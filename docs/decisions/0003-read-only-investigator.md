# 3. Keep the investigator read-only

**Status:** accepted, December 2026

## Context

The investigator reads log text that users of the platform can influence. Research such as [AIOpsDoom](https://arxiv.org/abs/2508.06394) shows that planted telemetry can steer AI operations agents into harmful actions.

## Decision

The investigator gets a fixed set of read-only tools. It has no shell, no free-form SQL and no access to fault records. Any suggested fix needs a person to carry it out.

## Consequences

- A poisoned log can at worst produce a wrong explanation, not a wrong action.
- Poisoned logs are part of the scorecard, so this risk is measured.
- The investigator can only answer questions that its tools support.
