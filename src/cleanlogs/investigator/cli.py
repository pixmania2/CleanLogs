"""Investigates an incident of the running platform, and saves the answer with the incident."""

import argparse
import os
import sys
import time

import httpx

from cleanlogs.detector.incidents import Incident
from cleanlogs.investigator import claude_code
from cleanlogs.investigator.answer import Answer
from cleanlogs.investigator.question import WAIT_SECONDS, describe
from cleanlogs.investigator.tools import Period


def find_incident(http: httpx.Client, incident_id: str) -> Incident:
    if incident_id != "latest":
        return Incident(**http.get(f"/incidents/{incident_id}").raise_for_status().json())
    incidents = http.get("/incidents").raise_for_status().json()
    if not incidents:
        sys.exit("There are no incidents")
    return Incident(**incidents[0])


def show(answer: Answer) -> str:
    lines = []
    for rank, cause in enumerate(answer.causes, start=1):
        lines += [f"{rank}. {cause.component}: {cause.type}", f"   {cause.explanation}"]
        lines += [f"   - {claim.statement}" for claim in cause.claims]
    return "\n".join([*lines, f"Next step: {answer.next_step}"])


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ask Claude for the cause of an incident, using your Claude plan."
    )
    parser.add_argument("incident", nargs="?", default="latest", help="its ID, or 'latest'")
    arguments = parser.parse_args()
    url = os.getenv("DETECTOR_URL", "http://localhost:8090")
    with httpx.Client(base_url=url, timeout=10) as http:
        incident = find_incident(http, arguments.incident)
        detected_at = incident.started_at.timestamp()
        now = detected_at + WAIT_SECONDS
        if (seconds := now - time.time()) > 0:
            print(f"Waiting {seconds:.0f} s for the symptoms to show")
            time.sleep(seconds)
        print(f"Investigating: {incident.title}")
        outcome = claude_code.investigate(describe(incident, now), Period(detected_at, now))
        if not outcome.submission:
            sys.exit(f"No answer: {outcome.problem}")
        print(show(outcome.submission.answer))
        http.put(
            f"/incidents/{incident.id}/investigation", json=outcome.model_dump(mode="json")
        ).raise_for_status()


if __name__ == "__main__":
    main()
