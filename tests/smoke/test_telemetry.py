"""Checks that telemetry sent to the running stack can be queried back."""

import os
import time
import uuid

import httpx

COLLECTOR_URL = "http://localhost:4318"
CLICKHOUSE_URL = "http://localhost:8123"
CLICKHOUSE_AUTH = ("cleanlogs", os.getenv("CLICKHOUSE_PASSWORD", "cleanlogs"))
TIMEOUT_SECONDS = 30


def send_log(body: str) -> None:
    record = {
        "timeUnixNano": str(time.time_ns()),
        "severityText": "INFO",
        "body": {"stringValue": body},
    }
    service = {"key": "service.name", "value": {"stringValue": "smoke-test"}}
    payload = {
        "resourceLogs": [
            {
                "resource": {"attributes": [service]},
                "scopeLogs": [{"logRecords": [record]}],
            }
        ]
    }
    httpx.post(f"{COLLECTOR_URL}/v1/logs", json=payload).raise_for_status()


def find_service(body: str) -> str:
    response = httpx.post(
        CLICKHOUSE_URL,
        params={"database": "cleanlogs", "param_body": body},
        content="SELECT ServiceName FROM otel_logs WHERE Body = {body:String}",
        auth=CLICKHOUSE_AUTH,
    )
    response.raise_for_status()
    return response.text.strip()


def test_log_reaches_clickhouse():
    body = f"smoke {uuid.uuid4()}"
    send_log(body)

    deadline = time.monotonic() + TIMEOUT_SECONDS
    while not (service := find_service(body)) and time.monotonic() < deadline:
        time.sleep(0.5)

    assert service == "smoke-test"
