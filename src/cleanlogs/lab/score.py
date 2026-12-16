"""Compares each detector's alerts with the true cause, and writes the scorecard."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from statistics import median

from cleanlogs.detector.alerts import Alert
from cleanlogs.detector.detectors import Detector
from cleanlogs.detector.incidents import Incident
from cleanlogs.lab.record import LEARNING_SECONDS, Recording
from cleanlogs.lab.replay import CONTENDERS, PARTS, replay
from cleanlogs.lab.scenario import Scenario


@dataclass(frozen=True)
class Score:
    """How one detector did on one recording."""

    scenario: Scenario
    seconds_to_detect: float | None
    matched: int
    false_alarms: int
    incidents: int
    healthy_incidents: int
    healthy_seconds: float

    @property
    def detected(self) -> bool:
        return self.seconds_to_detect is not None


def score(
    scenario: Scenario, recording: Recording, alerts: list[Alert], incidents: list[Incident]
) -> Score:
    """An alert is right if it starts during the fault, on a service that the fault affects."""
    judged_from = recording.started_at + LEARNING_SECONDS
    healthy_until = recording.injected_at if scenario.cause else recording.ended_at

    def started(item: Alert | Incident) -> float:
        return item.started_at.timestamp()

    counted = [alert for alert in alerts if started(alert) >= judged_from]
    matched = [
        started(alert)
        for alert in counted
        if started(alert) >= healthy_until and alert.service in scenario.affects
    ]
    opened = [started(incident) for incident in incidents if started(incident) >= judged_from]
    return Score(
        scenario=scenario,
        seconds_to_detect=min(matched) - recording.injected_at if matched else None,
        matched=len(matched),
        false_alarms=len(counted) - len(matched),
        incidents=len(opened),
        healthy_incidents=sum(at < healthy_until for at in opened),
        healthy_seconds=healthy_until - judged_from,
    )


def score_all(
    scenarios: list[Scenario],
    recordings: list[Recording],
    detectors: dict[str, Callable[[], Detector]],
) -> dict[str, list[Score]]:
    known = {scenario.name: scenario for scenario in scenarios}
    return {
        name: [score(known[r.scenario], r, *replay(r, create())) for r in recordings]
        for name, create in detectors.items()
    }


def table(header: list[str], rows: list[list[str]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join(f"| {' | '.join(line)} |" for line in lines)


def share(part: int, whole: int) -> str:
    return f"{part} of {whole} ({part / whole:.0%})" if whole else "not run"


def summarise(scores: list[Score]) -> list[str]:
    faults = [s for s in scores if s.scenario.cause]
    held_back = [s for s in faults if s.scenario.held_back]
    harmless = [s for s in scores if not s.scenario.cause]
    detected = [s for s in faults if s.detected]
    matched = sum(s.matched for s in scores)
    alerts = matched + sum(s.false_alarms for s in scores)
    days = sum(s.healthy_seconds for s in scores) / 86400
    return [
        share(len(detected), len(faults)),
        share(sum(s.detected for s in held_back), len(held_back)),
        share(matched, alerts) if alerts else "no alerts",
        share(sum(not s.false_alarms for s in harmless), len(harmless)),
        f"{median(s.seconds_to_detect for s in detected):.0f} s" if detected else "none",
        share(sum(s.incidents == 1 for s in detected), len(detected)) if detected else "none",
        f"{sum(s.healthy_incidents for s in scores) / days:.0f}",
    ]


MEASURES = [
    ("Faults detected", "At least 90%"),
    ("Held-back faults detected", "At least 90%"),
    ("Alerts that match a real fault", "At least 80%"),
    ("Harmless runs without an alert", "All"),
    ("Median time to detect", "Under 60 s"),
    ("Detected faults with exactly one incident", "All"),
    ("False incidents per day, estimated", "At most 1"),
]


def describe(scores: list[Score]) -> str:
    """One detector's result on every run of one scenario."""
    if scores[0].scenario.cause is None:
        return str(sum(s.false_alarms for s in scores))
    times = [s.seconds_to_detect for s in scores if s.seconds_to_detect is not None]
    if not times:
        return "missed"
    found = f"{len(times)} of {len(scores)}, " if len(scores) > 1 else ""
    return f"{found}{median(times):.0f} s"


def rows(
    scenarios: list[Scenario],
    results: dict[str, list[Score]],
    explain: Callable[[Scenario], list[str]],
) -> list[list[str]]:
    """One row for each scenario that was run."""
    return [
        [
            f"`{scenario.name}`{' *' if scenario.held_back else ''}",
            *explain(scenario),
            *(
                describe([s for s in scores if s.scenario == scenario])
                for scores in results.values()
            ),
        ]
        for scenario in scenarios
    ]


def scorecard(scenarios: list[Scenario], recordings: list[Recording]) -> str:
    results = score_all(scenarios, recordings, CONTENDERS)
    parts = score_all(scenarios, recordings, PARTS)
    ran = {recording.scenario: recording for recording in recordings}
    faults = [s for s in scenarios if s.cause and s.name in ran]
    harmless = [s for s in scenarios if not s.cause and s.name in ran]

    healthy_minutes = sum(s.healthy_seconds for s in next(iter(results.values()))) / 60
    summaries = [summarise(scores) for scores in results.values()]
    latest = datetime.fromtimestamp(max(r.ended_at for r in recordings), UTC)
    sections = [
        "# Scorecard",
        f"Generated by `faultlab` on {latest:%d %B %Y}. Recorded runs: {len(recordings)}.",
        table(
            ["Measure", "Target", *results],
            [
                [measure, target, *values]
                for (measure, target), *values in zip(MEASURES, *summaries, strict=True)
            ],
        ),
        "A detector that alerts all the time will match most faults by luck. "
        "Trust its detections only if it also stays quiet in the harmless runs.",
        f"False incidents per day are estimated from {healthy_minutes:.0f} minutes without a "
        "fault, so one false incident moves the number a lot.",
    ]
    if faults:
        sections += [
            "## Faults",
            "Time from the start of the fault to the first correct alert. "
            "Faults marked * are held back: no detector may be tuned on them.",
            table(
                ["Fault", "True cause", "Harm to customers", *results],
                rows(
                    faults,
                    results,
                    lambda s: [f"{s.cause.service}: {s.cause.type}", ran[s.name].harm.describe()],
                ),
            ),
            "## What each part of CleanLogs finds",
            table(["Fault", *parts], rows(faults, parts, lambda _: [])),
        ]
    if harmless:
        sections += [
            "## Harmless scenarios",
            "Number of alerts, all of them false alarms.",
            table(
                ["Scenario", "What happens", *results],
                rows(harmless, results, lambda s: [s.description]),
            ),
        ]
    return "\n\n".join(sections) + "\n"
