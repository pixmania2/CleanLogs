package dev.cleanlogs.order;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

@Component
class OrderEvents {

    private static final Logger log = LoggerFactory.getLogger(OrderEvents.class);

    private final KafkaTemplate<String, String> kafka;
    private final JsonMapper json;
    private final OrderRepository orders;

    OrderEvents(KafkaTemplate<String, String> kafka, JsonMapper json, OrderRepository orders) {
        this.kafka = kafka;
        this.json = json;
        this.orders = orders;
    }

    /** Waits for the broker, so a failure reaches the caller instead of losing the event silently. */
    void publish(Order order) {
        String event = json.writeValueAsString(OrderEvent.of(order));
        kafka.send(OrderEvent.TOPIC, order.id().toString(), event).join();
    }

    @KafkaListener(topics = OrderEvent.TOPIC)
    void receive(String message) {
        OrderEvent event = json.readValue(message, OrderEvent.class);
        if (orders.advance(event.orderId(), event.type())) {
            log.info("Order {} is now {}", event.orderId(), event.type());
        }
    }
}
