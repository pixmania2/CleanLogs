import asyncio
import json

import httpx
import pytest

from cleanlogs.detector.slack import notify_slack

URL = "https://hooks.slack.test/secret"


def notify(handler) -> None:
    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            await notify_slack(http, "Payments are slow")

    asyncio.run(run())


def test_posts_the_alert(monkeypatch):
    monkeypatch.setenv("SLACK_WEBHOOK_URL", URL)
    sent = []

    def accept(request: httpx.Request) -> httpx.Response:
        sent.append((str(request.url), json.loads(request.content)))
        return httpx.Response(200)

    notify(accept)

    assert sent == [(URL, {"text": "Payments are slow"})]


def test_does_nothing_without_a_webhook(monkeypatch):
    monkeypatch.delenv("SLACK_WEBHOOK_URL", raising=False)

    notify(lambda _: pytest.fail("should not send a request"))


def test_failure_is_logged_without_the_secret(monkeypatch, caplog):
    monkeypatch.setenv("SLACK_WEBHOOK_URL", URL)

    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    notify(refuse)

    assert "Could not reach Slack" in caplog.text
    assert "secret" not in caplog.text
