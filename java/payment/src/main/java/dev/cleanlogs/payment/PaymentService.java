package dev.cleanlogs.payment;

import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
class PaymentService {

    private static final Logger log = LoggerFactory.getLogger(PaymentService.class);

    private final PaymentRepository payments;
    private final ProviderClient provider;

    PaymentService(PaymentRepository payments, ProviderClient provider) {
        this.payments = payments;
        this.provider = provider;
    }

    /** Safe to retry: a finished payment is returned as it is, without charging again. */
    Payment pay(UUID orderId, long amountCents) {
        Payment payment = payments.findOrCreate(orderId, amountCents);
        if (payment.status() != PaymentStatus.PENDING) {
            return payment;
        }
        boolean approved = provider.charge(orderId, payment.amountCents());
        PaymentStatus status = approved ? PaymentStatus.CAPTURED : PaymentStatus.DECLINED;
        payments.updateStatus(orderId, status);
        log.info("Payment {} for order {}", status, orderId);
        return new Payment(orderId, payment.amountCents(), status);
    }
}
