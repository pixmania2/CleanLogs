import asyncio
import logging
import random
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from psycopg_pool import AsyncConnectionPool

from cleanlogs.common.database import database
from cleanlogs.common.events import EventBus, Handler, OrderEvent, OrderStatus, event_bus
from cleanlogs.common.logs import configure_logging

TRAVEL_SECONDS = 0.05
COURIERS = ["asha", "ben", "chen", "divya"]
TABLES = """
CREATE TABLE IF NOT EXISTS deliveries (
    order_id     uuid PRIMARY KEY,
    courier      text NOT NULL,
    assigned_at  timestamptz NOT NULL DEFAULT now(),
    delivered_at timestamptz
)
"""

log = logging.getLogger(__name__)


def deliver_orders(pool: AsyncConnectionPool, bus: EventBus) -> Handler:
    async def handle(event: OrderEvent) -> None:
        if event.type is not OrderStatus.ACCEPTED:
            return
        async with pool.connection() as connection:
            await connection.execute(
                "INSERT INTO deliveries (order_id, courier) VALUES (%s, %s)"
                " ON CONFLICT (order_id) DO NOTHING",
                (event.order_id, random.choice(COURIERS)),
            )
        log.info("Courier assigned to order %s", event.order_id)
        await bus.publish(event.becomes(OrderStatus.DISPATCHED))

        await asyncio.sleep(TRAVEL_SECONDS)
        async with pool.connection() as connection:
            await connection.execute(
                "UPDATE deliveries SET delivered_at = now()"
                " WHERE order_id = %s AND delivered_at IS NULL",
                (event.order_id,),
            )
        log.info("Order %s delivered", event.order_id)
        await bus.publish(event.becomes(OrderStatus.DELIVERED))

    return handle


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    async with (
        database("deliveries", TABLES) as pool,
        event_bus("delivery-service", lambda bus: deliver_orders(pool, bus)),
    ):
        yield


app = FastAPI(title="Delivery service", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
