import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from psycopg_pool import AsyncConnectionPool

from cleanlogs.common.database import database
from cleanlogs.common.events import Handler, OrderEvent, event_bus
from cleanlogs.common.logs import configure_logging

TABLES = """
CREATE TABLE IF NOT EXISTS notifications (
    order_id    uuid NOT NULL,
    type        text NOT NULL,
    customer_id text NOT NULL,
    sent_at     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (order_id, type)
)
"""

log = logging.getLogger(__name__)


def notify_customers(pool: AsyncConnectionPool) -> Handler:
    async def handle(event: OrderEvent) -> None:
        async with pool.connection() as connection:
            result = await connection.execute(
                "INSERT INTO notifications (order_id, type, customer_id) VALUES (%s, %s, %s)"
                " ON CONFLICT DO NOTHING",
                (event.order_id, event.type, event.customer_id),
            )
        if result.rowcount:
            log.info("Told the customer that order %s is %s", event.order_id, event.type)

    return handle


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    async with (
        database("notifications", TABLES) as pool,
        event_bus("notification-service", lambda _: notify_customers(pool)),
    ):
        yield


app = FastAPI(title="Notification service", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
