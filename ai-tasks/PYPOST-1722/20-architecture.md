# PYPOST-1722: Decompose `_McpServerEditor.__init__` into section builders

## Research

- Input: `ai-tasks/PYPOST-1722/10-requirements.md` (FR-1..FR-14, NFR-1..NFR-5, AC-1..AC-6),
  approved at Step 1. Every invariant there is binding for this design.
- Code read at detached HEAD `eb78876b`: `pypost/ui/dialogs/mcp_servers_dialog.py`,
  `_McpServerEditor.__init__` at `:458`-`:686` (body `:478`-`:686`); the methods it calls
  (`_selection_identity` `:976`, `_select_data` `:1341`, `_on_environment_changed` `:759`,
  `_on_server_type_changed` `:764`, `_on_collection_source_changed` `:788`,
  `_on_library_changed` `:837`, `_begin_library_listing` `:846`, `_refresh_copy_action` `:696`,
  `_update_configure_variables_button_state` `:1187`); `BuiltinCollectionCopy.__init__`
  (`mcp_builtin_collection_copy.py:23-36`: button and note created with parent `editor`, own
  `clicked` → `copy`, two `editor._layout.addRow`); `LibraryMcpSourcePicker`
  (`mcp_library_source_picker.py:17`, `begin_library_listing` `:67`, INFO `:75`, a worker
  without `operation_completed` is started as `worker.start(handler)`).
- Baseline `make complexity-report MODULE=pypost/ui/dialogs/mcp_servers_dialog.py`: 58 qualnames;
  `_McpServerEditor.__init__` 229 / 43 / 4 (LOC / CC / ND), registry `:247` `43 / 4`,
  `# Target: PYPOST-1722.`, the only key of this module. Other over-limit functions of the
  module (`_on_collection_source_changed` 23 / 2, `_populate_library_environment` 25 / 2,
  `_on_configure_variables_clicked` 28 / 3, `_accept_if_complete` 26 / 3, `configuration`
  15 / 1, `_replace_library_selections` 18 / 3, `_on_library_profile_changed` 9 / 4,
  `McpServersDialog._builtin_collection_description` 6 / 4,
  `_library_collection_description` 12 / 4) are unregistered and out of scope, so the red test
  must not assert the whole module.
- Gate rules (`doc/dev/function_complexity_gate.md`): `+1` per `if` / `elif`, `for`, `except`,
  conditional expression; `+(n-1)` per `BoolOp`; comprehensions add no depth; **lambda bodies
  count toward the enclosing def** (`lambda: environments`, `lambda: collections` have no
  branches, so they add nothing).
- Name check: none of the 17 helper names below occurs in `pypost/`, `tests/`, `scripts/`, or
  the PySide6 `.pyi` stubs (`grep -w`, 0 hits each). Existing near names avoided:
  `_build_ui` (`McpServersDialog`), `_populate_library_environment`,
  `_replace_library_selections`, `_refresh_copy_action`.
- `McpServerConfiguration` (`pypost/models/settings.py:70`) is a pydantic `BaseModel`;
  `library_collection_path` is a plain field (no property), so reading it once instead of once
  per loop iteration is unobservable.
- Qt facts relied on (all confirmed by the Step 1 probe, so no web research is needed):
  `QFormLayout.addRow` reparents a parentless widget to the dialog, appending it to the focus
  chain; a widget created with parent `self` joins the chain at creation; the first `addItem`
  on an empty `QComboBox` makes index 0 current (no slot connected yet, so nothing runs).
- Patterns: Extract Method (Fowler) with **contiguous slices**: every helper body is an
  unchanged, contiguous run of HEAD statements, and `__init__` calls them in HEAD order, so the
  concatenation of helper bodies in call order is the HEAD body. Characterization before a
  legacy refactor (Feathers). Precedents: PYPOST-1718..PYPOST-1721 (same two-file Step 3).

## Implementation Plan

1. **Step 3** — add the characterization suite (green on `eb78876b`) and the red complexity test
   (below). No production edit.
2. **Step 4** — re-check `git log` on the module and the registry (PYPOST-1626, PYPOST-1652,
   PYPOST-1569, PYPOST-1623, PYPOST-1655, PYPOST-1668, PYPOST-1309); run `make complexity-report`
   (before); extract the helpers top-down in call order, running the characterization suite
   after each; report again (after); update the registry (§ Registry plan); record the measured
   helper list and AC-6 ordering in the roadmap; run `make check-complexity`, `make lint`,
   `make typecheck`, `make check-baseline-metrics`, `make test`.
3. Steps 5-8 as usual; Step 8 updates the owner row in `doc/dev/function_complexity_gate.md`
   (`_McpServerEditor.__init__` → Done with measured values).

**Mandatory — Failing Repro (next Step 3):** behaviour-preserving refactor, but not `N/A`:
production code changes and AC-1 is checkable. `td-25` forbids `xfail` / `skip`, so Step 3
delivers two files:

- **Characterization suite (green)** —
  `tests/test_mcp_server_editor_construction_characterization.py` (new, Jira "Affected
  files"; the 13 Jira files stay unchanged, AC-2). Passes on `eb78876b` and unchanged after
  Step 4 (FR-14). Cases in § Test plan.
- **Red element** — `tests/test_mcp_server_editor_init_complexity.py`. Loads
  `scripts/check_function_complexity.py` in-process (same loader as
  `tests/test_mcp_registry_reconcile_complexity.py`) and asserts:
  1. `_McpServerEditor.__init__` measures `cc < 15`, `nd <= 3`, and its registry cap is
     `cc < 15`, `nd <= 3`;
  2. every measured qualname not in the frozen 58-name baseline at `eb78876b` (listed in the
     test, from the report above) has a registry key, is `cc < 15` / `nd <= 3`, is `<=` its
     cap; at least one such qualname exists;
  3. co-location (FR-1, NFR-4): in measured (source) order the new qualnames form one
     contiguous run directly after `_McpServerEditor.__init__` and directly before
     `_McpServerEditor._mark_copy_closed`;
  4. `test_baseline_is_frozen_at_58_names`.

  Not asserted (Step 2 lessons of PYPOST-1721): registry-key exclusivity ("only this child's
  keys", FR-13) stays a review check under the gate doc's Ratchet Policy; exact metrics of
  unrelated functions are not pinned. It fails now for the intended reason (target 43 / 4,
  cap 43 / 4, no new qualname) and passes after Step 4. `pytestmark =
  pytest.mark.timeout(30)`; no Qt import.

Sequencing: research (this step) → characterization green + gate test red (Step 3) → helpers and
registry (Step 4) until both are green and the characterization file is unchanged.

## Architecture

### Module diagram

```mermaid
flowchart TD
    I["__init__(*, 16 kw) -> None: super, then 14 calls in HEAD order"]
    I --> S1["_init_state: title, id, flags, callbacks"]
    I --> S2["_build_identity_fields: _layout, name, host, port (+ DEBUG)"]
    I --> S3["_build_source_selectors: server type, builtin_view, collection, source"]
    I --> S4["_build_builtin_collection_combo: list_entries once (+ WARNING)"]
    I --> S5["_init_library_state: library widgets/state; _initializing = True"]
    I --> S6["_populate_selection_combos: library collection, environment, collection items"]
    I --> S7["_build_proxy_fields: URL, transport, headers table(parent self)"]
    I --> S8["_preselect_from_configuration"]
    S8 --> S8a["_preselect_saved_server"]
    S8a --> S8b["_preselect_builtin_entry"]
    I --> S9["_bind_environment_selector: connect + call once"]
    I --> S10["_add_form_rows: rows 1-16"]
    S10 --> S10a["_build_configure_variables_button"]
    I --> S11["_build_copy_actions: BuiltinCollectionCopy (rows 17-18), row 19"]
    I --> S12["_add_error_and_button_rows: rows 20-21"]
    I --> S13["_connect_editor_signals: 6 connections"]
    I --> S14["_apply_initial_state: 2 source passes, _initializing = False"]
```

### Placement and contracts

- All helpers are private instance methods of `_McpServerEditor`, placed directly after
  `__init__` in the order of the table below, before `_mark_copy_closed` (FR-1, NFR-4). No new
  module, import, class, log, metric, or attribute (FR-3: helpers keep `target_environment`,
  `initial_port`, `entries`, `buttons` local, exactly as HEAD).
- Each helper body is a contiguous HEAD slice with statements, expressions, comments, and log
  format strings byte-identical; only `self.<attr>` / parameter names bind the same objects.
  Every HEAD line `:479`-`:686` maps to exactly one helper (§ Line mapping).
- Narrow arguments (NFR-4): each helper takes only the `__init__` parameters its slice reads;
  PYPOST-1652 later changes only the `__init__` head and these call sites.
  `library_service` / `library_worker_factory` stay unannotated as in HEAD (implicit `Any`).
- No `try` except the unchanged FR-6 catch in `_build_builtin_collection_combo`; every other
  exception propagates (FR-12).
- Closures: `lambda: environments` (`_init_state`) and `lambda: collections`
  (`_build_copy_actions`) capture the same list objects passed to `__init__`.

### Target after the split

```python
    def __init__(self, *, collections: ..., ..., parent=None) -> None:  # signature verbatim
        super().__init__(parent)
        self._init_state(
            configuration, existing_configurations, create_environment, get_environments,
            environments,
        )
        self._build_identity_fields(configuration, default_host, default_port)
        self._build_source_selectors(builtin_view)
        self._build_builtin_collection_combo()
        self._init_library_state(
            configuration, library_selections, library_service, library_worker_factory
        )
        self._populate_selection_combos(collections, environments)
        self._build_proxy_fields(configuration)
        self._preselect_from_configuration(configuration, default_environment)
        self._bind_environment_selector()
        self._add_form_rows()
        self._build_copy_actions(collections, create_collection, get_collections)
        self._add_error_and_button_rows()
        self._connect_editor_signals()
        self._apply_initial_state()
```

### Helpers

`cfg` = `configuration: McpServerConfiguration | None`. CC / ND are estimates under the gate
rules; Step 4 measures them.

| # | Helper (signature) | Responsibility | HEAD lines | Est. CC / ND |
| --- | --- | --- | --- | --- |
| 0 | `__init__(self, *, ...16 kw..., parent=None) -> None` | Signature, defaults, `-> None` verbatim; `super().__init__(parent)` first; 14 helper calls | 458-478 | 1 / 0 |
| 1 | `_init_state(self, cfg, existing_configurations, create_environment, get_environments, environments) -> None` | Window title; `_id`, `_enabled`, `_create_environment`, `_get_environments` (`or lambda`), `_copy_pending`, `_copy_closed`, `_existing_configurations` (`list(... or ())`), `_last_port_error` (FR-4) | 479-489 | 6 / 0 |
| 2 | `_build_identity_fields(self, cfg, default_host: str, default_port: int) -> None` | `_layout = QFormLayout(self)` (before any widget, FR-9); `_name`, `_host`; `_port`: `setRange` before `setValue`; `suggest_available_port` only for new; DEBUG `mcp_server_editor_port_suggested ...` iff suggested differs (FR-5) | 490-506 | 7 / 1 |
| 3 | `_build_source_selectors(self, builtin_view: BuiltinCollectionView \| None) -> None` | `_server_type` items; `_builtin_view` (`or BuiltinCollectionView()`); `_collection`; `_collection_source` items (FR-6) | 508-517 | 2 / 0 |
| 4 | `_build_builtin_collection_combo(self) -> None` | `_builtin_collection`; one `list_entries()`; `except Exception` → WARNING verbatim, empty list; items `"<name> (read-only)"` + entry data + tooltip role 3 (FR-6) | 519-532 | 3 / 1 |
| 5 | `_init_library_state(self, cfg, library_selections, library_service, library_worker_factory) -> None` | `_library`, `_library_records`, `_library_collection`, `_library_selections`, `_library_picker` (iff service), profile, variables layout and maps, flags, `_target_*` (identity via `_selection_identity` iff `library_id`), request ids, `_last_collection_source = "workspace"`, `_initializing = True` (last statement) (FR-7, FR-11) | 534-572 | 7 / 0 |
| 6 | `_populate_selection_combos(self, collections, environments) -> None` | Library collection items (`name or path or "Library collection"`), `_environment`, `_environments_by_id`, collection items, environment items, all before any connection (Qt auto-selects index 0) (FR-6) | 573-583 | 6 / 1 |
| 7 | `_build_proxy_fields(self, cfg) -> None` | `_upstream_url`, `_upstream_transport` items, `_headers_table = McpServerHeadersTable(self)` (parent `self`: first in focus chain), min height 140, `set_data` iff saved headers (FR-8, FR-9) | 585-595 | 5 / 1 |
| 8 | `_preselect_from_configuration(self, cfg, default_environment: Environment \| None) -> None` | `target_environment` computed first (saved id, else `getattr(default_environment, "id", None)`); `if cfg:` → `_preselect_saved_server(cfg)`; `if target_environment:` select environment (FR-8) | 597-602, 623-624 | 4 / 1 |
| 9 | `_preselect_saved_server(self, configuration: McpServerConfiguration) -> None` | Server type proxy / local; first matching of `bundled_library` (source `builtin` then `_preselect_builtin_entry`), `library_id` (source, then library no-op), `collection_id`; transport iff truthy (FR-8) | 603-608, 616-622 | 6 / 1 |
| 10 | `_preselect_builtin_entry(self, collection_path: str \| None) -> None` | First entry whose `getattr(data, "collection_path", data) == collection_path` becomes current; `break`; no match keeps index 0; HEAD comment kept (FR-8) | 609-615 | 3 / 2 |
| 11 | `_bind_environment_selector(self) -> None` | `_environment.currentIndexChanged` → `_on_environment_changed`, then one direct call (FR-10, FR-11) | 626-627 | 1 / 0 |
| 12 | `_add_form_rows(self) -> None` | Rows 1-11; `_build_configure_variables_button()`; rows 12-16 (`""` + button, Upstream URL, Transport, Custom Headers, Environment) (FR-9) | 629-639, 647-651 | 1 / 0 |
| 13 | `_build_configure_variables_button(self) -> None` | `_ConfigureVariablesButton("Configure Variables…")`, `setAutoDefault(False)`, `set_widget_id(...)`, `clicked` → `_on_configure_variables_clicked` (FR-9, FR-10) | 640-646 | 1 / 0 |
| 14 | `_build_copy_actions(self, collections, create_collection, get_collections) -> None` | `BuiltinCollectionCopy(self, create_collection, get_collections or (lambda: collections))` (adds rows 17-18), copy-environment button (`autoDefault False`, `clicked` → `_create_paired_environment`, row 19), built-in `currentIndexChanged` → `_refresh_copy_action`, `finished` → `_mark_copy_closed` (FR-9, FR-10) | 652-660 | 2 / 0 |
| 15 | `_add_error_and_button_rows(self) -> None` | `_error` (style, word wrap, row 20); local `buttons` Save \| Cancel, `accepted` → `_accept_if_complete`, `rejected` → `reject`, row 21 (FR-9, FR-10) | 662-672 | 1 / 0 |
| 16 | `_connect_editor_signals(self) -> None` | Server type, source, library, library collection, profile `currentIndexChanged`, port `valueChanged`, in HEAD order (FR-10) | 674-679 | 1 / 0 |
| 17 | `_apply_initial_state(self) -> None` | `_on_server_type_changed()`; `_last_collection_source = str(currentData() or "workspace")`; `_initializing = False`; `_on_collection_source_changed()`; iff source `library` `_begin_library_listing()`; `_update_configure_variables_button_state()` (FR-11) | 680-686 | 3 / 1 |

Totals: target `CC 43 → ~1`, `ND 4 → 0`; every helper `CC <= 7`, `ND <= 2` (limits `< 15`,
`<= 3`). The two log calls stay byte-identical; only the record's `funcName` / `lineno` change
(not part of any format, NFR-1).

### Line mapping check

`478` → 0; `479-489` → 1; `490-506` → 2; `508-517` → 3; `519-532` → 4; `534-572` → 5;
`573-583` → 6; `585-595` → 7; `597-602` → 8; `603-608` → 9; `609-615` → 10; `616-622` → 9;
`623-624` → 8; `626-627` → 11; `629-639` → 12; `640-646` → 13; `647-651` → 12; `652-660` → 14;
`662-672` → 15; `674-679` → 16; `680-686` → 17. Blank lines aside, every line maps once and
call order reproduces HEAD order (10 is called at its HEAD position inside 9; 9 inside 8; 13
inside 12).

### Invariants preserved

| Invariant | How it is kept |
| --- | --- |
| 46 attributes, same values (FR-3) | Same assignments in the same slices; no new `self.` attribute; `buttons`, `entries`, `initial_port`, `target_environment` stay locals |
| `_layout` before any widget (FR-9) | First statement of helper 2, after only state in helper 1 |
| Headers table first in focus chain (FR-9) | Created with parent `self` in helper 7, before any `addRow` (helper 12) |
| `BuiltinCollectionCopy` rows 17-18 between Environment and copy-env rows (FR-9) | Helper 12 ends with the Environment row; helper 14 constructs the copy, then adds row 19 |
| Qt auto-selection before connections (risk) | Helpers 3-7 add all items; first `connect` is in helper 11, after preselection (helper 8) |
| Preselection before any slot (FR-8) | Helper 8 runs before helpers 11-16; branch order and `break` verbatim in 9 / 10 |
| Environment slot connected after preselection, called once before rows (FR-10, FR-11) | Helper 11 between 8 and 12 |
| Configure button before first state update (FR-11) | Built in helper 13 (inside 12); first `_update_configure_variables_button_state` call is in helper 17 |
| Connection order (FR-10) | env (11), configure (13), copy-env, built-in, `finished` (14), accepted, rejected (15), six in 16 |
| `_initializing` window and two source passes (FR-11) | `True` as last statement of helper 5; `False` only in helper 17 between the two passes |
| Library listing paths `:834` / `:684` (FR-11, FR-12) | Handlers unchanged; helper 17 keeps the final `if ... == "library"` call after the second pass |
| Catalogue catch only (FR-6, FR-12) | Only `try` lives in helper 4, `except Exception` verbatim |
| Public contract (AC-3) | `__init__` signature, class signals, log names unchanged; new names private |

### Registry plan (`function-complexity-caps.toml`)

Only this child's keys change. Values are estimates; Step 4 writes the **measured** values.

- Lower `pypost/ui/dialogs/mcp_servers_dialog.py::_McpServerEditor.__init__` from `43 / 4` to
  the measured value (est. 1 / 0); comment `# PYPOST-1722: lowered 43 / 4 -> <cc> / <nd> after
  section-builder split (base eb78876b).`; keep `# Target: PYPOST-1722.`
- Add one key per helper (17), directly after the target entry in source order, each with
  `# PYPOST-1722: extracted from _McpServerEditor.__init__; measured <cc> / <nd> (base
  eb78876b).` and `# Target: PYPOST-1722.`
- No other key of the module is added; the over-limit functions listed in § Research stay
  unregistered (other work).

### Test plan

Step 3 file `tests/test_mcp_server_editor_construction_characterization.py`; module-level
`pytestmark = pytest.mark.timeout(60)` (GUI tier, default signal method, never
`method="thread"`); every test uses the `qapp` fixture (`tests/conftest.py:30`, offscreen
`:13`); the dialog is never shown, `exec()`'d, or given an event loop, so no waits exist.

Harness (all in the test file):

- `_make_editor(**overrides)`: builds the 16 keyword arguments from defaults (two real
  `Collection` and two real `Environment` models, `default_host="127.0.0.1"`,
  `default_port`), overridable per test.
- `RecordingBuiltinView(entries, raises=None)`: `list_entries` counts calls, raises the given
  exception or returns `SimpleNamespace(name, collection_path, environment_path)` entries.
- `FakeLibraryService` (`list_connections` records; no `list_manifest_collections`, so the
  sync path raises the FR-12 `ValueError`); `HeldWorkerFactory` (records each operation;
  `start(handler)` stores the handler, never completes); `SyncWorkerFactory`
  (`start(handler)` calls `handler(operation())` at once); shapes as in the Step 1 probe and
  `tests/test_mcp_library_collection_pypost_1280_repro.py:31`.
- Recording `get_environments` / `get_collections` callables (call counters).
- `SlotRecorder`: before construction, `monkeypatch.setattr(_McpServerEditor, name, wrapper)`
  for `_on_environment_changed`, `_on_configure_variables_clicked`,
  `_create_paired_environment`, `_refresh_copy_action`, `_mark_copy_closed`,
  `_accept_if_complete`, `reject`, `_on_server_type_changed`, `_on_collection_source_changed`,
  `_on_library_changed`, `_on_library_collection_changed`, `_on_library_profile_changed`,
  `_on_port_changed`, `_begin_library_listing`, `_update_configure_variables_button_state`,
  `_populate_library_environment`, `prepare_library_collections`. Each wrapper `(self, *args)`
  appends `(name, self._initializing)` to one ordered list and, while `passthrough` is `True`,
  delegates as `original(self, *args[:n])`, where `n` is the original's positional parameter
  count without `self` (PySide6 passes all signal args to a `*args` slot, and a surplus-arg
  `TypeError` would only be printed, silently corrupting the recorded expectations); with
  `passthrough=False` it only records.
- Logs via `caplog` at DEBUG, one block per logger: `pypost.ui.dialogs.mcp_servers_dialog`,
  `pypost.ui.widgets.mcp_server_headers_table`, `pypost.ui.mcp_library_source_picker`.
- Row reading: `QFormLayout.itemAt(row, LabelRole / FieldRole / SpanningRole)`; focus chain:
  walk `nextInFocusChain()` from the editor until it returns, keeping only the known row
  widgets and box buttons; visibility: `isHidden()` on field and `labelForField`.

Expected values that depend on Qt internals (call-sequence lists, label objects of the `""`
row, the focus chain) are recorded from `eb78876b` in Step 3 and written as literals; FR text
gives the observed shape.

| ID | Case | Asserts | FR |
| --- | --- | --- | --- |
| CH-1 | Contract | `inspect.signature(_McpServerEditor.__init__)`: 16 keyword-only names, defaults, `-> None`; after a new-mode construction `set(vars(editor))` equals the 46 FR-3 names (if PySide6 adds non-`_` entries, compare the `_`-prefixed subset); no attribute holds a `QDialogButtonBox` | FR-1, FR-3, AC-3 |
| CH-2 | New server | Title `"Add MCP server"`; `_id` parses as UUID v4; `_enabled is False`; name `""`; host = `default_host`; URL `""`; `_existing_configurations` is a new list equal to input; `_get_environments() is environments` when none given, the given callable otherwise; `_create_environment` identity; `_copy_pending` / `_copy_closed` `False`; `_last_port_error is None`; port range `MIN_MCP_PORT`..`MAX_MCP_PORT`; default port taken → suggested port and exact DEBUG `mcp_server_editor_port_suggested preferred=<d> suggested=<s>`; default free → no DEBUG; `default_environment` selected; `None` → index 0 | FR-4, FR-5, FR-8 |
| CH-3 | Combos | Exact `(text, data)` lists of server type, source, transport; collection / environment items in input order; `_environments_by_id`; library collection labels (`name`, `path`, `"Library collection"`) with the dict as data; built-in `"<name> (read-only)"`, data `is` entry, role 3 tooltip text; `_library`, `_library_profile` empty; `list_entries` called once | FR-6 |
| CH-4 | Catalogue failure | `RuntimeError("boom")` → dialog built, combo empty, exact WARNING `Failed to load builtin collection entries: boom`; a `BaseException` subclass propagates out of the constructor | FR-6, FR-12 |
| CH-5 | Workspace edit | Title `"Edit MCP server"`; `_id`, `_enabled`, name (`None` → `""`), host, saved port; saved port conflicting with an existing configuration → `_error.text() == ""`, `_last_port_error is None`, no `_on_port_changed`; `collection_id` selected; unknown collection id → index 0; unknown environment id → index 0; no environments → `_environment.currentIndex() == -1`, no `Bound environment` DEBUG | FR-4, FR-5, FR-8 |
| CH-6 | Proxy edit with headers + `sse` | Server type `proxy`, transport `sse`, URL, headers table data equals saved headers; URL / transport / headers shown, source and collection rows hidden (field and label); proxy without headers → `set_data` not called (recorder on `McpServerHeadersTable.set_data`) | FR-8, FR-11 |
| CH-7 | Built-in edit | Matching path → that entry current (not index 0); non-matching path → index 0; source `builtin`; built-in combo, `_collection_copy.button`, and `_copy_environment` not hidden | FR-8, FR-11 |
| CH-8 | Library + held worker | Picker type and its `worker_factory` identity; `_target_library_id`, `_target_collection_path`, `_target_collection_identity == _McpServerEditor._selection_identity({...})`; worker factory called once; INFO `mcp_library_discovery_started operation=libraries` once; `_error.text() == "Loading connected libraries…"`; `_begin_library_listing` recorded as `[True, False, False]` for `_initializing` (first start in the `:834` pass); `list_connections`, `_populate_library_environment`, `prepare_library_collections` not called; environment hidden; library rows shown; configure button shown and enabled iff the selection has `manifest_variables` (two variants) | FR-7, FR-11 |
| CH-9 | Library, no service | `_library_picker is None`; no listing INFO; `_error.text() == ""`; library rows shown | FR-7, FR-11 |
| CH-10 | Proxy edit with saved `library_id` + held worker | Source preselected `library`, server `proxy`; one listing started by the final `:684` call (`_begin_library_listing` recorded once, `_initializing False`); loading text set | FR-11 |
| CH-11 | Library + `SyncWorkerFactory` | `pytest.raises(ValueError, match="library_invalid: connected library service cannot list collections")`; worker factory called twice for `libraries` (two INFO records) before the raise | FR-11, FR-12 |
| CH-12 | Initial sync (new, workspace, proxy, built-in) | `_initializing is False`; `_last_collection_source` equals current source data; full recorded construction call sequence (literal from `eb78876b`): `_on_environment_changed` once and first, `_on_server_type_changed` once, `_on_collection_source_changed` twice (`_initializing` `True` then `False`), `_refresh_copy_action` twice, no `_on_port_changed` / `_on_library_changed`; `get_environments` called twice, `get_collections` never; `set_environment` once; `Bound environment` DEBUG iff an environment is current | FR-10, FR-11 |
| CH-13 | Layout, widgets, focus | `rowCount() == 21`; per row the label text (or none) and the field / spanning object in FR-9 order (row 11 is the `_library_variables` layout; rows 17-18 are `_collection_copy.button` / `.note`; row 21 is a `QDialogButtonBox` with exactly Save \| Cancel); `editor.layout() is editor._layout`; headers min height 140; error style `"color: #b00020;"`, word wrap, empty; configure button text, object name `pypost_mcp_server_configure_variables_button`, `autoDefault` `False`; copy-env text and `autoDefault` `False`; `BuiltinCollectionCopy` holds `create_collection` and `get_collections` (or a callable returning `collections`); filtered focus chain equals the FR-9 observed list (headers table first) | FR-9 |
| CH-14 | Connection set | After construction set `passthrough=False`, clear the log, emit each of the 13 FR-10 signals once (`currentIndexChanged.emit(0)`, `clicked.emit()`, `finished.emit(0)`, box `accepted` / `rejected`, `valueChanged.emit(p)`); after each emission the log is exactly its one slot; emitting `_collection_copy.button.clicked` records no editor slot | FR-10 |
| CH-15 | Exception propagation | Monkeypatched module names raising a sentinel: `suggest_available_port`, `LibraryMcpSourcePicker`, `BuiltinCollectionCopy`, and a recorder for `_on_server_type_changed`; each sentinel propagates as the same object; no `Failed to load builtin` WARNING | FR-12 |

Gap coverage (Step 1 list): title CH-2 / CH-5; 21 rows and focus chain CH-13; `:501` DEBUG
CH-2; `:523` WARNING and raising `list_entries` CH-4; non-matching built-in CH-7; proxy headers
+ `sse` CH-6; `_initializing` / `_last_collection_source` CH-12; picker present / absent CH-8 /
CH-9; `_get_environments` ×2, `get_collections` ×0, `_on_environment_changed` ×1 CH-12; no
`_on_port_changed` for a conflicting port CH-5; unknown ids CH-5; exception propagation CH-4,
CH-11, CH-15; `:684` path CH-10; connection set CH-14. AC-2 modes: new CH-2, workspace CH-5,
proxy CH-6, built-in CH-7, library CH-8, `list_entries` raising CH-4.

Existing suites run unchanged in Step 4: the 13 Jira files (callers `_add` / `_edit` included)
and `tests/test_check_function_complexity.py` (frozen fixture, out of scope).

### Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| A statement moves across a helper boundary (order is observable) | Contiguous-slice rule and § Line mapping; Step 4 review diffs helper bodies against HEAD; CH-12 call sequence, CH-13 rows and focus chain |
| Headers table created after a row, changing focus order | Stays in helper 7 with parent `self`; CH-13 |
| `BuiltinCollectionCopy` moved, shifting rows 17-19 | Helper 14 after helper 12; CH-13 |
| Items added after a connection fire handlers | All items in helpers 3-7; connections from helper 11; CH-12 (no extra slot calls) |
| `_initializing` toggled in the wrong helper | Set only in 5 and 17; CH-8 `_initializing` per `_begin_library_listing` call, CH-12 |
| Configure button built after the first state update (`hasattr` guard silently skips) | Helper 13 inside 12; CH-8 visibility / enabled |
| Lambda closures over helper parameters | Same list objects; CH-2 (`_get_environments() is environments`), CH-13 |
| Path read once in helper 10 | Pydantic field, no property; CH-7 |
| Harness patches class slots before construction | `monkeypatch` restores after each test; Step 3 verifies the wrapper path does not change HEAD results (compare one unpatched run) |
| Frozen 58-name baseline in the red test breaks when PYPOST-1626 moves or splits the module | Accepted (as PYPOST-1721); Step 7 records it as TD (update baseline and `MODULE` in the split) |
| Concurrent edits (PYPOST-1626, PYPOST-1652, PYPOST-1569, PYPOST-1623, PYPOST-1655, PYPOST-1668, PYPOST-1309) | All To Do; re-check `git log` before Step 4; if 1626 lands first, follow its layout and move registry keys (caps never raised); 1652 only changes the `__init__` head and call sites |
| mypy (`library_service` untyped, new annotations) | Helper parameters copy HEAD annotations; `make typecheck` in Step 4; module has no baseline entry |

### Alternatives considered

- **PYPOST-1672 plan as is** (`_build_workspace_combos`, `_build_action_rows`,
  `_connect_signals`): kept the shape; renamed to say what each slice does
  (`_populate_selection_combos` also fills the library collection combo at its HEAD position
  after `_initializing = True`; `_build_action_rows` split into copy actions and error / button
  rows; `_connect_editor_signals` names the editor-only set). Adopted with these changes.
- **Helpers returning widgets assigned in `__init__`**: would move attribute assignments away
  from their slices and reorder creation relative to state. Rejected.
- **Data-driven row table (`for label, widget in rows`)**: the configure button is built between
  rows 11 and 12 and `BuiltinCollectionCopy` adds rows itself; a loop adds CC and hides the
  order. Rejected.
- **Merge environment binding into preselection**: blurs the "connected after preselection,
  called once before rows" invariant. Rejected.

## Q&A

- **Q:** Why is Step 3 not `N/A`? **A:** Production code changes and AC-1 is checkable; `td-25`
  forbids `xfail` / `skip`, so the red part is the complexity assertion while the
  characterization suite stays green (FR-14).
- **Q:** Why a frozen baseline instead of "every function of the module"? **A:** Nine other
  functions exceed the limits today and belong to other work; asserting them would make the
  test unpassable by this child.
- **Q:** Why record slot calls with class-level wrappers? **A:** Connections bind
  `self.<slot>` at construction time; patching the class before construction is the only way
  to observe both construction calls (CH-12) and the connection set (CH-14) without touching
  production code.
- **Q:** Do moved log calls change output? **A:** Only `funcName` / `lineno`; message, level,
  logger name, and arguments are unchanged (NFR-1).
