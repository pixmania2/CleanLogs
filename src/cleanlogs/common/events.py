"""Order events on Kafka, with the trace context carried in message headers."""

import asyncio
import logging
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress
from enum import StrEnum
from uuid import UUID

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer, ConsumerRecord
from opentelemetry import propagate, trace
from pydantic import BaseModel, ConfigDict, ValidationError
from pydantic.alias_generators import to_camel

TOPIC = "order-events"
RETRY_SECONDS = 1

log = logging.getLogger(__name__)
tracer = trace.get_tracer(__name__)


class OrderStatus(StrEnum):
    PAID = "PAID"
    ACCEPTED = "ACCEPTED"
    DISPATCHED = "DISPATCHED"
    DELIVERED = "DELIVERED"


class OrderEvent(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    type: OrderStatus
    order_id: UUID
    customer_id: str
    restaurant_id: str

    def becomes(self, status: OrderStatus) -> "OrderEvent":
        return self.model_copy(update={"type": status})


Handler = Callable[[OrderEvent], Awaitable[None]]


class EventBus:
    def __init__(self, producer: AIOKafkaProducer) -> None:
        self._producer = producer

    async def publish(self, event: OrderEvent) -> None:
        with tracer.start_as_current_span(f"send {TOPIC}", kind=trace.SpanKind.PRODUCER):
            carrier: dict[str, str] = {}
            propagate.inject(carrier)
            await self._producer.send_and_wait(
                TOPIC,
                key=str(event.order_id).encode(),
                value=event.model_dump_json(by_alias=True).encode(),
                headers=[(name, value.encode()) for name, value in carrier.items()],
            )


async def process(message: ConsumerRecord, handler: Handler) -> None:
    """Handle one message inside the trace that sent it, retrying until it succeeds."""
    carrier = {name: value.decode() for name, value in message.headers}
    with tracer.start_as_current_span(
        f"process {TOPIC}", context=propagate.extract(carrier), kind=trace.SpanKind.CONSUMER
    ):
        try:
            event = OrderEvent.model_validate_json(message.value)
        except ValidationError:
            log.exception("Skipped an event that could not be read")
            return
        while True:
            try:
                return await handler(event)
            except Exception:
                log.exception("Could not handle %s for order %s", event.type, event.order_id)
                await asyncio.sleep(RETRY_SECONDS)


async def _consume(consumer: AIOKafkaConsumer, handler: Handler) -> None:
    async for message in consumer:
        await process(message, handler)
        await consumer.commit()


@asynccontextmanager
async def event_bus(
    group_id: str, make_handler: Callable[[EventBus], Handler]
) -> AsyncIterator[None]:
    """Run a consumer in the background for as long as the context is open."""
    servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    consumer = AIOKafkaConsumer(
        TOPIC,
        bootstrap_servers=servers,
        group_id=group_id,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        # Otherwise a quiet partition can hold back messages from the others for half a second.
        fetch_max_wait_ms=50,
    )
    async with AIOKafkaProducer(bootstrap_servers=servers) as producer, consumer:
        task = asyncio.create_task(_consume(consumer, make_handler(EventBus(producer))))
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
