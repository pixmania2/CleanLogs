# 4. Instrument services with agents

**Status:** accepted, December 2026

## Context

Every service must report traces, logs and metrics in the same format, in two languages. Adding this by hand would put telemetry code throughout the business logic.

## Decision

Use OpenTelemetry's Java agent and its Python equivalent, `opentelemetry-instrument`. The one exception is Kafka in Python, where a small module passes the trace context in message headers. This keeps the handling of a message inside the trace that sent it.

## Consequences

- Services contain no telemetry setup, and it is configured in one place in `compose.yaml`.
- Agents add memory and startup time, mainly in Java.
- Trace quality depends on library behaviour. Java's built-in HTTP client asked for an HTTP/2 upgrade that the Python server did not support, and some calls were then recorded in the wrong trace. The Java services use Apache HttpClient instead, and an end-to-end test covers this.
