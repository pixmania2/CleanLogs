import time
import uuid

import httpx
from stack import COLLECTOR_URL, query, wait_until


def send_log(body: str) -> None:
    record = {
        "timeUnixNano": str(time.time_ns()),
        "severityText": "INFO",
        "body": {"stringValue": body},
    }
    service = {"key": "service.name", "value": {"stringValue": "e2e-test"}}
    payload = {
        "resourceLogs": [
            {
                "resource": {"attributes": [service]},
                "scopeLogs": [{"logRecords": [record]}],
            }
        ]
    }
    httpx.post(f"{COLLECTOR_URL}/v1/logs", json=payload).raise_for_status()


def test_log_reaches_clickhouse():
    body = f"hello {uuid.uuid4()}"
    sql = "SELECT ServiceName FROM otel_logs WHERE Body = {body:String}"

    send_log(body)

    wait_until(lambda: query(sql, body=body) == ["e2e-test"], 30, "log was not stored")
