from datetime import UTC, datetime

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.signals import Span
from cleanlogs.lab.console_data import chart_for

OPENED = 1_000.0


def alert(service: str, operation: str) -> Alert:
    return Alert(service, operation, "reason", datetime.fromtimestamp(OPENED, UTC))


def span(seconds: float, service: str, operation: str, ms: float = 10, error: bool = False):
    return Span(OPENED + seconds, service, operation, ms, error, background="process" in operation)


def test_prefers_what_customers_felt_at_order_service():
    spans = [span(t, "order-service", "POST /orders", error=t > 0) for t in range(-90, 90, 2)]
    spans += [span(1, "payment-service", "POST /payments")]
    chart = chart_for(
        [alert("payment-service", "POST /payments"), alert("order-service", "POST /orders")],
        spans,
        OPENED,
    )
    assert (chart.measure, chart.service, chart.operation) == (
        "failed",
        "order-service",
        "POST /orders",
    )
    assert chart.seconds[0] == -90 and chart.seconds[-1] == 85
    assert chart.values[0] == 0 and chart.values[-1] == 1


def test_shows_the_slowest_requests_when_nothing_fails():
    spans = [
        span(t, "delivery-service", "process order-events", ms=100 + max(t, 0) * 100)
        for t in range(-90, 90)
    ]
    chart = chart_for([alert("delivery-service", "process order-events")], spans, OPENED)
    assert chart.measure == "slowest"
    assert chart.values[0] < 200 < 8_000 < chart.values[-1]


def test_counts_handled_messages_when_no_operation_alerted():
    spans = [span(t, "notification-service", "process order-events") for t in range(-90, 90)]
    spans = [s for s in spans if s.ended_at < OPENED or s.ended_at % 2 == 0]
    chart = chart_for([alert("notification-service", "Skipped an event")], spans, OPENED)
    assert (chart.measure, chart.operation) == ("handled", "process order-events")
    assert chart.values[0] == 5 and chart.values[-1] < 5
