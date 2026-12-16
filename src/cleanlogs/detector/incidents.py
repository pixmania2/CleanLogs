"""Groups alerts that belong to the same problem into one incident."""

from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from cleanlogs.detector.alerts import Alert

# An incident stays open this long after its last alert, so a problem that comes and goes is
# still one incident.
QUIET_PERIOD = timedelta(seconds=60)

Connections = set[frozenset[str]]


class Status(StrEnum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class Incident(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    status: Status = Status.OPEN
    started_at: datetime
    acknowledged_at: datetime | None = None
    resolved_at: datetime | None = None
    alerts: list[Alert]

    @property
    def title(self) -> str:
        return self.alerts[0].summary()

    @property
    def services(self) -> list[str]:
        """The affected services, in the order they raised alerts."""
        return list(dict.fromkeys(alert.service for alert in self.alerts))

    def quiet_since(self) -> datetime | None:
        """When the last alert resolved, or None while any alert is active."""
        times = [alert.resolved_at for alert in self.alerts]
        return None if None in times else max(times)


class IncidentManager:
    """Keeps every unresolved incident. Connected services share an incident."""

    def __init__(self, unresolved: list[Incident] | None = None) -> None:
        self.connections: Connections = set()
        self._unresolved = unresolved or []

    def update(self, now: datetime, alerts: list[Alert]) -> list[Incident]:
        """Take in new and resolved alerts, and return the incidents that changed."""
        changed: dict[UUID, Incident] = {}
        for alert in alerts:
            incident = self._holding(alert)
            if not incident and not alert.resolved_at:
                incident = self._join(alert)
            if incident:
                changed[incident.id] = incident
        for incident in list(self._unresolved):
            quiet_since = incident.quiet_since()
            if quiet_since and now - quiet_since >= QUIET_PERIOD:
                incident.status = Status.RESOLVED
                incident.resolved_at = quiet_since
                self._unresolved.remove(incident)
                changed[incident.id] = incident
        return list(changed.values())

    def acknowledge(self, incident_id: UUID, now: datetime) -> Incident | None:
        for incident in self._unresolved:
            if incident.id == incident_id:
                if incident.status is Status.OPEN:
                    incident.status = Status.ACKNOWLEDGED
                    incident.acknowledged_at = now
                return incident
        return None

    def _holding(self, alert: Alert) -> Incident | None:
        for incident in self._unresolved:
            if any(alert is known for known in incident.alerts):
                return incident
        return None

    def _join(self, alert: Alert) -> Incident:
        for incident in self._unresolved:
            for service in incident.services:
                if service == alert.service or {service, alert.service} in self.connections:
                    incident.alerts.append(alert)
                    return incident
        incident = Incident(started_at=alert.started_at, alerts=[alert])
        self._unresolved.append(incident)
        return incident
