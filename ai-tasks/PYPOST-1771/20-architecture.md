# PYPOST-1771 — Bounded test waits

## Research

[Audit F-P3-02](../PYPOST-1615/30-audit-report.md) lists six modules using
skip conditions. All nine fixed Qt waits remain. The previous full runs
recorded a native crash during the tabs presenter error case. Its fixture
returns a live widget without teardown.

## Architecture

`Qt test → tests.helpers.qt_wait.wait_until → Qt events → named predicate`

- Wait for search status in two debounce cases and the settings save in one.
  Keep immediate assertions and final counts.
- In three presenter waits, two agent double-body waits and one presentation
  matrix wait, distinguish positive flush progress from absence of late writes.
  For the latter, observe a precise timer sentinel beyond the flush deadline
  before checking the final body. Immediate equality cannot prove stability.
- Replace event-loop sleep polling in discovery, attach, server registry,
  import, collection, echo server and websocket cases with bounded predicates. Keep
  deadlines and diagnostics. For process, socket and worker waits use
  appropriate non-Qt synchronization where event pumping could re-enter code.
  Inventory intentional simulated delays and timing-sensitive checks.
- Give presenter fixtures explicit teardown. Stop pending callbacks and
  dispose owned widgets while the application and Python references are live.

## Implementation plan

1. Reproduce the native failure with the entire
   `tests/test_tabs_presenter_response_display.py` module in order via
   `make test WORKERS=2` with a module filter. Retain the error log and late-flush assertions.
   If intermittent, add a deterministic lifecycle check for leaked widgets.
2. Apply teardown and migrate waits. Repeat the module, verify delayed success
   and timeout diagnostics in `tests/test_ui_wait.py`, then run affected suites
   and the full gates.
3. Document current skip triggers and enablement in `doc/dev/testing.md` for
   git process cancellation, collection decode, live Jira, lock verification,
   IPv6 wire and bind errno tests. Identify removed conditions if applicable.

## Q&A

**Why preserve timing windows?** Absence checks need a chance for the delayed
callback to run. The sentinel supplies that opportunity within a hard limit.
