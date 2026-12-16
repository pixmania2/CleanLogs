import asyncio
import logging
import os
from collections import deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

import clickhouse_connect
import httpx
from clickhouse_connect.driver.asyncclient import AsyncClient
from fastapi import FastAPI

from cleanlogs.common.logs import configure_logging
from cleanlogs.detector.latency import Alert, Latency, LatencyMonitor
from cleanlogs.detector.slack import notify_slack

POLL_SECONDS = 5
LATENCY_QUERY = """
SELECT ServiceName, SpanName, quantile(0.95)(Duration) / 1e6, count()
FROM otel_traces
WHERE Timestamp > now() - INTERVAL 30 SECOND AND SpanKind = 'Server'
GROUP BY ServiceName, SpanName
"""

log = logging.getLogger(__name__)
recent_alerts: deque[Alert] = deque(maxlen=100)


async def check_latency(
    clickhouse: AsyncClient, http: httpx.AsyncClient, monitor: LatencyMonitor
) -> None:
    result = await clickhouse.query(LATENCY_QUERY)
    for alert in monitor.update([Latency(*row) for row in result.result_rows]):
        log.warning(alert.summary())
        if alert.resolved_at is None:
            recent_alerts.append(alert)
        await notify_slack(http, alert.summary())


async def watch() -> None:
    monitor = LatencyMonitor()
    async with (
        httpx.AsyncClient(timeout=5) as http,
        await clickhouse_connect.get_async_client(
            host=os.getenv("CLICKHOUSE_HOST", "localhost"),
            username="cleanlogs",
            password=os.getenv("CLICKHOUSE_PASSWORD", "cleanlogs"),
            database="cleanlogs",
        ) as clickhouse,
    ):
        while True:
            try:
                await check_latency(clickhouse, http, monitor)
            except Exception:
                log.exception("Latency check failed")
            await asyncio.sleep(POLL_SECONDS)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    task = asyncio.create_task(watch())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="Detector", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/alerts")
async def alerts() -> list[Alert]:
    return list(recent_alerts)
