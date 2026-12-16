"""Helpers for talking to the running stack."""

import os
import time
from collections.abc import Callable

import httpx

ORDER_URL = "http://localhost:8080"
DETECTOR_URL = "http://localhost:8090"
TOXIPROXY_URL = "http://localhost:8474"
COLLECTOR_URL = "http://localhost:4318"
CLICKHOUSE_URL = "http://localhost:8123"
CLICKHOUSE_AUTH = ("cleanlogs", os.getenv("CLICKHOUSE_PASSWORD", "cleanlogs"))


def query(sql: str, **parameters: str) -> list[str]:
    """Run a ClickHouse query and return its first column."""
    response = httpx.post(
        CLICKHOUSE_URL,
        params={"database": "cleanlogs"} | {f"param_{k}": v for k, v in parameters.items()},
        content=sql,
        auth=CLICKHOUSE_AUTH,
    )
    response.raise_for_status()
    return response.text.splitlines()


def place_order(headers: dict[str, str] | None = None, **changes: object) -> httpx.Response:
    order = {
        "customerId": "customer-1",
        "restaurantId": "noodle-bar",
        "items": [{"itemId": "ramen", "quantity": 2}],
    }
    return httpx.post(f"{ORDER_URL}/orders", json=order | changes, headers=headers, timeout=15)


def wait_until(condition: Callable[[], bool], timeout: float, message: str) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            raise AssertionError(f"Timed out after {timeout:.0f}s: {message}")
        time.sleep(0.5)
