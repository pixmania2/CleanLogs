import asyncio
import json
from datetime import UTC, datetime, timedelta

import httpx

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.incidents import Incident, IncidentManager, Status
from cleanlogs.detector.outputs import Announcer, ServiceNow, Slack

START = datetime(2026, 1, 1, tzinfo=UTC)
SLACK_URL = "https://hooks.slack.test/secret"


def at(seconds: int) -> datetime:
    return START + timedelta(seconds=seconds)


def alert(service: str, seconds: int = 0) -> Alert:
    return Alert(service, "POST /orders", "Failing 20% of requests", at(seconds))


def manager() -> IncidentManager:
    created = IncidentManager()
    created.connections = {frozenset(("order-service", "payment-service"))}
    return created


def test_alerts_on_connected_services_share_an_incident():
    incidents = manager()
    [first] = incidents.update(at(0), [alert("payment-service")])
    [second] = incidents.update(at(10), [alert("order-service", 10)])

    assert first is second
    assert first.services == ["payment-service", "order-service"]


def test_unconnected_services_get_their_own_incidents():
    changed = manager().update(at(0), [alert("payment-service"), alert("delivery-service")])

    assert len(changed) == 2


def test_incident_resolves_after_a_quiet_period():
    incidents = manager()
    problem = alert("payment-service")
    incidents.update(at(0), [problem])
    problem.resolved_at = at(20)

    [incident] = incidents.update(at(20), [problem])
    assert incident.status is Status.OPEN
    assert incidents.update(at(79), []) == []
    assert incidents.update(at(80), []) == [incident]
    assert (incident.status, incident.resolved_at) == (Status.RESOLVED, at(20))


def test_a_problem_that_returns_quickly_is_the_same_incident():
    incidents = manager()
    problem = alert("payment-service")
    [incident] = incidents.update(at(0), [problem])
    problem.resolved_at = at(20)
    incidents.update(at(20), [problem])

    assert incidents.update(at(50), [alert("payment-service", 50)]) == [incident]
    assert incidents.update(at(90), []) == []


def test_acknowledged_incident_still_resolves():
    incidents = manager()
    problem = alert("payment-service")
    [incident] = incidents.update(at(0), [problem])

    assert incidents.acknowledge(incident.id, at(5)).status is Status.ACKNOWLEDGED
    problem.resolved_at = at(20)
    incidents.update(at(90), [problem])
    assert incident.status is Status.RESOLVED
    assert incidents.acknowledge(incident.id, at(95)) is None


def test_stored_incident_reads_back_the_same():
    incident = Incident(started_at=START, alerts=[alert("payment-service")])

    assert Incident.model_validate_json(incident.model_dump_json()) == incident


def announce(make_output, answer, incident: Incident, is_new: bool) -> list[httpx.Request]:
    sent = []

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return answer(request)

    async def send() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as http:
            await Announcer([make_output(http)]).announce(incident, is_new)

    asyncio.run(send())
    return sent


def service_now(http: httpx.AsyncClient) -> ServiceNow:
    return ServiceNow(http, "https://example.service-now.test/", "user", "password")


def resolved_incident() -> Incident:
    return Incident(
        status=Status.RESOLVED,
        started_at=START,
        resolved_at=at(300),
        alerts=[alert("payment-service")],
    )


def test_slack_is_told_once_when_an_incident_opens():
    incident = Incident(started_at=START, alerts=[alert("payment-service")])

    [request] = announce(
        lambda http: Slack(http, SLACK_URL), lambda _: httpx.Response(200), incident, True
    )
    assert "payment-service, POST /orders: Failing 20%" in json.loads(request.content)["text"]

    incident.status = Status.ACKNOWLEDGED
    assert (
        announce(
            lambda http: Slack(http, SLACK_URL), lambda _: httpx.Response(200), incident, False
        )
        == []
    )


def test_slack_is_told_when_an_incident_resolves():
    [request] = announce(
        lambda http: Slack(http, SLACK_URL),
        lambda _: httpx.Response(200),
        resolved_incident(),
        False,
    )

    assert "Resolved after 5 min" in json.loads(request.content)["text"]


def test_service_now_record_is_resolved_by_its_correlation_id():
    incident = resolved_incident()

    find, change = announce(
        service_now,
        lambda _: httpx.Response(200, json={"result": [{"sys_id": "abc"}]}),
        incident,
        False,
    )

    assert find.url.params["sysparm_query"] == f"correlation_id={incident.id}"
    assert change.method == "PATCH"
    assert change.url.path == "/api/now/table/incident/abc"
    assert json.loads(change.content)["state"] == "6"


def test_failure_is_logged_without_the_secret(caplog):
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    announce(lambda http: Slack(http, SLACK_URL), refuse, resolved_incident(), False)
    announce(
        lambda http: Slack(http, SLACK_URL),
        lambda _: httpx.Response(404),
        resolved_incident(),
        False,
    )

    assert "Could not reach Slack" in caplog.text
    assert "Slack answered with status 404" in caplog.text
    assert "secret" not in caplog.text
