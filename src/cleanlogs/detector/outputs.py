"""Tells people about incidents, through Slack and ServiceNow when they are configured.

Each incident is announced once when it opens and once when it resolves. A failure is logged
without its details, because addresses can contain secrets, and it never stops detection.
"""

import logging
import os
from datetime import UTC
from typing import Protocol

import httpx

from cleanlogs.detector.incidents import Incident, Status

log = logging.getLogger(__name__)


class Output(Protocol):
    name: str

    async def opened(self, incident: Incident) -> None: ...

    async def resolved(self, incident: Incident) -> None: ...


def describe(incident: Incident) -> str:
    lines = [f"Started at {incident.started_at.astimezone(UTC):%H:%M:%S} UTC"]
    lines += [f"- {alert.summary()}" for alert in incident.alerts]
    return "\n".join(lines)


class Slack:
    name = "Slack"

    def __init__(self, http: httpx.AsyncClient, url: str) -> None:
        self._http = http
        self._url = url

    async def opened(self, incident: Incident) -> None:
        await self._post(f":red_circle: *{incident.title}*\n{describe(incident)}")

    async def resolved(self, incident: Incident) -> None:
        minutes = (incident.resolved_at - incident.started_at).total_seconds() / 60
        text = f":large_green_circle: *Resolved after {minutes:.0f} min: {incident.title}*"
        await self._post(f"{text}\n{describe(incident)}")

    async def _post(self, text: str) -> None:
        (await self._http.post(self._url, json={"text": text})).raise_for_status()


class ServiceNow:
    name = "ServiceNow"

    def __init__(self, http: httpx.AsyncClient, url: str, user: str, password: str) -> None:
        self._http = http
        self._table = f"{url.rstrip('/')}/api/now/table/incident"
        self._auth = (user, password)

    async def opened(self, incident: Incident) -> None:
        record = {
            "short_description": incident.title[:160],
            "description": describe(incident),
            "correlation_id": str(incident.id),
        }
        response = await self._http.post(self._table, json=record, auth=self._auth)
        response.raise_for_status()

    async def resolved(self, incident: Incident) -> None:
        query = {"sysparm_query": f"correlation_id={incident.id}", "sysparm_fields": "sys_id"}
        found = await self._http.get(self._table, params=query, auth=self._auth)
        found.raise_for_status()
        change = {
            "state": "6",  # Resolved
            "close_code": "Resolved by caller",
            "close_notes": f"Every alert recovered.\n{describe(incident)}",
        }
        for record in found.json()["result"]:
            address = f"{self._table}/{record['sys_id']}"
            (await self._http.patch(address, json=change, auth=self._auth)).raise_for_status()


def configured_outputs(http: httpx.AsyncClient) -> list[Output]:
    outputs: list[Output] = []
    if url := os.getenv("SLACK_WEBHOOK_URL"):
        outputs.append(Slack(http, url))
    if url := os.getenv("SERVICENOW_URL"):
        user, password = os.environ["SERVICENOW_USER"], os.environ["SERVICENOW_PASSWORD"]
        outputs.append(ServiceNow(http, url, user, password))
    return outputs


class Announcer:
    def __init__(self, outputs: list[Output]) -> None:
        self._outputs = outputs

    async def announce(self, incident: Incident, is_new: bool) -> None:
        for output in self._outputs:
            try:
                if is_new:
                    await output.opened(incident)
                if incident.status is Status.RESOLVED:
                    await output.resolved(incident)
            except httpx.HTTPStatusError as error:
                log.error("%s answered with status %s", output.name, error.response.status_code)
            except httpx.HTTPError as error:
                log.error("Could not reach %s: %s", output.name, type(error).__name__)
