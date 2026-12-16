import asyncio
import logging
import os
from collections import deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime

import clickhouse_connect
import httpx
from clickhouse_connect.driver.asyncclient import AsyncClient
from fastapi import FastAPI

from cleanlogs.common.logs import configure_logging
from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.slack import notify_slack
from cleanlogs.detector.threshold import (
    POLL_SECONDS,
    WINDOW_SECONDS,
    Measurement,
    ThresholdMonitor,
)

MEASURE = f"""
SELECT ServiceName, SpanName, quantile(0.95)(Duration) / 1e6, count(),
    countIf(StatusCode = 'Error')
FROM otel_traces
WHERE Timestamp > now() - INTERVAL {WINDOW_SECONDS} SECOND AND SpanKind = 'Server'
GROUP BY ServiceName, SpanName
"""

log = logging.getLogger(__name__)
recent_alerts: deque[Alert] = deque(maxlen=100)


async def check(
    clickhouse: AsyncClient, http: httpx.AsyncClient, monitor: ThresholdMonitor
) -> None:
    result = await clickhouse.query(MEASURE)
    measurements = [Measurement(*row) for row in result.result_rows]
    for alert in monitor.update(datetime.now(UTC), measurements):
        log.warning(alert.summary())
        if alert.resolved_at is None:
            recent_alerts.append(alert)
        await notify_slack(http, alert.summary())


async def watch() -> None:
    monitor = ThresholdMonitor()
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
                await check(clickhouse, http, monitor)
            except Exception:
                log.exception("Check failed")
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
