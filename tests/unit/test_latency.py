from cleanlogs.detector.latency import Latency, LatencyMonitor


def measure(p95_ms: float, requests: int = 50) -> list[Latency]:
    return [Latency("payment-service", "POST /payments", p95_ms, requests)]


def test_slow_operation_opens_one_alert():
    monitor = LatencyMonitor()

    [alert] = monitor.update(measure(2000))

    assert alert.service == "payment-service"
    assert alert.resolved_at is None
    assert monitor.update(measure(2100)) == []


def test_recovery_resolves_the_alert():
    monitor = LatencyMonitor()
    [alert] = monitor.update(measure(2000))

    assert monitor.update(measure(80)) == [alert]
    assert alert.resolved_at is not None


def test_silence_is_not_recovery():
    monitor = LatencyMonitor()
    monitor.update(measure(2000))

    assert monitor.update([]) == []
    assert monitor.update(measure(80, requests=2)) == []
    assert len(monitor.update(measure(80))) == 1


def test_a_few_slow_requests_are_ignored():
    assert LatencyMonitor().update(measure(9000, requests=3)) == []
