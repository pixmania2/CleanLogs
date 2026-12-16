"""Runs one scenario under steady traffic, and saves the spans it produced."""

import gzip
import json
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

from cleanlogs.lab import faults
from cleanlogs.lab.scenario import Scenario, TrafficPeak
from cleanlogs.lab.stack import clickhouse, compose, now, run

WARM_UP_SECONDS = 40
LEARNING_SECONDS = 60  # Detectors may learn, but their alerts do not count.
HEALTHY_SECONDS = 60
FAULT_SECONDS = 120
FLUSH_SECONDS = 10
TRAFFIC = "cleanlogs-traffic"

SPANS = """
SELECT toFloat64(Timestamp) + Duration / 1e9 AS ended_at, ServiceName, SpanName,
    Duration / 1e6, StatusCode = 'Error'
FROM otel_traces
WHERE SpanKind = 'Server'
    AND ended_at BETWEEN {start:Float64} AND {end:Float64}
ORDER BY ended_at
FORMAT JSONCompactEachRow
"""


class Span(BaseModel):
    ended_at: float
    service: str
    operation: str
    duration_ms: float
    error: bool

    @property
    def started_at(self) -> float:
        return self.ended_at - self.duration_ms / 1000


class Recording(BaseModel):
    scenario: str
    started_at: datetime
    injected_at: datetime
    ended_at: datetime
    spans: list[Span]

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(gzip.compress(self.model_dump_json().encode()))

    @classmethod
    def load(cls, path: Path) -> "Recording":
        return cls.model_validate_json(gzip.decompress(path.read_bytes()))


def fetch_spans(start: datetime, end: datetime) -> list[Span]:
    rows = clickhouse(SPANS, start=str(start.timestamp()), end=str(end.timestamp()))
    names = list(Span.model_fields)
    return [Span(**dict(zip(names, json.loads(row), strict=True))) for row in rows.splitlines()]


@contextmanager
def traffic(scenario: Scenario) -> Iterator[None]:
    healthy = WARM_UP_SECONDS + LEARNING_SECONDS + HEALTHY_SECONDS
    settings = [f"--env=DURATION={healthy + FAULT_SECONDS * 3}"]
    if isinstance(scenario.action, TrafficPeak):
        settings.append(f"--env=PEAK_AFTER={healthy}")
    stop_traffic()
    compose("run", "--detach", "--no-deps", "--name", TRAFFIC, *settings, "traffic")
    try:
        yield
    finally:
        stop_traffic()


def stop_traffic() -> None:
    with suppress(RuntimeError):
        run("docker", "rm", "--force", TRAFFIC)


def record(scenario: Scenario) -> Recording:
    with faults.prepared(scenario), traffic(scenario):
        time.sleep(WARM_UP_SECONDS)
        started_at = now()
        time.sleep(LEARNING_SECONDS + HEALTHY_SECONDS)
        injected_at = now()
        faults.apply(scenario)
        time.sleep(FAULT_SECONDS)
        ended_at = now()
        time.sleep(FLUSH_SECONDS)
    spans = fetch_spans(started_at, ended_at)
    if not spans:
        raise RuntimeError("No requests were recorded")
    return Recording(
        scenario=scenario.name,
        started_at=started_at,
        injected_at=injected_at,
        ended_at=ended_at,
        spans=spans,
    )
