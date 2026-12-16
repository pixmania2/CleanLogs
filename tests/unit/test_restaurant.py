from fastapi.testclient import TestClient

from cleanlogs.restaurant.app import app

# Not used as a context manager, so the Kafka consumer does not start.
client = TestClient(app)


def quote(restaurant: str, item: str):
    items = [{"itemId": item, "quantity": 2}]
    return client.post(f"/restaurants/{restaurant}/quote", json={"items": items})


def test_quote_adds_up_the_items():
    assert quote("noodle-bar", "ramen").json() == {"totalCents": 2700}


def test_unknown_item_is_not_found():
    assert quote("noodle-bar", "pizza").status_code == 404
    assert quote("nowhere", "ramen").status_code == 404
