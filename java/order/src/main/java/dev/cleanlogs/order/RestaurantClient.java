package dev.cleanlogs.order;

import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
class RestaurantClient {

    private final RestClient http;

    RestaurantClient(RestClient.Builder builder, @Value("${order.restaurant-url}") String url) {
        this.http = builder.baseUrl(url).build();
    }

    long quote(String restaurantId, List<OrderItem> items) {
        return http.post()
            .uri("/restaurants/{id}/quote", restaurantId)
            .body(new QuoteRequest(items))
            .retrieve()
            .requiredBody(Quote.class)
            .totalCents();
    }

    record QuoteRequest(List<OrderItem> items) {
    }

    record Quote(long totalCents) {
    }
}
