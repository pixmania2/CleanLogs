package dev.cleanlogs.order;

import java.util.UUID;

/** Shared with the Python services. The order ID is the message key, which keeps one order's events in sequence. */
public record OrderEvent(OrderStatus type, UUID orderId, String customerId, String restaurantId) {

    static final String TOPIC = "order-events";

    static OrderEvent of(Order order) {
        return new OrderEvent(order.status(), order.id(), order.customerId(), order.restaurantId());
    }
}
