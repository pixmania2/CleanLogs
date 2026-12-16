"""Learns how slow each operation normally gets, and alerts when that changes.

Two rules run side by side:

- Some requests are extremely slow. The limit comes from extreme value theory, following the
  SPOT algorithm (Siffer et al., KDD 2017): fit a generalised Pareto distribution to the slowest
  requests, and place the limit where only one request in many thousand should land.
- Most requests are slower than usual, even if no single one is extreme.

Requests only count as normal once they are WINDOW_SECONDS old and nothing looked wrong in the
meantime. Otherwise a new problem would be learned before it could be noticed.

For work done from Kafka, latency includes the time an event spent waiting to be picked up.
"""

import math
from collections import deque
from datetime import UTC, datetime

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.signals import Batch

LEARNING_SAMPLES = 300
MEMORY_SAMPLES = 2000
REFIT_SAMPLES = 50
TAIL_SHARE = 0.05
RISK = 1e-4
# Smaller changes than this can be unusual, but nobody would notice them.
MIN_SLOWDOWN = 2
MIN_EXTRA_MS = 50
MIN_EXTRA_BACKGROUND_MS = 2000

WINDOW_SECONDS = 30
MIN_SLOW_REQUESTS = 5
EXTREME_SHARE = 0.1
SHIFTED_SHARE = 0.5
CALM = 0.5


def extreme_limit(values: list[float]) -> float:
    """The level that a new value should pass with a probability of RISK."""
    ordered = sorted(values)
    start = ordered[int(len(ordered) * (1 - TAIL_SHARE))]
    excesses = [value - start for value in ordered if value > start]
    if len(excesses) < 2:
        return start
    mean = sum(excesses) / len(excesses)
    variance = sum((excess - mean) ** 2 for excess in excesses) / (len(excesses) - 1)
    if variance == 0:
        return start + mean
    # Method of moments, which stays stable with few samples.
    shape = 0.5 * (1 - mean**2 / variance)
    scale = mean * (1 - shape)
    ratio = RISK * len(values) / len(excesses)
    if abs(shape) < 1e-6:
        return start - scale * math.log(ratio)
    return start + scale / shape * (ratio**-shape - 1)


class OperationLatency:
    """The normal and recent latency of one operation. Normal is learned on a log scale."""

    def __init__(self, background: bool) -> None:
        self._min_extra_ms = MIN_EXTRA_BACKGROUND_MS if background else MIN_EXTRA_MS
        self._normal: deque[float] = deque(maxlen=MEMORY_SAMPLES)
        self._since_fit = 0
        self._recent: deque[tuple[float, float]] = deque()
        self._noticeable_ms = math.inf
        self._extreme_ms = math.inf

    def add(self, ended_at: float, duration_ms: float) -> None:
        self._recent.append((ended_at, duration_ms))

    def expire(self, before: float, learn: bool) -> None:
        """Drop requests that have left the window, learning from them if all was well."""
        while self._recent and self._recent[0][0] <= before:
            _, duration_ms = self._recent.popleft()
            if learn and duration_ms <= self._extreme_ms:
                self._normal.append(math.log(max(duration_ms, 0.01)))
                self._since_fit += 1
        if len(self._normal) >= LEARNING_SAMPLES and self._since_fit >= REFIT_SAMPLES:
            self._fit()

    def _fit(self) -> None:
        self._since_fit = 0
        values = list(self._normal)
        usual_ms = math.exp(sorted(values)[int(len(values) * (1 - TAIL_SHARE))])
        self._noticeable_ms = max(usual_ms * MIN_SLOWDOWN, usual_ms + self._min_extra_ms)
        self._extreme_ms = max(math.exp(extreme_limit(values)), self._noticeable_ms)

    def slow(self) -> list[float]:
        return [ms for _, ms in self._recent if ms > self._noticeable_ms]

    def pressure(self) -> float:
        """How close the rules are to firing. One or more means that one of them fires."""
        if not self._recent:
            return 0
        extreme = sum(ms > self._extreme_ms for _, ms in self._recent) / len(self._recent)
        slow = len(self.slow()) / len(self._recent)
        return max(extreme / EXTREME_SHARE, slow / SHIFTED_SHARE)

    def describe(self) -> str:
        slow = sorted(self.slow())
        return (
            f"{len(slow) / len(self._recent):.0%} of requests are unusually slow, "
            f"taking about {slow[len(slow) // 2]:.0f} ms"
        )

    @property
    def is_idle(self) -> bool:
        return not self._recent


class LatencyDetector:
    def __init__(self) -> None:
        self._operations: dict[tuple[str, str], OperationLatency] = {}
        self._active: dict[tuple[str, str], Alert] = {}

    def update(self, now: float, batch: Batch) -> list[Alert]:
        """Return the alerts that opened or resolved."""
        for span in batch.spans:
            key = (span.service, span.operation)
            if key not in self._operations:
                self._operations[key] = OperationLatency(span.background)
            self._operations[key].add(span.ended_at, span.duration_ms)
        changed = []
        for key, operation in self._operations.items():
            calm = key not in self._active and operation.pressure() < CALM
            operation.expire(before=now - WINDOW_SECONDS, learn=calm)
            pressure = operation.pressure()
            if key not in self._active:
                if pressure >= 1 and len(operation.slow()) >= MIN_SLOW_REQUESTS:
                    alert = Alert(*key, operation.describe(), datetime.fromtimestamp(now, UTC))
                    self._active[key] = alert
                    changed.append(alert)
            elif pressure < CALM and not operation.is_idle:
                alert = self._active.pop(key)
                alert.resolved_at = datetime.fromtimestamp(now, UTC)
                changed.append(alert)
        return changed
