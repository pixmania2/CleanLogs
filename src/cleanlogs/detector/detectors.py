from typing import Protocol

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.error_budget import ErrorBudgetDetector
from cleanlogs.detector.latency import LatencyDetector
from cleanlogs.detector.log_patterns import LogPatternDetector
from cleanlogs.detector.signals import Batch

POLL_SECONDS = 5


class Detector(Protocol):
    def update(self, now: float, batch: Batch) -> list[Alert]:
        """Return the alerts that opened or resolved."""
        ...


class CombinedDetector:
    """The detectors that run in production, side by side."""

    def __init__(self) -> None:
        self._detectors: list[Detector] = [
            ErrorBudgetDetector(),
            LatencyDetector(),
            LogPatternDetector(),
        ]

    def update(self, now: float, batch: Batch) -> list[Alert]:
        return [alert for detector in self._detectors for alert in detector.update(now, batch)]
