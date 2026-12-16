import subprocess
from datetime import UTC, datetime

import pytest
from signals import requests

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.incidents import Incident
from cleanlogs.detector.signals import Batch
from cleanlogs.lab.harm import measure_harm
from cleanlogs.lab.record import Recording
from cleanlogs.lab.replay import replay
from cleanlogs.lab.scenario import ROOT, Release, load_scenarios
from cleanlogs.lab.score import score, scorecard
from cleanlogs.lab.threshold import ThresholdDetector

SCENARIOS = {scenario.name: scenario for scenario in load_scenarios()}
INJECTED = 200
ENDED = 320


def as_customer_requests(spans):
    return [span.__class__(**{**span.__dict__, "service": "order-service"}) for span in spans]


def record(scenario: str, fault_ms: float = 50) -> Recording:
    """Steady payments, which may slow down when the fault starts."""
    spans = requests(range(INJECTED)) + requests(range(INJECTED, ENDED), lambda n: fault_ms)
    return Recording(
        scenario=scenario,
        started_at=0,
        injected_at=INJECTED,
        ended_at=ENDED,
        batch=Batch(spans, []),
        connections=[],
        harm=measure_harm(as_customer_requests(spans), INJECTED, undelivered=0),
    )


def alert(service: str, seconds: int) -> Alert:
    return Alert(service, "POST /payments", "Slow", datetime.fromtimestamp(seconds, UTC))


def test_there_are_twelve_faults_with_four_held_back():
    faults = [scenario for scenario in SCENARIOS.values() if scenario.cause]

    assert len(faults) == 12
    assert sum(fault.held_back for fault in faults) == 4
    assert all(fault.action and fault.affects for fault in faults)


@pytest.mark.parametrize(
    "patch", sorted((ROOT / "faultlab/releases").glob("*.patch")), ids=lambda path: path.stem
)
def test_release_patch_applies(patch):
    subprocess.run(["git", "apply", "--check", str(patch)], cwd=ROOT, check=True)


def test_every_release_patch_is_used():
    used = {s.action.patch for s in SCENARIOS.values() if isinstance(s.action, Release)}

    assert used - {None} == {path.stem for path in (ROOT / "faultlab/releases").glob("*.patch")}


def test_replayed_fault_opens_one_incident():
    alerts, incidents = replay(record("slow-payment-provider", fault_ms=2500), ThresholdDetector())

    assert [found.service for found in alerts] == ["payment-service"]
    assert INJECTED < alerts[0].started_at.timestamp() < INJECTED + 30
    assert len(incidents) == 1


def test_alerts_are_judged_by_time_and_service():
    fault = SCENARIOS["slow-payment-provider"]
    alerts = [
        alert("payment-service", 100),  # While learning, so not counted.
        alert("payment-service", 150),  # Before the fault.
        alert("restaurant-service", 210),  # Not affected by the fault.
        alert("payment-service", 225),
    ]
    incidents = [Incident(started_at=a.started_at, alerts=[a]) for a in alerts]

    result = score(fault, record(fault.name), alerts, incidents)

    assert result.seconds_to_detect == 25
    assert (result.matched, result.false_alarms) == (1, 2)
    assert (result.incidents, result.healthy_incidents) == (3, 1)


def test_any_alert_in_a_harmless_scenario_is_a_false_alarm():
    quiet = SCENARIOS["healthy-payment-release"]

    result = score(quiet, record(quiet.name), [alert("payment-service", 225)], [])

    assert not result.detected
    assert result.false_alarms == 1


def test_harm_is_measured_from_the_customers_side():
    spans = as_customer_requests(requests(range(INJECTED)))

    def harm(undelivered=0, **fault):
        during = as_customer_requests(requests(range(INJECTED, ENDED), **fault))
        return measure_harm(spans + during, INJECTED, undelivered)

    assert not harm().is_real
    assert harm(undelivered=0.9).describe() == "90% of orders not delivered"
    assert harm(is_error=lambda n: n % 4 == 0).describe() == "25% of requests failed"
    assert "went from 56 to 900 ms" in harm(duration_ms=lambda n: 900).describe()


def test_scorecard_reports_detections_and_misses():
    recordings = [record("slow-payment-provider", fault_ms=2500), record("missing-index")]

    card = scorecard(list(SCENARIOS.values()), recordings)

    assert "| Faults detected | At least 90% | 1 of 2 (50%) |" in card
    assert "| `missing-index` | order-service: missing index | none | missed |" in card
