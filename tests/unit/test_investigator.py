from types import SimpleNamespace

from cleanlogs.investigator import investigator
from cleanlogs.investigator.evidence import Evidence
from cleanlogs.investigator.investigator import Investigator
from cleanlogs.investigator.tools import Period, Tools

USAGE = SimpleNamespace(
    input_tokens=1000,
    cache_creation_input_tokens=0,
    cache_read_input_tokens=0,
    output_tokens=100,
)
ROW = ("payment-service", "ERROR", "", 0, 95, 985, "/ by zero")


class FakeClaude:
    """Plays back prepared turns, and keeps what it was sent."""

    def __init__(self, *turns: list[tuple[str, dict]], stop_reason: str = "tool_use") -> None:
        self._turns = iter(turns)
        self._stop_reason = stop_reason
        self.last_message: dict = {}
        self.beta = SimpleNamespace(messages=self)

    def create(self, **request) -> SimpleNamespace:
        self.last_message = request["messages"][-1]
        calls = next(self._turns)
        content = [
            SimpleNamespace(type="tool_use", id=f"call-{n}", name=name, input=given)
            for n, (name, given) in enumerate(calls)
        ]
        return SimpleNamespace(
            content=content, usage=USAGE, model="claude", stop_reason=self._stop_reason
        )


def answer(*claims: tuple[str, list[str]]) -> tuple[str, dict]:
    cause = {
        "component": "payment-service",
        "type": "bad release",
        "explanation": "A new version divides by zero.",
        "claims": [{"statement": text, "evidence": lines} for text, lines in claims],
    }
    return "submit_answer", {"causes": [cause], "next_step": "Roll back."}


def investigate(claude: FakeClaude):
    evidence = Evidence()
    tools = Tools(lambda sql, parameters: [ROW], Period(1000, 1060), evidence)
    return Investigator(claude, tools, evidence).investigate("Payments fail.")


GOOD = answer(("The error appeared 95 times", ["E1"]))
BAD = answer(("The error appeared 95 times", ["E1"]), ("Latency rose to 900 ms", ["E1"]))
LOOK = ("search_logs", {"service": "payment-service"})


def test_supported_answer_is_accepted():
    result = investigate(FakeClaude([LOOK], [GOOD]))

    assert result.answer.causes[0].component == "payment-service"
    assert result.tools_used == ["search_logs"]
    assert result.stopped_because == "answered"
    assert round(result.dollars, 6) == 0.012


def test_unsupported_claim_is_sent_back_for_correction():
    claude = FakeClaude([LOOK], [BAD], [GOOD])

    result = investigate(claude)

    [sent_back] = claude.last_message["content"]
    assert sent_back["is_error"]
    assert "The evidence does not contain 900" in sent_back["content"]
    assert result.removed_claims == []


def test_claim_that_stays_unsupported_is_removed():
    result = investigate(FakeClaude([LOOK], [BAD], [BAD], [BAD]))

    assert len(result.removed_claims) == 1
    assert [c.statement for c in result.answer.causes[0].claims] == ["The error appeared 95 times"]


def test_wrong_tool_input_is_reported_back():
    claude = FakeClaude([("find_traces", {"service": "order-service"})], [GOOD], [GOOD], [GOOD])

    result = investigate(claude)

    assert result.answer.causes == []


def test_investigation_stops_at_its_limits(monkeypatch):
    monkeypatch.setattr(investigator, "MAX_TURNS", 2)
    claude = FakeClaude(*[[LOOK]] * 10)

    result = investigate(claude)

    assert result.answer is None
    assert result.stopped_because == "limit"
    assert len(result.tools_used) == 4
    assert claude.last_message["content"][-1]["text"] == investigator.ANSWER_NOW


def test_refusal_ends_the_investigation():
    result = investigate(FakeClaude([], stop_reason="refusal"))

    assert (result.answer, result.stopped_because) == (None, "refusal")
