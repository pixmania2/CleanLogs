package dev.cleanlogs.payment;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.annotation.Bean;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.assertj.MockMvcTester;
import org.springframework.test.web.servlet.assertj.MvcTestResult;
import org.springframework.web.client.ResourceAccessException;
import org.testcontainers.postgresql.PostgreSQLContainer;

@SpringBootTest
@AutoConfigureMockMvc
class PaymentApiTest {

    @Autowired
    MockMvcTester mvc;

    @MockitoBean
    ProviderClient provider;

    private final UUID orderId = UUID.randomUUID();

    @Test
    void capturesApprovedPayment() {
        when(provider.charge(orderId, 1250)).thenReturn(true);

        assertThat(pay(1250)).hasStatusOk().bodyJson().extractingPath("$.status").isEqualTo("CAPTURED");
    }

    @Test
    void reportsDeclinedPayment() {
        when(provider.charge(orderId, 1250)).thenReturn(false);

        assertThat(pay(1250)).hasStatusOk().bodyJson().extractingPath("$.status").isEqualTo("DECLINED");
    }

    @Test
    void chargesAnOrderOnce() {
        when(provider.charge(orderId, 1250)).thenReturn(true);

        pay(1250);
        assertThat(pay(1250)).hasStatusOk().bodyJson().extractingPath("$.status").isEqualTo("CAPTURED");

        verify(provider, times(1)).charge(orderId, 1250);
    }

    @Test
    void canRetryAfterProviderFailure() {
        when(provider.charge(any(), anyLong()))
            .thenThrow(new ResourceAccessException("timed out"))
            .thenReturn(true);

        assertThat(pay(1250)).hasStatus(502);
        assertThat(pay(1250)).hasStatusOk().bodyJson().extractingPath("$.status").isEqualTo("CAPTURED");
    }

    @Test
    void rejectsInvalidAmount() {
        assertThat(pay(0)).hasStatus(400);
    }

    private MvcTestResult pay(long amountCents) {
        return mvc.post().uri("/payments")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"orderId": "%s", "amountCents": %d}
                """.formatted(orderId, amountCents))
            .exchange();
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class Containers {

        @Bean
        @ServiceConnection
        PostgreSQLContainer postgres() {
            return new PostgreSQLContainer("postgres:18.7-alpine");
        }
    }
}
