package dev.cleanlogs.order;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import java.util.List;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClientException;

@RestController
@RequestMapping("/orders")
class OrderController {

    private static final Logger log = LoggerFactory.getLogger(OrderController.class);

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<Order> place(@Valid @RequestBody OrderRequest request) {
        Order order = orders.place(request.customerId(), request.restaurantId(), request.items());
        HttpStatus status = order.status() == OrderStatus.PAID ? HttpStatus.CREATED : HttpStatus.PAYMENT_REQUIRED;
        return ResponseEntity.status(status).body(order);
    }

    @GetMapping("/{id}")
    ResponseEntity<Order> find(@PathVariable UUID id) {
        return ResponseEntity.of(orders.find(id));
    }

    @GetMapping
    List<Order> history(@RequestParam String customerId) {
        return orders.findRecent(customerId);
    }

    @ExceptionHandler
    ProblemDetail unknownItem(HttpClientErrorException.NotFound e) {
        return ProblemDetail.forStatusAndDetail(HttpStatus.UNPROCESSABLE_CONTENT, "Unknown restaurant or menu item");
    }

    @ExceptionHandler
    ProblemDetail dependencyFailed(RestClientException e) {
        log.error("A service the order depends on failed: {}", e.getMessage());
        return ProblemDetail.forStatusAndDetail(HttpStatus.SERVICE_UNAVAILABLE, "Order could not be completed");
    }

    record OrderRequest(
            @NotBlank String customerId,
            @NotBlank String restaurantId,
            @NotEmpty List<@Valid OrderItem> items) {
    }
}
