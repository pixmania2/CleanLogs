package dev.cleanlogs.order;

import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
class PaymentClient {

    private final RestClient http;

    PaymentClient(RestClient.Builder builder, @Value("${order.payment-url}") String url) {
        this.http = builder.baseUrl(url).build();
    }

    /** Returns false when the payment was declined. */
    boolean pay(UUID orderId, long amountCents) {
        return http.post()
            .uri("/payments")
            .body(new PaymentRequest(orderId, amountCents))
            .retrieve()
            .requiredBody(Payment.class)
            .status()
            .equals("CAPTURED");
    }

    record PaymentRequest(UUID orderId, long amountCents) {
    }

    record Payment(String status) {
    }
}
