import asyncio
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
from uuid import UUID

import clickhouse_connect
import httpx
from clickhouse_connect.driver.asyncclient import AsyncClient
from fastapi import FastAPI, HTTPException, Request

from cleanlogs.common.database import database
from cleanlogs.common.logs import configure_logging
from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.detectors import POLL_SECONDS, CombinedDetector
from cleanlogs.detector.incidents import Incident, IncidentManager
from cleanlogs.detector.outputs import Announcer, configured_outputs
from cleanlogs.detector.signals import Batch
from cleanlogs.detector.store import TABLES, IncidentStore
from cleanlogs.detector.telemetry import ARRIVAL_SECONDS, CONNECTIONS, ERRORS, SPANS, to_batch
from cleanlogs.investigator.claude_code import Outcome

# On start, learn from this much history instead of beginning with nothing.
HISTORY_SECONDS = 600
# After an outage of the store, catch up in steps of at most this length.
MAX_STEP_SECONDS = 60

log = logging.getLogger(__name__)


class Watcher:
    """Reads new telemetry, runs the detectors and keeps the incidents up to date."""

    def __init__(self, clickhouse: AsyncClient, store: IncidentStore, announcer: Announcer) -> None:
        self._clickhouse = clickhouse
        self._store = store
        self._announcer = announcer
        self._detector = CombinedDetector()
        self._announced: set[UUID] = set()
        self._unsaved: dict[UUID, Incident] = {}
        self._read_until = 0.0
        self.incidents = IncidentManager()

    async def start(self) -> None:
        """Learn from recent history, and carry on with incidents from before a restart."""
        unresolved = await self._store.unresolved()
        self._announced = {incident.id for incident in unresolved}
        self.incidents = IncidentManager(unresolved)
        end = await self._clock() - ARRIVAL_SECONDS
        self._read_until = end - HISTORY_SECONDS
        history = await self._read(end)
        await self._find_connections(end)
        active: list[Alert] = []
        tick = end - HISTORY_SECONDS
        while tick < end:
            tick += POLL_SECONDS
            batch = Batch(
                [s for s in history.spans if tick - POLL_SECONDS < s.ended_at <= tick],
                [e for e in history.errors if tick - POLL_SECONDS < e.at <= tick],
            )
            changed = self._detector.update(tick, batch)
            active = [alert for alert in active + changed if alert.resolved_at is None]
        # Alerts from before the restart are raised again here if the problem is still there.
        for incident in unresolved:
            for alert in incident.alerts:
                alert.resolved_at = alert.resolved_at or datetime.fromtimestamp(end, UTC)
        await self._handle(end, active)

    async def check(self) -> None:
        end = min(await self._clock() - ARRIVAL_SECONDS, self._read_until + MAX_STEP_SECONDS)
        batch = await self._read(end)
        await self._find_connections(end)
        await self._handle(end, self._detector.update(end, batch))

    async def acknowledge(self, incident_id: UUID) -> Incident | None:
        incident = self.incidents.acknowledge(incident_id, datetime.now(UTC))
        if incident:
            await self._store.save(incident)
        return incident

    async def _handle(self, now: float, alerts: list[Alert]) -> None:
        for incident in self.incidents.update(datetime.fromtimestamp(now, UTC), alerts):
            log.info("Incident %s is %s: %s", incident.id, incident.status, incident.title)
            self._unsaved[incident.id] = incident
        # Anything that cannot be saved now is tried again on the next check.
        for incident in list(self._unsaved.values()):
            await self._store.save(incident)
            del self._unsaved[incident.id]
            is_new = incident.id not in self._announced
            self._announced.add(incident.id)
            await self._announcer.announce(incident, is_new)

    async def _clock(self) -> float:
        result = await self._clickhouse.query("SELECT toFloat64(now64(6))")
        return result.result_rows[0][0]

    async def _read(self, end: float) -> Batch:
        period = {"start": self._read_until, "end": end}
        spans = await self._clickhouse.query(SPANS, parameters=period)
        errors = await self._clickhouse.query(ERRORS, parameters=period)
        self._read_until = end
        return to_batch(spans.result_rows, errors.result_rows)

    async def _find_connections(self, end: float) -> None:
        period = {"start": end - MAX_STEP_SECONDS, "end": end}
        found = await self._clickhouse.query(CONNECTIONS, parameters=period)
        self.incidents.connections |= {frozenset(pair) for pair in found.result_rows}


async def watch(watcher: Watcher) -> None:
    started = False
    while True:
        try:
            if started:
                await watcher.check()
            else:
                await watcher.start()
                started = True
        except Exception:
            log.exception("Detection failed")
        await asyncio.sleep(POLL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    async with (
        database("incidents", TABLES) as pool,
        httpx.AsyncClient(timeout=5) as http,
        await clickhouse_connect.get_async_client(
            host=os.getenv("CLICKHOUSE_HOST", "localhost"),
            username="cleanlogs",
            password=os.getenv("CLICKHOUSE_PASSWORD", "cleanlogs"),
            database="cleanlogs",
        ) as clickhouse,
    ):
        store = IncidentStore(pool)
        watcher = Watcher(clickhouse, store, Announcer(configured_outputs(http)))
        app.state.store = store
        app.state.watcher = watcher
        task = asyncio.create_task(watch(watcher))
        yield
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="Detector", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/incidents")
async def incidents(request: Request) -> list[Incident]:
    """The latest incidents, newest first."""
    return await request.app.state.store.recent()


@app.get("/incidents/{incident_id}")
async def incident(incident_id: UUID, request: Request) -> Incident:
    found = await request.app.state.store.get(incident_id)
    if not found:
        raise HTTPException(404, "Unknown incident")
    return found


@app.post("/incidents/{incident_id}/acknowledge")
async def acknowledge(incident_id: UUID, request: Request) -> Incident:
    """Record that a person is looking at an incident."""
    acknowledged = await request.app.state.watcher.acknowledge(incident_id)
    if not acknowledged:
        raise HTTPException(404, "No unresolved incident with this ID")
    return acknowledged


@app.put("/incidents/{incident_id}/investigation")
async def save_investigation(incident_id: UUID, outcome: Outcome, request: Request) -> Outcome:
    """Keep what the investigator found. A later investigation replaces an earlier one."""
    await incident(incident_id, request)
    await request.app.state.store.save_investigation(incident_id, outcome)
    return outcome


@app.get("/incidents/{incident_id}/investigation")
async def investigation(incident_id: UUID, request: Request) -> Outcome:
    found = await request.app.state.store.investigation(incident_id)
    if not found:
        raise HTTPException(404, "This incident has not been investigated")
    return found
