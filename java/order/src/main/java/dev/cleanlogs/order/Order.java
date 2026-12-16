package dev.cleanlogs.order;

import java.util.UUID;

public record Order(UUID id, String customerId, String restaurantId, long totalCents, OrderStatus status) {

    Order withStatus(OrderStatus status) {
        return new Order(id, customerId, restaurantId, totalCents, status);
    }
}
