# Roadmap: PYPOST-1722

## Task Metadata

- **Implementation language**: Python (behaviour-preserving refactor of
  `pypost/ui/dialogs/mcp_servers_dialog.py`; PySide6; pytest offscreen characterization tests)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Artifact: `ai-tasks/PYPOST-1722/10-requirements.md`.
  - Business reason: epic PYPOST-1648 (audit PYPOST-1616 `F-P1-003`, P1) requires every
    function at `CC < 15`, `ND <= 3`; `_McpServerEditor.__init__` is hotspot row 4 (`DCF-4`).
    It builds the Add / Edit / legacy-conversion MCP server dialog in one 229-line body, so one
    section (library, proxy, built-in) cannot be changed without reading all of it.
  - Sources read: Jira PYPOST-1722 (description, 6 AC, 0 comments), PYPOST-1672
    `20-architecture.md` § DCF-4, `50-observability.md` § PYPOST-1722, `60-tech-debt.md` TD-8,
    `PYPOST-1648/decomposition-notes.md` (DCF-4), `doc/dev/function_complexity_gate.md`,
    `function-complexity-caps.toml:247`, the target (`:458`–`:686`), every method it calls,
    `BuiltinCollectionCopy`, `LibraryMcpSourcePicker`, `McpServerHeadersTable`, callers
    `_add` / `_edit`, the 13 covering test files.
  - Baseline `make complexity-report MODULE=pypost/ui/dialogs/mcp_servers_dialog.py` at
    `eb78876b`: `_McpServerEditor.__init__` 229 / 43 / 4 (equal to the registry seed and the
    audit). No other key of this module is in the registry.
  - Ordering (Jira AC-6): PYPOST-1717 (DCF-7, soft) is Done and merged (`024814c4`), so
    `make check-complexity` is available and the FR-12 fallback does not apply. PYPOST-1626
    (module split) and PYPOST-1652 (parameter objects) are To Do, so this child lands first;
    the module has no `FILE_CAPS` entry and no mypy-baseline entry. Overlaps recorded:
    PYPOST-1569 (`_conflicting_server_for_port`, untouched), PYPOST-1623 (MVP extraction),
    PYPOST-1655 (broad catch `:522`), PYPOST-1668 (free-text WARNING `:523`), PYPOST-1309
    (SOLID re-audit); none In Progress.
  - Name check for Step 2: all 14 PYPOST-1672 plan helper names are unused in the module and
    tests; `_build_ui` exists on `McpServersDialog` only.
  - Probe (scratch test run via `make test PYTEST_ARGS=…`, not committed): confirmed 21 rows in
    order, headers table first in the focus chain, one `list_entries` call, port suggestion log,
    WARNING on raising catalogue, one `begin_library_listing` with a picker, none without, and a
    synchronous worker raising `ValueError` out of `__init__`.
  - Coverage finding: 13 / 13 Jira files pass at `eb78876b`; 41 tests in 11 files run the real
    constructor, 2 files only replace it with a fake. Title, row / focus order, both log texts,
    catalogue failure, proxy-with-headers edit, `_initializing` window, library listing,
    provider call counts, connection set, and exception propagation are unpinned. New
    characterization tests (module `qapp`, offscreen, no `exec()`, recording stubs) are
    required before any production edit.
  - Review: FAIL (3 gaps: 21 rows from 19 `addRow` calls; `BuiltinCollectionCopy` own connection;
    library listing start path `:834` vs `:684`) → fixed by orchestrator → PASS
- [x] **STEP 2: High-Level Architecture Design**
  - Artifact: `ai-tasks/PYPOST-1722/20-architecture.md`.
  - Design: 17 private helpers of `_McpServerEditor` directly after `__init__`, each a
    contiguous HEAD slice called in HEAD order (`_init_state` .. `_apply_initial_state`;
    `_preselect_saved_server` / `_preselect_builtin_entry` and
    `_build_configure_variables_button` nested at their HEAD positions); every line `:479`-`:686`
    mapped once. Estimates: `__init__` 43 / 4 → ~1 / 0; helpers CC <= 7, ND <= 2.
  - Name check: 17 names unused in `pypost/`, `tests/`, `scripts/`, PySide6 stubs.
  - Registry plan: lower target, add 17 keys with `# Target: PYPOST-1722.` (measured in Step 4).
  - Step 3 plan: green `tests/test_mcp_server_editor_construction_characterization.py`
    (CH-1..CH-15, every Step 1 gap, class-level slot recorders, never `exec()`, timeout 60) and
    red `tests/test_mcp_server_editor_init_complexity.py` (target / cap, new qualnames
    registered within caps vs frozen 58-name baseline, co-location after `__init__`; no
    registry-exclusivity or unrelated-metric assertions).
  - Review: FAIL (1 gap: recorder wrapper must truncate signal args to slot arity) → fixed by
    orchestrator → PASS
- [x] **STEP 3: Failing Repro Test**
  - Artifact: `ai-tasks/PYPOST-1722/25-failing-repro.md` (commands, results, per-CH mutations).
  - Green: `tests/test_mcp_server_editor_construction_characterization.py` (CH-1..CH-15,
    32 items, timeout 60, offscreen `qapp`, class-level slot recorders with arity-truncating
    delegation); 32 / 32 passed in 5 runs at `eb78876b`. Jira file name kept (brief said
    `..._init_characterization.py`).
  - Red: `tests/test_mcp_server_editor_init_complexity.py` (5 items, timeout 30); 4 fail only on
    `__init__` 43 / 4, cap 43 / 4, no new helper; frozen 58-name baseline test passes.
  - `make lint` OK; `make verify-ai-tasks` OK; no `pypost/` or registry edit.
  - Review: FAIL (30/32 mutations killed; first-match `break` unpinned) → orchestrator added
    `test_ch7_builtin_edit_preselects_first_of_duplicate_paths` (green on base; kills the `break`
    mutation; module restored byte-identical) and fixed the 25-failing-repro.md note → PASS
- [x] **STEP 4: Development**
  - [x] Split `_McpServerEditor.__init__` (229 / 43 / 4 -> 43 / 1 / 0) into 17 contiguous-slice
    helpers placed after `__init__`; measured CC / ND equal the Step 2 estimates (max 7 / 2).
  - [x] Registry: target lowered `43 / 4 -> 1 / 0`; 17 helper keys at measured caps.
  - [x] Gates: characterization 33 passed, complexity test 5 passed, 16 covering files green,
    `check-complexity` 0 violations, `lint`, `typecheck` (baseline), `verify-ai-tasks` OK.
  - Artifact: `ai-tasks/PYPOST-1722/30-development.md`.
  - Review: PASS (whitespace-normalised diff identical apart from defs and calls; designed
    `collection_path` parameter equivalent; caps equal measured; gates green)
- [x] **STEP 5: Code Cleanup**
  - [x] One-line docstrings added to the 17 `_McpServerEditor` helpers; the stale
    `library_collection_path` comment in `_preselect_builtin_entry` was folded into its docstring.
    No behaviour, CC / ND, cap, or test change.
  - [x] Gates: targeted tests 2 / 2 files, `check-complexity` 0 violations, `lint`, `typecheck`
    (baseline), `verify-ai-tasks` OK.
  - Artifact: `ai-tasks/PYPOST-1722/40-code-cleanup.md`.
  - Review: FAIL (3 docstring inaccuracies, 1 timeout claim) → fixed by orchestrator → PASS
- [x] **STEP 6: Observability**
  - No change (NFR-1, NFR-5, scope excludes new logs / metrics). 20 `logger.*` calls before and
    after, texts identical; DEBUG `:501` → `:541` (`_build_identity_fields`), WARNING `:523` →
    `:567` (`_build_builtin_collection_combo`); picker INFO path unchanged; no metrics.
  - Pinned by CH-2, CH-4, CH-8..CH-11, CH-15; 6 / 6 test files passed; `lint`,
    `verify-ai-tasks` OK.
  - Artifact: `ai-tasks/PYPOST-1722/50-observability.md`.
  - Review: FAIL (1 gap: +95 shift applies only after `__init__`) → fixed by orchestrator →
    PASS
- [x] **STEP 7: Technical Debt Analysis**
  - Artifact: `ai-tasks/PYPOST-1722/60-tech-debt.md` (TD-1..TD-12, 0 BLOCKER).
  - 9 over-cap unregistered functions remain in the module (pre-existing, outside the six
    PYPOST-1648 targets); no open issue owns them: FU-1 (7 `_McpServerEditor` methods) and
    FU-2 (2 `McpServersDialog` description helpers) created as PYPOST-1734 (13 SP) and
    PYPOST-1733 (2 SP) by the orchestrator after review.
  - Owners verified by Jira reads: PYPOST-1652 (16 parameters), PYPOST-1626 (module length,
    frozen baseline), PYPOST-1668 (free-text WARNING), PYPOST-1731 (cap == measured).
  - Review: PASS (facts and owners verified against Jira AC; one optional wording fix applied)
- [x] **STEP 8: Dev Docs**
  - Artifact: `ai-tasks/PYPOST-1722/70-dev-docs.md`.
  - Updated `doc/dev/maintainability_audit.md` (PYPOST-1722 Done `1 / 0`, two open, PYPOST-1734 /
    PYPOST-1733 leftovers), `doc/dev/function_complexity_gate.md` (owner row Done; `73`
    entries), `doc/dev/mcp_port_validation.md:116` (DEBUG emitter `_build_identity_fields`).
  - Checked, unchanged: other `doc/dev` pages naming `_McpServerEditor` (class-level text).
  - Review: PASS (doc claims match code; 73 entries; sprint counts correct; pre-existing
    `Custom Headers:` label mismatch in mcp_server_headers_editor.md noted, out of scope)
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1722/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1722/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1722/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1722/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1722/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
