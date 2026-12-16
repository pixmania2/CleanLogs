"""Compares each detector's alerts with the true cause, and writes the scorecard."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta
from statistics import median

from cleanlogs.detector.alerts import Alert
from cleanlogs.lab.record import LEARNING_SECONDS, Recording
from cleanlogs.lab.replay import DETECTORS
from cleanlogs.lab.scenario import Scenario


@dataclass(frozen=True)
class Score:
    """How one detector did on one recording."""

    scenario: Scenario
    seconds_to_detect: float | None
    matched: int
    false_alarms: int
    healthy_false_alarms: int
    healthy_seconds: float

    @property
    def detected(self) -> bool:
        return self.seconds_to_detect is not None


def score(scenario: Scenario, recording: Recording, alerts: list[Alert]) -> Score:
    """An alert is right if it starts during the fault, on a service that the fault affects."""
    judged_from = recording.started_at + timedelta(seconds=LEARNING_SECONDS)
    healthy_until = recording.injected_at if scenario.cause else recording.ended_at
    counted = [alert for alert in alerts if alert.started_at >= judged_from]
    healthy = [alert for alert in counted if alert.started_at < healthy_until]
    during = [alert for alert in counted if alert.started_at >= healthy_until]
    matched = [alert for alert in during if alert.service in scenario.affects]
    first = min((alert.started_at for alert in matched), default=None)
    return Score(
        scenario=scenario,
        seconds_to_detect=(first - recording.injected_at).total_seconds() if first else None,
        matched=len(matched),
        false_alarms=len(counted) - len(matched),
        healthy_false_alarms=len(healthy),
        healthy_seconds=(healthy_until - judged_from).total_seconds(),
    )


def score_all(scenarios: list[Scenario], recordings: list[Recording]) -> dict[str, list[Score]]:
    known = {scenario.name: scenario for scenario in scenarios}
    return {
        name: [score(known[r.scenario], r, detect(r)) for r in recordings]
        for name, detect in DETECTORS.items()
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
    times = [s.seconds_to_detect for s in faults if s.seconds_to_detect is not None]
    matched = sum(s.matched for s in scores)
    alerts = matched + sum(s.false_alarms for s in scores)
    hours = sum(s.healthy_seconds for s in scores) / 3600
    return [
        share(sum(s.detected for s in faults), len(faults)),
        share(sum(s.detected for s in held_back), len(held_back)),
        share(matched, alerts),
        share(sum(not s.false_alarms for s in harmless), len(harmless)),
        f"{median(times):.0f} s" if times else "none",
        f"{sum(s.healthy_false_alarms for s in scores) / hours:.0f}",
    ]


def describe(scores: list[Score]) -> str:
    """One detector's result on every run of one scenario."""
    if scores[0].scenario.cause is None:
        return str(sum(s.healthy_false_alarms for s in scores))
    times = [s.seconds_to_detect for s in scores if s.seconds_to_detect is not None]
    if not times:
        return "missed"
    found = f"{len(times)} of {len(scores)}, " if len(scores) > 1 else ""
    return f"{found}{median(times):.0f} s"


def scorecard(scenarios: list[Scenario], recordings: list[Recording]) -> str:
    results = score_all(scenarios, recordings)
    measures = [
        ("Faults detected", "At least 90%"),
        ("Held-back faults detected", "At least 90%"),
        ("Alerts that match a real fault", "At least 80%"),
        ("Harmless runs without an alert", "All"),
        ("Median time to detect", "Under 60 s"),
        ("False alarms per hour without faults", "Close to 0"),
    ]
    summaries = [summarise(scores) for scores in results.values()]
    summary = [
        [measure, target, *values]
        for (measure, target), *values in zip(measures, *summaries, strict=True)
    ]

    rows: dict[bool, list[list[str]]] = defaultdict(list)
    for scenario in scenarios:
        cells = [
            describe(matching)
            for scores in results.values()
            if (matching := [s for s in scores if s.scenario == scenario])
        ]
        if not cells:
            continue
        if cause := scenario.cause:
            name = f"`{scenario.name}`{' *' if scenario.held_back else ''}"
            rows[True].append([name, f"{cause.service}: {cause.type}", *cells])
        else:
            rows[False].append([f"`{scenario.name}`", scenario.description, *cells])

    detectors = list(results)
    sections = [
        "# Scorecard",
        f"Generated by `faultlab` on {max(r.ended_at for r in recordings):%d %B %Y}. "
        f"Recorded runs: {len(recordings)}.",
        table(["Measure", "Target", *detectors], summary),
        "A detector that alerts all the time will match most faults by luck. "
        "Trust its detections only if it also stays quiet in the harmless runs.",
    ]
    if rows[True]:
        sections += [
            "## Faults",
            "Time from the start of the fault to the first correct alert. "
            "Faults marked * are held back: no detector may be tuned on them.",
            table(["Fault", "True cause", *detectors], rows[True]),
        ]
    if rows[False]:
        sections += [
            "## Harmless scenarios",
            "Number of alerts, all of them false alarms.",
            table(["Scenario", "What happens", *detectors], rows[False]),
        ]
    return "\n\n".join(sections) + "\n"
