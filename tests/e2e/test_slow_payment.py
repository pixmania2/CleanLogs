import time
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


def place_healthy_orders() -> None:
    """A pace the restaurant can keep up with. A flood would build a queue, which is a problem."""
    place_orders(10)
    time.sleep(2)


def unresolved_incidents() -> list[dict]:
    incidents = httpx.get(f"{DETECTOR_URL}/incidents").json()
    return [incident for incident in incidents if incident["status"] != "resolved"]


def all_healthy() -> bool:
    place_healthy_orders()
    return not unresolved_incidents()


def test_slow_provider_opens_one_incident_that_resolves():
    # The detector first has to learn what is normal, and a cold start can look like a problem.
    for _ in range(40):
        place_healthy_orders()
    wait_until(all_healthy, 180, "the stack did not settle")

    with slow_payment_provider(milliseconds=2500):
        place_orders(30)
        wait_until(unresolved_incidents, 60, "no incident was opened")

    [incident] = unresolved_incidents()
    assert incident["alerts"][0]["service"] in {"order-service", "payment-service"}

    answer = httpx.post(f"{DETECTOR_URL}/incidents/{incident['id']}/acknowledge")
    assert answer.json()["status"] == "acknowledged"

    # Claude is not available here, so this only checks that an answer is kept with its incident.
    investigation = f"{DETECTOR_URL}/incidents/{incident['id']}/investigation"
    assert httpx.get(investigation).status_code == 404
    outcome = {"submission": None, "tools_used": ["search_logs"], "models": [], "tokens": 1}
    outcome |= {"seconds": 1.5, "api_dollars": 0.1, "problem": "None"}
    httpx.put(investigation, json=outcome).raise_for_status()
    assert httpx.get(investigation).json() == outcome

    wait_until(all_healthy, 180, "the incident did not resolve")
    resolved = httpx.get(f"{DETECTOR_URL}/incidents/{incident['id']}").json()
    assert resolved["status"] == "resolved"
    assert resolved["acknowledged_at"] is not None
