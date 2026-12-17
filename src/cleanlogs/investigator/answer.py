"""The form in which the investigator has to answer."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Component = Literal[
    "order-service",
    "payment-service",
    "restaurant-service",
    "delivery-service",
    "notification-service",
    "payment-provider",
    "postgres",
    "kafka",
]

# Wider than the faults that the lab injects, so that the list gives nothing away.
CauseType = Literal[
    "bad release",
    "broken event format",
    "consumer lag",
    "CPU limit",
    "dependency down",
    "disk full",
    "dropped connections",
    "expired credentials",
    "memory leak",
    "missing index",
    "network delay",
    "queue unavailable",
    "slow dependency",
    "table lock",
    "traffic surge",
    "wrong setting",
    "no fault",
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Claim(Strict):
    statement: str = Field(description="One fact. Copy its figures exactly from the evidence.")
    evidence: list[str] = Field(description="Numbers of the lines that show it, such as E12.")


class Cause(Strict):
    component: Component = Field(description="Where the problem began, not where it shows.")
    type: CauseType
    explanation: str = Field(description="How it led to the symptoms, in two sentences at most.")
    claims: list[Claim]


class Answer(Strict):
    causes: list[Cause] = Field(description="One to three possible causes, the likeliest first.")
    next_step: str = Field(description="The first thing a person should check or do.")


class Submission(BaseModel):
    """An accepted answer, with the claims that had to be removed from it."""

    answer: Answer
    removed_claims: list[str]
    # The text of every line that a claim names, so that a reader can check it later.
    evidence: dict[str, str] = {}
