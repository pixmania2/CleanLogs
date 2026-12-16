package dev.cleanlogs.payment;

import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

@Repository
class PaymentRepository {

    private final JdbcClient jdbc;

    PaymentRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    /** Returns the existing payment when the order already has one. */
    Payment findOrCreate(UUID orderId, long amountCents) {
        jdbc.sql("""
                INSERT INTO payments (order_id, amount_cents, status)
                VALUES (:orderId, :amountCents, 'PENDING')
                ON CONFLICT (order_id) DO NOTHING
                """)
            .param("orderId", orderId)
            .param("amountCents", amountCents)
            .update();
        return jdbc.sql("SELECT order_id, amount_cents, status FROM payments WHERE order_id = :orderId")
            .param("orderId", orderId)
            .query(Payment.class)
            .single();
    }

    void updateStatus(UUID orderId, PaymentStatus status) {
        jdbc.sql("UPDATE payments SET status = :status WHERE order_id = :orderId")
            .param("status", status.name())
            .param("orderId", orderId)
            .update();
    }
}
