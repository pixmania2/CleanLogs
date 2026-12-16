# 5. Inject faults from outside the services

**Status:** accepted, December 2026

## Context

The scorecard is only fair if detectors and the investigator cannot see which fault is active. Fault switches inside the services would show up in their settings, code or logs. They would also be code that a real platform does not have.

## Decision

Apply every fault from outside: network faults through Toxiproxy, limits through Docker, and database faults through SQL. Build bad releases from small patches, and roll them out beside the old version. Keep the true cause in scenario files and recordings, never in the telemetry store.

## Consequences

- The services stay free of fault code, and faulty releases behave like real ones.
- Calls between services pass through one extra hop.
- A patch can stop applying when a service changes. A unit test checks every patch.
