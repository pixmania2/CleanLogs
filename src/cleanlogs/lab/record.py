"""Runs one scenario under steady traffic, and saves what the detectors would have seen."""

import gzip
import json
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

from pydantic import BaseModel

from cleanlogs.detector.signals import Batch
from cleanlogs.detector.telemetry import CONNECTIONS, ERRORS, SPANS, to_batch
from cleanlogs.lab import faults
from cleanlogs.lab.harm import Harm, measure_harm
from cleanlogs.lab.scenario import Scenario, TrafficPeak
from cleanlogs.lab.stack import clickhouse, compose, now, run

WARM_UP_SECONDS = 20
LEARNING_SECONDS = 140  # Detectors may learn, but their alerts do not count.
HEALTHY_SECONDS = 60
FAULT_SECONDS = 120
FLUSH_SECONDS = 10
TRAFFIC = "cleanlogs-traffic"


class Recording(BaseModel):
    scenario: str
    started_at: float
    injected_at: float
    ended_at: float
    batch: Batch
    connections: list[tuple[str, str]]
    harm: Harm

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(gzip.compress(self.model_dump_json().encode()))

    @classmethod
    def load(cls, path: Path) -> "Recording":
        return cls.model_validate_json(gzip.decompress(path.read_bytes()))


def fetch(query: str, start: float, end: float) -> list[list]:
    rows = clickhouse(f"{query} FORMAT JSONCompactEachRow", start=str(start), end=str(end))
    return [json.loads(row) for row in rows.splitlines()]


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
    """Raises a RuntimeError if a fault did no harm, or a harmless scenario did."""
    with faults.prepared(scenario), traffic(scenario):
        time.sleep(WARM_UP_SECONDS)
        started_at = now()
        time.sleep(LEARNING_SECONDS + HEALTHY_SECONDS)
        injected_at = now()
        faults.apply(scenario)
        time.sleep(FAULT_SECONDS)
        ended_at = now()
        undelivered = faults.undelivered_share(injected_at, ended_at)
        time.sleep(FLUSH_SECONDS)
    batch = to_batch(fetch(SPANS, started_at, ended_at), fetch(ERRORS, started_at, ended_at))
    harm = measure_harm(batch.spans, injected_at, undelivered)
    if harm.is_real != bool(scenario.cause):
        raise RuntimeError(f"Not what this scenario should do to customers: {harm.describe()}")
    return Recording(
        scenario=scenario.name,
        started_at=started_at,
        injected_at=injected_at,
        ended_at=ended_at,
        batch=batch,
        connections=fetch(CONNECTIONS, injected_at - 60, injected_at),
        harm=harm,
    )
