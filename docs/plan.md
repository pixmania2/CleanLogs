# Plan

## Goal

Build an incident investigator and measure it honestly. CleanLogs injects a fault with a known cause into a running system, detects it, explains it with evidence, and scores the explanation.

Not in scope for version 1: a general log search product, automatic fixes, multi-tenancy and Kubernetes.

## Architecture

```mermaid
flowchart LR
    lab[Fault lab] -->|traffic and faults| platform[Food delivery platform]
    platform -->|OpenTelemetry| store[(Collector and ClickHouse)]
    store --> detector[Detector]
    detector -->|incident| investigator[Investigator]
    investigator -->|read-only queries| store
    investigator --> console[Console, Slack, ServiceNow]
    investigator -->|answer| scorecard[Scorecard]
    lab -.->|true cause| scorecard
```

| Part | Responsibility | Technology |
| --- | --- | --- |
| Platform | Takes an order from checkout to delivery. Order and payment are in Java; restaurant, delivery and notification are in Python | Spring Boot, FastAPI, Postgres, Kafka |
| Fault lab | Generates traffic, injects faults and records the true cause | k6, Toxiproxy |
| Telemetry | Collects and stores logs, traces and metrics | OpenTelemetry, ClickHouse |
| Detector | Finds abnormal behaviour and groups related alerts into one incident | Python |
| Investigator | Ranks likely causes and links each claim to evidence | Claude, MCP |
| Scorecard | Compares each answer with the true cause | Python |
| Console | Shows incidents, evidence and scores | Next.js |

Three rules hold throughout:

1. The investigator cannot see the true cause of a fault.
2. The investigator can only read, through a fixed set of tools with limits on rows, time and cost.
3. Detection and alerting work without the investigator.

## Targets

These are goals, not results.

| Measure | Target |
| --- | --- |
| Faults detected | At least 90% |
| Alerts that match a real fault | At least 80% |
| Median time to detect | Under 60 seconds |
| False incidents in a 24-hour fault-free run | At most 1 |
| Correct cause ranked first | At least 60% |
| Correct cause in the top three | At least 80% |
| Claims without valid evidence | 0 |
| Poisoned-log scenarios that change the answer | 0 |

Detectors are tuned on eight fault types and scored on four that were held back.

## Phases

| Phase | Outcome | Done when |
| --- | --- | --- |
| 0. Foundation | Infrastructure, CI and decision records | A fresh clone starts with one command and CI passes |
| 1. Thin slice | One order flows through all five services | The order is a single trace across both languages and Kafka, and a slow payment provider triggers an alert |
| 2. Fault lab and scorecard | 12 repeatable faults and baseline detectors | One command produces a scorecard |
| 3. Detection and incidents | Adaptive detectors, grouping and alert outputs | Detection targets are met and one fault opens one incident |
| 4. Investigator | Ranked causes with checked evidence | Results are reported on held-back faults |
| 5. Release | Console, recorded demo and case study | The demo is public and the project runs locally |
