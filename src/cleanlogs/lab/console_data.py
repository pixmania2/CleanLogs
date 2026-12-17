"""Exports recorded faults and Claude's answers for the console's replay of incidents."""

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.signals import Span
from cleanlogs.investigator.answer import Answer
from cleanlogs.lab.harm import Harm
from cleanlogs.lab.investigate import Result, first_incident, rank_of
from cleanlogs.lab.record import Recording
from cleanlogs.lab.scenario import Scenario, load_scenarios

STEP_SECONDS = 5
FIRST_SECOND = -90  # From when the incident was opened.
LAST_SECOND = 85
SHOWN_SECONDS = 60  # Alerts that came later than this were not given to Claude.
FAILING_SHARE = 0.1


class Chart(BaseModel):
    """One measure of the request or message that shows the fault best, every five seconds."""

    measure: Literal["failed", "slowest", "handled"]
    service: str
    operation: str
    seconds: list[int]
    values: list[float]  # Share failed, 95th percentile in ms, or a count.


class ConsoleIncident(BaseModel):
    name: str
    description: str
    kind: str
    held_back: bool
    injected: int  # Seconds from when the incident was opened.
    alerts: list[tuple[int, str, str, str]]
    true_cause: tuple[str, str]
    rank: int | None
    answer: Answer
    evidence: dict[str, str]
    seconds: int
    tool_calls: int
    harm: Harm
    chart: Chart


def chart_for(alerts: list[Alert], spans: list[Span], opened: float) -> Chart:
    """Prefer what customers felt at order-service, then the first slow or failing operation."""
    measured = [a for a in alerts if any(s.operation == a.operation for s in spans)]
    chosen = next((a for a in measured if a.service == "order-service"), None)
    chosen = chosen or next(iter(measured), None)
    seconds = list(range(FIRST_SECOND, LAST_SECOND + 1, STEP_SECONDS))

    def steps(keep) -> list[list[Span]]:
        found: list[list[Span]] = [[] for _ in seconds]
        for span in spans:
            step = int((span.ended_at - opened - FIRST_SECOND) // STEP_SECONDS)
            if 0 <= step < len(seconds) and keep(span):
                found[step].append(span)
        return found

    if chosen is None:
        # Nothing slowed down or failed, so show how much work the first alerting consumer did.
        service = alerts[0].service
        handled = steps(lambda span: span.service == service and span.background)
        return Chart(
            measure="handled",
            service=service,
            operation=next((s.operation for step in handled for s in step), "messages"),
            seconds=seconds,
            values=[len(step) for step in handled],
        )
    found = steps(lambda s: s.service == chosen.service and s.operation == chosen.operation)
    failed = [sum(s.error for s in step) / len(step) if step else 0 for step in found]
    if max(failed) > FAILING_SHARE:
        return Chart(
            measure="failed",
            service=chosen.service,
            operation=chosen.operation,
            seconds=seconds,
            values=[round(share, 3) for share in failed],
        )
    slowest = []
    for step in found:
        times = sorted(s.duration_ms for s in step)
        slowest.append(round(times[int(0.95 * (len(times) - 1))]) if times else 0)
    return Chart(
        measure="slowest",
        service=chosen.service,
        operation=chosen.operation,
        seconds=seconds,
        values=slowest,
    )


def export(scenario: Scenario, recording: Recording, result: Result) -> ConsoleIncident | None:
    incident = first_incident(recording)
    answer = result.answer
    if not (
        incident and answer and scenario.cause and scenario.action and result.outcome.submission
    ):
        return None
    opened = incident.started_at.timestamp()
    shown = [a for a in incident.alerts if a.started_at.timestamp() <= opened + SHOWN_SECONDS]
    return ConsoleIncident(
        name=scenario.name,
        description=scenario.description,
        kind=scenario.action.kind,
        held_back=scenario.held_back,
        injected=round(recording.injected_at - opened),
        alerts=[
            (round(a.started_at.timestamp() - opened), a.service, a.operation, a.reason)
            for a in shown
        ],
        true_cause=(scenario.cause.service, scenario.cause.type),
        rank=rank_of(scenario.cause, answer),
        answer=answer,
        evidence=result.outcome.submission.evidence,
        seconds=round(result.outcome.seconds),
        tool_calls=len(result.outcome.tools_used),
        harm=recording.harm,
        chart=chart_for(shown, recording.batch.spans, opened),
    )


def export_folder(folder: Path, output: Path) -> int:
    """Writes the first run of each fault, with its unpoisoned answer. Returns how many."""
    incidents = []
    for scenario in load_scenarios():
        recording_path = folder / f"{scenario.name}-1.json.gz"
        answer_path = folder / "investigations" / f"{scenario.name}-1.json"
        if not (recording_path.exists() and answer_path.exists()):
            continue
        result = Result.model_validate_json(answer_path.read_text(encoding="utf-8"))
        exported = export(scenario, Recording.load(recording_path), result)
        if exported:
            incidents.append(exported.model_dump(mode="json"))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(incidents, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    return len(incidents)
