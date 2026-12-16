"""Alerts on how fast an operation spends its error budget.

This is the two-window method from the Google SRE workbook, with its windows shortened to suit
runs of a few minutes. The long window shows that the problem matters, and the short window
that it is still happening.
"""

from collections import defaultdict, deque
from datetime import UTC, datetime

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.signals import Batch

ERROR_BUDGET = 0.01
MAX_BURN_RATE = 10
LONG_SECONDS = 60
SHORT_SECONDS = 15
MIN_ERRORS = 5


class ErrorBudgetDetector:
    def __init__(self) -> None:
        self._requests: dict[tuple[str, str], deque[tuple[float, bool]]] = defaultdict(deque)
        self._active: dict[tuple[str, str], Alert] = {}

    def update(self, now: float, batch: Batch) -> list[Alert]:
        """Return the alerts that opened or resolved."""
        for span in batch.spans:
            self._requests[span.service, span.operation].append((span.ended_at, span.error))
        changed = []
        for key, requests in self._requests.items():
            while requests and requests[0][0] <= now - LONG_SECONDS:
                requests.popleft()
            recent = [error for at, error in requests if at > now - SHORT_SECONDS]
            long_burn = burn_rate([error for _, error in requests])
            short_burn = burn_rate(recent)
            errors = sum(error for _, error in requests)
            if key not in self._active:
                if min(long_burn, short_burn) >= MAX_BURN_RATE and errors >= MIN_ERRORS:
                    reason = f"Failing {long_burn * ERROR_BUDGET:.0%} of requests"
                    alert = Alert(*key, reason, datetime.fromtimestamp(now, UTC))
                    self._active[key] = alert
                    changed.append(alert)
            elif recent and short_burn < MAX_BURN_RATE:
                alert = self._active.pop(key)
                alert.resolved_at = datetime.fromtimestamp(now, UTC)
                changed.append(alert)
        return changed


def burn_rate(errors: list[bool]) -> float:
    """How many times faster than allowed the error budget is being spent."""
    return sum(errors) / len(errors) / ERROR_BUDGET if errors else 0
