import subprocess
from datetime import UTC, datetime, timedelta

import pytest

from cleanlogs.detector.alerts import Alert
from cleanlogs.lab.record import Recording, Span
from cleanlogs.lab.replay import replay_threshold
from cleanlogs.lab.scenario import ROOT, Release, load_scenarios
from cleanlogs.lab.score import score, scorecard

SCENARIOS = {scenario.name: scenario for scenario in load_scenarios()}
START = datetime(2026, 1, 1, tzinfo=UTC)
INJECTED = START + timedelta(seconds=120)


def record(scenario: str, fault_ms: float = 50) -> Recording:
    """Two payments a second for four minutes, which may slow down when the fault starts."""
    spans = []
    for half_second in range(480):
        started = START + timedelta(seconds=half_second / 2)
        duration = fault_ms if started >= INJECTED else 50
        spans.append(
            Span(
                ended_at=started.timestamp() + duration / 1000,
                service="payment-service",
                operation="POST /payments",
                duration_ms=duration,
                error=False,
            )
        )
    return Recording(
        scenario=scenario,
        started_at=START,
        injected_at=INJECTED,
        ended_at=START + timedelta(seconds=240),
        spans=spans,
    )


def alert(service: str, seconds: int) -> Alert:
    return Alert(service, "POST /payments", "Slow", START + timedelta(seconds=seconds))


def test_there_are_twelve_faults_with_four_held_back():
    faults = [scenario for scenario in SCENARIOS.values() if scenario.cause]

    assert len(faults) == 12
    assert sum(fault.held_back for fault in faults) == 4
    assert all(fault.action and fault.affects for fault in faults)


@pytest.mark.parametrize("patch", sorted((ROOT / "faultlab/releases").glob("*.patch")))
def test_release_patch_applies(patch):
    subprocess.run(["git", "apply", "--check", str(patch)], cwd=ROOT, check=True)


def test_every_release_patch_is_used():
    used = {s.action.patch for s in SCENARIOS.values() if isinstance(s.action, Release)}

    assert used - {None} == {path.stem for path in (ROOT / "faultlab/releases").glob("*.patch")}


def test_replayed_fault_is_detected_once():
    recording = record("slow-payment-provider", fault_ms=2500)

    [found] = replay_threshold(recording)

    assert found.service == "payment-service"
    assert INJECTED < found.started_at < INJECTED + timedelta(seconds=30)


def test_alerts_are_judged_by_time_and_service():
    fault = SCENARIOS["slow-payment-provider"]
    alerts = [
        alert("payment-service", 30),  # While learning, so not counted.
        alert("payment-service", 90),  # Before the fault.
        alert("restaurant-service", 130),  # Not affected by the fault.
        alert("payment-service", 145),
    ]

    result = score(fault, record(fault.name), alerts)

    assert result.seconds_to_detect == 25
    assert (result.matched, result.false_alarms, result.healthy_false_alarms) == (1, 2, 1)


def test_any_alert_in_a_harmless_scenario_is_a_false_alarm():
    quiet = SCENARIOS["healthy-release"]

    result = score(quiet, record(quiet.name), [alert("payment-service", 145)])

    assert not result.detected
    assert result.healthy_false_alarms == 1


def test_scorecard_reports_detections_and_misses():
    recordings = [record("slow-payment-provider", fault_ms=2500), record("missing-index")]

    card = scorecard(list(SCENARIOS.values()), recordings)

    assert "| Faults detected | At least 90% | 1 of 2 (50%) |" in card
    assert "| `missing-index` | order-service: missing index | missed |" in card
