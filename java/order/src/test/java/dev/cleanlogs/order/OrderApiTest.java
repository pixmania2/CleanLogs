package dev.cleanlogs.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

import com.jayway.jsonpath.JsonPath;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.annotation.Bean;
import org.springframework.http.MediaType;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.assertj.MockMvcTester;
import org.springframework.test.web.servlet.assertj.MvcTestResult;
import org.springframework.web.client.ResourceAccessException;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.postgresql.PostgreSQLContainer;

@SpringBootTest
@AutoConfigureMockMvc
class OrderApiTest {

    @Autowired
    MockMvcTester mvc;

    @Autowired
    KafkaTemplate<String, String> events;

    @MockitoBean
    RestaurantClient restaurants;

    @MockitoBean
    PaymentClient payments;

    @BeforeEach
    void quoteOrders() {
        when(restaurants.quote(any(), any())).thenReturn(1250L);
    }

    @Test
    void lateEventDoesNotMoveAnOrderBack() throws Exception {
        when(payments.pay(any(), eq(1250L))).thenReturn(true);

        MvcTestResult result = placeOrder();
        assertThat(result).hasStatus(201).bodyJson().extractingPath("$.status").isEqualTo("PAID");

        String id = JsonPath.read(result.getResponse().getContentAsString(), "$.id");
        send(id, "DELIVERED");
        send(id, "ACCEPTED");
        await().atMost(Duration.ofSeconds(20)).untilAsserted(() -> assertStatus(id, "DELIVERED"));
        await().during(Duration.ofSeconds(2)).atMost(Duration.ofSeconds(5))
            .untilAsserted(() -> assertStatus(id, "DELIVERED"));
    }

    @Test
    void declinedPaymentStopsTheOrder() {
        when(payments.pay(any(), anyLong())).thenReturn(false);

        assertThat(placeOrder()).hasStatus(402)
            .bodyJson().extractingPath("$.status").isEqualTo("PAYMENT_DECLINED");
    }

    @Test
    void paymentOutageIsReported() {
        when(payments.pay(any(), anyLong())).thenThrow(new ResourceAccessException("timed out"));

        assertThat(placeOrder()).hasStatus(503);
    }

    @Test
    void historyOnlyHasTheCustomersOwnOrders() {
        when(payments.pay(any(), anyLong())).thenReturn(true);
        placeOrder();

        assertThat(mvc.get().uri("/orders?customerId=c1")).bodyJson().extractingPath("$[0].customerId").isEqualTo("c1");
        assertThat(mvc.get().uri("/orders?customerId=nobody")).bodyJson().isEqualTo("[]");
    }

    @Test
    void unknownOrderIsNotFound() {
        assertThat(mvc.get().uri("/orders/{id}", UUID.randomUUID())).hasStatus(404);
    }

    private MvcTestResult placeOrder() {
        return mvc.post().uri("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"customerId": "c1", "restaurantId": "r1", "items": [{"itemId": "i1", "quantity": 2}]}
                """)
            .exchange();
    }

    private void send(String orderId, String type) {
        events.send(OrderEvent.TOPIC, orderId, """
            {"type": "%s", "orderId": "%s", "customerId": "c1", "restaurantId": "r1"}
            """.formatted(type, orderId)).join();
    }

    private void assertStatus(String id, String status) {
        assertThat(mvc.get().uri("/orders/{id}", id)).bodyJson().extractingPath("$.status").isEqualTo(status);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class Containers {

        @Bean
        @ServiceConnection
        PostgreSQLContainer postgres() {
            return new PostgreSQLContainer("postgres:18.7-alpine");
        }

        @Bean
        @ServiceConnection
        KafkaContainer kafka() {
            return new KafkaContainer("apache/kafka:4.3.2");
        }
    }
}
