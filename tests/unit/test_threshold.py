from datetime import UTC, datetime, timedelta

from cleanlogs.detector.threshold import Measurement, ThresholdMonitor

NOW = datetime(2026, 1, 1, tzinfo=UTC)
LATER = NOW + timedelta(minutes=1)


def measure(p95_ms: float = 80, requests: int = 50, errors: int = 0) -> list[Measurement]:
    return [Measurement("payment-service", "POST /payments", p95_ms, requests, errors)]


def test_slow_operation_opens_one_alert():
    monitor = ThresholdMonitor()

    [alert] = monitor.update(NOW, measure(p95_ms=2000))

    assert (alert.service, alert.started_at, alert.resolved_at) == ("payment-service", NOW, None)
    assert monitor.update(LATER, measure(p95_ms=2100)) == []


def test_failing_operation_opens_an_alert():
    [alert] = ThresholdMonitor().update(NOW, measure(errors=10))

    assert alert.summary() == "Failing 20% of requests: POST /payments on payment-service"


def test_recovery_resolves_the_alert():
    monitor = ThresholdMonitor()
    [alert] = monitor.update(NOW, measure(p95_ms=2000))

    assert monitor.update(LATER, measure()) == [alert]
    assert alert.resolved_at == LATER


def test_silence_is_not_recovery():
    monitor = ThresholdMonitor()
    monitor.update(NOW, measure(p95_ms=2000))

    assert monitor.update(LATER, []) == []
    assert monitor.update(LATER, measure(requests=2)) == []
    assert len(monitor.update(LATER, measure())) == 1


def test_a_few_bad_requests_are_ignored():
    assert ThresholdMonitor().update(NOW, measure(p95_ms=9000, requests=3, errors=3)) == []
