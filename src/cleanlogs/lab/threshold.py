"""Fixed limits on latency and errors, as a baseline to beat."""

from collections import defaultdict, deque
from datetime import UTC, datetime

import numpy as np

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.signals import Batch, Span

WINDOW_SECONDS = 30
MAX_P95_MS = 1500
MAX_ERROR_RATE = 0.05
MIN_REQUESTS = 10


class ThresholdDetector:
    """Opens one alert per broken limit, and resolves it when the operation recovers."""

    def __init__(self) -> None:
        self._recent: dict[tuple[str, str], deque[Span]] = defaultdict(deque)
        self._active: dict[tuple[str, str, str], Alert] = {}

    def update(self, now: float, batch: Batch) -> list[Alert]:
        """Return the alerts that opened or resolved.

        An operation with too few requests is left as it is, because silence is not recovery.
        """
        for span in batch.spans:
            if not span.background:
                self._recent[span.service, span.operation].append(span)
        changed = []
        for (service, operation), spans in self._recent.items():
            while spans and spans[0].ended_at <= now - WINDOW_SECONDS:
                spans.popleft()
            if len(spans) < MIN_REQUESTS:
                continue
            p95_ms = float(np.percentile([span.duration_ms for span in spans], 95))
            error_rate = sum(span.error for span in spans) / len(spans)
            limits = {
                "latency": (p95_ms > MAX_P95_MS, f"Slow, with a p95 of {p95_ms:.0f} ms"),
                "errors": (error_rate > MAX_ERROR_RATE, f"Failing {error_rate:.0%} of requests"),
            }
            for limit, (broken, reason) in limits.items():
                key = (service, operation, limit)
                time = datetime.fromtimestamp(now, UTC)
                if broken and key not in self._active:
                    self._active[key] = Alert(service, operation, reason, time)
                    changed.append(self._active[key])
                elif not broken and key in self._active:
                    alert = self._active.pop(key)
                    alert.resolved_at = time
                    changed.append(alert)
        return changed
