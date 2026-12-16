# Development log

How CleanLogs was built, one phase at a time: what was done, what went wrong, and what the evidence showed. Larger choices have their own [decision records](decisions).

## Phase 0: Foundation

**16 December 2026** · [Commits](https://github.com/pixmania2/CleanLogs/compare/8de7436...90782f0)

**Goal:** a fresh clone starts with one command, and CI passes.

The work began by finding out why the [hackathon prototype](origin.md) did not work. Reading the code showed that its logs were never shipped and that one live rule could never match. Running its spike detector's logic on its own dataset showed that it found 51 of 487 spikes, and still flagged 74 of 93 series once every spike was removed.

That result set the direction: **no detector counts as working until it has been scored against faults with a known cause.**

**Built:** Postgres, Kafka, ClickHouse and an OpenTelemetry Collector in Docker Compose, with linting, secret scanning and a telemetry test in CI.

## Phase 1: One order through five services

**16 December 2026** · [Commits](https://github.com/pixmania2/CleanLogs/compare/90782f0...4672c39)

**Goal:** one order is a single trace across both languages and Kafka, and a slow payment provider triggers an alert.

**Built:** order and payment services in Java, restaurant, delivery and notification in Python, a payment provider stand-in, and a first latency alert.

| Problem | Cause | Fix |
| --- | --- | --- |
| All Java order tests failed because a table did not exist | The test database replaced the connection URL, and the schema name in it was lost | Set the schema on the connection pool |
| The stack did not start on a PC that already used port 5432 | Compose published ports that nothing outside the stack needed | Stopped publishing Postgres and Kafka |
| Java services ran but were marked unhealthy | The slim base image had no `wget` for the health check | Moved to the Alpine image, which includes it |
| No logs arrived from the Python services | A setting that older versions needed now turns log export off | Removed the setting |
| Payment provider calls landed in other orders' traces | Java's HTTP client asked for an HTTP/2 upgrade that the Python server did not support | Switched to Apache HttpClient |

The last one was the most valuable find. The end-to-end test had already passed its tracing check, because one order on a fresh connection looked right. Counting provider calls per trace showed the truth: 67 traces had none, and some had ten. A test now sends ten orders over shared connections and checks that each trace has exactly one call.

## Phase 2: Fault lab and scorecard

**16 December 2026** · [Commits](https://github.com/pixmania2/CleanLogs/compare/4672c39...phase-2-fault-lab)

**Goal:** 12 repeatable faults, and one command that produces a scorecard.

**Built:** repeatable customer traffic, 12 faults, three harmless scenarios, a port of the 2025 detector as a baseline, and the [scorecard](scorecard.md). See [how the fault lab works](fault-lab.md).

Three faults did not do what their names said, and only measuring them showed it:

| Fault | What was measured | Fix |
| --- | --- | --- |
| Dropped connections | No failed orders. The fault hit half of all new connections, but the services reused one that had escaped it | Cut every connection after 500 bytes, which failed 91 of 372 orders |
| CPU limit | Payments slowed only to about 200 ms | Halved the limit. The 95th percentile went from 110 ms to 715 ms |
| Memory leak | One failed order in two minutes. Docker let the service use swap, so it never ran out of memory | Made the leak faster, so the service is killed. Only this scenario was recorded again |

CI also caught a startup race that had never appeared locally. On first start, ClickHouse runs a temporary server to create its database. That server passed the health check, then restarted just as the collector tried to connect, and the collector exited. The health check now uses an address that only the real server answers.

Before the memory leak was fixed, the fixed threshold scored 6 of 12 faults. Afterwards it scored 7 of 12. The change came from repairing the fault, not from tuning the detector.

**What the first scorecard showed:** the 2025 detector matched 11 of 12 faults, which looks excellent. It also raised alerts in every harmless run, and only 38 of its 151 alerts were right. The fixed threshold raised no false alarms but missed five faults. A row for harmless runs was added to the scorecard so that the first number cannot be read alone.

**Still open:**

- Each scenario has been recorded once, so the scores have no ranges yet.
- With a slow payment provider, orders waited far longer than the provider's delay: a median of 23 seconds for a 2.5 second fault. The reason has not been confirmed.
- Neither baseline looks at work done from Kafka, so the slow delivery consumer goes unseen.
