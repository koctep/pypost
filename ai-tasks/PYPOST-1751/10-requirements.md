# PYPOST-1751 — Register five mid-size module limits

## Goals

Five mid-size modules can grow today without anyone noticing, because no size limit
covers them. Give each one a limit so that further growth fails the size check and
becomes a deliberate decision. Parent: PYPOST-1652.

## User Stories

- As a maintainer, I see the size check fail when one of these modules outgrows its limit.
- As a contributor, I have about 10% of room for routine fixes before a limit applies.
- As a reviewer, I can trace each new limit to the issues that introduced it.

## Task Description

The implementation language is Python. A module limit is the maximum number of physical
lines allowed in one file. Each new limit is the measured size plus 10%, rounded up to a
whole line. Measure again when implementing: if a size differs from the table, the rule
decides the limit.

| Module | Lines | Limit |
| --- | ---: | ---: |
| `pypost/ui/widgets/library_manager_panel.py` | 920 | 1012 |
| `pypost/ui/mcp_persistence_transaction.py` | 857 | 943 |
| `pypost/ui/presenters/collection_import_actions.py` | 794 | 874 |
| `pypost/core/encryption_migration.py` | 752 | 828 |
| `pypost/ui/widgets/request_editor.py` | 734 | 808 |

Out of scope:

- changes to the five modules themselves;
- changes to existing limits;
- limits for other modules that have none.

## Definition of Done

- All five modules are registered in `FILE_CAPS`, each with the limit the rule gives for
  its size at implementation time.
- The comment beside each new limit names PYPOST-1652 and PYPOST-1751.
- Every existing limit keeps its value, and the five modules are unchanged.
- An automated test fails if any of the five limits is missing or differs from the
  expected value.
- The published size baseline and the developer documentation include the new limits.
- `make lint`, `make typecheck` and `make check-baseline-metrics` pass.
- `make test` shows no new failures, and mypy baseline totals do not increase.
- New or changed tests have an explicit `@pytest.mark.timeout` and bounded waits.

## Q&A

**Why is `collection_import_actions.py` larger than in the plan?** The
[audit plan](../PYPOST-1674/20-architecture.md), section D, recorded 779 lines before the
import dependencies were grouped. It asks for a new measurement afterward, which gives 794.

**Why not reduce the modules now?** This issue only stops unnoticed growth. Splitting a
module is separate work.
