# PYPOST-1674 — Plan the work for PYPOST-1652

## Goals

Maintainers need room to change crowded modules without weakening size limits. They also
need smaller groups of dependencies to review when changing the collection and MCP interfaces.
The [maintainability audit](../PYPOST-1616/60-tech-debt.md) groups both risks under TD-7.
This task makes each outcome independently estimable, testable and visible in sprint 2135.

## User Stories

- As a developer, I can select a child issue and identify its scope, dependencies and tests.
- As a reviewer, I can trace every epic criterion to a responsible issue and spot overlaps.
- As a sprint lead, I can confirm that every new issue belongs to the epic and active sprint.

## Definition of Done

- Cover all six existing limits, five new limits and four constructors below. Give each
  outcome one owner and document dependencies where work touches the same files.
- Create focused PYPOST Debt or Story issues under [PYPOST-1652][epic]. Each has explicit
  acceptance criteria and a positive Fibonacci estimate of at most 8 SP. Prefer 5 SP or less
  where the work can be verified independently.
- Add every new child to active sprint 2135, FILE_CAPS & Param Objects. Before closing
  PYPOST-1674, verify through JQL that the complete list of created keys has the expected
  parent and sprint. Record each key, scope and estimate and resolve any discrepancies.

## Task Description

**Language and boundaries.** This task produces English Markdown and Jira records.
The children own Python changes, tests and verification. PYPOST-1674 is already a child
of the epic and does not count toward implementation coverage. Avoid duplicating the
large-module work in PYPOST-1626 or the editor work shared with audit item TD-3.

**Required outcomes for the children**

- Restore at least 10% unused capacity through extraction alone for
  `collection_item_dispatch.py`, `core/qt/worker.py`, `collections_presenter.py`,
  `template_service.py`, `mcp_server_impl.py` and `websocket_registry.py`.
  Preserve every existing limit.
- Register limits about 10% above the current measured sizes of `library_manager_panel.py`,
  `mcp_persistence_transaction.py`, `collection_import_actions.py`, `encryption_migration.py`
  and `request_editor.py`. Each limit must identify its Jira source.
- Reduce each constructor to at most seven parameters excluding `self` for
  `CollectionTreeActions`, `McpServersDialog`, `CollectionImportActions` and
  `_McpServerEditor`. Preserve the epic's dependency grouping requirement and cover all
  callers and tests.
- Preserve behavior. Require successful lint, type and baseline metrics checks, no increase
  in known type errors and no new test failures. New or modified tests need explicit
  timeouts and bounded waits.

## Q&A

**Why measure again?** The audit captured an earlier revision. Current measurements determine
the necessary work and prevent stale limits from becoming acceptance targets.

**When can the planning issue close?** Once the verified children cover the entire epic.
Their implementation and acceptance remain separate sprint work.

[epic]: https://pypost.atlassian.net/browse/PYPOST-1652
