from dataclasses import dataclass
from datetime import datetime


@dataclass
class Alert:
    service: str
    operation: str
    reason: str
    started_at: datetime
    resolved_at: datetime | None = None

    def summary(self) -> str:
        return f"{self.service}, {self.operation}: {self.reason}"
