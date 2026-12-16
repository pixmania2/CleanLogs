# 2. Query telemetry instead of streaming it

**Status:** accepted, December 2026

## Context

Kafka is already in the stack for order events, so telemetry could also pass through it to a streaming detector.

## Decision

The Collector writes straight to ClickHouse, and the detector queries short time windows on a schedule. Kafka carries order events only.

## Consequences

- There are fewer moving parts, and the detector can be replayed over any past period.
- Detection is delayed by the query interval. That fits the target of under 60 seconds.
- Telemetry is lost if ClickHouse is down for longer than the Collector can retry. This is acceptable for a test system.
