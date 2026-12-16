# CleanLogs

CleanLogs breaks a food delivery platform on purpose, finds the cause with an AI investigator, and publishes how often it is right.

> **Status:** early development. The platform, tracing and a first latency alert work today. The fault lab and scorecard come next, then the investigator. See the [plan](docs/plan.md).

## What works today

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

Order and payment are Java with Spring Boot. Restaurant, delivery and notification are Python with FastAPI. If the payment provider slows down, the detector raises an alert, and resolves it once the provider recovers.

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

| Address | What it is |
| --- | --- |
| `localhost:8080` | Order API |
| `localhost:8090/alerts` | Alerts raised by the detector |
| `localhost:8474` | Toxiproxy API, for slowing down the payment provider |
| `localhost:8123` | ClickHouse, which keeps telemetry for three days |
| `localhost:4317`, `localhost:4318` | OpenTelemetry Collector (gRPC, HTTP) |

Ports are open to your machine only. Settings go in a `.env` file:

| Variable | Default | Purpose |
| --- | --- | --- |
| `SLACK_WEBHOOK_URL` | none | Sends alerts to Slack |
| `POSTGRES_PASSWORD`, `CLICKHOUSE_PASSWORD` | `cleanlogs` | Set these before the first start |

Stop everything with `docker compose down`. Add `--volumes` to delete the data too.

## Tests

| Command | Needs | Covers |
| --- | --- | --- |
| `uv run pytest tests/unit` | [uv](https://docs.astral.sh/uv/) | Python services and detector |
| `mvn --file java/pom.xml verify` | JDK 25, Maven, Docker | Java services against real Postgres and Kafka |
| `uv run pytest tests/e2e` | uv and the running stack | Order flow, tracing, and fault to alert |

## Layout

| Path | Contents |
| --- | --- |
| `java/` | Order and payment services |
| `src/cleanlogs/` | Python services, payment provider stand-in and detector |
| `faultlab/` | Fault injection |
| `telemetry/` | OpenTelemetry Collector configuration |
| `docs/` | [Plan](docs/plan.md), [decisions](docs/decisions) and [origin](docs/origin.md) |

## Licence

[MIT](LICENSE)
