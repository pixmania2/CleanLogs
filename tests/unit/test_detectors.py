from signals import requests, run

from cleanlogs.detector.error_budget import ErrorBudgetDetector
from cleanlogs.detector.latency import LatencyDetector, extreme_limit
from cleanlogs.detector.log_patterns import LogPatternDetector, pattern_of
from cleanlogs.detector.signals import ErrorLog
from cleanlogs.lab.threshold import ThresholdDetector

HEALTHY = range(0, 200)
FAULT = range(200, 260)
RECOVERY = range(260, 400)


class TestErrorBudget:
    def test_failing_operation_opens_one_alert_that_resolves(self):
        spans = (
            requests(HEALTHY) + requests(FAULT, is_error=lambda n: n % 4 == 0) + requests(RECOVERY)
        )

        [alert] = run(ErrorBudgetDetector(), spans)

        assert 200 < alert.started_at.timestamp() <= 240
        assert 260 < alert.resolved_at.timestamp() <= 280

    def test_a_single_failure_is_ignored(self):
        assert run(ErrorBudgetDetector(), requests(HEALTHY, is_error=lambda n: n == 400)) == []


class TestLatency:
    def test_a_few_extremely_slow_requests_open_an_alert(self):
        spans = requests(HEALTHY) + requests(FAULT, lambda n: 900 if n % 5 == 0 else 50)

        [alert] = run(LatencyDetector(), spans)

        assert 200 < alert.started_at.timestamp() <= 230

    def test_a_shift_of_every_request_opens_an_alert(self):
        spans = requests(HEALTHY, lambda n: 2 + n % 3) + requests(FAULT, lambda n: 80)

        assert len(run(LatencyDetector(), spans)) == 1

    def test_a_lasting_problem_is_not_learned_as_normal(self):
        spans = requests(HEALTHY) + requests(range(200, 900), lambda n: 900)

        [alert] = run(LatencyDetector(), spans)

        assert alert.resolved_at is None

    def test_changes_that_nobody_would_notice_are_ignored(self):
        spans = requests(HEALTHY, lambda n: 1) + requests(FAULT, lambda n: 20)

        assert run(LatencyDetector(), spans) == []

    def test_background_work_may_wait_a_little(self):
        healthy = requests(HEALTHY, background=True)

        assert (
            run(LatencyDetector(), healthy + requests(FAULT, lambda n: 900, background=True)) == []
        )
        assert run(LatencyDetector(), healthy + requests(FAULT, lambda n: 9000, background=True))

    def test_extreme_limit_is_above_almost_everything(self):
        values = [(n * 7919 % 1000) / 1000 for n in range(1000)]

        assert 0.95 < extreme_limit(values) < 1.2


class TestLogPatterns:
    def test_repeating_error_opens_an_alert(self):
        errors = [ErrorLog(200 + n, "order-service", f"Order {n} failed") for n in range(30)]

        [alert] = run(LogPatternDetector(), requests(range(300)), errors)

        assert alert.operation == "Order * failed"
        assert alert.resolved_at is not None

    def test_error_that_was_always_there_is_ignored_once_known(self):
        errors = [ErrorLog(2 * n, "order-service", "Known problem") for n in range(400)]

        alerts = run(LogPatternDetector(), [], errors)

        assert all(alert.started_at.timestamp() < 60 for alert in alerts)

    def test_pattern_hides_what_changes(self):
        body = "Order 3f2b8c1e-0f7a-4b52-9c3d-1a2b3c4d5e6f took 12 ms\nstack trace"

        assert pattern_of(body) == "Order * took * ms"


def test_fixed_threshold_only_sees_large_problems():
    assert len(run(ThresholdDetector(), requests(HEALTHY, lambda n: 2000))) == 1
    assert run(ThresholdDetector(), requests(HEALTHY, lambda n: 1000)) == []
