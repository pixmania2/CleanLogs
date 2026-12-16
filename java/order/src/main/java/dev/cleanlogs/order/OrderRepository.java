package dev.cleanlogs.order;

import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

@Repository
class OrderRepository {

    private final JdbcClient jdbc;

    OrderRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    void insert(Order order) {
        jdbc.sql("""
                INSERT INTO orders (id, customer_id, restaurant_id, total_cents, status)
                VALUES (:id, :customerId, :restaurantId, :totalCents, :status)
                """)
            .param("id", order.id())
            .param("customerId", order.customerId())
            .param("restaurantId", order.restaurantId())
            .param("totalCents", order.totalCents())
            .param("status", order.status().name())
            .update();
    }

    Optional<Order> find(UUID id) {
        return jdbc.sql("SELECT id, customer_id, restaurant_id, total_cents, status FROM orders WHERE id = :id")
            .param("id", id)
            .query(Order.class)
            .optional();
    }

    /** Only moves an order forward, so a repeated or late event changes nothing. */
    boolean advance(UUID id, OrderStatus next) {
        List<String> earlier = Arrays.stream(OrderStatus.values())
            .filter(status -> status.compareTo(next) < 0 && status != OrderStatus.PAYMENT_DECLINED)
            .map(Enum::name)
            .toList();
        return jdbc.sql("UPDATE orders SET status = :next WHERE id = :id AND status IN (:earlier)")
            .param("next", next.name())
            .param("id", id)
            .param("earlier", earlier)
            .update() == 1;
    }
}
