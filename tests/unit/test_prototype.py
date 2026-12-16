import numpy as np

from cleanlogs.lab.prototype import error_threshold, is_drifting, spike_threshold


def test_newest_bin_never_affects_its_own_threshold():
    assert spike_threshold(np.array([50.0, 60.0, 900.0])) < 61


def test_threshold_is_zero_until_there_is_enough_history():
    assert spike_threshold(np.array([50.0])) == 0
    assert error_threshold(np.zeros(8)) == 0


def test_error_threshold_follows_the_usual_error_rate():
    assert error_threshold(np.full(20, 0.1)) == 0.1


def test_steady_latency_is_not_drift():
    assert not is_drifting(np.full(12, 50.0))
    assert not is_drifting(np.array([50.0, 52.0] * 6))
