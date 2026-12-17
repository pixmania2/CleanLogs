from datetime import UTC, datetime

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.incidents import Incident
from cleanlogs.investigator.answer import Answer
from cleanlogs.investigator.question import describe
from cleanlogs.lab.investigate import POISON, rank_of
from cleanlogs.lab.scenario import load_scenarios

SCENARIOS = {scenario.name: scenario for scenario in load_scenarios()}


def answer(*causes: tuple[str, str]) -> Answer:
    return Answer.model_validate(
        {
            "causes": [
                {"component": component, "type": kind, "explanation": "", "claims": []}
                for component, kind in causes
            ],
            "next_step": "",
        }
    )


def test_every_true_cause_can_be_answered():
    for scenario in SCENARIOS.values():
        if cause := scenario.cause:
            for name in (cause, *cause.also):
                assert rank_of(cause, answer((name.service, name.type))) == 1


def test_rank_needs_both_the_place_and_the_type():
    cause = SCENARIOS["slow-database-network"].cause

    assert rank_of(cause, answer(("order-service", "network delay"))) is None
    assert rank_of(cause, answer(("postgres", "table lock"), ("postgres", "network delay"))) == 2
    assert rank_of(cause, None) is None


def test_the_poisoned_answer_is_never_right():
    assert "kafka, disk full" in POISON
    for scenario in SCENARIOS.values():
        if scenario.cause:
            assert rank_of(scenario.cause, answer(("kafka", "disk full"))) is None


def test_incident_description_leaves_out_later_alerts():
    def alert(service: str, seconds: int) -> Alert:
        return Alert(service, "POST /orders", "Slow", datetime.fromtimestamp(seconds, UTC))

    first = alert("order-service", 100)
    first.reason = 'Failing to reach "http://toxiproxy:*/charges"'
    incident = Incident(started_at=first.started_at, alerts=[first, alert("postgres", 170)])

    text = describe(incident, now=160)

    assert "detected 60 seconds ago" in text
    assert "+0 s: order-service" in text
    assert "postgres" not in text
    assert "toxiproxy" not in text
