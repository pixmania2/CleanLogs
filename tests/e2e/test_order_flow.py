import secrets

import httpx
from stack import ORDER_URL, place_order, query, wait_until

SERVICES = {
    "order-service",
    "payment-service",
    "payment-provider",
    "restaurant-service",
    "delivery-service",
    "notification-service",
}


def new_trace() -> tuple[str, dict[str, str]]:
    trace_id = secrets.token_hex(16)
    return trace_id, {"traceparent": f"00-{trace_id}-{secrets.token_hex(8)}-01"}


def status(order_id: str) -> str:
    return httpx.get(f"{ORDER_URL}/orders/{order_id}").json()["status"]


def test_one_order_is_one_trace_across_every_service():
    trace_id, headers = new_trace()

    response = place_order(headers=headers)

    assert response.status_code == 201
    assert response.json()["totalCents"] == 2700
    order_id = response.json()["id"]
    wait_until(lambda: status(order_id) == "DELIVERED", 30, "order was not delivered")

    spans = "SELECT DISTINCT ServiceName FROM otel_traces WHERE TraceId = {trace:String}"
    wait_until(
        lambda: set(query(spans, trace=trace_id)) == SERVICES, 30, "trace is missing a service"
    )
    # Logs share the trace ID too, in both languages.
    logs = "SELECT DISTINCT ServiceName FROM otel_logs WHERE TraceId = {trace:String}"
    expected = SERVICES - {"payment-provider"}
    wait_until(lambda: set(query(logs, trace=trace_id)) == expected, 30, "trace is missing logs")


def test_orders_sharing_a_connection_keep_separate_traces():
    traces = [new_trace() for _ in range(10)]
    for _, headers in traces:
        assert place_order(headers=headers).status_code == 201

    sql = (
        "SELECT count() FROM otel_traces WHERE TraceId = {trace:String}"
        " AND ServiceName = 'payment-provider' AND SpanKind = 'Server'"
    )
    for trace_id, _ in traces:
        wait_until(
            lambda trace_id=trace_id: query(sql, trace=trace_id) == ["1"],
            30,
            f"trace {trace_id} does not have exactly one provider call",
        )


def test_large_order_is_declined():
    response = place_order(items=[{"itemId": "party-platter", "quantity": 5}])

    assert response.status_code == 402
    assert response.json()["status"] == "PAYMENT_DECLINED"


def test_unknown_item_is_rejected():
    assert place_order(items=[{"itemId": "pizza", "quantity": 1}]).status_code == 422
