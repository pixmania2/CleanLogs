"""Keeps incidents in Postgres, so that they survive a restart."""

from uuid import UUID

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from cleanlogs.detector.incidents import Incident, Status
from cleanlogs.investigator.claude_code import Outcome

TABLES = """
CREATE TABLE IF NOT EXISTS incidents (
    id              uuid PRIMARY KEY,
    status          text NOT NULL,
    started_at      timestamptz NOT NULL,
    acknowledged_at timestamptz,
    resolved_at     timestamptz,
    alerts          jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS investigations (
    incident_id uuid PRIMARY KEY REFERENCES incidents,
    outcome     jsonb NOT NULL
)
"""


class IncidentStore:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def save(self, incident: Incident) -> None:
        row = incident.model_dump() | {"alerts": Jsonb(incident.model_dump(mode="json")["alerts"])}
        async with self._pool.connection() as connection:
            await connection.execute(
                "INSERT INTO incidents VALUES (%(id)s, %(status)s, %(started_at)s,"
                " %(acknowledged_at)s, %(resolved_at)s, %(alerts)s)"
                " ON CONFLICT (id) DO UPDATE SET status = EXCLUDED.status,"
                " acknowledged_at = EXCLUDED.acknowledged_at,"
                " resolved_at = EXCLUDED.resolved_at, alerts = EXCLUDED.alerts",
                row,
            )

    async def recent(self, limit: int = 50) -> list[Incident]:
        return await self._find("ORDER BY started_at DESC LIMIT %s", limit)

    async def unresolved(self) -> list[Incident]:
        return await self._find("WHERE status <> %s ORDER BY started_at", Status.RESOLVED)

    async def get(self, incident_id: UUID) -> Incident | None:
        found = await self._find("WHERE id = %s", incident_id)
        return found[0] if found else None

    async def save_investigation(self, incident_id: UUID, outcome: Outcome) -> None:
        async with self._pool.connection() as connection:
            await connection.execute(
                "INSERT INTO investigations VALUES (%s, %s)"
                " ON CONFLICT (incident_id) DO UPDATE SET outcome = EXCLUDED.outcome",
                (incident_id, Jsonb(outcome.model_dump(mode="json"))),
            )

    async def investigation(self, incident_id: UUID) -> Outcome | None:
        async with self._pool.connection() as connection:
            cursor = await connection.execute(
                "SELECT outcome FROM investigations WHERE incident_id = %s", (incident_id,)
            )
            row = await cursor.fetchone()
        return Outcome(**row[0]) if row else None

    async def _find(self, condition: str, value: object) -> list[Incident]:
        async with (
            self._pool.connection() as connection,
            connection.cursor(row_factory=dict_row) as cursor,
        ):
            await cursor.execute(f"SELECT * FROM incidents {condition}", (value,))
            return [Incident(**row) for row in await cursor.fetchall()]
