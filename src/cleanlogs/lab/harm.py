"""Measures what a scenario did to customers, without asking any detector.

A fault that harms nobody would make every detector look bad, or lucky.
"""

from collections import defaultdict

import numpy as np
from pydantic import BaseModel

from cleanlogs.detector.signals import Span

CUSTOMER_FACING = "order-service"
MIN_FAILED = 0.05
MIN_UNDELIVERED = 0.2
MIN_SLOWDOWN = 2
MIN_EXTRA_MS = 50


class Harm(BaseModel):
    failed: float  # Share of requests to the operation that failed most.
    undelivered: float  # Share of orders.
    slowest: str  # The operation that slowed down most.
    healthy_p95_ms: float
    fault_p95_ms: float

    @property
    def is_slower(self) -> bool:
        extra = self.fault_p95_ms - self.healthy_p95_ms
        return extra >= MIN_EXTRA_MS and self.fault_p95_ms >= self.healthy_p95_ms * MIN_SLOWDOWN

    @property
    def is_real(self) -> bool:
        failed = self.failed >= MIN_FAILED
        return failed or self.undelivered >= MIN_UNDELIVERED or self.is_slower

    def describe(self) -> str:
        parts = []
        if self.failed >= MIN_FAILED:
            parts.append(f"{self.failed:.0%} of requests failed")
        if self.undelivered >= MIN_UNDELIVERED:
            parts.append(f"{self.undelivered:.0%} of orders not delivered")
        if self.is_slower:
            change = f"{self.healthy_p95_ms:.0f} to {self.fault_p95_ms:.0f} ms"
            parts.append(f"p95 of `{self.slowest}` went from {change}")
        return ", ".join(parts) or "none"


def measure_harm(spans: list[Span], injected_at: float, undelivered: float) -> Harm:
    healthy: dict[str, list[Span]] = defaultdict(list)
    fault: dict[str, list[Span]] = defaultdict(list)
    for span in spans:
        if span.service == CUSTOMER_FACING and not span.background:
            (fault if span.ended_at > injected_at else healthy)[span.operation].append(span)
    both = healthy.keys() & fault.keys()
    if not both:
        raise RuntimeError("Customers sent no requests")

    def p95(group: list[Span]) -> float:
        return float(np.percentile([span.duration_ms for span in group], 95))

    slowest = max(both, key=lambda name: p95(fault[name]) - p95(healthy[name]))
    return Harm(
        failed=max(sum(s.error for s in fault[name]) / len(fault[name]) for name in both),
        undelivered=undelivered,
        slowest=slowest,
        healthy_p95_ms=p95(healthy[slowest]),
        fault_p95_ms=p95(fault[slowest]),
    )
