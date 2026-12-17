import tomllib
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).parents[3]
SCENARIOS = ROOT / "faultlab" / "scenarios"

Service = Literal["order", "payment", "restaurant", "delivery", "notification", "payment-provider"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NetworkFault(Strict):
    """A Toxiproxy toxic on the calls that go through one proxy."""

    kind: Literal["network"]
    proxy: Literal["payment-provider", "payment", "restaurant", "postgres"]
    toxic: Literal["latency", "limit_data"]
    attributes: dict[str, int]


class Outage(Strict):
    """A proxy that refuses every connection."""

    kind: Literal["outage"]
    proxy: Literal["payment-provider", "payment", "restaurant", "postgres"]


class Release(Strict):
    """A rolling release, with faultlab/releases/<patch>.patch applied or settings changed."""

    kind: Literal["release"]
    service: Literal["payment", "restaurant", "delivery"]
    patch: str | None = None
    settings: dict[str, str] = {}


class DroppedIndex(Strict):
    kind: Literal["dropped-index"]


class TableLock(Strict):
    """A transaction that locks a table and is never finished."""

    kind: Literal["table-lock"]
    table: str


class CpuLimit(Strict):
    kind: Literal["cpu-limit"]
    service: Service
    cpus: float


class TrafficPeak(Strict):
    kind: Literal["traffic-peak"]


Action = Annotated[
    NetworkFault | Outage | Release | DroppedIndex | TableLock | CpuLimit | TrafficPeak,
    Field(discriminator="kind"),
]


class CauseName(Strict):
    service: str
    type: str


class Cause(CauseName):
    """The true cause.

    It is named by what was changed, not by a symptom, and as precisely as the investigator's
    list of types allows. A fault between two services can be named from either end.
    """

    also: list[CauseName] = []


class Scenario(Strict):
    name: str
    description: str
    action: Action | None = None
    # Scenarios without a cause are harmless, and any alert during them is a false alarm.
    cause: Cause | None = None
    # Services where customers or operators would see the fault.
    affects: list[str] = []
    held_back: bool = False


def load_scenarios() -> list[Scenario]:
    """Faults first, then the harmless scenarios."""
    scenarios = [
        Scenario(name=path.stem, **tomllib.loads(path.read_text(encoding="utf-8")))
        for path in sorted(SCENARIOS.glob("*.toml"))
    ]
    return sorted(scenarios, key=lambda scenario: scenario.cause is None)
