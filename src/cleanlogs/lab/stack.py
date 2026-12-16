"""Controls the running stack from outside, through Docker, Toxiproxy and ClickHouse."""

import os
import subprocess
import time

import httpx

from cleanlogs.lab.scenario import ROOT

CLICKHOUSE_URL = "http://localhost:8123"
TOXIPROXY_URL = "http://localhost:8474"
START_SECONDS = 120


def run(*command: str) -> str:
    """Run a command in the repository, and include its output in any error."""
    result = subprocess.run(
        command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if result.returncode:
        raise RuntimeError(f"{' '.join(command)} failed:\n{result.stdout}{result.stderr}")
    return result.stdout.strip()


def compose(*arguments: str) -> str:
    return run("docker", "compose", *arguments)


def postgres(sql: str) -> str:
    return compose(
        "exec", "-T", "postgres", "psql", "-U", "cleanlogs", "-v", "ON_ERROR_STOP=1", "-Atc", sql
    )


def clickhouse_password() -> str:
    return os.getenv("CLICKHOUSE_PASSWORD", "cleanlogs")


def clickhouse(sql: str, **parameters: str) -> str:
    response = httpx.post(
        CLICKHOUSE_URL,
        params={"database": "cleanlogs"} | {f"param_{k}": v for k, v in parameters.items()},
        content=sql,
        auth=("cleanlogs", clickhouse_password()),
        timeout=30,
    )
    response.raise_for_status()
    return response.text


def now() -> float:
    """The stack's own clock, because Docker's virtual machine can drift from the host."""
    return float(clickhouse("SELECT toFloat64(now64(6))"))


def toxiproxy(method: str, path: str, body: dict | None = None) -> None:
    httpx.request(method, f"{TOXIPROXY_URL}{path}", json=body).raise_for_status()


def wait_until_healthy(container: str) -> None:
    deadline = time.monotonic() + START_SECONDS
    while True:
        state = run("docker", "inspect", "--format", "{{.State.Health.Status}}", container)
        if state == "healthy":
            return
        if time.monotonic() > deadline:
            raise TimeoutError(f"{container} is {state} after {START_SECONDS} seconds")
        time.sleep(1)
