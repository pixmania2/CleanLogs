"""Exports a long run without faults for the console, before ClickHouse deletes its telemetry."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

from cleanlogs.lab.archive import connect

STEP_MINUTES = 10


def export_soak(end: datetime, hours: int, busy: set[str], detector: str, output: Path) -> dict:
    """Totals, the order rate and latency every ten minutes, and the incidents of the run.

    Incidents whose ID starts with one of `busy` began while the machine was busy with other
    work, so they are marked as not counted.
    """
    start = end - timedelta(hours=hours)
    window = {"start": start.replace(tzinfo=None), "end": end.replace(tzinfo=None)}
    client = connect()
    during = "Timestamp BETWEEN {start:DateTime64(6)} AND {end:DateTime64(6)}"

    orders = client.query(
        f"""SELECT SpanAttributes['http.response.status_code'] AS status, count()
        FROM otel_traces WHERE ServiceName = 'order-service' AND SpanName = 'POST /orders'
        AND {during} GROUP BY status""",
        parameters=window,
    ).result_rows
    by_status = {status: count for status, count in orders}
    spans, traces, consumed, writes = client.query(
        f"""SELECT count(), uniq(TraceId), countIf(SpanName LIKE 'process %'),
        countIf(SpanName LIKE 'INSERT%' OR SpanName LIKE 'UPDATE%')
        FROM otel_traces WHERE {during}""",
        parameters=window,
    ).result_rows[0]
    logs = client.query(f"SELECT count() FROM otel_logs WHERE {during}", parameters=window)
    series = client.query(
        f"""SELECT toStartOfInterval(Timestamp, INTERVAL {STEP_MINUTES} MINUTE) AS step, count(),
        quantile(0.5)(Duration) / 1e6, quantile(0.95)(Duration) / 1e6
        FROM otel_traces WHERE ServiceName = 'order-service' AND SpanName = 'POST /orders'
        AND {during} GROUP BY step ORDER BY step""",
        parameters=window,
    ).result_rows

    incidents = []
    for found in httpx.get(f"{detector}/incidents", timeout=10).raise_for_status().json():
        opened = datetime.fromisoformat(found["started_at"])
        if not start <= opened <= end:
            continue
        resolved = datetime.fromisoformat(found["resolved_at"])
        incidents.append(
            {
                "hour": round((opened - start).total_seconds() / 3600, 3),
                "seconds": round((resolved - opened).total_seconds()),
                "services": sorted({alert["service"] for alert in found["alerts"]}),
                "counted": not any(found["id"].startswith(prefix) for prefix in busy),
            }
        )

    data = {
        "start": start.isoformat(),
        "hours": hours,
        "orders": sum(by_status.values()),
        "declined": by_status.get("402", 0),
        "unexpected": sum(n for status, n in by_status.items() if status not in ("201", "402")),
        "spans": spans,
        "traces": traces,
        "logs": logs.result_rows[0][0],
        "events": consumed,
        "writes": writes,
        "step_minutes": STEP_MINUTES,
        "series": {
            "orders": [row[1] for row in series],
            "p50_ms": [round(row[2], 1) for row in series],
            "p95_ms": [round(row[3], 1) for row in series],
        },
        "incidents": sorted(incidents, key=lambda incident: incident["hour"]),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    return data


def parse_time(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)
