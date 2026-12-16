"""Keeps the raw telemetry of a recording, because ClickHouse deletes it after three days."""

from pathlib import Path

import clickhouse_connect
from clickhouse_connect.driver.client import Client

from cleanlogs.lab.record import Recording
from cleanlogs.lab.stack import clickhouse_password

DATABASE = "recordings"
TIME_COLUMNS = {
    "otel_traces": "Timestamp",
    "otel_logs": "Timestamp",
    "otel_metrics_gauge": "TimeUnix",
    "otel_metrics_sum": "TimeUnix",
}


def connect(database: str = "cleanlogs", read_only: bool = False) -> Client:
    """A read-only connection also limits how long a query may run and how much it may return."""
    limits = {"max_execution_time": 20, "max_result_rows": 1000, "readonly": 1}
    return clickhouse_connect.get_client(
        host="localhost",
        username="cleanlogs",
        password=clickhouse_password(),
        database=database,
        settings=limits if read_only else {},
    )


def files_of(recording: Path) -> dict[str, Path]:
    name = recording.name.removesuffix(".json.gz")
    return {table: recording.parent / f"telemetry/{name}.{table}.parquet" for table in TIME_COLUMNS}


def save_telemetry(recording: Recording, path: Path) -> None:
    client = connect()
    for table, file in files_of(path).items():
        file.parent.mkdir(parents=True, exist_ok=True)
        column = TIME_COLUMNS[table]
        file.write_bytes(
            client.raw_query(
                f"SELECT * FROM {table} WHERE ServiceName != 'detector' AND {column} BETWEEN"
                " toDateTime64({start:Float64}, 9) AND toDateTime64({end:Float64}, 9)",
                parameters={"start": recording.started_at, "end": recording.ended_at},
                fmt="Parquet",
            )
        )


def load_telemetry(path: Path) -> Client:
    """Put one recording in a database of its own, and return a read-only connection to it."""
    client = connect()
    client.command(f"CREATE DATABASE IF NOT EXISTS {DATABASE}")
    for table, file in files_of(path).items():
        order = f"(ServiceName, {TIME_COLUMNS[table]})"
        client.command(
            f"CREATE OR REPLACE TABLE {DATABASE}.{table} ENGINE = MergeTree"
            f" ORDER BY {order} EMPTY AS SELECT * FROM cleanlogs.{table}"
        )
        client.raw_insert(f"{DATABASE}.{table}", insert_block=file.read_bytes(), fmt="Parquet")
    return connect(DATABASE, read_only=True)
