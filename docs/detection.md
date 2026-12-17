# Detection and incidents

Every five seconds the detector reads new telemetry from ClickHouse, passes it to three detectors, and groups what they find into incidents.

## Detectors

| Detector | What it notices | How |
| --- | --- | --- |
| Error budget | Requests that fail | Alerts when an operation spends its 1% error budget at least ten times too fast, over both the last 60 and the last 15 seconds. This is the two-window method from the [Google SRE workbook](https://sre.google/workbook/alerting-on-slos/), shortened for runs of a few minutes |
| Latency | Requests that are slower than normal | Learns each operation's normal latency. Alerts when 10% of requests pass a limit that almost none should, or when half are clearly slower than usual |
| Log patterns | Errors that start to repeat | Removes the parts of a message that change, then alerts when the same error repeats five times in 30 seconds and that is unusual |

The latency limit comes from extreme value theory, following the [SPOT algorithm](https://dl.acm.org/doi/10.1145/3097983.3098144). Three choices keep it honest:

- **Old data only.** A request counts as normal once it is 30 seconds old and nothing looked wrong in the meantime. Otherwise a new problem would be learned before it was noticed.
- **Only noticeable changes.** A request has to take at least twice as long as usual, and 50 ms longer. For work from Kafka, where no customer is waiting, that is two seconds.
- **Waiting time counts.** For work from Kafka, latency starts when the event was sent, so a growing queue shows up.

## Incidents

Alerts join the same incident when their services are the same or connected, meaning that one calls the other or reads its events. The detector learns these connections from traces.

An incident is **open**, then **acknowledged** once a person takes it, and **resolved** when every alert has been quiet for 60 seconds. A problem that returns within that time stays one incident.

| Request | Purpose |
| --- | --- |
| `GET /incidents` | Latest incidents |
| `GET /incidents/{id}` | One incident with its alerts |
| `POST /incidents/{id}/acknowledge` | Record that a person is looking at it |

Slack and ServiceNow hear about each incident twice: when it opens and when it resolves. If either cannot be reached, the failure is logged and detection carries on.

After a restart, the detector learns from the last ten minutes and continues with any unresolved incidents.

## Limits

- The detector needs about 300 requests to an operation before it can judge its latency.
- Two unrelated problems in connected services at the same time become one incident.
- A permanent change, such as a feature that makes requests slower, keeps its incident open until the detector is restarted.
- It does not notice work that silently stops, unless something else slows down or logs an error.
- It raises false incidents. A 24-hour run without faults had two, against a target of at most one a day. Each was a burst of slow requests to `order-service` or `payment-service` that cleared within a minute. The run opened four more, but each started while the same laptop was busy building other software, which really did slow the platform down, so they are not counted.
