# PYPOST-1722: Development (Step 4)

## Pre-check

- `git log` on `pypost/ui/dialogs/mcp_servers_dialog.py` and `function-complexity-caps.toml`:
  last change `eb78876b` (PYPOST-1721, registry only). PYPOST-1626, PYPOST-1652, PYPOST-1569,
  PYPOST-1623, PYPOST-1655, PYPOST-1668, PYPOST-1309 have not landed; the design applies as is.
- AC-6 ordering: PYPOST-1717 (`make check-complexity`) is merged (`024814c4`); this child lands
  before PYPOST-1626 / PYPOST-1652.

## Changes

- `pypost/ui/dialogs/mcp_servers_dialog.py`: `_McpServerEditor.__init__` keeps its signature
  verbatim; the body is `super().__init__(parent)` plus 14 helper calls in HEAD order. 17
  private helpers placed directly after `__init__`, before `_mark_copy_closed`, in the
  `20-architecture.md` table order. Each body is the contiguous HEAD slice from § Line mapping,
  statements, comments, and both log calls byte-identical. Nested calls as designed:
  `_preselect_from_configuration` → `_preselect_saved_server` → `_preselect_builtin_entry`;
  `_add_form_rows` → `_build_configure_variables_button`. The only expression change is the
  designed one: `_preselect_builtin_entry(collection_path)` compares against its parameter
  (passed `configuration.library_collection_path`, a plain pydantic field) instead of reading
  the field per iteration. No new attribute, import, `try`, log, or metric; `entries`,
  `initial_port`, `target_environment`, `buttons` stay locals.
- `function-complexity-caps.toml`: target lowered `43 / 4 -> 1 / 0` (comment added, seed
  comment and `# Target: PYPOST-1722.` kept); 17 helper keys added directly after it in source
  order, cap equal to measured, each with the planned comment and `# Target: PYPOST-1722.`. No
  other key touched.
- Tests: none edited (both Step 3 files unchanged).

## Measured complexity

`make complexity-report MODULE=pypost/ui/dialogs/mcp_servers_dialog.py` (before: `__init__`
229 / 43 / 4).

| Qualname (`_McpServerEditor.`) | LOC | CC | ND | Cap |
| --- | --- | --- | --- | --- |
| `__init__` | 43 | 1 | 0 | 1 / 0 |
| `_init_state` | 19 | 6 | 0 | 6 / 0 |
| `_build_identity_fields` | 23 | 7 | 1 | 7 / 1 |
| `_build_source_selectors` | 11 | 2 | 0 | 2 / 0 |
| `_build_builtin_collection_combo` | 15 | 3 | 1 | 3 / 1 |
| `_init_library_state` | 46 | 7 | 0 | 7 / 0 |
| `_populate_selection_combos` | 14 | 6 | 1 | 6 / 1 |
| `_build_proxy_fields` | 12 | 5 | 1 | 5 / 1 |
| `_preselect_from_configuration` | 14 | 4 | 1 | 4 / 1 |
| `_preselect_saved_server` | 15 | 6 | 1 | 6 / 1 |
| `_preselect_builtin_entry` | 8 | 3 | 2 | 3 / 2 |
| `_bind_environment_selector` | 3 | 1 | 0 | 1 / 0 |
| `_add_form_rows` | 18 | 1 | 0 | 1 / 0 |
| `_build_configure_variables_button` | 8 | 1 | 0 | 1 / 0 |
| `_build_copy_actions` | 15 | 2 | 0 | 2 / 0 |
| `_add_error_and_button_rows` | 12 | 1 | 0 | 1 / 0 |
| `_connect_editor_signals` | 7 | 1 | 0 | 1 / 0 |
| `_apply_initial_state` | 8 | 3 | 1 | 3 / 1 |

All values equal the Step 2 estimates; every function `CC < 15`, `ND <= 3`.

## Verbatim check

HEAD body `:479`-`:686` vs the new `:478`-`:765` (whitespace-stripped, blank lines dropped,
sequential `diff`): the only HEAD lines not matched in sequence are the nested-helper slices
(`_preselect_builtin_entry`, the trailing `target_environment` select, rows 12-16 after the
configure button), which appear verbatim inside their helpers, and the designed
`== collection_path` comparison.

## Gate results

| Gate | Result |
| --- | --- |
| `td-log run test --task PYPOST-1722 -- make test PYTEST_ARGS="<2 Step 3 files>"` | 33 passed (characterization), 5 passed (complexity, was 4 failed) |
| Same, 16 files: 2 Step 3 files, 11 constructor files, 2 persistence-diagnostics files, `test_check_function_complexity.py` | 16 / 16 files passed |
| `make check-complexity` | 73 entries checked, 0 violations |
| `make lint` | OK (exit 0) |
| `make typecheck` | mypy baseline OK (175 known errors; no new) |
| `make verify-ai-tasks` | OK |
