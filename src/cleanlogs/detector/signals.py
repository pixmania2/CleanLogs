"""What detectors look at: finished requests, finished Kafka messages and error logs."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Span:
    ended_at: float
    service: str
    operation: str
    duration_ms: float
    error: bool
    # True for work done from Kafka, where no customer is waiting.
    background: bool = False

    @property
    def started_at(self) -> float:
        return self.ended_at - self.duration_ms / 1000


@dataclass(frozen=True)
class ErrorLog:
    at: float
    service: str
    body: str


@dataclass(frozen=True)
class Batch:
    """Everything that arrived since the last look."""

    spans: list[Span] = field(default_factory=list)
    errors: list[ErrorLog] = field(default_factory=list)
