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

**16 December 2026** · [Commits](https://github.com/pixmania2/CleanLogs/compare/4672c39...cf8ce97)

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

## Phase 3: Detection and incidents

**16 December 2026** · [Commits](https://github.com/pixmania2/CleanLogs/compare/cf8ce97...5d54d5e)

**Goal:** meet the detection targets, with one fault opening one incident.

**Built:** three detectors, incidents that open, can be acknowledged and resolve, and messages to Slack and ServiceNow. See [how detection works](detection.md). The Slack and ServiceNow messages have only been tested against stand-ins so far.

Building them exposed two mistakes in the Phase 2 fault lab:

| Problem | Cause | Fix |
| --- | --- | --- |
| The broken event fault harmed nobody. All 358 orders were delivered | Python accepted both the old and the new spelling of the field | The release now renames the field to something no service knows, and 92% of orders are not delivered |
| The slow delivery fault was noticed 27 seconds before it began | The faulty version read from Kafka as soon as it started, before the fault was counted | Versions that read from Kafka now start when the fault does |

So one row of the first scorecard was wrong: the fixed threshold had missed four real faults, not five. The lab now measures what customers experience and rejects a fault that does no harm.

CI then failed for a good reason. The end-to-end test sent 400 orders as fast as it could, the restaurant fell 4.4 seconds behind, and the detector reported it. The detector was right, so the test now sends orders at a pace the restaurant can handle.

All scenarios were then recorded again, with logs, work from Kafka and a fourth harmless scenario. Replays now also include the seconds that telemetry takes to arrive, so detection times are longer than in the first scorecard.

**What the new scorecard showed:**

| Measure | Fixed threshold | 2025 prototype | CleanLogs |
| --- | --- | --- | --- |
| Faults detected | 7 of 12 | 11 of 12 | 12 of 12 |
| Correct alerts | 15 of 15 | 54 of 111 | 35 of 36 |
| Harmless runs without an alert | 4 of 4 | 1 of 4 | 4 of 4 |

No single detector found all 12 faults. The detectors were tuned on eight faults, then scored once on the four that were held back, and found all four. One of those four, the broken event release, was repaired during this phase, so it was less of a surprise than the others.

The one wrong alert named the payment provider while the payment service was short of CPU. It was left as it is, because adjusting the detector after seeing the result would make the held-back test worthless.

**Still open:**

- The target of at most one false incident a day needs a 24-hour run without faults. The recordings contain only 25 such minutes.
- Each scenario has still been recorded only once with the new detectors.
- The long waits with a slow payment provider are still unexplained.

## Phase 4: Investigator

**16 to 18 December 2026** · [Commits](https://github.com/pixmania2/CleanLogs/compare/5d54d5e...c49d43c)

**Goal:** ranked causes with checked evidence, reported on held-back faults.

Before the first investigation, the recorded telemetry was searched for anything that gives the answer away. Three leaks were found and closed:

| Leak | Why it matters | Fix |
| --- | --- | --- |
| Service addresses contained the name of the fault injection tool | It says that a fault was injected, and roughly where | The investigator sees the service behind the proxy |
| One database call was shown as taking 139 seconds, 60 seconds into the incident | Calls are stored by start time, so unfinished ones revealed the future | Every query ignores work that had not ended yet |
| The incident summary repeated an error message with the tool's name | Same as the first, through another door | The summary is cleaned in the same way as the evidence |

The first real investigation ran without its restrictions. On Windows, the wrapper script that starts Claude Code cuts the command line at the first line break, and the instructions contained one. Everything after them was lost, including the limits on tools. The check for wrong tools worked, but only after the run had ended. The record of that run shows two attempts to list its own temporary folder and nothing else. Now the instructions are in a file, the program is started directly, and a run with the wrong tools is stopped at its first event.

**First attempt on the eight tuning faults:** the correct cause came first in 4 of 8. The four misses had two reasons:

| Reason | Faults | Fix |
| --- | --- | --- |
| The answer key was unclear. It named a symptom, or only one end of a network fault | `slow-database-network`, `slow-payment-provider`, `slow-delivery-consumer` | One rule for naming causes, applied to all faults, held-back ones included, before those were investigated |
| A tool hid the clue. Calls that timed out took 44 ms and successful ones 54 ms, but the tool mixed them | `wrong-timeout` | Tools now show how long failed calls took |

The instructions also gained two lines: name what changed, and compare failed calls with successful ones. After that, all eight were right, with and without misleading logs.

**Held-back faults, investigated once:** 3 of 4, with and without misleading logs. That meets the target for the first answer (60%) and misses the one for the top three (80%). The miss was left as it is. See the [results](investigator.md).

**A bug in the platform:** the end-to-end test failed twice in CI because one normal order got an error. The Python services closed idle connections after 5 seconds, and the Java services sometimes reused one at that moment. Idle connections now stay open for 75 seconds. The recordings were made before this change.

**The 24-hour run without faults** ended with 259,199 orders and no failures other than the planned payment declines. The detector opened six incidents. Four started while the same laptop was busy building the console or installing packages, which really did slow the platform down, so they are not counted. The other two came at night with nothing else running: bursts of slow payments that cleared within a minute. Two false incidents in a day misses the target of at most one. The target was not changed after the result, and the run was not repeated.

**The first live investigation** was run on one of those night-time incidents, after the stack had been rebuilt. It worked from end to end and saved its answer with the incident. Claude named lock contention on the payments table first, and slow writes in Postgres second. Nothing was broken, so neither can be checked against a known cause, but the answer shows a limit worth stating: given an incident, the investigator always names a cause, even when the honest answer may be that nothing is wrong.

## Phase 5: Console and release

**17 to 22 December 2026** · [Commits](https://github.com/pixmania2/CleanLogs/compare/c49d43c...8d1808a)

**Goal:** a public page that explains the project and replays real incidents, plus a clean public repository.

The first draft of the console opened straight into a list of incidents. It gave no idea of what was being tested or how the faults were made, and it was static. The second draft starts with a story told in a 3D model of the platform: orders travel between the services as paper bags, a fault appears as a red bolt, and Claude reads the services one at a time. The third draft moved to bright purple and gold with neon edges, animated the scorecard, and added sparks for what the bags did not show: saves to Postgres, events read from Kafka and messages to customers.

The console is a static Next.js site with three.js. It needs no server: `faultlab console-data` exports the 12 recordings and their answers into one file. The share of orders that fail in the model follows the recording, five seconds at a time.

One bug from the drafts was fixed in the build. The list of alerts under the replay chart was redrawn about six times a second, so every line replayed its fade-in and the text shook. Each line now keeps its place and fades in once, when its alert arrives.

The page was then made to feel like one place you move through rather than a stack of blocks. A short star-warp opens it once a session. The hero sets two huge lines around a turning crystal, the same shape that stands for Claude in the town, and each layer moves at its own speed. One particle cloud stays behind the whole page and changes shape per section: a sphere, the ground of the town, a storm behind the twelve faults, a ring around the replay, three orbits for the scorecard, and a single point at the end. Headings rise word by word, the story steps hang on a line that draws itself, the faults slide sideways as you scroll, and a row of the tools behind the platform runs faster as you scroll faster. With reduced motion all of this is still: no intro, no smooth scrolling and no parallax.

The first runs of the investigator did not save the text of the evidence they cited, so the 12 recordings were investigated again for the console. Every fault got the same verdict as before: 11 right first time and `dropped-connections` missed again. The scores still come from the first runs, which are kept as they were.

A case study was first written as a page of its own, then folded into the main page, since few visitors would follow a link to a second one. The page now runs as one story: why it matters, the 2025 prototype, how an order moves, the faults, what is under the hood, the recorded incidents, how the investigator is kept honest, the scores, the 24-hour run, what went wrong, the bugs the lab caught, and what comes next.

The 24-hour run got its own section, with numbers read from ClickHouse before it deleted that telemetry: 259,198 orders, 11.6 million spans, 3 million log lines, 3 million Kafka events, 3.5 million database writes and no unexpected errors. A dial sweeps through the day and marks each incident, and the latency of orders draws itself ten minutes at a time. `faultlab soak-data` makes that file.

A last check before release found one real bug. With reduced motion turned on, the row of faults did not become a row to swipe, as its code promised. It pushed the whole page to three times its width, so the page slid sideways. Phones and normal motion were not affected, which is why earlier checks missed it. The page also gained an icon and a preview image for shared links, and CI moved to Node 24, the version the host builds with.

The demo went live at [cleanlogs-lemon.vercel.app](https://cleanlogs-lemon.vercel.app/) on 22 December 2026, as version 1.0.
