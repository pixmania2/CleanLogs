"""Alerts when an error that is new, or normally rare, starts to repeat."""

import re
from collections import defaultdict, deque
from datetime import UTC, datetime

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.signals import Batch

WINDOW_SECONDS = 30
HISTORY_SECONDS = 600
MIN_REPEATS = 5
SURGE = 5
MAX_PATTERN_LENGTH = 100

VARIABLE = re.compile(r"[0-9a-f]{8}-[0-9a-f-]{27}|0x[0-9a-f]+|@[0-9a-f]+|\d+", re.IGNORECASE)


def pattern_of(body: str) -> str:
    """The first line of a message, without the parts that change each time."""
    first_line = body.strip().partition("\n")[0]
    return VARIABLE.sub("*", first_line)[:MAX_PATTERN_LENGTH]


class LogPatternDetector:
    def __init__(self) -> None:
        self._seen: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._active: dict[tuple[str, str], Alert] = {}

    def update(self, now: float, batch: Batch) -> list[Alert]:
        """Return the alerts that opened or resolved."""
        for log in batch.errors:
            self._seen[log.service, pattern_of(log.body)].append(log.at)
        changed = []
        for key, times in self._seen.items():
            while times and times[0] <= now - HISTORY_SECONDS:
                times.popleft()
            recent = sum(at > now - WINDOW_SECONDS for at in times)
            usual = (len(times) - recent) / (HISTORY_SECONDS / WINDOW_SECONDS - 1)
            if key not in self._active:
                if recent >= MIN_REPEATS and recent > usual * SURGE:
                    reason = f"An error repeated {recent} times in {WINDOW_SECONDS} seconds"
                    self._active[key] = Alert(*key, reason, datetime.fromtimestamp(now, UTC))
                    changed.append(self._active[key])
            elif recent < MIN_REPEATS:
                alert = self._active.pop(key)
                alert.resolved_at = datetime.fromtimestamp(now, UTC)
                changed.append(alert)
        return changed
