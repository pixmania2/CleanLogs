package dev.cleanlogs.order;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;

public record OrderItem(@NotBlank String itemId, @Positive int quantity) {
}
