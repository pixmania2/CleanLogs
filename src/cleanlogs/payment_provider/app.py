"""Stands in for an external payment provider."""

import asyncio
from uuid import UUID

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

RESPONSE_SECONDS = 0.05
LIMIT_CENTS = 50_000

app = FastAPI(title="Payment provider")


class Charge(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel)

    reference: UUID
    amount_cents: int = Field(gt=0)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/charges")
async def charge(request: Charge) -> dict[str, bool]:
    """Decline large amounts, so the same request always gets the same answer."""
    await asyncio.sleep(RESPONSE_SECONDS)
    return {"approved": request.amount_cents <= LIMIT_CENTS}
