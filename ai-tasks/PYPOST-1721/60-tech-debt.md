# PYPOST-1721: Technical Debt Analysis

## Scope and Method

[PYPOST-1721](https://pypost.atlassian.net/browse/PYPOST-1721) splits
`MCPServerRegistry.reconcile_references` (CC 40 / ND 4) into the target (3 / 2) and nine private
helpers (`_unresolved_reference` .. `_fail_unresolved_reference`, `:743`-`:895`, all `CC <= 8`,
`ND <= 1`). Changed: `pypost/core/mcp_server_registry.py` (1,714 -> 1,721 lines), the
PYPOST-1721 keys in `function-complexity-caps.toml` (target lowered, 9 keys added). New:
`tests/test_mcp_registry_reconcile_characterization.py` (CH-1..CH-11, 71 items) and
`tests/test_mcp_registry_reconcile_complexity.py`.

Evidence was collected read-only on 2026-12-12 at detached HEAD `117eeeb5` plus the working tree:

- Artifacts `10-requirements.md` .. `50-observability.md` (FR-7 / FR-10, risks, Step 3
  "not pinned" list, Step 4 review note, Step 6 line cites).
- `make complexity-report MODULE=pypost/core/mcp_server_registry.py` (after the change).
- `scripts/audit_baseline_metrics.py`: no `FILE_CAPS` entry for the module.
- Jira reads only: open-issue JQL for `mcp_server_registry` / `refresh_collection` /
  `_reconfigure_process` / `_validate_replacement_references` / `complexity` / `F-P1-003` /
  `parent = PYPOST-1648`; descriptions of PYPOST-1648 (6 named functions only) and PYPOST-1626
  (module split, `FILE_CAPS`, mypy; no CC criterion). No open issue owns the four over-cap
  methods below (TD-3).

## Shortcuts Taken

- **Double `get_connection` per library row kept** (TD-1). FR-7 preserves call order and
  count: `_library_connection_resolves` (`:880`) checks the record, then the unchanged
  `_ordinary_library_collection_resolves` fetches it again (`:1209`). CH-6 pins both calls.
- **`getattr` duck-typing moved verbatim** (TD-2). The PYPOST-1622 `getattr(self.library_service,
  "get_connection", None)` now sits at `:877`; the same idiom remains at `:1206` and `:1386`.
- **Live iteration kept** (TD-6). The loop still walks `self._configurations.items()` without a
  snapshot (FR-10); a `status_changed` slot that adds or removes a key raises `RuntimeError`.

## Code Quality Issues

- **Four over-cap methods remain in the module, unregistered** (TD-3). After this change
  `make complexity-report` lists: `stop` (`:301`, 81 LOC, CC 21 / ND 3), `refresh_collection`
  (`:582`, 137 / 18 / 4), `_validate_replacement_references` (`:1372`, 33 / 13 / 4),
  `_reconfigure_process` (`:1424`, 71 / 20 / 4). They are outside PYPOST-1648's six targets
  and not keys in the registry, so `make check-complexity` does not watch them.
- **Module length 1,714 -> 1,721** (TD-7); no `FILE_CAPS` entry. The nine helpers form one
  contiguous block after the target, ready to move with it in the PYPOST-1626 split.
- `_missing_reference` (`:1237`, CC 6 / ND 1) is untouched, unregistered, and under the cap; no
  debt.

## Missing Tests

- **Timeout markers:** both new files set `pytestmark = pytest.mark.timeout(30)`; stubs, no
  ports, threads, or `qapp`. No `do-testing` blocker.
- **Raising `status_changed` slot not pinned** (TD-5). PySide6 does not pass slot exceptions
  back to `emit()`, so no test can observe them through the registry; unchanged by this refactor
  (Step 2 Q&A, Step 3 "not pinned").
- **Caps equal measured is not asserted** (TD-8). The complexity test and
  `make check-complexity` check measured `<=` cap; equality was verified by hand in Step 4.

## Performance Concerns

- None new. One extra method call per row and per kind; the second `get_connection` (TD-1) and
  one `list_entries()` per bundled row are pre-existing.

## Technical Debt Items

Blocker means one of PYPOST-1721's own Jira acceptance criteria is broken. Deferred work owned
by another issue, or outside the task scope, is never a blocker for this task.

| ID | Item | Severity | Blocker for PYPOST-1721 | Owner / Jira |
| -- | ---- | -------- | ----------------------- | ------------ |
| TD-1 | Two `get_connection` calls per ordinary library row (`:880`, `:1209`), kept per FR-7 | Low | NON-BLOCKER | None needed (accepted; FR-7 / CH-6); note for [PYPOST-1622](https://pypost.atlassian.net/browse/PYPOST-1622) |
| TD-2 | `getattr(self.library_service, "get_connection", None)` at `:877` (also `:1206`, `:1386`) | Medium | NON-BLOCKER (line recorded) | [PYPOST-1622](https://pypost.atlassian.net/browse/PYPOST-1622) (High, To Do) |
| TD-3 | `stop` 21 / 3, `refresh_collection` 18 / 4, `_reconfigure_process` 20 / 4, `_validate_replacement_references` 13 / 4: over cap, unregistered | Medium | NON-BLOCKER (outside the six PYPOST-1648 targets) | [PYPOST-1732](https://pypost.atlassian.net/browse/PYPOST-1732) (FU-1, Medium, 8 SP) |
| TD-4 | `reconcile_references` holds no lock; `stop` and `_set_status` emits run inline | Medium | NON-BLOCKER (unchanged) | None needed (no lock held; outside PYPOST-1647 scope) |
| TD-5 | Raising `status_changed` slot untested (PySide6 swallows slot exceptions) | Low | NON-BLOCKER | None needed (accepted; untestable under Qt); note for [PYPOST-1621](https://pypost.atlassian.net/browse/PYPOST-1621) |
| TD-6 | Live iteration over `_configurations` (slot key add / remove raises `RuntimeError`) | Low | NON-BLOCKER (FR-10) | None needed (accepted; FR-10, CH-11 pins `RuntimeError`) |
| TD-7 | Module 1,721 lines, no `FILE_CAPS` entry | Low | NON-BLOCKER | [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626) (Medium, To Do) |
| TD-8 | Complexity test and gate check measured `<=` cap, not cap `==` measured | Low | NON-BLOCKER | [PYPOST-1731](https://pypost.atlassian.net/browse/PYPOST-1731) (Low, To Do) |
| TD-9 | ~330 edited lines in one Step 4 iteration (guideline: 100) | Low | NON-BLOCKER | None needed (accepted; process note) |
| TD-10 | Stale line cites in `ai-tasks/PYPOST-1672/50-observability.md` (`:764`, `:801`, ...) | Low | NON-BLOCKER | None needed (historical planning artifact) |
| TD-11 | Frozen 72-name baseline and fixed module path in `tests/test_mcp_registry_reconcile_complexity.py` (`:37`-`:68`, check `:123`-`:140`): any new unregistered function in the module, or the module split, breaks it | Low | NON-BLOCKER | [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626) (update `MODULE` / baseline when splitting); later editors of the module (PYPOST-1622 / 1647 / 1682 / FU-1) extend the baseline |

**Blocker verdict: 0 BLOCKER items.** AC: target 3 / 2 and every helper `CC <= 8`, `ND <= 1`,
caps equal measured (`make check-complexity` 56 entries, 0 violations); 71 characterization
items green before and after, 8 caller files green; no public signature, log text, or metric
change; lint, typecheck (baseline), verify-ai-tasks OK; PYPOST-1717 ordering met.

New Jira issues: **1** (FU-1 → [PYPOST-1732](https://pypost.atlassian.net/browse/PYPOST-1732),
created by the orchestrator after review).

### TD-1: Double `get_connection`

- **Description:** Behaviour-preserving (FR-7, CH-6). Fetching the record once and passing it to
  the collection resolver would change the call count a test pins.
- **Owner:** none needed (accepted). Note for
  [PYPOST-1622](https://pypost.atlassian.net/browse/PYPOST-1622): its criteria cover the protocol
  and removing the `getattr` (TD-2), not fetching once; if it chooses to fetch once, update CH-6
  in the same change.

### TD-2: `getattr` on `library_service`

- **Owner:** [PYPOST-1622](https://pypost.atlassian.net/browse/PYPOST-1622); use lines `:877`
  (`_library_connection_resolves`), `:1206`, `:1386` (the Jira text cites the pre-change line).

### TD-3: Remaining over-cap methods in `mcp_server_registry.py`

- **Description:** The audit counted 77 functions at `CC >= 15`; PYPOST-1648 owns six, and
  PYPOST-1728 set the precedent of one follow-up per leftover. PYPOST-1626 splits the module
  but has no CC / ND criterion; PYPOST-1682 rewrites the stop path but has no CC criterion.
- **Owner:** [PYPOST-1732](https://pypost.atlassian.net/browse/PYPOST-1732) (FU-1, below).

### TD-4 / TD-6: Locking and live iteration (accepted)

- **Description:** `stop` and two `_set_status` emits run per failed row inside the loop. A
  snapshot of `_configurations` before acting removes the `RuntimeError` risk but changes FR-10
  behaviour, so it belongs to the lock-discipline change.
- **Owner:** none needed. PYPOST-1647 covers `_complete_` / `_rollback_reconfiguration` and the
  process reconfigure path under `_reconfiguration_lock`; `reconcile_references` holds no lock and
  a `_configurations` snapshot is not in its criteria. Live iteration is accepted (FR-10; CH-11
  pins the `RuntimeError`); the loop is now in a 22-line target if a later change wants it.

### TD-5: Raising slot

- **Owner:** none needed (accepted; untestable under Qt). Note for
  [PYPOST-1621](https://pypost.atlassian.net/browse/PYPOST-1621): if the registry moves off Qt
  signals, a raising callback would propagate and becomes testable.

### TD-7: Module length (PYPOST-1626)

- **Owner:** [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626). Seed any new
  `FILE_CAPS` entry at 1,721 or below; move the `:720`-`:895` block as one unit.

### TD-9 / TD-10: Accepted

- TD-9: mitigated by 71 characterization items and 22 / 22 killed mutations (Step 3).
- TD-10: planning artifact of a closed step; line cites are not maintained. Current lines are in
  `50-observability.md` of this task.

## Follow-up Tasks

### FU-1 (Debt, Medium) — PYPOST-1732

- **Title:** Lower `MCPServerRegistry.stop`, `refresh_collection`, `_reconfigure_process` and
  `_validate_replacement_references` to CC < 15 / ND <= 3 and register them.
- **Description:** After PYPOST-1721 (`make complexity-report
  MODULE=pypost/core/mcp_server_registry.py`) four methods remain over the PYPOST-1648 cap and
  are not in `function-complexity-caps.toml`: `stop` (`:301`, 81 LOC, CC 21 / ND 3),
  `refresh_collection` (`:582`, 137 / 18 / 4), `_reconfigure_process` (`:1424`, 71 / 20 / 4),
  `_validate_replacement_references` (`:1372`, 33 / 13 / 4). Same method as the PYPOST-1648
  children: characterization tests first, then behaviour-preserving extraction. Coordinate with
  PYPOST-1626 (module split), PYPOST-1682 (stop / restart path), PYPOST-1647 (locks) and
  PYPOST-1622 (`getattr` at `:1386`). Source: `ai-tasks/PYPOST-1721/60-tech-debt.md` TD-3.
- **Acceptance criteria:**
  - Each of the 4 methods and every helper extracted from it has `CC < 15` and `ND <= 3`,
    registered at measured values with `# Target:` comments and an owner row in
    `doc/dev/function_complexity_gate.md`; `make check-complexity` exits 0.
  - Characterization tests with `pytest.mark.timeout` pin each method before the edit and pass
    unchanged after it.
  - No public signature, log event text, or metric changes; `make lint`, `make typecheck`, and
    `make check-baseline-metrics` exit 0; `make test` has no new failures.

### Existing owners, no action here

- PYPOST-1732 (TD-3, new), PYPOST-1622 (TD-2), PYPOST-1626 (TD-7, TD-11), PYPOST-1731 (TD-8).
- Accepted, no issue: TD-1 (note for PYPOST-1622), TD-4, TD-5 (note for PYPOST-1621), TD-6,
  TD-9, TD-10.
- Pre-existing test failures: none found in this run (Step 4 targeted suites all green).
