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
        if self.resolved_at:
            return f"Resolved: {self.operation} on {self.service}"
        return f"{self.reason}: {self.operation} on {self.service}"
