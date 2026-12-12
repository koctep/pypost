# PYPOST-1722: Technical Debt Analysis

## Scope and Method

[PYPOST-1722](https://pypost.atlassian.net/browse/PYPOST-1722) splits
`_McpServerEditor.__init__` (229 LOC, CC 43 / ND 4) into a 43-line target (1 / 0) and 17
private helpers (`_init_state` .. `_apply_initial_state`, `:502`-`:781`, max CC 7 / ND 2).
Changed: `pypost/ui/dialogs/mcp_servers_dialog.py` (1,520 -> 1,615 lines), the PYPOST-1722 keys
in `function-complexity-caps.toml` (target lowered, 17 keys added). New:
`tests/test_mcp_server_editor_construction_characterization.py` (CH-1..CH-15, 33 items) and
`tests/test_mcp_server_editor_init_complexity.py` (5 items).

Evidence was collected read-only on 2026-12-12 at detached HEAD `eb78876b` plus the working tree:

- Artifacts `10-requirements.md` .. `50-observability.md` (FR-1, NFR-4, Step 2 risk table,
  Step 6 line cites).
- `make complexity-report MODULE=pypost/ui/dialogs/mcp_servers_dialog.py` (75 functions).
- `scripts/audit_baseline_metrics.py`: no `FILE_CAPS` entry for the module.
- Jira reads only: open issues matching `mcp_servers_dialog` / `_McpServerEditor`; descriptions
  of PYPOST-1648 (six named functions only), PYPOST-1652 (AC: 4 constructors, including
  `_McpServerEditor`, take <= 7 parameters), PYPOST-1626 (splits `mcp_servers_dialog.py`,
  `FILE_CAPS`; no CC criterion), PYPOST-1623 (MVP for `McpServersDialog`; no CC criterion),
  PYPOST-1622 (library protocol; dialog not in its files), PYPOST-1655 (4 other modules),
  PYPOST-1668 (lists `mcp_servers_dialog.py` legacy log shapes), PYPOST-1309 (audit only),
  PYPOST-1728..PYPOST-1732 (other modules or gate tooling). No open issue owns TD-1 / TD-2.

## Shortcuts Taken

- **Signature kept verbatim** (TD-3, TD-4). FR-1 keeps the 16 keyword parameters, so 5 of them
  travel into `_init_library_state` and `library_service` / `library_worker_factory` stay
  unannotated there (`:582`-`:583`), as at HEAD (`:469`-`:470`).
- **Broad catch and free-text WARNING moved verbatim** (TD-6, TD-7) into
  `_build_builtin_collection_combo` (`:566`-`:567`); CH-4 pins both.
- **One designed expression change**: `_preselect_builtin_entry(collection_path)` compares with
  its parameter instead of re-reading the pydantic field; equivalent (CH-7), no debt.

## Code Quality Issues

- **Nine over-cap functions remain in the module, unregistered** (TD-1, TD-2). After this
  change `make complexity-report` lists, all pre-existing with byte-identical bodies:
  `_McpServerEditor._on_collection_source_changed` (`:883`, 48 LOC, CC 23 / ND 2),
  `_replace_library_selections` (`:1027`, 42 / 18 / 3), `_on_library_profile_changed`
  (`:1088`, 14 / 9 / 4), `_populate_library_environment` (`:1134`, 79 / 25 / 2),
  `_on_configure_variables_clicked` (`:1318`, 93 / 28 / 3), `_accept_if_complete` (`:1466`,
  78 / 26 / 3), `configuration` (`:1545`, 71 / 15 / 1); and
  `McpServersDialog._builtin_collection_description` (`:217`, 14 / 6 / 4),
  `_library_collection_description` (`:232`, 28 / 12 / 4). They are outside PYPOST-1648's six
  targets and not registry keys, so `make check-complexity` does not watch them.
- **Module length 1,520 -> 1,615** (TD-5); no `FILE_CAPS` entry. The 17 helpers form one block
  after `__init__`, ready to move with it in the PYPOST-1626 split (NFR-4).

## Missing Tests

- **Timeout markers:** the new files set `pytestmark = pytest.mark.timeout(60)` (GUI, default
  signal method) and `timeout(30)`; offscreen `qapp`, no `exec()`, no ports or threads. No
  `do-testing` blocker.
- **Frozen 58-name baseline** (TD-8): see the table.
- **Caps equal measured is not asserted** (TD-9); equality was verified by hand in Step 4.
- **Characterization patches private slot names** (TD-10): CH recorders wrap editor slots by
  name, so renaming one (FU-1) needs a matching test edit; this is the intended pinning.

## Performance Concerns

- None. 14 extra method calls per dialog construction; no new I/O, loop, or Qt object.

## Technical Debt Items

Blocker means one of PYPOST-1722's own Jira acceptance criteria is broken. Deferred work owned
by another issue, or outside the task scope, is never a blocker for this task.

| ID | Item | Severity | Blocker for PYPOST-1722 | Owner / Jira |
| -- | ---- | -------- | ----------------------- | ------------ |
| TD-1 | `_McpServerEditor`: `_on_configure_variables_clicked` 28 / 3, `_accept_if_complete` 26 / 3, `_populate_library_environment` 25 / 2, `_on_collection_source_changed` 23 / 2, `_replace_library_selections` 18 / 3, `configuration` 15 / 1, `_on_library_profile_changed` 9 / 4: over cap, unregistered | Medium | NON-BLOCKER (outside the six PYPOST-1648 targets) | [PYPOST-1734](https://pypost.atlassian.net/browse/PYPOST-1734) (FU-1, Medium, 13 SP) |
| TD-2 | `McpServersDialog._builtin_collection_description` 6 / 4, `_library_collection_description` 12 / 4: ND over cap, unregistered | Low | NON-BLOCKER (same) | [PYPOST-1733](https://pypost.atlassian.net/browse/PYPOST-1733) (FU-2, Low, 2 SP) |
| TD-3 | `_McpServerEditor.__init__` keeps 16 keyword parameters (FR-1) | Medium | NON-BLOCKER (Out of Scope) | [PYPOST-1652](https://pypost.atlassian.net/browse/PYPOST-1652) (Epic, Medium, To Do; AC: the 4 constructors take <= 7 parameters; to be split by PYPOST-1674 (Story, To Do)) |
| TD-4 | `library_service=None`, `library_worker_factory=None` unannotated in `__init__` (`:469`-`:470`) and `_init_library_state` (`:582`-`:583`) | Low | NON-BLOCKER (pre-existing; FR-1 copies HEAD annotations) | None needed (accepted; HEAD signature), note for [PYPOST-1652](https://pypost.atlassian.net/browse/PYPOST-1652) |
| TD-5 | Module 1,615 lines (+95), no `FILE_CAPS` entry | Low | NON-BLOCKER (AC-4: no cap exists to raise) | [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626) (Medium, To Do; Jira cites 1,520) |
| TD-6 | Broad `except Exception` around `list_entries()` (`:566`) | Low | NON-BLOCKER (Out of Scope; CH-4 pins it) | None needed (accepted UI boundary; logs and keeps the dialog usable), note for [PYPOST-1655](https://pypost.atlassian.net/browse/PYPOST-1655) (its 4 modules exclude this one) |
| TD-7 | Free-text WARNING `"Failed to load builtin collection entries: %s"` (`:567`) | Low | NON-BLOCKER (NFR-1) | [PYPOST-1668](https://pypost.atlassian.net/browse/PYPOST-1668) (Low, To Do; lists `mcp_servers_dialog.py` 13 / 20 legacy shapes) |
| TD-8 | Frozen 58-name `BASELINE`, fixed `MODULE` and `NEXT_EXISTING` in `tests/test_mcp_server_editor_init_complexity.py` (`:28`-`:65`, checks `:123`-`:153`): any new function in the module, or the split, breaks it | Low | NON-BLOCKER | [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626) (update `MODULE` / baseline when splitting); FU-1, FU-2, PYPOST-1652, PYPOST-1569 extend the baseline |
| TD-9 | Complexity test and gate check measured `<=` cap, not cap `==` measured | Low | NON-BLOCKER | [PYPOST-1731](https://pypost.atlassian.net/browse/PYPOST-1731) (Low, To Do) |
| TD-10 | Characterization recorders wrap private slots by name | Low | NON-BLOCKER | None needed (accepted; pins call order, FR-10 / FR-11) |
| TD-11 | Stale line cites (`:458`, `:501`, `:523`, `:684`) in `ai-tasks/PYPOST-1672/*` and `ai-tasks/PYPOST-1648/decomposition-notes.md` | Low | NON-BLOCKER | None needed (historical planning artifacts) |
| TD-12 | `doc/dev/mcp_port_validation.md:116` names `__init__` as the DEBUG emitter; `doc/dev/function_complexity_gate.md:178` owner row says only "PYPOST-1722" | Low | NON-BLOCKER | Not debt: Step 8 of this task updates both |

**Blocker verdict: 0 BLOCKER items.** AC: target 1 / 0 and every helper `CC <= 7`, `ND <= 2`,
caps equal measured (`make check-complexity` 73 entries, 0 violations); 33 characterization
items green before and after, 16 covering files green; no public signature, log text, or metric
change; lint, typecheck (baseline), verify-ai-tasks OK; PYPOST-1717 ordering met (AC-6).

New Jira issues: **2** (FU-1 → PYPOST-1734, FU-2 → PYPOST-1733; created by the orchestrator
after review).

### TD-1 / TD-2: Remaining over-cap functions

- **Description:** The audit counted 77 functions at `CC >= 15`; PYPOST-1648 owns six, and
  PYPOST-1728 / PYPOST-1732 set the precedent of one follow-up per leftover group. PYPOST-1626
  splits the module and PYPOST-1623 extracts `McpServersDialog` logic, but neither has a CC /
  ND criterion. TD-2 is split off because it is a different class, small, and may move with
  PYPOST-1623.
- **Owner:** FU-1 and FU-2 (below).

### TD-3 / TD-4: Constructor parameters (PYPOST-1652)

- **Owner:** [PYPOST-1652](https://pypost.atlassian.net/browse/PYPOST-1652). Only the
  `__init__` head and the `_init_state` / `_init_library_state` / `_build_copy_actions`
  arguments change; the helper bodies stay. A typed dependency dataclass is the natural place
  to annotate `library_service` (`LibraryManagerProtocol`) and the worker factory; PYPOST-1652's
  AC do not require it, hence TD-4 is a note only.

### TD-6: Broad catch (accepted)

- Pre-existing deliberate boundary: a broken catalogue must not block opening the dialog;
  `BaseException` still propagates (CH-4). Narrowing it needs a test per type; not in
  PYPOST-1655's four modules, so no owner is claimed.

### TD-8: Frozen baseline (PYPOST-1626)

- **Description:** `test_registry_registers_extracted_helpers_within_caps` treats every name
  outside the 58 as a PYPOST-1722 helper, and `test_helpers_placed_as_one_block_after_init`
  requires all of them between `__init__` and `_mark_copy_closed`. A helper extracted elsewhere
  (FU-1, FU-2) or a moved class fails the test with a clear message.
- **Owner:** [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626); later editors of
  the module add their new names to `BASELINE` in the same change.

## Follow-up Tasks

### FU-1 (Debt, Medium) — PYPOST-1734

- **Title:** Lower seven `_McpServerEditor` methods (`_on_configure_variables_clicked`,
  `_accept_if_complete`, `_populate_library_environment`, `_on_collection_source_changed`,
  `_replace_library_selections`, `configuration`, `_on_library_profile_changed`) to CC < 15 /
  ND <= 3 and register them.
- **Description:** After PYPOST-1722 (`make complexity-report
  MODULE=pypost/ui/dialogs/mcp_servers_dialog.py`) seven editor methods remain over the
  PYPOST-1648 cap and are not in `function-complexity-caps.toml`:
  `_on_configure_variables_clicked` (`:1318`, 93 LOC, CC 28 / ND 3), `_accept_if_complete`
  (`:1466`, 78 / 26 / 3), `_populate_library_environment` (`:1134`, 79 / 25 / 2),
  `_on_collection_source_changed` (`:883`, 48 / 23 / 2), `_replace_library_selections`
  (`:1027`, 42 / 18 / 3), `configuration` (`:1545`, 71 / 15 / 1), `_on_library_profile_changed`
  (`:1088`, 14 / 9 / 4). Same method as the PYPOST-1648 children: characterization tests first,
  then behaviour-preserving extraction. Coordinate with PYPOST-1626 (module split), PYPOST-1652
  (parameters), PYPOST-1569 (`_conflicting_server_for_port`), PYPOST-1668 (log shapes). Source:
  `ai-tasks/PYPOST-1722/60-tech-debt.md` TD-1.
- **Acceptance criteria:**
  - Each of the 7 methods and every helper extracted from it has `CC < 15` and `ND <= 3`,
    registered at measured values with `# Target:` comments and an owner row in
    `doc/dev/function_complexity_gate.md`; `make check-complexity` exits 0.
  - Characterization tests with `pytest.mark.timeout` pin each method before the edit and pass
    unchanged after it; `tests/test_mcp_server_editor_init_complexity.py` `BASELINE` is
    extended with the new names.
  - No public signature, log event text, or metric changes; `make lint`, `make typecheck`, and
    `make check-baseline-metrics` exit 0; `make test` has no new failures.

### FU-2 (Debt, Low) — PYPOST-1733

- **Title:** Lower `McpServersDialog._builtin_collection_description` and
  `_library_collection_description` to CC < 15 / ND <= 3 and register them.
- **Description:** Both measure ND 4 (`:217`, 14 LOC, CC 6; `:232`, 28 LOC, CC 12) and are not
  registry keys. Flatten the nesting with a small lookup helper per kind; keep the silent
  catches (`:228`, `:257`) unless narrowed with a test. Coordinate with
  PYPOST-1623 (presenter extraction may move them) and PYPOST-1626. Source:
  `ai-tasks/PYPOST-1722/60-tech-debt.md` TD-2.
- **Acceptance criteria:**
  - Both methods and every extracted helper have `CC < 15` and `ND <= 3`, registered at
    measured values with `# Target:` comments and an owner row in
    `doc/dev/function_complexity_gate.md`; `make check-complexity` exits 0.
  - Characterization tests with `pytest.mark.timeout` pin the description texts (match, no match,
    service or catalogue raising) before the edit and pass unchanged after it; the
    PYPOST-1722 complexity test `BASELINE` is extended with the new names.
  - `make lint`, `make typecheck`, and `make check-baseline-metrics` exit 0; `make test` has no
    new failures.

### Existing owners, no action here

- PYPOST-1734 (TD-1, new), PYPOST-1733 (TD-2, new), PYPOST-1652 (TD-3), PYPOST-1626 (TD-5,
  TD-8), PYPOST-1668 (TD-7), PYPOST-1731 (TD-9).
- Accepted, no issue: TD-4 (note for PYPOST-1652), TD-6 (note for PYPOST-1655), TD-10, TD-11.
- Not debt: TD-12 (Step 8).
- Pre-existing test failures: none found in this run (Step 4 targeted suites all green).
