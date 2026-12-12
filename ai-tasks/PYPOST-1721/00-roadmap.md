# Roadmap: PYPOST-1721

## Task Metadata

- **Implementation language**: Python (behaviour-preserving refactor of
  `pypost/core/mcp_server_registry.py`; pytest characterization tests)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Artifact: `ai-tasks/PYPOST-1721/10-requirements.md`.
  - Business reason: epic PYPOST-1648 (audit PYPOST-1616 `F-P1-003`, P1) requires every
    function at `CC < 15`, `ND <= 3`; `MCPServerRegistry.reconcile_references` is hotspot
    row 5 (`DCF-5`). It decides which MCP endpoints keep running after collections,
    environments, libraries, or built-in collections are deleted, and its 169-line,
    four-kind loop is hard to change safely.
  - Sources read: Jira PYPOST-1721 (description, 6 AC, 0 comments), PYPOST-1672
    `20-architecture.md` § DCF-5, `50-observability.md` § PYPOST-1721,
    `PYPOST-1648/decomposition-notes.md` (DCF-5), `doc/dev/function_complexity_gate.md`,
    `function-complexity-caps.toml`, `McpServerConfiguration` validator, `stop`,
    `_set_status`, `_ordinary_library_collection_resolves`, `_missing_reference`, the
    `McpControlsPresenter` callers, the 7 covering test files.
  - Baseline `make complexity-report MODULE=pypost/core/mcp_server_registry.py` at
    `117eeeb5`: `reconcile_references` 169 / 40 / 4 (equal to the registry seed and the
    audit); `_ordinary_library_collection_resolves` 48 / 13 / 1; `_missing_reference`
    13 / 6 / 1. No other key of this module is in the registry.
  - Ordering (Jira AC-6): PYPOST-1717 (DCF-7, soft) is Done and merged (`024814c4`), so
    `make check-complexity` is available and the FR-10 fallback does not apply.
    PYPOST-1626 (module split) is To Do, so this child lands first; the module has no
    `FILE_CAPS` entry and no mypy-baseline entry. Overlaps recorded: PYPOST-1647 (lock
    discipline; the method holds no lock), PYPOST-1622 (`getattr` on `library_service` at
    `:823`), PYPOST-1621 (signals; does not touch the method).
  - Name clash for Step 2: a private `MCPServerRegistry._missing_reference` already exists
    (`:1230`, 4 callers, different texts), so the PYPOST-1672 helper name `_missing_reference`
    for the kind dispatch cannot be reused as is.
  - Coverage finding: 12 test functions reach the method, mostly through running servers;
    proxy failure, the lookup paths for proxy / bundled / library, bundled invalid
    collection, library-service absent / not callable / `None` connection, library
    environment failure, workspace environment failure, collaborator call order and count,
    the bundled DEBUG log, the `stopped` → `failed` signal pair, and exception propagation
    are unpinned. New characterization tests (thread mode, no server started, stub
    collaborators) are required before any production edit.
  - Review: FAIL (5 gaps: test count 12; test line :361; `_set_status` metrics invariant;
    dict mutation wording; getattr :823) → fixed by orchestrator → PASS
- [x] **STEP 2: High-Level Architecture Design**
  - Artifact: `ai-tasks/PYPOST-1721/20-architecture.md`.
  - Design: `reconcile_references` keeps the live loop, `changed`, and return (est. 3 / 2);
    `_unresolved_reference` (kind dispatch, FR-3 order) → `_proxy_` / `_bundled_` /
    `_library_` / `_workspace_unresolved_reference` (return the missing label or `None`);
    shared `_optional_environment_resolves` (FR-4), static `_required_reference_resolves`
    (FR-8, collection and environment), `_library_connection_resolves` (PYPOST-1622 `getattr`
    moves here), `_fail_unresolved_reference` (stop + failed status). Est. every helper
    `CC <= 8`, `ND <= 1`. `_missing_reference` (`:1230`) untouched; no new name contains it.
  - Registry plan: lower the target cap to measured; add 9 helper keys with
    `# Target: PYPOST-1721.`; no other key of the module.
  - Step 3 plan: green `tests/test_mcp_registry_reconcile_characterization.py` (CH-1..CH-11,
    recording stubs, wrapped `stop`, synchronous signal recorder, no ports / qapp) and red
    `tests/test_mcp_registry_reconcile_complexity.py` (target and new qualnames vs a frozen
    72-name baseline; `_missing_reference` asserted to exist, untouched checked in review).
  - Risks recorded: PYPOST-1626 split (To Do; helpers form one block), PYPOST-1622 `getattr`
    line, PYPOST-1647 locking, call order / count, live iteration.
  - Review: FAIL (4 gaps: drop registry-key exclusivity assertion; replace `_missing_reference`
    exact pin; CH-5 library env `""`; CH-10 `_set_status` raise) → fixed by orchestrator → PASS
- [x] **STEP 3: Failing Repro Test**
  - [/] Artifact: `ai-tasks/PYPOST-1721/25-failing-repro.md` (commands, results, per-CH
    mutation list).
  - [/] Green characterization: `tests/test_mcp_registry_reconcile_characterization.py`
    (CH-1..CH-11 incl. Step 2 review additions, 71 passed on `117eeeb5`; recording stubs,
    wrapped `stop`, synchronous signal slot, no ports / threads / qapp).
  - [/] Red element: `tests/test_mcp_registry_reconcile_complexity.py` (3 failed, 2 passed:
    `reconcile_references` measures and is capped at 40 / 4; no helper outside the frozen
    72-name baseline; `_missing_reference` exists).
  - [/] `make lint` OK; `make verify-ai-tasks` OK; no `pypost/` or registry edits.
  - Review: PASS (71 green / 3 red as intended; 22/22 mutations killed; module restored
    byte-identical; Step 4 review must check caps equal measured values and no hunk inside
    `_missing_reference`)
- [x] **STEP 4: Development**
  - [x] Split `reconcile_references` (40 / 4 -> 3 / 2) into `_unresolved_reference` dispatch,
    four per-kind checks, `_optional_environment_resolves`, `_required_reference_resolves`,
    `_library_connection_resolves`, `_fail_unresolved_reference` (all CC <= 8, ND <= 1,
    equal to estimates); `_missing_reference` untouched.
  - [x] Registry: target lowered to 3 / 2; 9 helper keys at measured values
    (`# Target: PYPOST-1721.`); no other key changed.
  - [x] PYPOST-1622 `getattr` now at `mcp_server_registry.py:877` (`_library_connection_resolves`).
  - [x] Gates: characterization + complexity + 8 caller files green; `check-complexity` 0
    violations; lint, typecheck (baseline), verify-ai-tasks OK. Artifact:
    `ai-tasks/PYPOST-1721/30-development.md`.
  - Review: PASS (equivalence per kind; no hunk in `_missing_reference`; caps equal measured;
    gates green; note: ~330 edited lines in one iteration, above the 100-line guideline)
- [x] **STEP 5: Code Cleanup**
  - [/] Artifact: `ai-tasks/PYPOST-1721/40-code-cleanup.md`.
  - [/] One docstring fix (`_proxy_unresolved_reference`: "optional ... required" ->
    "optional ... checked"); imports, naming, dead code, type hints, comments, test notes and
    registry entries checked, no change needed. No CC / ND change, no cap changed; tests and
    `_missing_reference` / DEBUG logs untouched.
  - [/] Gates: targeted tests 2 / 2 files green; `check-complexity` 56 entries, 0 violations;
    lint, typecheck (baseline), verify-ai-tasks OK.
  - Review: PASS (docstrings match code; caps equal measured; gates green; one wording fix
    in 40-code-cleanup.md applied by orchestrator)
- [x] **STEP 6: Observability**
  - [/] Artifact: `ai-tasks/PYPOST-1721/50-observability.md`. No code change: no requirement
    asks for a new log or metric (FR-9, AC-3, scope).
  - [/] 30 `logger.*` calls before and after, text sequence identical; DEBUG (a) :783 (:764),
    (b) :805 (:801), (c) :821 (:837); INFO `stop` :327, `_set_status` :1705 (:1698); no
    `exc_info`, ids only; metrics only via `_set_status` (8 references before and after).
  - [/] Pinned by CH-2..CH-11, `test_standalone_mcp_observability_and_logging`,
    `test_ordinary_library_lifecycle_observability_and_logging`; 4 / 4 files green.
  - [/] Step 8: no `doc/` line cites; optional prose touch in
    `doc/dev/collection_scoped_variables.md:342`; stale cites in
    `ai-tasks/PYPOST-1672/50-observability.md` (planning, not edited).
  - Review: PASS (line numbers verified vs HEAD; 30 logger calls AST-identical; pinning tests
    green; doc/ claims hold)
- [x] **STEP 7: Technical Debt Analysis**
  - [x] Artifact: `ai-tasks/PYPOST-1721/60-tech-debt.md` (TD-1..TD-11, 0 blockers).
  - [x] Existing owners: PYPOST-1622 (`getattr` `:877`), PYPOST-1626 (module length, frozen
    complexity-test baseline), PYPOST-1731 (cap == measured). Accepted: double `get_connection`,
    no lock, live iteration, raising slot, ~330-line iteration, stale PYPOST-1672 cites.
  - [x] Follow-up FU-1 created as PYPOST-1732 (Debt, Medium, 8 SP): lower `stop`,
    `refresh_collection`, `_reconfigure_process`, `_validate_replacement_references` to
    CC < 15 / ND <= 3 and register them.
  - Review: FAIL (4 gaps: TD-4/TD-6 and TD-1/TD-5 owner attributions; missed TD-11 frozen
    baseline; FU-1 wording) → fixed by orchestrator → PASS; PYPOST-1732 created
- [x] **STEP 8: Dev Docs**
  - [x] Artifact: `ai-tasks/PYPOST-1721/70-dev-docs.md`.
  - [x] Updated `doc/dev/maintainability_audit.md` (PYPOST-1721 Done `3 / 2`, three open,
    PYPOST-1732 leftover note), `doc/dev/function_complexity_gate.md` (owner row Done; `56`
    entries), `doc/dev/collection_scoped_variables.md` (`:342` dispatch helper named).
  - [x] Verified unchanged: `mcp_server_registry.md`, `predefined_collection_library.md`,
    `mcp_proxy.md`, `environment_mcp_signals.md`, `presenter_architecture.md`.
  - Review: PASS (doc claims match code; 56 entries; sprint counts correct; precedent followed)
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1721/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1721/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1721/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1721/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1721/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
