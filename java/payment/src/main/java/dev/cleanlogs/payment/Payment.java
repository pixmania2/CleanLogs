package dev.cleanlogs.payment;

import java.util.UUID;

public record Payment(UUID orderId, long amountCents, PaymentStatus status) {
}
