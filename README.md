# CleanLogs

CleanLogs breaks a food delivery platform on purpose, finds the cause with an AI investigator, and publishes how often it is right.

**[See the live demo](https://cleanlogs-lemon.vercel.app/)**, which replays 12 recorded incidents.

> **Status:** the first version is complete. See the [plan](docs/plan.md), and [how it was built](docs/development-log.md).

## How it works

One order passes through five services in two languages and leaves a single trace:

```mermaid
sequenceDiagram
    actor Customer
    Customer->>Order: POST /orders
    Order->>Restaurant: price the items
    Order->>Payment: take payment
    Payment->>Provider: charge
    Order-->>Customer: 201 PAID
    Order--)Kafka: PAID
    Kafka--)Restaurant: PAID
    Restaurant--)Kafka: ACCEPTED
    Kafka--)Delivery: ACCEPTED
    Delivery--)Kafka: DISPATCHED, DELIVERED
    Kafka--)Order: updates the status
    Kafka--)Notification: tells the customer
```

Order and payment are Java with Spring Boot. Restaurant, delivery and notification are Python with FastAPI. The [detector](docs/detection.md) learns what is normal, notices when something breaks, and groups related alerts into one incident. An incident resolves by itself once the platform recovers.

The fault lab breaks this platform in 12 known ways and scores every detector on what it noticed. See the [scorecard](docs/scorecard.md) and [how the fault lab works](docs/fault-lab.md).

The [investigator](docs/investigator.md) uses Claude to find the cause of a recorded fault, and links each claim to evidence. It ranked the correct cause first in 3 of 4 held-back faults. In a 24-hour run without faults the detector raised two false incidents, more than the target of one; see its [limits](docs/detection.md#limits).

The [console](console/) tells the story in a 3D model of the platform, then replays the 12 recorded incidents. For each one you can read Claude's answer before checking it against what was really broken. It is a static Next.js site:

```bash
uv run faultlab console-data runs/<recording>   # export the incidents, after recording new ones
cd console && npm ci && npm run dev
```

It needs Node.js 24. To host it on [Vercel](https://vercel.com/docs), import the repository and set the root directory to `console`. Only `main` is deployed.

## Quick start

You need [Docker](https://docs.docker.com/get-started/get-docker/) with Compose, and about 4 GB of free memory.

```bash
docker compose up --build --detach --wait
```

Place an order:

```bash
curl http://localhost:8080/orders \
  --header 'Content-Type: application/json' \
  --data '{"customerId": "ada", "restaurantId": "noodle-bar", "items": [{"itemId": "ramen", "quantity": 2}]}'
```

Follow it to `DELIVERED`, using the `id` from the response:

```bash
curl http://localhost:8080/orders/<id>
```

List a customer's recent orders with `curl 'http://localhost:8080/orders?customerId=ada'`.

| Address | What it is |
| --- | --- |
| `localhost:8080` | Order API |
| `localhost:8090/incidents` | Incidents found by the detector |
| `localhost:8474` | Toxiproxy API, for slowing down or cutting calls between services |
| `localhost:8123` | ClickHouse, which keeps telemetry for three days |
| `localhost:4317`, `localhost:4318` | OpenTelemetry Collector (gRPC, HTTP) |

Ports are open to your machine only. Settings go in a `.env` file:

| Variable | Default | Purpose |
| --- | --- | --- |
| `SLACK_WEBHOOK_URL` | none | Sends incidents to Slack |
| `SERVICENOW_URL`, `SERVICENOW_USER`, `SERVICENOW_PASSWORD` | none | Creates and resolves incidents in ServiceNow |
| `POSTGRES_PASSWORD`, `CLICKHOUSE_PASSWORD` | `cleanlogs` | Set these before the first start |

Stop everything with `docker compose down`. Add `--volumes` to delete the data too.

## Fault lab

Run every scenario and write a scorecard. This needs [uv](https://docs.astral.sh/uv/) and takes about 105 minutes:

```bash
uv run faultlab run
```

Name one or more scenarios for a shorter run, such as `uv run faultlab run missing-index`. Recordings and the scorecard are saved in `runs/`.

## Investigate an incident

Ask Claude for the cause of the latest incident. This needs [uv](https://docs.astral.sh/uv/) and [Claude Code](https://code.claude.com/docs/en/overview), signed in, and counts towards your Claude plan:

```bash
uv run investigate
```

## Tests

| Command | Needs | Covers |
| --- | --- | --- |
| `uv run pytest tests/unit` | [uv](https://docs.astral.sh/uv/) | Python services and detector |
| `mvn --file java/pom.xml verify` | JDK 25, Maven, Docker | Java services against real Postgres and Kafka |
| `uv run pytest tests/e2e` | uv and the running stack | Order flow, tracing, and fault to incident |

## Layout

| Path | Contents |
| --- | --- |
| `java/` | Order and payment services |
| `src/cleanlogs/` | Python services, payment provider stand-in, detector, investigator and fault lab code |
| `faultlab/` | Scenarios, faulty releases and customer traffic |
| `telemetry/` | OpenTelemetry Collector configuration |
| `docs/` | [Plan](docs/plan.md), [scorecard](docs/scorecard.md), [detection](docs/detection.md), [investigator](docs/investigator.md), [fault lab](docs/fault-lab.md), [development log](docs/development-log.md), [decisions](docs/decisions) and [origin](docs/origin.md) |

## Licence

[MIT](LICENSE)
