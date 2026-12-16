"""A fixed latency threshold. Later detectors have to beat this baseline."""

from dataclasses import dataclass
from datetime import UTC, datetime

THRESHOLD_MS = 1500
MIN_REQUESTS = 10


@dataclass(frozen=True)
class Latency:
    service: str
    operation: str
    p95_ms: float
    requests: int


@dataclass
class Alert:
    service: str
    operation: str
    p95_ms: float
    started_at: datetime
    resolved_at: datetime | None = None

    def summary(self) -> str:
        if self.resolved_at:
            return f"Resolved: {self.operation} on {self.service} is fast again"
        return (
            f"Slow requests: {self.operation} on {self.service} has a p95 of "
            f"{self.p95_ms:.0f} ms (limit {THRESHOLD_MS} ms)"
        )


class LatencyMonitor:
    """Opens one alert per slow operation, and resolves it when the operation recovers."""

    def __init__(self) -> None:
        self._active: dict[tuple[str, str], Alert] = {}

    def update(self, measurements: list[Latency]) -> list[Alert]:
        """Return the alerts that opened or resolved.

        An operation with too few requests is left as it is, because silence is not recovery.
        """
        changed = []
        for latency in measurements:
            if latency.requests < MIN_REQUESTS:
                continue
            key = (latency.service, latency.operation)
            slow = latency.p95_ms > THRESHOLD_MS
            if slow and key not in self._active:
                alert = Alert(latency.service, latency.operation, latency.p95_ms, datetime.now(UTC))
                self._active[key] = alert
                changed.append(alert)
            elif not slow and key in self._active:
                alert = self._active.pop(key)
                alert.resolved_at = datetime.now(UTC)
                changed.append(alert)
        return changed
