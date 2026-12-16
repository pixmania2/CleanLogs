package dev.cleanlogs.order;

/** Listed in the order they happen. PAYMENT_DECLINED is final. */
public enum OrderStatus {
    PENDING,
    PAYMENT_DECLINED,
    PAID,
    ACCEPTED,
    DISPATCHED,
    DELIVERED
}
