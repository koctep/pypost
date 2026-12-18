# PYPOST-1756: Log safe tracebacks in the MCP persistence transaction

**Programming language:** Python.

## Goals

When saving MCP settings fails, the log names the error type but not the place in the code.
Support and developers must guess or reproduce the fault. The message is left out on purpose,
because it can contain tokens, headers or overlay values. The log must show where the error
happened without showing any of that. Catches that hide programming mistakes must become narrower,
while a failed save must still roll back.

## User Stories

- As a developer, I want each failed save, rollback or recovery to name the failing function, so
  that I can find the fault from one log.
- As a user, I want my secrets kept out of the logs and my old settings restored after any error.
- As a maintainer, I want a test that limits broad handlers, so that their number cannot grow.
- As the developer of PYPOST-1757 or PYPOST-1758, I want to reuse the helper and that test.

## Definition of Done

1. Each failed save stage, rollback or journal recovery with an available diagnostic logs
   the error type and the last 20 locations at most (module, line and function) on one line.
   A missing location appears as `<no frames>`. Save results, rollback results and messages
   shown to users never include this trace.
2. The trace shows up to two causes. Explicit causes take precedence over implicit context.
   Suppressed context, repeated errors in a cycle and group members are excluded.
3. No message, argument, note, local value or source text appears in a trace, even for a
   cause. Tests verify this without converting the error to text. Every changed warning is
   tested for the failing function and absence of secret values.
4. Settings comparison, recovery and cleanup each handle their agreed failures and propagate
   unexpected errors. Tests cover both outcomes for each operation. The exact error lists
   are recorded in the [roadmap](00-roadmap.md).
5. Ten documented safeguards remain for rollback and save failures. Each logs a trace or
   propagates the error. Automated checks cap broad handlers at ten here and 204 overall.
   No broad handler is added. The transaction stays within 943 lines.
6. Existing diagnostics and secrecy tests pass unchanged. Quality checks pass without
   raising limits, the full suite has no new failures and developer guidance covers safe traces.

## Task Description

An MCP save combines library changes and settings. A failed save must restore the prior
state. A recovery journal records unfinished work so a later save can recover it.
Unreadable or damaged journals must remain available for investigation. Failed cleanup
must preserve the outcome of an already completed save or rollback. Existing error
categories and user messages remain unchanged.

The work covers the shared trace format and MCP persistence only. Supervisor, transport,
registry, presenter and dialog changes belong to PYPOST-1757 through PYPOST-1759.

## Q&A

- **Why exclude messages and source text?** Either may contain credentials.
- **Why retain broad safeguards?** An unexpected error could otherwise leave a save incomplete.
- See the [delivery plan](../PYPOST-1675/20-architecture.md) and
  [audit](../PYPOST-1616/60-tech-debt.md).
