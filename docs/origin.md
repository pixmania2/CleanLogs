# Origin

CleanLogs began as a 36-hour hackathon prototype in 2025. Six Flask services logged every request, an ELK stack was meant to collect the logs, and a Python pipeline looked for latency spikes, latency drift and error surges. Alerts went to ServiceNow and Slack.

This repository is a rewrite. No prototype code is included.

## What the prototype got wrong

| Problem | Rebuild approach |
| --- | --- |
| Logs were written to files that nothing sent to Logstash | Sends telemetry through OpenTelemetry, checked by a smoke test |
| The live pipeline passed raw logs to functions that expected 15-minute aggregates | Uses typed interfaces and tests the path from fault to alert |
| The live error-rate rule needed a rate above 1.25, which is impossible | Alerts on how fast the error budget is being spent |
| Each series was compared with its own 99th percentile | Learns baselines from past data only |
| Services never called each other and left trace IDs empty | Uses services that depend on each other, with one trace per order |
| Detectors were never scored | Scores every detector against faults with a known cause |

The percentile problem was measured by reproducing the spike detector's logic on the prototype's synthetic dataset. It flagged 51 of the 487 time bins that contained a spike (10%). With every spike removed, it still flagged 74 of 93 series.

## What carried over

- Adaptive thresholds based on extreme value theory, now computed on a stream
- Fault injection as a first-class part of the project
- Slack and ServiceNow as alert outputs
