# 1. Store telemetry in ClickHouse

**Status:** accepted, December 2026

## Context

Finding a cause means joining logs, traces and metrics for the same request. Keeping each signal in its own store would mean three query languages and joins in application code.

## Decision

Store all three signals in ClickHouse, written by the OpenTelemetry Collector's ClickHouse exporter.

## Consequences

- The detector and the investigator use SQL for everything.
- The exporter is beta for logs and traces and alpha for metrics, so its version is pinned and a smoke test covers the write path.
- Full-text search is less mature than in Elasticsearch. Log patterns are extracted before they are searched, which reduces the need for it.
