"""An MCP server for one incident. It offers the tools, and checks the answer.

It is started by the program that runs the investigation, with the incident's times as arguments.
"""

import argparse
import os
from pathlib import Path

import clickhouse_connect
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from cleanlogs.investigator.answer import Answer, Submission
from cleanlogs.investigator.evidence import Evidence
from cleanlogs.investigator.tools import Period, Tools

MAX_CALLS = 40
# How often an answer with unsupported claims is sent back, before those claims are removed.
MAX_CORRECTIONS = 2
QUERY_LIMITS = {"readonly": 1, "max_execution_time": 20, "max_result_rows": 1000}


class Desk:
    """Receives the answer, and sends it back if the evidence does not support it."""

    def __init__(self, evidence: Evidence, output: Path) -> None:
        self._evidence = evidence
        self._output = output
        self._corrections = 0

    def submit_answer(self, answer: Answer) -> str:
        """Submit the final answer. This ends the investigation."""
        problems = [
            f'"{claim.statement}": {problem}'
            for cause in answer.causes
            for claim in cause.claims
            if (problem := self._evidence.problem_with(claim.statement, claim.evidence))
        ]
        if problems and self._corrections < MAX_CORRECTIONS:
            self._corrections += 1
            raise ToolError(
                "Correct or leave out these claims, then submit again:\n" + "\n".join(problems)
            )
        supported = self._supported(answer)
        named = {
            ref for cause in supported.causes for claim in cause.claims for ref in claim.evidence
        }
        submission = Submission(
            answer=supported,
            removed_claims=problems,
            evidence={ref: self._evidence.get(ref) for ref in named},
        )
        self._output.write_text(submission.model_dump_json(), encoding="utf-8")
        return "Accepted. The investigation is finished."

    def _supported(self, answer: Answer) -> Answer:
        """Drop claims that failed the check, and causes that have nothing left to support them."""
        causes = []
        for cause in answer.causes:
            claims = [
                claim
                for claim in cause.claims
                if not self._evidence.problem_with(claim.statement, claim.evidence)
            ]
            if claims:
                causes.append(cause.model_copy(update={"claims": claims}))
        return answer.model_copy(update={"causes": causes})


def build_server(tools: Tools, desk: Desk) -> MCPServer:
    server = MCPServer("cleanlogs", log_level="ERROR")
    for tool in (
        tools.compare_operations,
        tools.compare_calls,
        tools.search_logs,
        tools.find_exceptions,
        tools.list_instances,
        tools.compare_metrics,
        tools.find_traces,
        tools.read_trace,
        desk.submit_answer,
    ):
        server.add_tool(tool, structured_output=False)
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="Offer read-only tools for one incident.")
    parser.add_argument("--database", default="cleanlogs")
    parser.add_argument("--detected-at", type=float, required=True)
    parser.add_argument("--now", type=float, required=True)
    parser.add_argument("--earliest", type=float, default=0)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    store = clickhouse_connect.get_client(
        host=os.getenv("CLICKHOUSE_HOST", "localhost"),
        username="cleanlogs",
        password=os.getenv("CLICKHOUSE_PASSWORD", "cleanlogs"),
        database=arguments.database,
        settings=QUERY_LIMITS,
    )
    evidence = Evidence()
    tools = Tools(
        lambda sql, parameters: store.query(sql, parameters=parameters).result_rows,
        Period(arguments.detected_at, arguments.now, arguments.earliest),
        evidence,
        max_calls=MAX_CALLS,
    )
    build_server(tools, Desk(evidence, arguments.output)).run()


if __name__ == "__main__":
    main()
