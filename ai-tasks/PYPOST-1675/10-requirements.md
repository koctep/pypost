# PYPOST-1675 — Plan the work for PYPOST-1655

## Goals

Unexpected failures in the MCP and library features can be hidden by broad error handling, so
users see a wrong state and maintainers have no evidence. Library dialogs also present messages
outside the shared dialog helpers. The [maintainability audit](../PYPOST-1616/60-tech-debt.md)
groups both risks under TD-10 (`F-P2-004`). This task turns epic [PYPOST-1655][epic] into child
issues that can be estimated, tested and delivered separately in sprint 2136.

## User Stories

- As a developer, I can pick a child issue and know its handlers, limits and tests.
- As a reviewer, I can trace every epic criterion to one responsible child.
- As a sprint lead, I can confirm that every child belongs to the epic and the active sprint.

## Definition of Done

- Every handler in the table below, the two listed `websocket_transport.py` sites and the 24
  dialog calls have exactly one owning child.
- Each child is a Debt or Story issue with parent PYPOST-1655, its own acceptance criteria and a
  positive Fibonacci estimate of at most 8 points; 5 or less is preferred.
- All children are in active sprint 2136, and the Jira checks below pass before closure.
- The created keys, scopes and estimates are recorded in this task's artifacts.

## Task Description

**Language and boundaries.** This task produces English Markdown and Jira records. The children
own the Python changes and tests. The split into concrete children is decided in Step 2.

**Counting rule.** Measured at commit `be6797f4`. A handler is an `except Exception` clause in
a tracked Python file under `pypost/`, counted from the syntax tree. `BaseException` (5 more),
`tests/` and `scripts/` are excluded. A plain search of `pypost/` gives the same 205. A dialog call
is an invocation of a `QMessageBox` method; imports and button constants are excluded. "Log"
includes logging through a helper that the handler calls.

| Module | Handlers | Traceback or re-raise | Log, no traceback | No log |
| --- | ---: | ---: | ---: | ---: |
| `core/mcp_process_supervisor.py` | 20 | 11 | 3 | 6 |
| `ui/presenters/library_presenter.py` | 17 | 13 | 2 | 2 |
| `ui/mcp_persistence_transaction.py` | 13 | 0 | 12 | 1 |
| `core/mcp_server_registry.py` | 12 | 5 | 3 | 4 |
| **Four modules** | **62** | **29** | **20** | **13** |

**Differences from the epic**

- **Codebase limit:** the count is 205, not 204. The extra handler is in
  `core/mcp_instance_operations.py` (PYPOST-1647) and logs a traceback. The limit of 204 is
  therefore exceeded today, and the epic needs a net reduction of at least one. Narrowing the
  listed silent sites alone would bring the count to 195.
- **Silent sites:** 10 remain, not 11. The supervisor has 6 instead of 7, at lines 131, 404, 615,
  629, 749 and 1534, because two kill guards were merged. The presenter sites are still at 531
  and 1465. The `websocket_transport.py` sites moved from 124 and 131 to 263 and 275.
- **Unlisted sites without a log:** `mcp_persistence_transaction.py:339` and
  `mcp_server_registry.py:1270`, `1281`, `1526` and `1594`. The epic's silent list omits them, but
  its four-module criterion covers them. `mcp_server_registry.py:1621` logs only the failed state,
  not the error, so it counts as "Log, no traceback". `websocket_transport.py:164` also falls
  back silently and is outside both criteria; Step 2 decides whether a child takes it.
- **Dialogs:** unchanged at 24 direct calls in `library_dialogs.py`. A search for
  `QMessageBox` finds 31 lines: 24 calls, 6 with button constants and the import.

**Constraints to resolve in Step 2**

- **Tracebacks and secrets.** The epic requires that each remaining boundary "logs with a
  traceback or re-raises", and a traceback can contain the error message. These handlers do
  neither and log only error types or categories: the 12 logging handlers in the persistence
  module, `library_presenter.py:496`, `mcp_process_supervisor.py:818` and
  `mcp_server_registry.py:698`. The 13 presenter handlers that re-raise already comply. The
  affected children must state how both needs are met.
- **Overlap with TD-9.** `mcp_process_supervisor.py:1412` and `1510` and
  `mcp_server_registry.py:698` belong to new children, like all other handlers. [PYPOST-1654][td9]
  is open, is not in sprint 2136 and also asks for tracebacks there. Step 2 decides only how the
  two are coordinated, so that the work is not done twice.

**Each child issue must contain**

- The business reason, the files and handlers it owns, and a link to TD-10.
- The epic criteria it satisfies. Remaining broad handlers must be last-resort boundaries,
  documented as [maintainability_audit.md](../../doc/dev/maintainability_audit.md) requires, that
  log with a traceback or re-raise. Listed silent sites catch explicit types.
- For each narrowed catch, a test that the expected type is still handled and a test that an
  unexpected type is no longer swallowed. New tests have explicit timeouts.
- For the dialog work, 0 direct calls in `library_dialogs.py`, use of the shared dialog helpers,
  and unchanged user-visible texts, buttons and defaults. PYPOST-1654 also makes the four broad
  handlers in this file log a traceback before their dialog, so the child must coordinate with it.
- Passing `make lint`, `make typecheck` and `make check-baseline-metrics`, with no raised limits.
  `mcp_persistence_transaction.py` has 857 lines against a limit of 943; a change in its length
  also needs `make baseline-metrics`.
- The effect on the codebase count. No child may increase it, and the last one confirms at most 204.
- Order and dependencies where children share files, including PYPOST-1623 (`library_dialogs.py`),
  PYPOST-1626 (file splits) and PYPOST-1654 (tracebacks and dialog logging).

**Verification in Jira**

- `parent = PYPOST-1655 AND sprint = 2136` returns every created key. PYPOST-1675 is not counted
  as coverage if it appears there.
- `parent = PYPOST-1655 AND (sprint is EMPTY OR sprint != 2136)` returns no created key.
- Every created key has story points (`customfield_10016`) above 0 and at most 8.

**Out of scope.** Python changes, `QMessageBox` use in other files, the file splits in PYPOST-1626,
TD-9 logging work on handlers that no child owns, and handlers outside the four modules and the
two listed websocket sites. Step 2 decides only whether to add `websocket_transport.py:164`.

## Q&A

**Why measure again?** The audit describes an earlier revision. Line numbers and two totals have
changed, and children must not start from stale targets.

**When can this issue close?** When the verified children cover the whole epic. Their
implementation is separate sprint work.

[epic]: https://pypost.atlassian.net/browse/PYPOST-1655
[td9]: https://pypost.atlassian.net/browse/PYPOST-1654
