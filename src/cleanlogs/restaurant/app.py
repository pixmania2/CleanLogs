import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from cleanlogs.common.events import EventBus, Handler, OrderEvent, OrderStatus, event_bus
from cleanlogs.common.logs import configure_logging

ACCEPT_SECONDS = 0.05

# Prices in cents.
MENUS = {
    "spice-route": {"paneer-tikka": 1150, "dal-makhani": 950, "garlic-naan": 300},
    "noodle-bar": {"ramen": 1350, "gyoza": 700, "party-platter": 12000},
}

log = logging.getLogger(__name__)


def accept_orders(bus: EventBus) -> Handler:
    async def handle(event: OrderEvent) -> None:
        if event.type is OrderStatus.PAID:
            await asyncio.sleep(ACCEPT_SECONDS)
            log.info("Restaurant %s accepted order %s", event.restaurant_id, event.order_id)
            await bus.publish(event.becomes(OrderStatus.ACCEPTED))

    return handle


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    async with event_bus("restaurant-service", accept_orders):
        yield


app = FastAPI(title="Restaurant service", lifespan=lifespan)


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Item(ApiModel):
    item_id: str
    quantity: int = Field(gt=0)


class QuoteRequest(ApiModel):
    items: list[Item] = Field(min_length=1)


class Quote(ApiModel):
    total_cents: int


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/restaurants")
async def menus() -> dict[str, dict[str, int]]:
    return MENUS


@app.post("/restaurants/{restaurant_id}/quote")
async def quote(restaurant_id: str, request: QuoteRequest) -> Quote:
    menu = MENUS.get(restaurant_id, {})
    if any(item.item_id not in menu for item in request.items):
        raise HTTPException(404, "Unknown restaurant or menu item")
    return Quote(total_cents=sum(menu[item.item_id] * item.quantity for item in request.items))
