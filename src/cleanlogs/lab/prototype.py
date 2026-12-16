"""The 2025 hackathon detector, ported with its thresholds and quirks unchanged.

The prototype looked at 15-minute bins. Runs here last minutes, so one bin is 10 seconds and
every other window shrinks to match. It also judges each bin as it arrives, instead of a whole
day at once.
"""

import warnings
from collections import defaultdict
from datetime import UTC, datetime

import numpy as np
from scipy.stats import genpareto, linregress
from sklearn.cluster import KMeans
from sklearn.exceptions import ConvergenceWarning

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.signals import Batch, Span

BIN_SECONDS = 10
STEPS_PER_BIN = 15  # Windows moved one minute at a time over 15-minute bins.
ERROR_WINDOW_BINS = 8
TREND_BINS = 6
QUANTILE = 99


def sliding_means(values: np.ndarray, window_bins: int) -> np.ndarray:
    """Average over a moving window. As in the prototype, it never reaches the newest bin."""
    positions = np.arange(len(values)) * STEPS_PER_BIN
    window = window_bins * STEPS_PER_BIN
    starts = range(positions[-1] - window + 1)
    return np.array([values[(positions >= s) & (positions < s + window)].mean() for s in starts])


def spike_threshold(latencies: np.ndarray) -> float:
    means = sliding_means(latencies, 1)
    return round(float(np.percentile(means, QUANTILE)), 2) if len(means) else 0


def error_threshold(error_rates: np.ndarray) -> float:
    means = sliding_means(error_rates, ERROR_WINDOW_BINS)
    if len(means) < 2:  # The prototype needs two values to form its clusters.
        return 0
    with warnings.catch_warnings():
        # Identical values cannot be split into two clusters.
        warnings.simplefilter("ignore", ConvergenceWarning)
        clusters = KMeans(n_clusters=2, random_state=42).fit(means.reshape(-1, 1))
    normal = means[clusters.labels_ == np.argmin(clusters.cluster_centers_.flatten())]
    base = np.percentile(normal, 90)
    excess = normal[normal > base] - base
    if len(excess) < 10:
        return round(float(np.percentile(normal, QUANTILE)), 2)
    shape, loc, scale = genpareto.fit(excess)
    return round(float(base + genpareto.ppf(QUANTILE / 100, shape, loc=loc, scale=scale)), 2)


def is_drifting(latencies: np.ndarray) -> bool:
    if len(latencies) < TREND_BINS or np.ptp(latencies) == 0:
        return False
    overall = linregress(np.arange(len(latencies)), latencies)
    slopes = [
        linregress(np.arange(TREND_BINS), latencies[i : i + TREND_BINS]).slope
        for i in range(len(latencies) - TREND_BINS + 1)
    ]
    return overall.slope > np.percentile(slopes, QUANTILE) and overall.pvalue < 0.05


class PrototypeDetector:
    """Opens an alert when a rule starts to match, and resolves it when the rule stops."""

    def __init__(self) -> None:
        self._bin_ends_at: float | None = None
        self._bin: dict[tuple[str, str], list[Span]] = defaultdict(list)
        self._latencies: dict[tuple[str, str], list[float]] = defaultdict(list)
        self._error_rates: dict[tuple[str, str], list[float]] = defaultdict(list)
        self._active: dict[tuple[str, str, str], Alert] = {}

    def update(self, now: float, batch: Batch) -> list[Alert]:
        """Return the alerts that opened or resolved, once every BIN_SECONDS."""
        for span in batch.spans:
            if not span.background:
                self._bin[span.service, span.operation].append(span)
        if self._bin_ends_at is None:
            self._bin_ends_at = now + BIN_SECONDS
        if now < self._bin_ends_at:
            return []
        self._bin_ends_at += BIN_SECONDS
        finished, self._bin = self._bin, defaultdict(list)
        return [
            alert
            for (service, operation), spans in finished.items()
            for alert in self._judge(now, service, operation, spans)
        ]

    def _judge(self, now: float, service: str, operation: str, spans: list[Span]) -> list[Alert]:
        latency = float(np.mean([span.duration_ms for span in spans]))
        error_rate = float(np.mean([span.error for span in spans]))
        latencies = self._latencies[service, operation]
        error_rates = self._error_rates[service, operation]
        latencies.append(latency)
        error_rates.append(error_rate)
        matches = {
            "Latency spike": latency > spike_threshold(np.array(latencies)),
            "Latency drift": is_drifting(np.array(latencies)),
            "Error surge": error_rate > error_threshold(np.array(error_rates)),
        }
        changed = []
        time = datetime.fromtimestamp(now, UTC)
        for rule, matched in matches.items():
            key = (service, operation, rule)
            if matched and key not in self._active:
                self._active[key] = Alert(service, operation, rule, time)
                changed.append(self._active[key])
            elif not matched and key in self._active:
                alert = self._active.pop(key)
                alert.resolved_at = time
                changed.append(alert)
        return changed
