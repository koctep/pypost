# PYPOST-1718: Technical Debt Analysis

## Scope and Method

[PYPOST-1718](https://pypost.atlassian.net/browse/PYPOST-1718) splits
`LibraryVariableResolver.resolve` (CC 79 / ND 5) into `_CollectionScope`, `_LayerAccumulator`,
and module helpers. Changed: `pypost/core/variable_resolver.py`, the PYPOST-1718 keys in
`function-complexity-caps.toml`. New: `tests/test_variable_resolver_characterization.py` (38
items) and `tests/test_variable_resolver_complexity.py` (3 items).

Evidence was collected read-only on 2026-12-11 at detached HEAD `024814c4` plus the working tree:

- Artifacts `10-requirements.md` .. `50-observability.md` (out-of-scope list, architecture
  risks, Step 4 deviations, Step 6 correction).
- The working-tree diff of both changed files and the two new test files.
- Jira reads only: JQL probes for `resolve_detailed_variables`, `run_parallel_tests`, and test
  counts; PYPOST-1648 (epic AC) and PYPOST-1636 (status, comments). No open issue covers
  `resolve_detailed_variables` or per-item counts in the `make test` summary.

## Shortcuts Taken

- **`resolve_detailed_variables` is left at CC 15 / ND 3** (TD-1). The epic limit is `CC < 15`,
  so it misses by one. It is not one of the 6 epic targets and is not registered, so
  `make check-complexity` does not check it. `test_variable_resolver_complexity.py` excludes it
  by name (`OUT_OF_SCOPE`).
- **`has_collection` is evaluated once** in `_build_scope` instead of per filter call (TD-3).
  NFR-1 asks for the same collaborator calls "in the same order and count"; `bool(collection)`
  now runs once. The architecture accepted this: `Collection` and the test doubles have no
  side-effecting `__bool__`.

## Code Quality Issues

- **Frozen dataclass with mutable `set` fields** (TD-2). `_CollectionScope` is
  `frozen=True`, but `var_names`, `prefixes`, and `other_prefixes` are plain `set`s, and
  `_partition_manifest_stems` fills `prefixes` in place before the scope is built. Nothing
  mutates them afterwards. Accepted in `20-architecture.md` (risk table).
- **Module length 386 -> 466 lines** (TD-4). The split adds signatures, docstrings, and two
  dataclasses. `variable_resolver.py` has no `FILE_CAPS` entry in
  `scripts/audit_baseline_metrics.py`, and `make check-baseline-metrics` exits 0.
- The new registry lines stay within 100 columns; no long-header exemption is needed here.

## Missing Tests

- **Timeout markers:** both new files set `pytestmark = pytest.mark.timeout(30)`. No
  `do-testing` blocker.
- No test pins the number of `bool(collection)` calls (TD-3); none is needed while the models
  have no custom `__bool__`.
- The characterization suite pins current behaviour, including any latent bug. Fixes stay
  separate issues (`10-requirements.md` § Out of Scope).

## Performance Concerns

- None. One scope and one accumulator per `resolve` call; `has_collection` is now computed
  once, which removes repeated truth tests.

## Technical Debt Items

Blocker means one of PYPOST-1718's own Jira acceptance criteria is broken. Deferred work owned
by another issue, or outside the task scope, is never a blocker for this task.

| ID | Item | Severity | Blocker for PYPOST-1718 | Owner / Jira |
| -- | ---- | -------- | ----------------------- | ------------ |
| TD-1 | `resolve_detailed_variables` CC 15 / ND 3, unregistered, excluded by name in the complexity test | Low | NON-BLOCKER (out of scope) | [PYPOST-1728](https://pypost.atlassian.net/browse/PYPOST-1728) (Low, 3 SP) |
| TD-2 | `_CollectionScope` frozen but holds mutable `set` fields; `prefixes` filled in place before freeze | Low | NON-BLOCKER | None needed (accepted in architecture) |
| TD-3 | `has_collection` evaluated once (NFR-1 "same count" read literally) | Low | NON-BLOCKER | None needed (accepted in architecture) |
| TD-4 | `variable_resolver.py` grew 386 -> 466 lines; no `FILE_CAPS` entry | Low | NON-BLOCKER | None needed (accepted) |
| TD-5 | Stale PYPOST-1672 `50-observability.md` claim that `test_library_manifest_and_overlay_repro.py` pins `variable_resolution_missing_required` | Low | NON-BLOCKER | None needed (corrected in `50-observability.md`; CH-14 pins the site) |
| TD-6 | `make test` summary counts files only, not test items; item counts here come from collection | Low | NON-BLOCKER | [PYPOST-1729](https://pypost.atlassian.net/browse/PYPOST-1729) (Low, 3 SP) |
| TD-7 | Native Qt crashes (SIGSEGV / SIGBUS) in the parallel full suite, load- and order-dependent | High | NON-BLOCKER — pre-existing | [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) |

**Blocker verdict: 0 BLOCKER items.** AC-1 holds: `resolve` 4 / 1, every extracted helper within
`CC < 15` / `ND <= 3`, no `resolve.<locals>` left, registry lowered (`make check-complexity` 0
violations). AC-2 holds: 38 characterization items and 13 / 13 resolver files pass. Gate ACs
(`lint`, `typecheck`, `check-baseline-metrics`, `verify-ai-tasks`) exit 0 per Steps 4-5.

New Jira issues proposed: **2** (TD-1, TD-6). This step created none.

### TD-1: `resolve_detailed_variables` at the CC limit

- **Description:** Measured CC 15 / ND 3 at `024814c4` and unchanged. Epic PYPOST-1648 names 6
  functions only, so no child owns it. It has no registry key, so the gate never sees it, and
  `tests/test_variable_resolver_complexity.py:32` excludes it via `OUT_OF_SCOPE`.
- **Impact:** Low. The module is not fully within the epic limit; a later edit can raise its
  CC without any gate failing.
- **Owner:** [PYPOST-1728](https://pypost.atlassian.net/browse/PYPOST-1728) (created in Phase D; JQL
  found no prior owner).
- **Proposed Debt:** "Lower resolve_detailed_variables below CC 15 and register it in
  function-complexity-caps.toml; drop the OUT_OF_SCOPE exclusion" — priority **Low**.

### TD-2: Mutable sets in a frozen scope

- **Description:** `frozen=True` freezes attribute bindings only. Switching the fields to
  `frozenset` would make the scope immutable at a small construction cost.
- **Owner:** none needed; accepted in `20-architecture.md`. Optional cleanup at the next edit.

### TD-3: `has_collection` evaluated once

- **Description:** The closure tested `if not collection` on every call; the method reads
  `self.has_collection`. Results are equal for every real and mock collection (CH-7 / CH-9
  cover both paths). A future `Collection.__bool__` with side effects would break the
  equivalence.
- **Owner:** none needed; accepted in `20-architecture.md` (risk table).

### TD-4: Module length

- **Description:** +80 lines from helper signatures and docstrings, the price of the split.
- **Owner:** none needed. If the module later gets a `FILE_CAPS` entry, seed it at 466 or below.

### TD-5: Stale PYPOST-1672 observability note

- **Description:** `ai-tasks/PYPOST-1672/50-observability.md` is a historical artifact and was
  not edited. The correction is recorded in `ai-tasks/PYPOST-1718/50-observability.md`.
- **Owner:** none needed.

### TD-6: `make test` reports file counts only

- **Description:** `scripts/run_parallel_tests.py` `RunSummary` holds `total_files`,
  `passed_files`, `failed_files`, `skipped_files`. Step 3-5 item counts (38, 3) came from
  collection, not from the run summary. A silently skipped or deselected item inside a passing
  file is not visible.
- **Owner:** [PYPOST-1729](https://pypost.atlassian.net/browse/PYPOST-1729) (created in Phase D).
  PYPOST-1326 (live logging cost) and PYPOST-1586
  (`PYTHONFAULTHANDLER`) touch the runner but not its counts.
- **Proposed Debt:** "run_parallel_tests: report passed / failed / skipped test item counts per
  file and in the run summary" — priority **Low**.

### TD-7: Native crashes in the full suite

- **Description:** PYPOST-1636 comments (2026-12-10, 2026-12-11) record teardown SIGSEGV and
  SIGBUS in GUI files under the parallel full suite; they pass alone. This task changes no Qt
  code. The orchestrator's `make check` at commit may hit them.
- **Owner:** [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) (To Do, Highest).
  NON-BLOCKER — pre-existing.

## Follow-up Tasks

- Create (orchestrator): Debt, Low — "Lower resolve_detailed_variables below CC 15 and register
  it in function-complexity-caps.toml; drop the OUT_OF_SCOPE exclusion" (TD-1).
- Create (orchestrator): Debt, Low — "run_parallel_tests: report passed / failed / skipped test
  item counts per file and in the run summary" (TD-6).
- Existing owner, no action here: PYPOST-1636 (TD-7).
- Accepted, no issue: TD-2, TD-3, TD-4, TD-5.
