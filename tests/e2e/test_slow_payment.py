from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import httpx
from stack import DETECTOR_URL, TOXIPROXY_URL, place_order, wait_until

TOXICS_URL = f"{TOXIPROXY_URL}/proxies/payment-provider/toxics"


@contextmanager
def slow_payment_provider(milliseconds: int) -> Iterator[None]:
    toxic = {"name": "slow", "type": "latency", "attributes": {"latency": milliseconds}}
    httpx.post(TOXICS_URL, json=toxic).raise_for_status()
    try:
        yield
    finally:
        httpx.delete(f"{TOXICS_URL}/slow").raise_for_status()


def place_orders(count: int) -> None:
    with ThreadPoolExecutor(max_workers=5) as pool:
        for response in pool.map(lambda _: place_order(), range(count)):
            assert response.status_code == 201


def slow_services() -> set[str]:
    alerts = httpx.get(f"{DETECTOR_URL}/alerts").json()
    return {alert["service"] for alert in alerts if alert["resolved_at"] is None}


def all_healthy() -> bool:
    place_orders(10)
    return not slow_services()


def test_slow_provider_raises_an_alert_that_resolves():
    # The first requests after a cold start can be slow enough to raise an alert of their own.
    wait_until(all_healthy, 90, "the stack did not settle")

    with slow_payment_provider(milliseconds=2500):
        place_orders(20)
        wait_until(lambda: "payment-service" in slow_services(), 60, "no alert was raised")

    wait_until(all_healthy, 90, "the alert did not resolve")
