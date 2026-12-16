import asyncio
from types import SimpleNamespace
from uuid import uuid4

from cleanlogs.common import events
from cleanlogs.common.events import OrderEvent, OrderStatus, process

EVENT = OrderEvent(
    type=OrderStatus.PAID, order_id=uuid4(), customer_id="c1", restaurant_id="noodle-bar"
)


def message(value: bytes) -> SimpleNamespace:
    return SimpleNamespace(value=value, headers=[])


def test_event_uses_the_field_names_java_expects():
    assert set(EVENT.model_dump(by_alias=True)) == {
        "type",
        "orderId",
        "customerId",
        "restaurantId",
    }


def test_failed_event_is_retried(monkeypatch):
    monkeypatch.setattr(events, "RETRY_SECONDS", 0)
    attempts = []

    async def fail_once(event: OrderEvent) -> None:
        attempts.append(event)
        if len(attempts) == 1:
            raise ConnectionError("database is down")

    asyncio.run(process(message(EVENT.model_dump_json(by_alias=True).encode()), fail_once))

    assert attempts == [EVENT, EVENT]


def test_unreadable_event_is_skipped():
    async def handler(_: OrderEvent) -> None:
        raise AssertionError("should not be called")

    asyncio.run(process(message(b'{"type": "UNKNOWN"}'), handler))
