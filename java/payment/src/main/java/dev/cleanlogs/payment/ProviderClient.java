package dev.cleanlogs.payment;

import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/** Calls the external payment provider, which charges each reference at most once. */
@Component
class ProviderClient {

    private final RestClient http;

    ProviderClient(RestClient.Builder builder, @Value("${payment.provider-url}") String url) {
        this.http = builder.baseUrl(url).build();
    }

    boolean charge(UUID reference, long amountCents) {
        return http.post()
            .uri("/charges")
            .body(new ChargeRequest(reference, amountCents))
            .retrieve()
            .requiredBody(Charge.class)
            .approved();
    }

    record ChargeRequest(UUID reference, long amountCents) {
    }

    record Charge(boolean approved) {
    }
}
