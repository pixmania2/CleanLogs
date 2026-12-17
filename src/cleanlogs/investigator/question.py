"""What the investigator is told about an incident."""

from cleanlogs.detector.incidents import Incident
from cleanlogs.investigator.tools import clean

# An investigation covers this much time after detection, when the symptoms have shown themselves.
WAIT_SECONDS = 60


def describe(incident: Incident, now: float) -> str:
    """The alerts so far. Nothing here may say that a fault was injected."""
    detected_at = incident.started_at
    lines = [
        f"- {(alert.started_at - detected_at).total_seconds():+.0f} s: {clean(alert.summary())}"
        for alert in incident.alerts
        if alert.started_at.timestamp() <= now
    ]
    after = now - detected_at.timestamp()
    return (
        f"An incident was detected {after:.0f} seconds ago. Times are relative to its detection.\n"
        "Alerts so far:\n" + "\n".join(lines)
    )
