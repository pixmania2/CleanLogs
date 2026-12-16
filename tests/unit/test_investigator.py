import asyncio
import json

import pytest

from cleanlogs.investigator.answer import Answer, Submission
from cleanlogs.investigator.claude_code import command, environment, read_events
from cleanlogs.investigator.evidence import Evidence
from cleanlogs.investigator.server import Desk, build_server
from cleanlogs.investigator.tools import OUT_OF_CALLS, Period, Tools

ROW = ("payment-service", "ERROR", "", 0, 95, 985, "/ by zero")
GOOD = ("The error appeared 95 times", ["E1"])
BAD = ("Latency rose to 900 ms", ["E1"])


def answer(*claims: tuple[str, list[str]]) -> dict:
    cause = {
        "component": "payment-service",
        "type": "bad release",
        "explanation": "A new version divides by zero.",
        "claims": [{"statement": text, "evidence": lines} for text, lines in claims],
    }
    return {"causes": [cause], "next_step": "Roll back."}


@pytest.fixture
def call(tmp_path):
    """Call a tool through the MCP server, and return its text."""
    evidence = Evidence()
    tools = Tools(lambda sql, parameters: [ROW], Period(1000, 1060), evidence, max_calls=2)
    server = build_server(tools, Desk(evidence, tmp_path / "answer.json"))

    def use(name: str, **arguments) -> str:
        return asyncio.run(server.call_tool(name, arguments)).content[0].text

    return use


def submitted(tmp_path) -> Submission:
    return Submission.model_validate_json((tmp_path / "answer.json").read_text())


def test_supported_answer_is_accepted(call, tmp_path):
    assert call("search_logs").startswith("[E1] payment-service ERROR")
    call("submit_answer", answer=answer(GOOD))

    assert submitted(tmp_path) == Submission(answer=answer(GOOD), removed_claims=[])


def test_unsupported_claim_is_sent_back_then_removed(call, tmp_path):
    call("search_logs")
    for _ in range(2):
        with pytest.raises(Exception, match="The evidence does not contain 900"):
            call("submit_answer", answer=answer(GOOD, BAD))
        assert not (tmp_path / "answer.json").exists()

    call("submit_answer", answer=answer(GOOD, BAD))

    assert submitted(tmp_path).answer == Answer.model_validate(answer(GOOD))
    assert len(submitted(tmp_path).removed_claims) == 1


def test_tool_calls_are_limited(call):
    call("search_logs")
    call("search_logs")
    assert call("search_logs") == OUT_OF_CALLS


def events(tools: list[str]) -> str:
    used = {"type": "tool_use", "name": "mcp__cleanlogs__search_logs"}
    lines = [
        {"type": "system", "subtype": "init", "tools": tools},
        {"type": "assistant", "message": {"content": [used]}},
        {
            "type": "result",
            "result": "Done",
            "duration_ms": 2000,
            "total_cost_usd": 0.5,
            "usage": {"input_tokens": 10, "output_tokens": 5, "service_tier": "standard"},
            "modelUsage": {"claude": {}},
        },
    ]
    return "\n".join(map(json.dumps, lines))


def test_events_show_what_the_investigation_took():
    outcome = read_events(events(["mcp__cleanlogs__search_logs"]), None)

    assert outcome.tools_used == ["search_logs"]
    assert (outcome.tokens, outcome.seconds) == (15, 2)
    assert outcome.problem == "Done"


@pytest.mark.parametrize("tools", [["mcp__cleanlogs__search_logs", "Read"], []])
def test_result_is_refused_if_claude_had_other_tools(tools):
    with pytest.raises(RuntimeError, match="wrong tools"):
        read_events(events(tools), None)


def test_claude_starts_without_files_or_settings(monkeypatch, tmp_path):
    monkeypatch.setattr("shutil.which", lambda name: name)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "outer")

    started = command(Period(1000, 1060), "recordings", tmp_path / "answer.json")

    assert started[started.index("--tools") + 1] == ""
    assert {"--restricted", "--strict-mcp-config"} <= set(started)
    assert "CLAUDE_CODE_SESSION_ID" not in environment()
