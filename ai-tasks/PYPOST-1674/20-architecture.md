# PYPOST-1674 — Delivery plan for PYPOST-1652

## Research

The [requirements](10-requirements.md) cover 15 outcomes from audit TD-7. The current
`scripts/audit_baseline_metrics.py` counts physical lines. Two inputs have changed since
the audit. The worker now has 170 lines and the MCP server has 399. All six still need
extraction. The four named constructors still have 16–19 arguments. Direct construction
appears in three production files and 21 test files. Check factories and mocks as well.

## Implementation Plan

Create four Debt issues under PYPOST-1652, each with its own acceptance tests and an
independent Fibonacci estimate of at most 8 SP. Deliver B before A and D so their measurements
include changes to the presenter and import actions. C is independent. Split A by domain
if estimation exceeds 8 SP.

**Step 3 failing repro** — N/A — no behavioral change. This task changes Jira records
and planning documents only. Each child owns its own regression evidence.

### A — Restore at least 10% unused capacity in six capped modules

Extract cohesive helpers or collaborators. Preserve public imports, signatures, state and
side effects. No existing cap may increase. Each module must use at most 90% of its cap.
A shared numerical acceptance rule lets reviewers verify all six in one metrics pass.

| Module | Current | Cap | Maximum | Regression coverage |
| --- | ---: | ---: | ---: | --- |
| `collection_item_dispatch.py` | 83 | 83 | 74 | Rename and delete routing |
| `core/qt/worker.py` | 170 | 180 | 162 | Cancellation, signals and execution ID |
| `collections_presenter.py` | 535 | 535 | 481 | Selection, refresh and action wiring |
| `template_service.py` | 264 | 265 | 238 | Parsing, strict conversion and cache |
| `mcp_server_impl.py` | 399 | 407 | 366 | Validation, masking and execution ID |
| `websocket_registry.py` | 129 | 131 | 117 | Lookup, rename, delete and indexing |

### B — Group collection action dependencies

Use typed dependency or parameter dataclasses for `CollectionTreeActions` (19) and
`CollectionImportActions` (16). Reduce each constructor to at most seven parameters
excluding `self`. Update every caller and test, including `CollectionsPresenter`.
Verify tree events, import success and cancellation, optional services and parent ownership.
Keep the presenter's current limit intact and leave the final extraction target to A.

### C — Group MCP dialog and editor dependencies

Use typed dependency or parameter dataclasses for `McpServersDialog` (18) and
`_McpServerEditor` (16). Reduce each constructor to at most seven parameters excluding
`self`. Migrate all callers and tests, including the controls presenter and editor factories.
Verify add, edit, legacy conversion, save callbacks, defaults and Qt ownership. Coordinate
with TD-3 and PYPOST-1626. Keep unrelated lifecycle changes and dialog splitting out of C.

### D — Register five mid-size module limits

Measure the following files again when implementing D. Use the measured size plus about
10%, rounded up, and identify PYPOST-1652 and the child key in the `FILE_CAPS` comments.
Preserve existing limits. Verify complete registration and the resulting limits.

- `pypost/ui/widgets/library_manager_panel.py` (920 lines)
- `pypost/ui/mcp_persistence_transaction.py` (857)
- `pypost/ui/presenters/collection_import_actions.py` (779 before B)
- `pypost/core/encryption_migration.py` (752)
- `pypost/ui/widgets/request_editor.py` (734)

### Acceptance criteria shared by all four children

Require `make lint`, `make typecheck` and `make check-baseline-metrics` to pass.
Require no new failures in `make test`, no increase in mypy baseline totals or existing
caps, and explicit `@pytest.mark.timeout` and bounded waits for new or changed tests.

## Architecture

```text
PYPOST-1652 -> A, B, C, D -> sprint 2135 -> verified child inventory
CollectionsPresenter -> B (action dependencies) -> A (presenter extraction)
                                               -> D (import actions measurement)
MCP controls presenter -> C (servers dialog -> editor)
```

The two composition roots pass named groups of related services and callbacks. Keep
Qt parent ownership explicit. [Python dataclasses][dataclasses]
give each group a typed interface with inspectable defaults. Pairing constructors by caller
keeps a complete migration within one issue. A owns extraction and D owns cap registration.

The orchestrator records each returned key, sets its estimate in `customfield_10016`, adds the
keys to sprint 2135, then checks the result with JQL.

```jql
project = PYPOST AND parent = PYPOST-1652 AND Sprint = 2135 AND key != PYPOST-1674
```

Compare every returned key and estimate with the creation record. Resolve missing or
duplicate coverage before closure. Keep unrelated children untouched.

## Q&A

**Why does D follow B?** The import action constructor changes in B. Measuring afterward
keeps the new limit aligned with the resulting file size.

[dataclasses]: https://docs.python.org/3/library/dataclasses.html
