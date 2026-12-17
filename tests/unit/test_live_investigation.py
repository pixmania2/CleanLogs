import json
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.incidents import Incident
from cleanlogs.investigator import claude_code, cli
from cleanlogs.investigator.claude_code import Outcome

ANSWER = {
    "causes": [
        {
            "component": "payment-provider",
            "type": "dependency down",
            "explanation": "It refuses connections.",
            "claims": [{"statement": "Every call failed", "evidence": ["E1"]}],
        }
    ],
    "next_step": "Call the provider.",
}


@pytest.fixture
def incident():
    started = datetime(2026, 12, 1, tzinfo=UTC)
    alert = Alert("payment-service", "POST /payments", "Failing", started)
    return Incident(id=uuid4(), started_at=started, alerts=[alert])


@pytest.fixture
def saved(monkeypatch, incident):
    """Run the command against a stand-in for the detector, and collect what it saves."""
    requests = {}
    body = incident.model_dump(mode="json")

    def detector(request: httpx.Request) -> httpx.Response:
        if request.method == "PUT":
            requests[request.url.path] = json.loads(request.content)
            return httpx.Response(200)
        return httpx.Response(200, json=[body] if request.url.path == "/incidents" else body)

    client = httpx.Client
    monkeypatch.setattr(
        cli.httpx, "Client", lambda **kw: client(**kw, transport=httpx.MockTransport(detector))
    )
    return requests


def outcome(submission: dict | None) -> Outcome:
    return Outcome(
        submission=submission, tools_used=[], models=[], tokens=1, seconds=1, api_dollars=0
    )


def test_latest_incident_is_investigated_and_saved(monkeypatch, capsys, incident, saved):
    asked = []
    monkeypatch.setattr("sys.argv", ["investigate"])
    monkeypatch.setattr(
        claude_code,
        "investigate",
        lambda *question: (
            asked.append(question) or outcome({"answer": ANSWER, "removed_claims": []})
        ),
    )

    cli.main()

    [(description, period)] = asked
    assert "payment-service" in description
    assert period.now - period.detected_at == 60
    assert "1. payment-provider: dependency down" in capsys.readouterr().out
    [(path, body)] = saved.items()
    assert path == f"/incidents/{incident.id}/investigation"
    assert body["submission"]["answer"] == ANSWER


def test_nothing_is_saved_without_an_answer(monkeypatch, saved):
    monkeypatch.setattr("sys.argv", ["investigate"])
    monkeypatch.setattr(claude_code, "investigate", lambda *question: outcome(None))

    with pytest.raises(SystemExit, match="No answer"):
        cli.main()

    assert not saved
