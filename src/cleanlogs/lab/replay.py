"""Feeds a recording to each detector, in the order it would have seen the data live."""

from collections import defaultdict
from collections.abc import Callable, Iterator
from datetime import UTC, datetime

import numpy as np

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.threshold import (
    POLL_SECONDS,
    WINDOW_SECONDS,
    Measurement,
    ThresholdMonitor,
)
from cleanlogs.lab.prototype import BIN_SECONDS, PrototypeMonitor
from cleanlogs.lab.record import Recording, Span

Groups = dict[tuple[str, str], list[Span]]


def ticks(recording: Recording, seconds: int) -> Iterator[float]:
    end = recording.ended_at.timestamp()
    tick = recording.started_at.timestamp() + seconds
    while tick <= end:
        yield tick
        tick += seconds


def by_operation(spans: list[Span]) -> Groups:
    groups: Groups = defaultdict(list)
    for span in spans:
        groups[span.service, span.operation].append(span)
    return groups


def replay_threshold(recording: Recording) -> list[Alert]:
    monitor = ThresholdMonitor()
    opened = []
    for tick in ticks(recording, POLL_SECONDS):
        visible = [
            span
            for span in recording.spans
            if span.ended_at <= tick and span.started_at > tick - WINDOW_SECONDS
        ]
        measurements = [
            Measurement(
                service,
                operation,
                p95_ms=float(np.percentile([span.duration_ms for span in spans], 95)),
                requests=len(spans),
                errors=sum(span.error for span in spans),
            )
            for (service, operation), spans in by_operation(visible).items()
        ]
        changed = monitor.update(datetime.fromtimestamp(tick, UTC), measurements)
        opened += [alert for alert in changed if alert.resolved_at is None]
    return opened


def replay_prototype(recording: Recording) -> list[Alert]:
    monitor = PrototypeMonitor()
    opened = []
    for tick in ticks(recording, BIN_SECONDS):
        newest = [span for span in recording.spans if tick - BIN_SECONDS < span.ended_at <= tick]
        for (service, operation), spans in by_operation(newest).items():
            changed = monitor.update(
                datetime.fromtimestamp(tick, UTC),
                service,
                operation,
                latency_ms=float(np.mean([span.duration_ms for span in spans])),
                error_rate=float(np.mean([span.error for span in spans])),
            )
            opened += [alert for alert in changed if alert.resolved_at is None]
    return opened


DETECTORS: dict[str, Callable[[Recording], list[Alert]]] = {
    "Fixed threshold": replay_threshold,
    "2025 prototype": replay_prototype,
}
