# CleanLogs

CleanLogs breaks a food delivery platform on purpose, finds the cause with an AI investigator, and publishes how often it is right.

> **Status:** early development. The infrastructure runs today. The services, detector and investigator are next. See the [plan](docs/plan.md).

## Quick start

You need [Docker](https://docs.docker.com/get-started/get-docker/) with Compose, and [uv](https://docs.astral.sh/uv/).

```bash
docker compose up --detach --wait
uv run pytest tests/smoke
```

The smoke test sends a log to the OpenTelemetry Collector and reads it back from ClickHouse.

| Service | Address | Purpose |
| --- | --- | --- |
| OpenTelemetry Collector | `localhost:4317` (gRPC), `localhost:4318` (HTTP) | Receives logs, traces and metrics |
| ClickHouse | `localhost:8123` | Stores telemetry for three days |
| Postgres | `localhost:5432` | Application and incident data |
| Kafka | `localhost:9092` | Order events |

Ports are bound to your machine only. The default password is `cleanlogs`. To change it, set `POSTGRES_PASSWORD` and `CLICKHOUSE_PASSWORD` in a `.env` file before the first start.

Stop the stack with `docker compose down`. Add `--volumes` to delete its data too.

## Documentation

- [Plan](docs/plan.md): scope, architecture and phases
- [Decisions](docs/decisions): why the main technologies were chosen
- [Origin](docs/origin.md): the hackathon prototype and what was wrong with it

## Licence

[MIT](LICENSE)
