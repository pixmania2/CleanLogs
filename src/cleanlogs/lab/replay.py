"""Feeds a recording to a detector, with the timing it would have had live."""

from collections.abc import Callable, Iterator
from datetime import UTC, datetime

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.detectors import POLL_SECONDS, CombinedDetector, Detector
from cleanlogs.detector.error_budget import ErrorBudgetDetector
from cleanlogs.detector.incidents import Incident, IncidentManager
from cleanlogs.detector.latency import LatencyDetector
from cleanlogs.detector.log_patterns import LogPatternDetector
from cleanlogs.detector.signals import Batch
from cleanlogs.detector.telemetry import ARRIVAL_SECONDS
from cleanlogs.lab.prototype import PrototypeDetector
from cleanlogs.lab.record import Recording
from cleanlogs.lab.threshold import ThresholdDetector

CLEANLOGS = "CleanLogs"
CONTENDERS: dict[str, Callable[[], Detector]] = {
    "Fixed threshold": ThresholdDetector,
    "2025 prototype": PrototypeDetector,
    CLEANLOGS: CombinedDetector,
}
PARTS: dict[str, Callable[[], Detector]] = {
    "Error budget": ErrorBudgetDetector,
    "Latency": LatencyDetector,
    "Log patterns": LogPatternDetector,
}


def steps(recording: Recording) -> Iterator[tuple[float, Batch]]:
    """Each check of a live detector: the time, and what had arrived since the last one."""
    spans = iter(recording.batch.spans)
    errors = iter(recording.batch.errors)
    span, error = next(spans, None), next(errors, None)
    now = recording.started_at + POLL_SECONDS
    while now <= recording.ended_at:
        batch = Batch([], [])
        while span and span.ended_at <= now - ARRIVAL_SECONDS:
            batch.spans.append(span)
            span = next(spans, None)
        while error and error.at <= now - ARRIVAL_SECONDS:
            batch.errors.append(error)
            error = next(errors, None)
        yield now, batch
        now += POLL_SECONDS


def replay(recording: Recording, detector: Detector) -> tuple[list[Alert], list[Incident]]:
    """Return every alert and every incident that the detector would have opened."""
    manager = IncidentManager()
    manager.connections = {frozenset(pair) for pair in recording.connections}
    alerts: list[Alert] = []
    incidents: dict = {}
    for now, batch in steps(recording):
        changed = detector.update(now, batch)
        alerts += [alert for alert in changed if alert.resolved_at is None]
        for incident in manager.update(datetime.fromtimestamp(now, UTC), changed):
            incidents[incident.id] = incident
    return alerts, list(incidents.values())
