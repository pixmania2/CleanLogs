"""Builds steady streams of telemetry for detector tests."""

from collections.abc import Callable

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.signals import Batch, ErrorLog, Span

POLL = 5


def requests(
    seconds: range,
    duration_ms: Callable[[int], float] = lambda n: 50 + n % 7,
    is_error: Callable[[int], bool] = lambda n: False,
    background: bool = False,
) -> list[Span]:
    """Four requests a second to the payment service."""
    return [
        Span(
            second + part / 4,
            "payment-service",
            "POST /payments",
            duration_ms(second * 4 + part),
            is_error(second * 4 + part),
            background,
        )
        for second in seconds
        for part in range(4)
    ]


def run(detector, spans: list[Span], errors: list[ErrorLog] | None = None) -> list[Alert]:
    """Feed telemetry to a detector as if it were live, and return the alerts that opened."""
    errors = errors or []
    last = max([span.ended_at for span in spans] + [error.at for error in errors])
    opened = []
    now = 0
    while now <= last:
        now += POLL
        batch = Batch(
            [span for span in spans if now - POLL <= span.ended_at < now],
            [error for error in errors if now - POLL <= error.at < now],
        )
        opened += [alert for alert in detector.update(now, batch) if alert.resolved_at is None]
    return opened
