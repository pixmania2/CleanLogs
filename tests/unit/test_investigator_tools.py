import pytest

from cleanlogs.investigator import tools
from cleanlogs.investigator.evidence import Evidence
from cleanlogs.investigator.tools import MAX_ROWS, MAX_TEXT, Period, Tools


class FakeStore:
    def __init__(self, *rows: tuple) -> None:
        self.rows = rows
        self.asked: list[dict] = []

    def __call__(self, sql: str, parameters: dict) -> tuple:
        self.asked.append(parameters)
        return self.rows


def make_tools(*rows: tuple) -> tuple[Tools, FakeStore, Evidence]:
    store, evidence = FakeStore(*rows), Evidence()
    return Tools(store, Period(detected_at=1000, now=1060, earliest=800), evidence), store, evidence


def test_lines_are_numbered_across_tools():
    used, _, evidence = make_tools(("order-service", "abcdefgh-1", 900, 1050, 12))

    assert used.list_instances().startswith("[E1] order-service instance abcdefgh: first seen -100")
    assert used.list_instances().startswith("[E2]")
    assert "12 spans" in evidence.get("E2")


def test_periods_leave_out_the_uncertain_time_and_everything_later():
    used, store, _ = make_tools()
    assert used.compare_operations() == "Nothing found."

    expected = {"earliest": 800, "baseline_end": 940, "began": 970, "now": 1060}
    assert store.asked == [expected | {"limit": MAX_ROWS}]


def test_the_fault_injection_proxy_is_never_visible():
    example = 'Request for "http://toxiproxy:8001/charges" failed: toxiproxy:8001, toxiproxy'
    used, _, _ = make_tools(("payment-service", "ERROR", "", 0, 5, 1001, example))

    shown = used.search_logs()

    assert "payment-provider:8000/charges" in shown
    assert "toxi" not in shown


def test_long_messages_are_cut_to_one_line():
    used, _, evidence = make_tools(("order-service", "ERROR", "", 0, 5, 1001, "long\n" * 500))
    used.search_logs()

    assert len(evidence.get("E1")) == MAX_TEXT
    assert "\n" not in evidence.get("E1")


@pytest.mark.parametrize(
    "name", ["OPERATIONS", "CALLS", "EXCEPTIONS", "INSTANCES", "TRACES", "TRACE"]
)
def test_unfinished_work_is_never_visible(name):
    assert tools.ENDED in getattr(tools, name)


class TestClaims:
    evidence = Evidence()
    evidence.add(["payment-service failed 35% of 269 requests", "restaurant p95 1.5 ms"])

    def test_supported_claim(self):
        assert self.evidence.problem_with("Payments failed 35% of the time", ["E1"]) is None

    @pytest.mark.parametrize(
        ("claim", "references", "problem"),
        [
            ("Payments failed", [], "It has no evidence"),
            ("Payments failed", ["E1", "E9"], "E9 does not exist"),
            ("Payments failed 53% of the time", ["E1"], "The evidence does not contain 53"),
            ("The p95 was 1.5 ms", ["E1"], "The evidence does not contain 1.5"),
        ],
    )
    def test_unsupported_claim(self, claim, references, problem):
        assert self.evidence.problem_with(claim, references) == problem
