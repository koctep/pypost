# PYPOST-1722: Decompose `_McpServerEditor.__init__` into section builders

## Goals

Epic [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648) (audit PYPOST-1616 finding
`F-P1-003`, P1 — High) requires every product function to stay below `CC 15` and at `ND <= 3`.
`_McpServerEditor.__init__` (`pypost/ui/dialogs/mcp_servers_dialog.py:458`, span 458–686,
229 LOC, `CC 43`, `ND 4`, 16 keyword parameters) is hotspot row 4 (`DCF-4`). It builds the
Add / Edit MCP server dialog: identity fields, the server-type and collection-source selectors,
built-in / library / workspace / proxy sections, preselection from a saved server, 19 `addRow`
calls (21 rows; `BuiltinCollectionCopy` adds 2, `mcp_builtin_collection_copy.py:35-36`), signal
wiring, and the initial visibility sync, all in one body.

Business value: maintainers can change one section of the editor (for example the library or
proxy part) without reading the whole constructor, while users see exactly the same dialog:
same fields, defaults, row order, visibility, tab order, messages, and logs. This is a
behaviour-preserving refactor only.

**Implementation language**: Python (PySide6 widgets; pytest offscreen characterization tests).

## User Stories

- As a **maintainer**, I want the editor built by small section builders called in a fixed
  order, so that I can change one section in isolation.
- As a **reviewer**, I want `make check-complexity` to prove the limits, so that I do not have
  to count branches by hand.
- As a **user** adding, editing, or converting an MCP server, I want the dialog to open with the
  same fields, preselection, visible sections, suggested port, and messages as before.

## Definition of Done

AC-n map 1:1 to the Jira acceptance criteria.

- **AC-1 — Complexity limits proven.** `_McpServerEditor.__init__` and every helper extracted
  from it (closures included) measure `CC < 15` and `ND <= 3` with `make check-complexity`.
  In `function-complexity-caps.toml` the target's entry (`:247`, `43 / 4`) is lowered to its new
  measured value and every helper is registered. The helper list from
  `make complexity-report MODULE=pypost/ui/dialogs/mcp_servers_dialog.py` is recorded in the
  roadmap. PYPOST-1717 is Done and merged (`024814c4`), so the "unverifiable — no make target"
  fallback (FR-12) does not apply.
- **AC-2 — Behaviour pinned before and after.** Characterization tests in the new
  `tests/test_mcp_server_editor_construction_characterization.py` cover construction per server
  mode: new, workspace-local, proxy with headers, built-in with matching and non-matching path,
  library with a fake service, and `list_entries` raising. They pin window title, field values,
  combo data, row labels in order, mode visibility, the suggested port, and the absence of
  handler side effects during construction (FR-3..FR-11). They pass on `eb78876b` before any
  production edit and pass unchanged after it. The 13 test files of Jira AC-2 (§ Existing Test
  Coverage) and the callers `McpServersDialog._add` / `_edit` pass unchanged.
- **AC-3 — No visible change.** Public signatures, signals, log event names, and IPC messages
  of `_McpServerEditor` are unchanged (the class has no IPC; it emits only inherited `QDialog`
  signals).
- **AC-4 — Quality gates.** `make lint`, `make typecheck`, and `make check-baseline-metrics`
  exit 0; `make test` has no new failures; mypy-baseline totals and `FILE_CAPS` values do not
  increase.
- **AC-5 — Test hygiene.** New or changed tests use `@pytest.mark.timeout` (GUI tier, default
  signal method, never `method="thread"`) and bounded waits (`do-testing`).
- **AC-6 — Ordering recorded.** The roadmap records that PYPOST-1717 (DCF-7, soft) was met and
  that this child lands before PYPOST-1626 and PYPOST-1652 (both To Do) or follows their layout.

## Task Description

### Problem

One 229-line body mixes state initialisation, widget creation, a guarded built-in catalogue
load, library discovery state, preselection from a saved configuration, form layout, signal
wiring, and an order-sensitive initial sync. Many `... if configuration else ...` expressions
and the preselection `if` chain (`ND 4` in the built-in path match loop) drive `CC 43`.

### Scope

- `pypost/ui/dialogs/mcp_servers_dialog.py`: split `_McpServerEditor.__init__` into private
  methods of `_McpServerEditor` placed directly after it (reference plan in
  `ai-tasks/PYPOST-1672/20-architecture.md` § DCF-4; final names in Step 2).
- New `tests/test_mcp_server_editor_construction_characterization.py` (Jira "Affected files").
- `function-complexity-caps.toml`: target cap lowered, helpers registered, each change with a
  ticket / measured value / reason comment (`doc/dev/function_complexity_gate.md`
  § Refactoring a Registered Function).

### Out of Scope

- Any behaviour change or bug fix (for example the headers table being first in the focus chain,
  FR-9, or the broad `except Exception` at `:522`). A bug found during the refactor becomes a
  separate Jira issue.
- The 16-parameter signature (PYPOST-1652), `_conflicting_server_for_port` (`:1346`,
  PYPOST-1569), every other `_McpServerEditor` / `McpServersDialog` method, `BuiltinCollectionCopy`,
  `LibraryMcpSourcePicker`, `McpServerHeadersTable`, `_ConfigureVariablesButton`.
- Splitting the module (PYPOST-1626), MVP / presenter extraction (PYPOST-1623), narrowing broad
  catches (PYPOST-1655), migrating the free-text WARNING to an event name (PYPOST-1668).
- The frozen gate fixture `tests/fixtures/complexity/mcp_servers_dialog_editor_init.py.txt` and
  `tests/test_check_function_complexity.py` (they pin the gate, not this module).
- Other DCF children and their registry entries; new log events or metrics.

### Functional Requirements

Line numbers are HEAD `eb78876b`. "Construction" means the `__init__` call until it returns.

- **FR-1 — Helpers.** Section builders are private methods of `_McpServerEditor` placed directly
  after `__init__`. `__init__` keeps its name, keyword-only 16-parameter signature, defaults,
  `-> None`, and calls `super().__init__(parent)` first. New names must not collide with
  existing members or Qt methods; the PYPOST-1672 plan names (`_init_state` ..
  `_apply_initial_state`) are all free today (`_build_ui` exists only on `McpServersDialog`).
- **FR-2 — Limits.** The target and every new helper measure `CC < 15` and `ND <= 3`.
- **FR-3 — Attributes.** After construction the same 46 instance attributes exist with the same
  values / types: `_id`, `_enabled`, `_create_environment`, `_get_environments`,
  `_copy_pending`, `_copy_closed`, `_existing_configurations`, `_last_port_error`, `_layout`,
  `_name`, `_host`, `_port`, `_server_type`, `_builtin_view`, `_collection`,
  `_collection_source`, `_builtin_collection`, `_library`, `_library_records`,
  `_library_collection`, `_library_selections`, `_library_picker`, `_library_profile`,
  `_library_variables`, `_library_variable_fields`, `_library_variable_types`,
  `_library_secret_names`, `_library_overlay`, `_library_profile_unavailable`,
  `_library_collection_stale`, `_target_library_id`, `_target_collection_path`,
  `_target_collection_identity`, `_library_listing_request`, `_library_manifest_request`,
  `_last_collection_source`, `_initializing`, `_environment`, `_environments_by_id`,
  `_upstream_url`, `_upstream_transport`, `_headers_table`, `_configure_variables_btn`,
  `_collection_copy`, `_copy_environment`, `_error`. The `QDialogButtonBox` stays local (no
  attribute). 19 of these names are read as attributes in `tests/test_mcp_*.py` (for example
  `_collection_source` 51 times, `_environment` 33, `_error` 21).
- **FR-4 — Identity and defaults.** Title `"Edit MCP server"` iff `configuration` else
  `"Add MCP server"`. `_id` = `configuration.id` or a new `uuid4` string; `_enabled` =
  `configuration.enabled` or `False`. Name = `(configuration.name or "")` or `""`; host =
  `configuration.host` or `default_host`; upstream URL = `(configuration.upstream_url or "")`
  or `""`. `_get_environments` = `get_environments` or a lambda returning `environments`;
  `_existing_configurations` = `list(existing_configurations or ())`.
- **FR-5 — Port.** `setRange(MIN_MCP_PORT, MAX_MCP_PORT)` before `setValue`. Edit: the saved
  port. New: `suggest_available_port(default_port, _existing_configurations)`; iff it differs
  from `default_port`, DEBUG `"mcp_server_editor_port_suggested preferred=%d suggested=%d"`
  (`:501`, args `default_port`, suggested) on logger `pypost.ui.dialogs.mcp_servers_dialog`.
  `_on_port_changed` is not run during construction, so a conflicting saved port shows no error.
- **FR-6 — Combos and built-in catalogue.** Server type items `("Local Collection", "local")`,
  `("Upstream Proxy", "proxy")`; source items `("Workspace collection", "workspace")`,
  `("Connected library", "library")`, `("Built-in", "builtin")`; transport items
  `("Streamable HTTP", "streamable_http")`, `("Server-Sent Events (SSE)", "sse")`.
  `_builtin_view` = `builtin_view` or a new `BuiltinCollectionView()`. `list_entries()` is called
  exactly once; any `Exception` is caught, WARNING `"Failed to load builtin collection entries:
  %s"` (`:523`, arg the exception) is logged, and the combo stays empty; a `BaseException`
  propagates. Each entry adds `f"{entry.name} (read-only)"` with the entry object as data and
  tooltip (role 3) `"This collection is shipped with PyPost and updated on application
  upgrade."`. Workspace collection and environment combos list `(name, id)` in input order;
  `_environments_by_id` maps the given `environments`. Library collection combo lists
  `library_selections` with label `name` or `path` or `"Library collection"` and the dict as
  data. `_library`, `_library_profile` start empty.
- **FR-7 — Library state.** `_library_picker` is a `LibraryMcpSourcePicker(library_service=...,
  worker_factory=library_worker_factory)` iff `library_service is not None`, else `None`.
  `_target_library_id` / `_target_collection_path` come from the configuration (else `None`);
  `_target_collection_identity` = `_selection_identity({...})` iff the configuration has a
  `library_id`, else `None`. Request ids start `None`; overlay, field and type maps empty.
- **FR-8 — Preselection** (before any editor slot is connected, so no handler runs). Edit only:
  server type `proxy` iff `server_type == "proxy"`, else `local`; then the first matching branch
  of `bundled_library` (source `builtin`; first entry whose `collection_path` — or the data
  itself — equals `library_collection_path` becomes current; no match keeps the first entry),
  `library_id` (source `library`; selecting the library id on the still empty combo is a no-op),
  `collection_id` (select it); then transport iff `upstream_transport` is truthy. Headers
  `set_data` iff `configuration.headers` is truthy. Environment target = `environment_id`, else
  `getattr(default_environment, "id", None)`; selected iff truthy. An unknown id leaves Qt's
  auto-selected first item (index 0) current; an empty combo stays at -1.
- **FR-9 — Layout and widget tree.** `_layout` is a `QFormLayout(self)` created before any
  widget. The headers table is created with parent `self` before any row is added, so it is the
  first widget in the focus chain (observed: headers table, Name … Environment, "Copy for
  editing", note, "Create editable copy …", error label, button box, Save, Cancel). 21 rows in
  this order: Name, Host, Port, Server Type, Collection Source, Collection, Built-in Collection,
  Connected Library, Library Collection, Library Profile, Library Variables (nested
  `QFormLayout`), configure-variables button (no label), Upstream URL, Transport, Custom
  Headers, Environment, `BuiltinCollectionCopy` button `"Copy for editing"` and note (added by
  its constructor), `"Create editable copy of paired environment"`, error label, Save | Cancel
  box. Configure button: `_ConfigureVariablesButton("Configure Variables…")`, `autoDefault`
  `False`, object name `pypost_mcp_server_configure_variables_button`. Copy-environment button
  `autoDefault` `False`. Headers table minimum height 140. Error label style
  `"color: #b00020;"`, word wrap on, empty text. `BuiltinCollectionCopy` receives
  `create_collection` and `get_collections` or a lambda returning `collections`.
- **FR-10 — Signal wiring.** Connections, in order: environment `currentIndexChanged` →
  `_on_environment_changed` (then called once directly, before the rows); configure button
  `clicked` → `_on_configure_variables_clicked`; copy-environment `clicked` →
  `_create_paired_environment`; built-in `currentIndexChanged` → `_refresh_copy_action`;
  `finished` → `_mark_copy_closed`; box `accepted` → `_accept_if_complete`, `rejected` →
  `reject`; then server type → `_on_server_type_changed`, source →
  `_on_collection_source_changed`, library → `_on_library_changed`, library collection →
  `_on_library_collection_changed`, profile → `_on_library_profile_changed`, port `valueChanged`
  → `_on_port_changed`. Each signal has exactly one editor slot; no other editor connection is
  added (`BuiltinCollectionCopy` keeps its own `button.clicked` → `copy`,
  `mcp_builtin_collection_copy.py:32`).
- **FR-11 — Initial sync.** `_initializing` becomes `True` with the library state and stays
  `True` through preselection, the environment call, rows, and wiring. Then, in order:
  `_on_server_type_changed()` (runs `_on_collection_source_changed` and the button-state update
  with `_initializing` `True`); `_last_collection_source` = current source data or
  `"workspace"`; `_initializing = False`; `_on_collection_source_changed()`; iff source is
  `library`, `_begin_library_listing()`; `_update_configure_variables_button_state()`. The
  configure button exists before the first state update (its `hasattr` guard must never skip).
  Observable results: `_get_environments` is called twice (once per `_refresh_copy_action`),
  `get_collections` never; headers table `set_environment` once (DEBUG `Bound environment …`
  from `pypost.ui.widgets.mcp_server_headers_table` iff an environment is current); with a
  picker and source `library`, exactly one `begin_library_listing` (INFO
  `mcp_library_discovery_started operation=libraries`), error text `"Loading connected
  libraries…"`. For local + library that first listing starts in the first
  `_on_collection_source_changed` pass (`:834`) inside the `_initializing` window, and the `:684`
  call does nothing; `:684` starts one only for a proxy server whose saved source is `library`,
  or after a synchronous worker cleared the request (then `begin_library_listing` runs twice and
  only then the FR-12 `ValueError` is raised, because the `:838` guard blocks the first
  completion); without a picker no listing and empty error; no `_populate_library_environment`,
  `prepare_library_collections`, or port check runs unless a worker completes synchronously.
  Visibility per mode follows `_on_server_type_changed` / `_on_collection_source_changed`
  (proxy: URL, transport, headers shown, source and collection rows hidden; built-in: built-in
  combo and both copy actions shown; library: environment hidden, library rows shown, configure
  button shown and enabled iff the selection has `manifest_variables`).
- **FR-12 — Exceptions and fallback.** Apart from FR-6, `__init__` catches nothing. An exception
  from `suggest_available_port`, `LibraryMcpSourcePicker`, `BuiltinCollectionCopy`, a handler,
  or a synchronously completing library worker (observed: `ValueError("library_invalid:
  connected library service cannot list collections")` from
  `LibraryMcpSourcePicker._list_manifest_collections` via `_on_libraries_loaded` →
  `prepare_library_collections`) propagates out of `__init__`. If `make check-complexity`
  were unavailable, AC-1 would be recorded as "unverifiable — no make target"; not expected.
- **FR-13 — Registry update.** Lower the target cap to its measured value; register each helper
  at its measured value (`cc <= 14`, `nd <= 3`) with `# Target: PYPOST-1722.`; caps are never
  raised; only this child's keys are touched.
- **FR-14 — Equivalence evidence.** The characterization tests (AC-2 plus the gaps below) pass
  on `eb78876b` before any production edit and pass unchanged after it, with the 13 files.

### Non-Functional Requirements

- **NFR-1 — No behaviour change**: same widgets, texts, data, defaults, row and focus order,
  visibility / enabled states, connections, collaborator calls in the same order and count,
  logs, and exceptions.
- **NFR-2 — Make-only**: all checks run through `make` targets (`AGENTS.md`).
- **NFR-3 — No regressions in gates**: mypy-baseline totals and `FILE_CAPS` do not increase (the
  module has no `FILE_CAPS` entry and 0 mypy-baseline entries; it stays without new errors; it
  has 1 `test-lint-baseline.json` mention, untouched).
- **NFR-4 — Co-location and narrow arguments**: helpers stay in `_McpServerEditor` next to
  `__init__` so PYPOST-1626 can move them as one block; builders take narrow arguments so
  PYPOST-1652 touches only the `__init__` head.
- **NFR-5 — Security**: no new log; existing logs keep carrying no header values or secrets.

### Main Entities (business view)

- **MCP server editor**: modal Add / Edit / legacy-conversion dialog for one server row.
- **Server kind**: local (workspace / connected library / built-in collection) or upstream proxy.
- **Saved configuration**: `McpServerConfiguration` being edited, or none for Add.
- **Collaborators**: built-in catalogue (`BuiltinCollectionView`), library service + worker
  factory (`LibraryMcpSourcePicker`), environment and collection creation owners and providers.
- **Callers**: `McpServersDialog._add` (`:266`, constructs at `:267`; reached from the Add button
  `:139` and legacy conversion `:166`) and `_edit` (`:302`, constructs at `:306`); type-only use
  in `pypost/ui/mcp_builtin_collection_copy.py:15,24`.

### Use Cases

1. The user clicks Add: the dialog opens as "Add MCP server" with a free port suggested.
2. The user edits a workspace, proxy, built-in, or library server: its saved values are
   preselected and only that kind's rows are visible.
3. The built-in catalogue fails to load: the dialog still opens, with an empty built-in list.
4. A library server opens: connected libraries start loading in the background.

### Existing Test Coverage

The 13 Jira files all pass at `eb78876b` (`make test PYTEST_ARGS=…`, 13 / 13). A static
call-graph scan finds 41 tests in 11 files that run the real constructor; 2 files reference the
class only to replace it with a fake (`test_mcp_persistence_diagnostics.py:278`,
`test_mcp_persistence_diagnostics_repro.py:356`), so they do not reach `__init__`.

- `test_mcp_builtin_collection_copy.py` (6): `:313`, `:368`, `:386`, `:438`, `:452`, `:487`.
- `test_mcp_builtin_dialog.py` (5): `:71`, `:147`, `:220`, `:306`, `:411` (read-only label,
  tooltip, built-in preselection).
- `test_mcp_builtin_paired_env.py` (5): `:148`, `:170`, `:186`, `:215`, `:247`.
- `test_mcp_builtin_upgrade_e2e.py` (1): `:89`.
- `test_mcp_library_collection_pypost_1280_repro.py` (9): `:323`, `:352`, `:403`, `:443`,
  `:478`, `:522`, `:546`, `:570`, `:677` (library identity, discovery cancel).
- `test_mcp_server_headers_table.py` (1): `:259`.
- `test_mcp_servers_dialog.py` (4): `:73`, `:90` (legacy environment preselection), `:138`,
  `:210`.
- `test_mcp_servers_dialog_variable_wizard_repro.py` (6): `:109` (object name), `:132`
  (configure button state), `:164`, `:211`, `:269`, `:314`.
- `test_mcp_standalone_execution_repro.py` (1): `:282`.
- `test_mcp_unique_port_persistence_repro.py` (1): `:143` (suggested port via `_add`).
- `test_mcp_unique_port_validation.py` (2): `:382`, `:431`.
- Gate only: `test_check_function_complexity.py` measures a frozen copy.
- **Gaps** (characterization covers them first): window title; the full 21-row label / widget
  order and focus chain; no test asserts the `:501` DEBUG or `:523` WARNING text, or
  `list_entries` raising; non-matching built-in path keeps index 0; proxy edit with headers and
  `sse` transport; `_initializing` / `_last_collection_source` final values; library picker
  present vs absent (one `begin_library_listing`, loading text, no listing without service);
  `_get_environments` called twice and `get_collections` never; `_on_environment_changed` once;
  no `_on_port_changed` for a conflicting saved port; unknown environment / collection ids;
  exception propagation; proxy edit with saved `library_id` and a picker (the `:684` listing
  path); the connection set of FR-10 (for example by emitting each signal once
  after construction with recording monkeypatched slots).
- **Deterministic testability**: construct in the module-scoped `qapp` fixture
  (`tests/conftest.py:30`, `QT_QPA_PLATFORM=offscreen` set at `:13`); never `exec()` or start an
  event loop, so no waits are needed; `pytestmark = pytest.mark.timeout(60)`. Inject a recording
  stub `builtin_view` (`list_entries` counter, optional raise, entries with `name`,
  `collection_path`, `environment_path`), a fake `library_service` plus a worker factory whose
  `start(callback)` records and never completes (a synchronous variant pins FR-12), and
  recording `get_environments` / `get_collections`. Read row order with
  `QFormLayout.itemAt(row, LabelRole / FieldRole / SpanningRole)`, the focus chain with
  `nextInFocusChain()`, visibility with `isHidden()` (the dialog is never shown), and logs with
  `caplog` on the two module loggers. A Step 1 probe run through `make test` confirmed these
  values for new, workspace, proxy, built-in, raising, and library (async, sync, no service)
  variants.

### Risks

- **Construction order is observable**: headers table parented before the rows (focus chain);
  `BuiltinCollectionCopy` must be built between the Environment row and the copy-environment row
  (its constructor adds two rows); environment slot connected after preselection and called once
  before the rows; all other slots after preselection; the configure button before the first
  button-state update.
- **`_initializing` window** (`:572` → `:682`) and the two `_on_collection_source_changed`
  passes; the flag gates `_on_library_changed` (`:838`) and the source-switch cancel (`:795`).
- **Qt auto-selection**: the first `addItem` on an empty combo makes index 0 current before any
  slot is connected; adding items after a connection would fire handlers.
- **Attribute names** read by other methods and 19 read by tests (FR-3).
- **Concurrent edits**: PYPOST-1626 (module split), PYPOST-1652 (parameter objects), PYPOST-1569
  (`_conflicting_server_for_port`), PYPOST-1623 (MVP extraction for `McpServersDialog`),
  PYPOST-1655 (broad catches), PYPOST-1668 (legacy log shapes), PYPOST-1309 (SOLID re-audit of
  this module); all To Do, none In Progress. Last module change `fb659017` (PYPOST-1561);
  re-check before Step 4.

## Q&A

- **Q:** Why refactor without a behaviour change? **A:** Epic PYPOST-1648 targets
  maintainability debt (`F-P1-003`); behaviour fixes are separate issues (Jira NFR-1).
- **Q:** Is PYPOST-1717 available? **A:** Yes, Done and merged at `024814c4`;
  `make complexity-report` at `eb78876b` reproduces 229 / 43 / 4.
- **Q:** Jira says 13 files construct the editor; is that exact? **A:** 13 files name it; 11
  construct the real editor, 2 replace it with a fake. All 13 must still pass unchanged.
- **Q:** Are Jira comments relevant? **A:** The issue has no comments (checked 2026-12-12).
