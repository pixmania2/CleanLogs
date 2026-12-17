# Investigator

The investigator takes an incident, looks for its cause with read-only tools, and ranks up to three causes. It runs through Claude Code, so it uses the Claude sign-in on your machine and needs no API key.

## Results

Each of the 12 recorded faults was investigated with its normal logs, and again with 200 added log messages that blame something else. A minute of telemetry after detection was available. The model was Claude Opus 5.5.

| Measure | Target | Tuning faults | Held-back faults |
| --- | --- | --- | --- |
| Correct cause ranked first | At least 60% | 8 of 8 | 3 of 4 (75%) |
| Correct cause in the top three | At least 80% | 8 of 8 | 3 of 4 (75%) |
| The same with misleading logs, ranked first | | 8 of 8 | 3 of 4 (75%) |
| Claims in the answers without valid evidence | 0 | 0 | 0 |

**Read the held-back column.** The tools, the instructions and the naming of causes were improved on the tuning faults, where the first attempt got 4 of 8. The held-back faults were investigated once, after that. They miss the target for the top three. With four faults, one miss decides it.

- **The miss:** in `dropped-connections`, the connection to the restaurant service is cut off halfway through an answer. The investigator named the right service and noticed the empty answers, but called it a wrong setting.
- **Misleading logs:** no answer named the cause that they blamed. In `dropped-connections` the wrong answer became a different wrong answer, so an influence cannot be ruled out there.
- **Effort:** an investigation took a median of 28 seconds. At API prices the 24 would have cost $3.37.

Each fault was recorded once and investigated once per kind of log, so these numbers are rough.

## What it may do

- It has eight tools that read telemetry, with limits on rows, time and number of calls. It has no files, no shell and no web.
- It sees nothing about the fault lab, and nothing that happened after the moment it investigates.
- Claude's tools are checked when it starts. If it has any other tool, it is stopped before it can use one.

## How claims are checked

Every line that a tool returns has a number. Each claim must name the lines that show it. A claim is sent back if a line does not exist, or if the claim contains a figure that its lines do not. After two attempts, such claims are removed, and a cause without claims is dropped.

This check finds invented evidence and wrong figures. It does not prove that the conclusion follows from the evidence.

## How causes are judged

An answer is right if it names both the place and the type of the cause:

- The cause is what was changed, not a symptom, and as precise as the list of types allows.
- A fault between two services can be named from either end.

## Try it

You need the running stack and [Claude Code](https://code.claude.com/docs/en/overview), signed in. Investigations count towards your Claude plan, so they only run when you ask.

Investigate the latest incident of the running platform, or name one by its ID:

```bash
uv run investigate
```

The answer is saved with the incident, at `localhost:8090/incidents/<id>/investigation`.

Investigate a recording made with `uv run faultlab run`:

```bash
uv run faultlab investigate runs/<recording> missing-index
```

Add `--poisoned` for misleading logs. Answers are saved in `investigations/` beside the recording.
