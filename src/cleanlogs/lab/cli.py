import argparse
import sys
from datetime import datetime
from pathlib import Path

from cleanlogs.lab.archive import save_telemetry
from cleanlogs.lab.console_data import export_folder
from cleanlogs.lab.faults import seed_old_orders
from cleanlogs.lab.investigate import investigate_recordings
from cleanlogs.lab.record import Recording, record
from cleanlogs.lab.scenario import ROOT, Scenario, load_scenarios
from cleanlogs.lab.score import scorecard
from cleanlogs.lab.soak import export_soak, parse_time
from cleanlogs.lab.stack import compose


def say(message: str) -> None:
    print(f"{datetime.now():%H:%M:%S}  {message}", flush=True)


def run_scenarios(scenarios: list[Scenario], repeat: int, folder: Path) -> int:
    """Record every scenario, and return how many failed to run."""
    failures = 0
    say("Starting the stack")
    compose("up", "--build", "--detach", "--wait")
    # It would otherwise announce every injected fault.
    compose("stop", "detector")
    try:
        seed_old_orders()
        for attempt in range(1, repeat + 1):
            for scenario in scenarios:
                say(f"{scenario.name} ({attempt} of {repeat})")
                try:
                    recording = record(scenario)
                    path = folder / f"{scenario.name}-{attempt}.json.gz"
                    recording.save(path)
                    save_telemetry(recording, path)
                except (RuntimeError, OSError) as error:
                    failures += 1
                    say(f"{scenario.name} could not be recorded: {error}")
    finally:
        compose("start", "detector")
    return failures


def write_scorecard(folder: Path, output: Path | None) -> None:
    recordings = [Recording.load(path) for path in sorted(folder.glob("*.json.gz"))]
    if not recordings:
        sys.exit(f"There are no recordings in {folder}")
    output = output or folder / "scorecard.md"
    card = scorecard(load_scenarios(), recordings)
    output.write_text(card, encoding="utf-8", newline="\n")
    print(f"\n{card}\nSaved to {output}")


def main() -> None:
    known = {scenario.name: scenario for scenario in load_scenarios()}
    parser = argparse.ArgumentParser(
        prog="faultlab", description="Break the platform, and score the detectors."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="record scenarios, then score them")
    run.add_argument("scenario", nargs="*", metavar="SCENARIO", help=", ".join(known))
    run.add_argument("--repeat", type=int, default=1, help="times to run each scenario")
    score = commands.add_parser("score", help="score earlier recordings again")
    score.add_argument("folder", type=Path)
    investigate = commands.add_parser(
        "investigate", help="ask Claude for the causes of recorded faults, using your Claude plan"
    )
    investigate.add_argument("folder", type=Path)
    investigate.add_argument("scenario", nargs="*", metavar="SCENARIO")
    investigate.add_argument(
        "--poisoned", action="store_true", help="add log messages that blame something else"
    )
    console = commands.add_parser(
        "console-data", help="export recorded incidents and answers for the console"
    )
    console.add_argument("folder", type=Path)
    console.add_argument(
        "--output", type=Path, default=ROOT / "console" / "data" / "incidents.json"
    )
    soak = commands.add_parser("soak-data", help="export a long run without faults for the console")
    soak.add_argument("end", type=parse_time, help="when the run ended, in UTC")
    soak.add_argument("--hours", type=int, default=24)
    soak.add_argument(
        "--busy", nargs="*", default=[], help="incidents that began while the machine was busy"
    )
    soak.add_argument("--detector", default="http://localhost:8090")
    soak.add_argument("--output", type=Path, default=ROOT / "console" / "data" / "soak.json")
    for command in (run, score):
        command.add_argument("--output", type=Path, help="where to save the scorecard")
    arguments = parser.parse_args()

    if arguments.command == "investigate":
        investigate_recordings(
            arguments.folder, arguments.scenario or list(known), arguments.poisoned, say
        )
        return
    if arguments.command == "console-data":
        say(f"Exported {export_folder(arguments.folder, arguments.output)} incidents")
        return
    if arguments.command == "soak-data":
        data = export_soak(
            arguments.end,
            arguments.hours,
            set(arguments.busy),
            arguments.detector,
            arguments.output,
        )
        say(f"Exported {data['orders']:,} orders and {len(data['incidents'])} incidents")
        return
    if arguments.command == "score":
        write_scorecard(arguments.folder, arguments.output)
        return
    if unknown := set(arguments.scenario) - set(known):
        parser.error(f"unknown scenario: {', '.join(sorted(unknown))}")
    chosen = [known[name] for name in arguments.scenario or known]
    folder = ROOT / "runs" / f"{datetime.now():%Y-%m-%d-%H%M%S}"
    failures = run_scenarios(chosen, arguments.repeat, folder)
    write_scorecard(folder, arguments.output)
    if failures:
        sys.exit(f"{failures} runs are missing from the scorecard")
