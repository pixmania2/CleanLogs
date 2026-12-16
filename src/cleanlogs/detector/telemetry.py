"""Queries for the signals that detectors need. Times are in seconds since 1970."""

from collections.abc import Iterable, Sequence

from cleanlogs.detector.signals import Batch, ErrorLog, Span

# Telemetry needs a few seconds to arrive, so detectors look this far behind the clock.
ARRIVAL_SECONDS = 5

# Spans are stored by start time, so a slow request that just ended has to be looked up further
# back. Latency of work from Kafka is counted from the moment the event was sent.
SPANS = """
WITH sent AS (
    SELECT SpanId, toFloat64(Timestamp) AS sent_at
    FROM otel_traces
    WHERE SpanKind = 'Producer'
        AND Timestamp BETWEEN toDateTime64({start:Float64} - 900, 9)
            AND toDateTime64({end:Float64}, 9)
)
SELECT toFloat64(span.Timestamp) + span.Duration / 1e9 AS ended_at,
    span.ServiceName,
    span.SpanName,
    if(sent.sent_at > 0, (ended_at - sent.sent_at) * 1000, span.Duration / 1e6),
    span.StatusCode = 'Error',
    span.SpanKind = 'Consumer'
FROM otel_traces AS span
LEFT JOIN sent ON span.ParentSpanId = sent.SpanId
WHERE span.SpanKind IN ('Server', 'Consumer')
    AND span.ServiceName != 'detector'
    AND span.Timestamp BETWEEN toDateTime64({start:Float64} - 300, 9)
        AND toDateTime64({end:Float64}, 9)
    AND ended_at > {start:Float64} AND ended_at <= {end:Float64}
ORDER BY ended_at
"""

ERRORS = """
SELECT toFloat64(Timestamp) AS at, ServiceName, Body
FROM otel_logs
WHERE SeverityNumber >= 17
    AND ServiceName != 'detector'
    AND at > {start:Float64} AND at <= {end:Float64}
ORDER BY at
"""

# Pairs of services where one called the other, or read an event that it sent.
CONNECTIONS = """
SELECT DISTINCT parent.ServiceName, child.ServiceName
FROM otel_traces AS child
JOIN otel_traces AS parent ON child.ParentSpanId = parent.SpanId
WHERE parent.ServiceName != child.ServiceName
    AND child.Timestamp BETWEEN toDateTime64({start:Float64}, 9) AND toDateTime64({end:Float64}, 9)
    AND parent.Timestamp BETWEEN toDateTime64({start:Float64}, 9) AND toDateTime64({end:Float64}, 9)
"""


def to_batch(spans: Iterable[Sequence], errors: Iterable[Sequence]) -> Batch:
    return Batch(
        spans=[
            Span(ended_at, service, operation, duration_ms, bool(error), bool(background))
            for ended_at, service, operation, duration_ms, error, background in spans
        ],
        errors=[ErrorLog(*row) for row in errors],
    )
