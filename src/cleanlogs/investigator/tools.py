"""The only ways the investigator can look at the system. All of them just read telemetry.

Every tool compares the time before the incident with the time since it began, returns a limited
number of rows, and cannot see past the moment the investigation started.
"""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from cleanlogs.investigator.evidence import Evidence

MAX_ROWS = 40
OUT_OF_CALLS = "No tool calls are left. Submit your answer now."
MAX_TEXT = 300
BASELINE_SECONDS = 300
# A problem starts a little before it is noticed. This time belongs to neither period.
UNCERTAIN_SECONDS = 60

Query = Callable[[str, dict[str, Any]], Sequence[Sequence[Any]]]

# Calls between services pass through a proxy that the fault lab controls. Its name would reveal
# that faults are injected, so the investigator sees the service behind it.
PROXIED = {
    "toxiproxy:8001": "payment-provider:8000",
    "toxiproxy:8002": "payment-service:8080",
    "toxiproxy:8003": "restaurant-service:8000",
    "toxiproxy:5432": "postgres:5432",
}
PROXY = re.compile("|".join(map(re.escape, PROXIED)))

COMPARED = """
    countIf(before) AS count_before, countIf(not before) AS count_now,
    countIf(before AND StatusCode = 'Error') AS errors_before,
    countIf(not before AND StatusCode = 'Error') AS errors_now,
    quantileIf(0.5)(ms, before), quantileIf(0.5)(ms, not before),
    quantileIf(0.95)(ms, before), quantileIf(0.95)(ms, not before),
    quantileIf(0.5)(ms, before AND StatusCode = 'Error'),
    quantileIf(0.5)(ms, not before AND StatusCode = 'Error')
"""

PERIODS = """
    toFloat64(Timestamp) AS at, at < {baseline_end:Float64} AS before, Duration / 1e6 AS ms
"""

# Spans are stored by start time. One that is still running would reveal how long it will take.
ENDED = "toFloat64(Timestamp) + Duration / 1e9 <= {now:Float64}"

VISIBLE = """
    Timestamp BETWEEN toDateTime64({earliest:Float64}, 9) AND toDateTime64({now:Float64}, 9)
    AND (at < {baseline_end:Float64} OR at >= {began:Float64})
    AND ServiceName != 'detector'
"""

# Work from Kafka is timed from the moment the event was sent, so waiting in the queue counts.
OPERATIONS = f"""
WITH sent AS (
    SELECT SpanId, toFloat64(Timestamp) AS sent_at
    FROM otel_traces
    WHERE SpanKind = 'Producer'
        AND Timestamp BETWEEN toDateTime64({{earliest:Float64}}, 9)
            AND toDateTime64({{now:Float64}}, 9)
)
SELECT ServiceName, SpanName, SpanKind, {COMPARED}
FROM (
    SELECT ServiceName, SpanName, SpanKind, StatusCode, before,
        if(sent_at > 0, (at - sent_at) * 1000 + own_ms, own_ms) AS ms
    FROM (
        SELECT * EXCEPT ms, ms AS own_ms
        FROM (SELECT *, {PERIODS} FROM otel_traces WHERE {VISIBLE} AND {ENDED})
        WHERE SpanKind IN ('Server', 'Consumer')
    ) AS span
    LEFT JOIN sent ON span.ParentSpanId = sent.SpanId
)
GROUP BY 1, 2, 3 ORDER BY 1, 2 LIMIT {{limit:UInt32}}
"""

CALLS = f"""
SELECT concat(SpanAttributes['server.address'], ':', SpanAttributes['server.port']) AS target,
    SpanName,
    anyLast(coalesce(nullIf(SpanAttributes['db.statement'], ''),
        nullIf(SpanAttributes['db.query.text'], ''), SpanAttributes['url.full'])),
    {COMPARED}
FROM (
    SELECT *, {PERIODS} FROM otel_traces
    WHERE {VISIBLE} AND {ENDED} AND SpanKind = 'Client' AND ServiceName = {{service:String}}
)
GROUP BY 1, 2 ORDER BY 1, 2 LIMIT {{limit:UInt32}}
"""

LOGS = (
    """
SELECT ServiceName, SeverityText,
    replaceRegexpAll(Body, '[0-9a-f]{8}-[0-9a-f-]{27}|[0-9]+', '*') AS pattern,
    countIf(before), countIf(not before), min(at), any(Body)
FROM (
    SELECT *, toFloat64(Timestamp) AS at, at < {baseline_end:Float64} AS before
    FROM otel_logs WHERE """
    f"""{VISIBLE}
        AND ({{service:String}} = '' OR ServiceName = {{service:String}})
        AND SeverityNumber >= {{severity:UInt8}}
        AND positionCaseInsensitive(Body, {{text:String}}) > 0
)
GROUP BY 1, 2, 3 ORDER BY 5 DESC LIMIT {{limit:UInt32}}
"""
)

EXCEPTIONS = f"""
SELECT ServiceName, SpanName,
    event['exception.type'] AS type, event['exception.message'] AS message,
    count(), min(at),
    arrayStringConcat(arraySlice(splitByChar('\\n', any(event['exception.stacktrace'])), 2, 3), ' ')
FROM (SELECT *, {PERIODS} FROM otel_traces WHERE {VISIBLE} AND {ENDED})
ARRAY JOIN Events.Attributes AS event
WHERE not before AND event['exception.type'] != ''
    AND ({{service:String}} = '' OR ServiceName = {{service:String}})
GROUP BY 1, 2, 3, 4 ORDER BY 5 DESC LIMIT {{limit:UInt32}}
"""

INSTANCES = f"""
SELECT ServiceName, ResourceAttributes['service.instance.id'] AS instance,
    min(toFloat64(Timestamp)), max(toFloat64(Timestamp)), count()
FROM otel_traces
WHERE Timestamp BETWEEN toDateTime64({{earliest:Float64}}, 9) AND toDateTime64({{now:Float64}}, 9)
    AND ServiceName != 'detector' AND {ENDED}
GROUP BY 1, 2 ORDER BY 1, 3 LIMIT {{limit:UInt32}}
"""

# Readings of the whole machine are left out, because every service reports the same ones.
METRICS = """
SELECT MetricName, arrayStringConcat(arraySort(mapValues(Attributes)), ' ') AS detail,
    any(MetricUnit), avgIf(Value, before), avgIf(Value, not before), maxIf(Value, not before)
FROM (
    SELECT MetricName, Attributes, MetricUnit, Value, at, at < {baseline_end:Float64} AS before,
        arrayStringConcat(mapValues(Attributes)) AS detail_text
    FROM (
        SELECT ServiceName, MetricName, Attributes, MetricUnit, Value, toFloat64(TimeUnix) AS at
        FROM otel_metrics_gauge
        UNION ALL
        SELECT ServiceName, MetricName, Attributes, MetricUnit, Value, toFloat64(TimeUnix) AS at
        FROM otel_metrics_sum WHERE NOT IsMonotonic
    )
    WHERE ServiceName = {service:String} AND at BETWEEN {earliest:Float64} AND {now:Float64}
        AND (at < {baseline_end:Float64} OR at >= {began:Float64})
        AND match(MetricName, '^(process|jvm|db|http)\\\\.|records_lag')
        AND NOT match(MetricName, 'committed|limit|class|virtual')
        AND NOT match(detail_text, 'CodeHeap|Metaspace|Compressed')
        AND positionCaseInsensitive(MetricName, {text:String}) > 0
)
GROUP BY 1, 2
ORDER BY abs(log2((avgIf(Value, not before) + 1e-3) / (avgIf(Value, before) + 1e-3))) DESC
LIMIT {limit:UInt32}
"""

TRACES = f"""
SELECT TraceId, at, ms, StatusCode
FROM (SELECT *, {PERIODS} FROM otel_traces WHERE {VISIBLE} AND {ENDED})
WHERE ServiceName = {{service:String}} AND SpanName = {{operation:String}}
    AND before = {{healthy:Bool}}
ORDER BY if({{failed:Bool}}, StatusCode = 'Error', 0) DESC,
    if({{healthy:Bool}}, rand(), ms) DESC
LIMIT 3
"""

TRACE = f"""
SELECT SpanId, ParentSpanId, ServiceName, SpanName, SpanKind, toFloat64(Timestamp) AS at,
    Duration / 1e6, StatusCode,
    concat(SpanAttributes['server.address'], ':', SpanAttributes['server.port'])
FROM otel_traces
WHERE TraceId = {{trace:String}} AND {ENDED}
    AND Timestamp BETWEEN toDateTime64({{earliest:Float64}}, 9) AND toDateTime64({{now:Float64}}, 9)
ORDER BY at LIMIT {{limit:UInt32}}
"""


KINDS = {"Server": "HTTP", "Consumer": "Kafka, including time in the queue"}


@dataclass(frozen=True)
class Period:
    """What the investigator may look at, in seconds since 1970."""

    detected_at: float
    now: float
    earliest: float = 0

    def parameters(self) -> dict[str, float]:
        began = self.detected_at - UNCERTAIN_SECONDS / 2
        return {
            "earliest": max(self.earliest, self.detected_at - BASELINE_SECONDS),
            "baseline_end": self.detected_at - UNCERTAIN_SECONDS,
            "began": began,
            "now": self.now,
        }


def clean(text: str) -> str:
    """Hide the proxy, and keep each piece of evidence on one short line."""
    text = PROXY.sub(lambda match: PROXIED[match[0]], " ".join(text.split()))
    return text.replace("toxiproxy", "gateway")[:MAX_TEXT]


def change(before: int, now: int, values: Sequence[float]) -> str:
    """Requests, errors and latency, before the incident and since it began."""
    errors_before, errors_now, p50_before, p50_now, p95_before, p95_now = values[:6]
    failed_before, failed_now = values[6:]

    def side(count: int, errors: float, p50: float, p95: float, failed: float) -> str:
        if not count:
            return "none"
        share = errors / count
        text = f"{count} requests, {share:.0%} failed, p50 {p50:.0f} ms, p95 {p95:.0f} ms"
        # A timeout shows in how long the failed requests took.
        return f"{text}, failed ones p50 {failed:.0f} ms" if errors else text

    return (
        f"before: {side(before, errors_before, p50_before, p95_before, failed_before)}; "
        f"now: {side(now, errors_now, p50_now, p95_now, failed_now)}"
    )


class Tools:
    def __init__(
        self, query: Query, period: Period, evidence: Evidence, max_calls: int = 1000
    ) -> None:
        self._query = query
        self._calls_left = max_calls
        self._period = period
        self._evidence = evidence

    def compare_operations(self) -> str:
        """Compare every operation of every service before and since the incident."""
        return self._report(
            f"{service} {name} ({KINDS[kind]}): {change(before, now, values)}"
            for service, name, kind, before, now, *values in self._run(OPERATIONS)
        )

    def compare_calls(self, service: str) -> str:
        """Compare the calls one service makes to databases and other services."""
        return self._report(
            f"{service} calls {target}, {name} ({detail[:120]}): {change(before, now, values)}"
            for target, name, detail, before, now, *values in self._run(CALLS, service=service)
        )

    def search_logs(self, service: str = "", text: str = "", errors_only: bool = True) -> str:
        """Count log messages by pattern, with an example and when each was first seen."""
        rows = self._run(LOGS, service=service, text=text, severity=13 if errors_only else 1)
        return self._report(
            f"{name} {level}: {before} times before, {now} times now, "
            f"first at {self._since(first)}, for example: {example}"
            for name, level, _, before, now, first, example in rows
        )

    def find_exceptions(self, service: str = "") -> str:
        """List exceptions since the incident began, with where in the code they came from."""
        return self._report(
            f"{name} {operation}: {kind} '{message}' {count} times, "
            f"first at {self._since(first)} {where}"
            for name, operation, kind, message, count, first, where in self._run(
                EXCEPTIONS, service=service
            )
        )

    def list_instances(self) -> str:
        """List running copies of each service. A new one means a restart or a release."""
        return self._report(
            f"{service} instance {instance[:8]}: first seen {self._since(first)}, "
            f"last seen {self._since(last)}, {count} spans"
            for service, instance, first, last, count in self._run(INSTANCES)
        )

    def compare_metrics(self, service: str, text: str = "") -> str:
        """Compare CPU, memory, connection and queue metrics, with the largest changes first."""
        return self._report(
            f"{service} {name} {detail}: average {before:.4g} before, {now:.4g} now, "
            f"highest now {highest:.4g} {unit}"
            for name, detail, unit, before, now, highest in self._run(
                METRICS, service=service, text=text
            )
        )

    def find_traces(
        self, service: str, operation: str, kind: Literal["slowest", "failed", "healthy"]
    ) -> str:
        """Find example traces of an operation, to open with read_trace."""
        rows = self._run(
            TRACES,
            service=service,
            operation=operation,
            failed=kind == "failed",
            healthy=kind == "healthy",
        )
        return self._report(
            f"trace {trace}: {service} {operation} at {self._since(at)} took {ms:.0f} ms, {status}"
            for trace, at, ms, status in rows
        )

    def read_trace(self, trace_id: str) -> str:
        """Show each step of one request, across services, with its start and duration."""
        rows = self._run(TRACE, trace=trace_id)
        depth: dict[str, int] = {}
        lines = []
        for span, parent, service, name, kind, at, ms, status, target in rows:
            depth[span] = depth.get(parent, -1) + 1
            called = f" to {target}" if target != ":" and kind == "Client" else ""
            lines.append(
                f"{'> ' * depth[span]}{service} {name}{called}: started at "
                f"+{(at - rows[0][5]) * 1000:.0f} ms, took {ms:.0f} ms, {status}"
            )
        return self._report(lines)

    def _since(self, at: float) -> str:
        return f"{at - self._period.detected_at:+.0f} s"

    def _run(self, sql: str, **parameters: Any) -> Sequence[Sequence[Any]]:
        self._calls_left -= 1
        if self._calls_left < 0:
            return []
        return self._query(sql, self._period.parameters() | {"limit": MAX_ROWS} | parameters)

    def _report(self, lines: Any) -> str:
        if self._calls_left < 0:
            return OUT_OF_CALLS
        return self._evidence.add([clean(line) for line in lines])
