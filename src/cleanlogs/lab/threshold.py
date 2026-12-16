"""Fixed limits on latency and errors. Later detectors have to beat this baseline."""

from dataclasses import dataclass
from datetime import datetime

from cleanlogs.detector.alerts import Alert

WINDOW_SECONDS = 30
POLL_SECONDS = 5
MAX_P95_MS = 1500
MAX_ERROR_RATE = 0.05
MIN_REQUESTS = 10


@dataclass(frozen=True)
class Measurement:
    """One operation's requests over the last WINDOW_SECONDS."""

    service: str
    operation: str
    p95_ms: float
    requests: int
    errors: int


class ThresholdMonitor:
    """Opens one alert per broken limit, and resolves it when the operation recovers."""

    def __init__(self) -> None:
        self._active: dict[tuple[str, str, str], Alert] = {}

    def update(self, now: datetime, measurements: list[Measurement]) -> list[Alert]:
        """Return the alerts that opened or resolved.

        An operation with too few requests is left as it is, because silence is not recovery.
        """
        changed = []
        for m in measurements:
            if m.requests < MIN_REQUESTS:
                continue
            error_rate = m.errors / m.requests
            limits = {
                "latency": (m.p95_ms > MAX_P95_MS, f"Slow, with a p95 of {m.p95_ms:.0f} ms"),
                "errors": (error_rate > MAX_ERROR_RATE, f"Failing {error_rate:.0%} of requests"),
            }
            for limit, (broken, reason) in limits.items():
                key = (m.service, m.operation, limit)
                if broken and key not in self._active:
                    self._active[key] = Alert(m.service, m.operation, reason, now)
                    changed.append(self._active[key])
                elif not broken and key in self._active:
                    alert = self._active.pop(key)
                    alert.resolved_at = now
                    changed.append(alert)
        return changed
