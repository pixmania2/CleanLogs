package dev.cleanlogs.order;

import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private static final Logger log = LoggerFactory.getLogger(OrderService.class);

    private final OrderRepository orders;
    private final RestaurantClient restaurants;
    private final PaymentClient payments;
    private final OrderEvents events;

    OrderService(OrderRepository orders, RestaurantClient restaurants, PaymentClient payments, OrderEvents events) {
        this.orders = orders;
        this.restaurants = restaurants;
        this.payments = payments;
        this.events = events;
    }

    /** If the payment call fails, the order stays PENDING because the charge may still have gone through. */
    Order place(String customerId, String restaurantId, List<OrderItem> items) {
        long totalCents = restaurants.quote(restaurantId, items);
        Order order = new Order(UUID.randomUUID(), customerId, restaurantId, totalCents, OrderStatus.PENDING);
        orders.insert(order);

        boolean paid = payments.pay(order.id(), totalCents);
        order = order.withStatus(paid ? OrderStatus.PAID : OrderStatus.PAYMENT_DECLINED);
        orders.advance(order.id(), order.status());
        log.info("Order {} is now {}", order.id(), order.status());
        if (paid) {
            events.publish(order);
        }
        return order;
    }

    Optional<Order> find(UUID id) {
        return orders.find(id);
    }

    List<Order> findRecent(String customerId) {
        return orders.findRecent(customerId);
    }
}
