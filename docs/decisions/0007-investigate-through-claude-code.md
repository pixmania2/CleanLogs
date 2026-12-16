# 7. Run the investigator through Claude Code and MCP

**Status:** accepted, December 2026

## Context

The investigator needs Claude. Calling the Claude API needs an API key and separate billing. The project should run on a developer's own machine with what they already have.

## Decision

The investigator's tools are an MCP server. Claude Code runs the investigation with the sign-in that is already on the machine, and with these restrictions:

- It gets the MCP server's tools and nothing else: no files, no shell and no web.
- It starts in an empty folder, ignores personal settings, and saves no session.
- Claude's tools are checked when it starts. If it has any other tool, it is stopped before it can use one.

The server checks the answer itself. It sends back claims whose evidence does not exist or does not contain their figures, and removes them after two attempts.

## Consequences

- Anyone with Claude Code can run an investigation, and the tools work with any other MCP client too.
- Investigations count towards the user's Claude plan, and run where Claude Code is signed in.
- Results depend on the Claude Code version, so each one records the model that answered.
- Live incidents can only be investigated on a machine with Claude Code. The public demo replays saved investigations instead.
