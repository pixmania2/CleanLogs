# 6. Find log patterns without a parsing library

**Status:** accepted, December 2026

## Context

The plan was to find log patterns with Drain3, a library that learns message templates. Its purpose is to handle many unknown log formats. CleanLogs controls its own services, and the variable parts of their errors are almost always IDs and numbers.

## Decision

Replace IDs, addresses and numbers with a placeholder, and treat what remains as the pattern.

## Consequences

- The rule is one regular expression that anyone can read and test, with no extra dependency or saved state.
- Two messages that differ in a word, such as a restaurant name, count as different patterns.
- If CleanLogs has to read logs from systems it does not control, this should be reconsidered.
