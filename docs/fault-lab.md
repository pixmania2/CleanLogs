# Fault lab

The fault lab breaks the platform in known ways, records what the telemetry showed, and scores each detector against the true cause.

## What happens in a run

Each scenario takes about five minutes:

| Phase | Length | Purpose |
| --- | --- | --- |
| Warm-up | 40 s | Traffic starts. Nothing is recorded |
| Learning | 60 s | Detectors see data, but their alerts do not count |
| Healthy | 60 s | Any alert is a false alarm |
| Fault | 120 s | The fault is active |

Traffic is the same sequence of orders every time, at three customers a second. Each customer places an order, checks it, and lists recent orders.

## Scenarios

Each file in [`faultlab/scenarios`](../faultlab/scenarios) describes one scenario: what happens, the true cause, and which services it affects.

| Group | Faults |
| --- | --- |
| Slow or failing dependencies | `slow-payment-provider`, `payment-provider-down`, `slow-database-network`, `dropped-connections` |
| Resource limits | `connection-pool-exhausted`, `cpu-starved-payment`, `restaurant-memory-leak`, `slow-delivery-consumer` |
| Bad changes | `failing-payment-release`, `wrong-timeout`, `missing-index`, `broken-event-format` |
| Harmless | `steady-traffic`, `traffic-peak`, `healthy-release` |

The services contain no fault code. Network faults go through [Toxiproxy](https://github.com/Shopify/toxiproxy). A bad release is a real patch from [`faultlab/releases`](../faultlab/releases), built into its own image and rolled out beside the old version.

## Scoring

Recordings are replayed to each detector in the order it would have seen them live, so every detector is judged on the same data.

- An alert is **correct** if it starts during a fault, on a service that the fault affects.
- A fault is **detected** if it has at least one correct alert.
- Every other alert is a **false alarm**.

Four faults are held back. No detector may be tuned on them, so they show how well it copes with something new.

## Baselines

| Detector | How it decides |
| --- | --- |
| Fixed threshold | Alerts when, over 30 seconds, the 95th percentile latency passes 1,500 ms or more than 5% of requests fail. This one runs live in the platform |
| 2025 prototype | The hackathon detector, with its thresholds unchanged and its time windows shortened to fit a run |

Both look only at requests that a service answers. Neither looks at work done from Kafka.

## Limits

- Results come from one machine and one traffic level.
- Replay leaves out the few seconds that telemetry takes to arrive, so live detection is slightly slower.
- A detector that alerts often can match a fault by luck. Read detection together with false alarms.
