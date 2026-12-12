# PYPOST-1722: Step 3 — Failing Repro

Base: detached HEAD `eb78876b`. No production file (`pypost/`) or
`function-complexity-caps.toml` was edited.

## Files

- `tests/test_mcp_server_editor_construction_characterization.py` — green characterization
  suite, CH-1..CH-15 (32 test items), `pytestmark = pytest.mark.timeout(60)`, module `qapp`
  (offscreen), never shown / `exec()`'d, no waits.
- `tests/test_mcp_server_editor_init_complexity.py` — red complexity gate test (5 items),
  `pytestmark = pytest.mark.timeout(30)`, no Qt import.

File name: the orchestrator brief said `test_mcp_server_editor_init_characterization.py`;
Jira "Affected files", `10-requirements.md` (Scope) and `20-architecture.md` (Test plan) all
name `tests/test_mcp_server_editor_construction_characterization.py`, so the Jira name is
used.

## Commands and results

1. `make complexity-report MODULE=pypost/ui/dialogs/mcp_servers_dialog.py` → 58 qualnames;
   `_McpServerEditor.__init__` 229 / 43 / 4.
2. `td-log run test --task PYPOST-1722 -- make test
   PYTEST_ARGS="tests/test_mcp_server_editor_construction_characterization.py -q -p no:randomly"`
   (first draft) → 7 failed / 25 passed: harness assumptions, fixed in the test (below).
3. same, `-q` (run 1 after fix) → 32 passed.
4. same, `-v` (runs 2-5) → 32 passed each time.
5. `td-log run test --task PYPOST-1722 -- make test
   PYTEST_ARGS="tests/test_mcp_server_editor_init_complexity.py"` → 4 failed, 1 passed (red,
   intended).
6. `make lint` → OK (test lint baseline, flake8, Markdown, links).
7. `make verify-ai-tasks` → OK.

Draft fixes (test-only, observed Qt behaviour at `eb78876b`, not a production change):

- Built-in / library field labels copy `field.isVisible()` in `_on_collection_source_changed`,
  which is `False` on a never-shown dialog, so those labels are hidden while the fields are not
  (`field_shown_label_hidden`). Proxy, library-variables and environment labels are driven by
  the mode flag directly and are asserted shown / hidden accordingly.
- `addRow("", button)` creates no label item: row 12 has only a field.

Red failure messages (intended reason only):

- `test_target_measures_within_epic_caps`: `CC 43 (need < 15), ND 4 (need <= 3)`.
- `test_registry_lowers_target_cap`: `registry cap still 43 / 4`.
- `test_registry_registers_extracted_helpers_within_caps`: `no helper extracted from
  _McpServerEditor.__init__ (measures (43, 4))`.
- `test_helpers_placed_as_one_block_after_init`: `no helper extracted`.
- `test_baseline_is_frozen_at_58_names` passes; together with the empty "new" set it proves the
  frozen baseline equals the measured module exactly.

## Characterization: mutation each case catches (reasoned)

- **CH-1** — pins: 16 keyword-only params, defaults, `-> None`; `_`-attribute set == 46 FR-3 names;
  no `QDialogButtonBox` attribute. Catches: Helper turns a local (`buttons`, `entries`,
  `initial_port`, `target_environment`) into `self.` state, drops / renames an attribute, or changes
  the signature.
- **CH-2** — pins: Title, UUID v4 `_id`, defaults, `_existing_configurations` copy,
  `_get_environments` closure identity, port range, suggested port + exact DEBUG, no DEBUG when
  free, default environment. Catches: Inverted title branch; aliasing the input list; lambda
  capturing another list; `setValue` before `setRange` (clamped); DEBUG dropped / reworded /
  unconditional; `_on_port_changed` wired before `setValue`.
- **CH-3** — pins: Exact `(text, data)` of all combos, entry identity, tooltip role 3, library
  labels fallback, empty library / profile, `list_entries` once, default view created once. Catches:
  Item order / text / data drift; second catalogue call; tooltip role or text; label fallback chain;
  view always / never defaulted; library state initialised differently.
- **CH-4** — pins: `Exception` → empty combo, exact WARNING, 21 rows; `BaseException` propagates, no
  WARNING. Catches: Catch removed / narrowed (RuntimeError escapes); broadened to `BaseException`;
  WARNING text change; catalogue guard skipping later rows.
- **CH-5** — pins: Edit title / id / enabled / `None` name / host / saved port; conflicting saved
  port shows no error and no `_on_port_changed`; saved / unknown ids; empty environments stay -1
  with "Cleared" DEBUG. Catches: `valueChanged` connected before `setValue`; `name or ""` lost;
  preselection branch order; unknown id clearing to -1; environment preselect after connect (extra
  slot).
- **CH-6** — pins: Proxy + `sse` + URL + headers data; proxy rows shown, source / collection hidden
  (field and label); `set_data` skipped without headers. Catches: `set_data` unconditional;
  transport preselect skipped; server-type pass not run or run before preselect.
- **CH-7** — pins: Matching path → index 1, non-matching → 0; builtin source; built-in field, copy
  button, copy-env button shown. Catches: Path compared on wrong attribute; `break` / fallback
  changes moving the index; copy refresh before preselection.
- **CH-8** — pins: Picker type, service and factory identity; target ids / identity; one worker, one
  INFO, loading text; `_begin_library_listing` flags `[True, False, False]`; no `list_connections` /
  `_populate_library_environment` / `prepare_library_collections` / `_on_library_changed`;
  environment hidden; library rows; configure button shown + enabled iff `manifest_variables`.
  Catches: `_initializing = True` moved (flags change); `:834` or `:684` call dropped / duplicated;
  picker built with other factory; selections added after a connection (handler fires); configure
  button built after state update.
- **CH-9** — pins: No service → no picker, no picker log, empty error, flags `[True, False, False]`.
  Catches: Picker created unconditionally; loading text set without picker.
- **CH-10** — pins: Proxy + saved `library_id` → one listing, flags `[False]`, as the second-last
  call; loading text. Catches: Final `if source == "library": _begin_library_listing()` dropped or
  moved before `_initializing = False`.
- **CH-11** — pins: Sync worker: `ValueError` propagates after INFO libraries ×2 + collections ×1,
  `list_connections` ×2, 3 workers, flags. Catches: Exception swallowed; `_initializing` window
  shifted (`_on_library_changed` flags `[True, False]` change); listing count drift.
- **CH-12** — pins: Full `(slot, _initializing)` sequence for new / workspace / proxy / built-in;
  `_initializing` False; `_last_collection_source`; providers 2 / 0; one "Bound environment" DEBUG;
  recorder vs unpatched snapshots equal. Catches: Any reorder / extra / missing sync call; slot
  connected before items or preselection; `_initializing` toggled in the wrong place; extra
  `_on_environment_changed`; harness altering behaviour.
- **CH-13** — pins: 21 rows (label text / no label / spanning, field identity incl. nested layout),
  box Save \| Cancel only, `layout()`, styles / texts / object name / `autoDefault`,
  `BuiltinCollectionCopy` callables, filtered focus chain (headers table first). Catches: Row order;
  headers table created after a row; `BuiltinCollectionCopy` moved (rows 17-18 shift); configure
  button parented early; box stored / extra button; collection-provider fallback lost.
- **CH-14** — pins: Each of 13 signals reaches exactly its one slot (`passthrough=False`); copy
  button reaches none. Catches: Missing, duplicated, or crossed connection; extra editor connection
  on the copy button.
- **CH-15** — pins: `suggest_available_port`, `LibraryMcpSourcePicker`, `BuiltinCollectionCopy`,
  `_on_server_type_changed` sentinels propagate as the same object; no catalogue WARNING. Catches:
  New `try` around a section swallowing / wrapping exceptions; catalogue catch widened over other
  code.

Duplicate-path case pins first match (`break`): added by the orchestrator after the Step 3
review (`test_ch7_builtin_edit_preselects_first_of_duplicate_paths`; index 0, would be 2 without
the `break`).
