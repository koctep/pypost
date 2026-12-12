# PYPOST-1721: Decompose `MCPServerRegistry.reconcile_references` into per-kind checks

## Goals

Epic [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648) (audit PYPOST-1616 finding
`F-P1-003`, P1 — High) requires every product function to stay below `CC 15` and at `ND <= 3`.
`MCPServerRegistry.reconcile_references` (`pypost/core/mcp_server_registry.py:720`, span
720–888, 169 LOC, `CC 40`, `ND 4`) is hotspot row 5 (`DCF-5`). After the user deletes a
collection, environment, library, or built-in collection, it decides which persisted MCP
endpoints may keep serving and which must stop with a "missing ..." diagnostic. One loop handles
four server kinds (proxy, bundled built-in, library, workspace), repeats the optional-environment
check three times, and repeats the same stop-and-fail block four times.

Business value: maintainers can change the reference rule of one server kind without reading
the other three, while users, presenters, and operators see exactly the same kept / stopped
endpoints, status texts, signals, and logs. This is a behaviour-preserving refactor only.

**Implementation language**: Python.

## User Stories

- As a **maintainer**, I want one small reference check per server kind and one shared failure
  step, so that I can change one kind's rule in isolation.
- As a **reviewer**, I want `make check-complexity` to prove the limits, so that I do not have
  to count branches by hand.
- As a **user** who deletes a collection, environment, or library, I want the same endpoints to
  stop with the same "missing ..." text as before, and the others to keep running.

## Definition of Done

AC-n map 1:1 to the Jira acceptance criteria.

- **AC-1 — Complexity limits proven.** `MCPServerRegistry.reconcile_references` and every
  helper extracted from it (closures included) measure `CC < 15` and `ND <= 3` with
  `make check-complexity`. In `function-complexity-caps.toml` the target's cap is lowered to
  its new measured value and every helper is registered. The helper list from
  `make complexity-report MODULE=pypost/core/mcp_server_registry.py` is recorded in the
  roadmap. PYPOST-1717 is merged, so the "unverifiable — no make target" fallback (FR-10) does
  not apply.
- **AC-2 — Behaviour pinned before and after.** Characterization tests cover reconciliation
  outcomes per server kind: kind × environment (none / valid / invalid) × ids given vs lookup ×
  collection / library validity → kept vs failed, status text, return value, `stop` calls, and
  lookup call order. They are added before the refactor, pass on the original code, and pass
  unchanged after it. The 7 covering files (`test_mcp_server_registry.py`,
  `test_mcp_library_lifecycle.py`, `test_mcp_proxy_server.py`,
  `test_mcp_standalone_execution_repro.py`, `test_mcp_builtin_lifecycle.py`,
  `test_mcp_controls_presenter.py`, `test_env_mcp_signals_decoupled.py`) and the
  `McpControlsPresenter` callers pass unchanged.
- **AC-3 — No visible change.** Public signatures, signals, log event names, and IPC messages
  of `MCPServerRegistry` are unchanged.
- **AC-4 — Quality gates.** `make lint`, `make typecheck`, and `make check-baseline-metrics`
  exit 0; `make test` has no new failures; mypy-baseline totals and `FILE_CAPS` values do not
  increase.
- **AC-5 — Test hygiene.** New or changed tests use `@pytest.mark.timeout` and bounded waits
  (`do-testing`).
- **AC-6 — Ordering recorded.** The roadmap records that PYPOST-1717 (DCF-7, soft) was met,
  that this child lands before PYPOST-1626 (To Do) or follows its layout, and the overlap with
  PYPOST-1647.

## Task Description

### Problem

The loop body is an `if` chain over four kinds. Each kind computes its own validity flags
(environment, built-in collection, library, library collection, workspace collection) with
`ids given` vs `lookup` sub-branches, then either `continue`s or runs `stop` + `_set_status`
(failed) + `changed = True`. The optional-environment computation is an exact clone in three
kinds; the workspace kind uses a different (required) rule.

### Scope

- `pypost/core/mcp_server_registry.py`: split `reconcile_references` into private helpers of
  `MCPServerRegistry` placed directly after it (reference plan in
  `ai-tasks/PYPOST-1672/20-architecture.md` § DCF-5; final names in Step 2).
- New `tests/test_mcp_registry_reconcile_characterization.py` (Jira "Affected files").
- `function-complexity-caps.toml`: target cap lowered, helpers registered, each change with a
  ticket / measured value / reason comment (`doc/dev/function_complexity_gate.md`
  § Refactoring a Registered Function).

### Out of Scope

- Any behaviour change or bug fix (for example the `""` vs `None` environment asymmetry in
  FR-4 / FR-8, or the double `get_connection` call in FR-7). A bug found during the refactor
  becomes a separate Jira issue.
- `stop`, `_set_status`, `_ordinary_library_collection_resolves`, the existing
  `_missing_reference` (`:1230`), `refresh_collection`, `refresh_environment`, the presenters.
- Replacing the `getattr` access to `library_service` (PYPOST-1622), lock discipline
  (PYPOST-1647), moving signals (PYPOST-1621), splitting the module (PYPOST-1626).
- The frozen gate fixture
  `tests/fixtures/complexity/mcp_server_registry_reconcile_references.py.txt` and
  `tests/test_check_function_complexity.py` (they pin the gate, not this module).
- Other DCF children and their registry entries; new log events or metrics.

### Functional Requirements

- **FR-1 — Helpers.** Per-kind reference checks, the environment / collection validity rules,
  and the shared failure step live in private methods of `MCPServerRegistry` placed directly
  after `reconcile_references`. The target keeps its name, keyword signature
  `(valid_collection_ids: set[str] | None = None, valid_environment_ids: set[str] | None = None)
  -> bool`, docstring, and return / raise contract. New names must not collide with existing
  members: `_missing_reference` (`:1230`, used by `start`, `_reconfigure`,
  `refresh_collection`, `_rollback_reconfiguration`, with different texts such as
  `"library, manifest, collection, or profile"`) stays unchanged.
- **FR-2 — Limits.** The target and every new helper measure `CC < 15` and `ND <= 3` with
  `make check-complexity`.
- **FR-3 — Iteration and result.** One pass over the live `self._configurations.items()` in
  insertion order (no copy, no sort, no early exit). `changed` starts `False` and becomes
  `True` when any row fails; the method returns that `bool`. A row that passes is untouched: no
  `stop`, no status write, no signal. Kind order: `server_type == "proxy"` first, then truthy
  `bundled_library`, then truthy `library_id`, else workspace. (A bundled row always has
  `library_id == "pypost-examples"`, so the bundled check must stay before the library check.)
- **FR-4 — Optional environment rule** (proxy, bundled, library; exact clone ×3). With
  `valid_environment_ids` given: valid iff `not environment_id` or `environment_id in ids`; no
  lookup. Otherwise `_environment_lookup(environment_id)` is called once iff `environment_id`
  is truthy; valid iff `not environment_id` or the lookup result is not `None`. `""` counts as
  "no environment".
- **FR-5 — Proxy.** Only FR-4. Invalid → failure with missing `"environment"`.
- **FR-6 — Bundled built-in.** In order: if `environment_id is None` (not `""`), the DEBUG log
  of FR-9 (a); FR-4; then `self._builtin_view.list_entries()` is called exactly once for this
  row (not hoisted, also when the environment is invalid); collection valid iff
  `library_collection_path` is in the set of `entry.collection_path`. Both valid → kept.
  Otherwise failure with missing `"built-in collection"` if the collection is invalid (wins
  over the environment), else `"environment"`.
- **FR-7 — Library.** In order: if `environment_id is None`, the DEBUG log of FR-9 (b); FR-4
  (environment lookup before any library call); library and collection start invalid; only if
  `self.library_service is not None`: `getattr(library_service, "get_connection", None)`; if
  callable, library valid iff `get_connection(library_id) is not None`; only if the library is
  valid, collection valid iff `_ordinary_library_collection_resolves(configuration)` (which
  calls `get_connection` a second time). All three valid → kept. Otherwise missing is
  `"library"` if the library is invalid; else `"library collection"` with the DEBUG log of
  FR-9 (c) before `stop`; else `"environment"`.
- **FR-8 — Workspace.** Collection first, then environment; both are always evaluated (no
  short circuit between them). Collection: with `valid_collection_ids` given, valid iff
  `collection_id is not None` and in the ids; otherwise iff `collection_id is not None` and
  `_collection_lookup(collection_id) is not None` (lookup skipped when `None`). Environment:
  same rule with `valid_environment_ids` / `_environment_lookup` and `is not None` (required:
  `None` is invalid; `""` is looked up or matched, not treated as absent). Each id set is
  independent (one may be given, the other `None`). Both valid → kept. Otherwise missing
  `"collection"` if the collection is invalid (wins), else `"environment"`.
- **FR-9 — Failure step and logs.** On failure, in order: `self.stop(instance_id)`, then
  `self._set_status(instance_id, "failed",
  f"{instance_id} cannot run: missing {missing} for port {configuration.port}")`, then
  `changed = True`. Observable effect per failed row: `status_changed` emits
  `(id, "stopped", "")` from `stop`, then `(id, "failed", <text>)`; each `_set_status` stores
  the status, logs INFO, calls `_publish_instance_metrics()` (`set_mcp_server_instance_counts`
  when `_metrics` is set), then emits, so every failed row publishes metrics twice; INFO
  `mcp_registry_stop_requested` (thread mode only) and two INFO `mcp_registry_status`. Log
  calls of the method, verbatim, DEBUG, no `exc_info`, logger `pypost.core.mcp_server_registry`:
  - (a) `:764` `"mcp_registry_reconcile_standalone_bundled_server instance_id=%s "
    "skipping_environment_check=True"` with `instance_id`.
  - (b) `:801` `"mcp_registry_reconcile_standalone_library_server instance_id=%s "
    "library_id=%s skipping_environment_check=True"` with `instance_id`, `library_id`.
  - (c) `:837` `"mcp_registry_ordinary_library_collection_unresolved "
    "instance_id=%s library_id=%s"` with `instance_id`, `library_id`.
- **FR-10 — Exceptions and fallback.** The method catches nothing. An exception from a lookup,
  `list_entries`, `get_connection`, `_ordinary_library_collection_resolves`, `stop` (for
  example a re-raised `manager.stop_server` error, or `RuntimeError` on process-mode cleanup
  deadline), `_set_status`, or a `status_changed` slot propagates at once: the current row gets
  no `failed` status from this method, later rows are not visited, and nothing is returned.
  A slot that adds or removes `_configurations` keys raises `RuntimeError`; replacing an
  existing key's value does not raise, and later rows see the new value. If
  `make check-complexity` were unavailable, AC-1 would be recorded as "unverifiable — no make
  target"; not expected (PYPOST-1717 merged).
- **FR-11 — Registry update.** Lower the target cap to its measured value; register each
  helper at its measured value (`cc <= 14`, `nd <= 3`) with `# Target: PYPOST-1721.`; caps are
  never raised; only this child's keys are touched.
- **FR-12 — Equivalence evidence.** The characterization tests (AC-2 plus the gaps in
  § Existing Test Coverage) pass on `117eeeb5` before any production edit and pass unchanged
  after it, together with the 7 covering files.

### Non-Functional Requirements

- **NFR-1 — No behaviour change**: same kept / failed rows, status texts, signal sequence,
  `stop` calls, collaborator calls in the same order and count, logs, metrics publications
  (two per failed row), and exceptions.
- **NFR-2 — Make-only**: all checks run through `make` targets (`AGENTS.md`).
- **NFR-3 — No regressions in gates**: mypy-baseline totals and `FILE_CAPS` do not increase
  (the module has neither entry today; it stays without new mypy errors).
- **NFR-4 — Co-location**: helpers stay in `MCPServerRegistry` next to the target so
  PYPOST-1626 can move them as one block; no new module.
- **NFR-5 — Locking**: the method and its helpers take no lock (`stop` keeps its own);
  PYPOST-1647 owns lock discipline.
- **NFR-6 — Security**: logs keep carrying only ids; no environment values or paths.

### Main Entities (business view)

- **MCP server row**: persisted endpoint with id, port, kind, and references.
- **Server kind**: proxy (upstream URL + optional environment), bundled built-in (curated
  collection + optional environment), library (library + collection + optional environment),
  workspace (collection + required environment).
- **Reference sources**: workspace collections and environments (ids or lookups), connected
  libraries (`library_service`), curated built-in collections (`BuiltinCollectionView`).
- **Status**: `stopped` / `failed` with the "cannot run: missing ..." diagnostic.
- **Callers**: `McpControlsPresenter.refresh_tools` (`:214`) and `.reconcile_references`
  (`:234`, also reached from `on_environment_manager_closed`); both pass no arguments, so the
  lookup paths are the production path.

### Use Cases

1. The user deletes a workspace collection: its workspace endpoint stops with
   "missing collection"; library and built-in endpoints keep running.
2. The user deletes an environment: every endpoint that names it stops with
   "missing environment"; standalone library / built-in endpoints without one keep running.
3. A library is disconnected: its endpoints stop with "missing library"; a library whose
   collection file vanished stops with "missing library collection".
4. A curated built-in collection disappears: the endpoint stops with
   "missing built-in collection".

### Existing Test Coverage

- `test_mcp_server_registry.py:454`: workspace, lookup path, deleted collection → failed,
  `stop_server` once; the other row untouched (`MagicMock` managers, no qapp).
- `test_mcp_library_lifecycle.py:80`, `:127`, `:283`, `:338`: library kept (ids path), library
  collection unresolved → failed + log (c); workspace missing collection (ids path). Real
  servers on free ports.
- `test_mcp_builtin_lifecycle.py:61`, `:119`, `:419`, `:508`: bundled kept with unrelated
  collection ids; bundled environment deleted (ids path) → "missing environment"; workspace
  collection missing; stop / status logs. Real servers.
- `test_mcp_proxy_server.py:397`: proxy kept with valid environment id (ids path).
- `test_mcp_standalone_execution_repro.py:248`, `:361`: standalone library kept with empty id
  sets; log (b) asserted.
- `test_mcp_controls_presenter.py:293`, `test_env_mcp_signals_decoupled.py:214`, `:300`: callers
  only (mock registry).
- Gate only: `test_check_function_complexity.py` measures a frozen copy.
- **Gaps** (characterization covers them first): proxy failure and lookup path, proxy without
  environment; bundled lookup path, invalid built-in collection and its precedence over the
  environment, log (a), one `list_entries()` per bundled row even when the environment is
  invalid; library `library_service is None`, `get_connection` missing / not callable /
  returning `None` (→ "library", resolver not called), library valid + environment invalid
  (→ "environment"), lookup path, `get_connection` call count and order after the environment
  lookup; workspace environment failure, both invalid (→ "collection"), lookup order
  (collection then environment, both called), `None` collection id skips its lookup, mixed
  ids / lookup; `""` environment for optional kinds; return `False` with no rows; several rows
  in insertion order with mixed outcomes; `stopped` then `failed` signal pair; exception from
  a lookup or `stop` aborts the pass.
- **Deterministic testability**: construct the registry in default thread mode and never start
  a server, so `stop` only writes `stopped` and logs (no thread, port, or wait). Inject
  recording stubs for `collection_lookup`, `environment_lookup`, a fake `builtin_view`
  (`list_entries` counter returning entries with `collection_path`), and a fake
  `library_service` (`get_connection` recorder) appending to one shared call log; stub
  `_ordinary_library_collection_resolves` per instance with `monkeypatch` where the library
  layout is not under test. Record `status_changed` with a plain slot (direct connection,
  synchronous; no qapp needed, as `test_mcp_server_registry.py:454` shows); assert logs with
  `caplog` at DEBUG on `pypost.core.mcp_server_registry`. Configurations come from
  `McpServerConfiguration`; invalid-by-validator shapes (workspace `""` / `None` environment)
  need `model_copy(update=...)` or `model_construct`. No Qt widget is involved.

### Risks

- **Call order and count**: environment lookup before `get_connection`; `get_connection` only
  when `library_service` is set and the attribute is callable; the resolver only when the
  library is valid; one `list_entries()` per bundled row (do not hoist); workspace collection
  lookup before environment lookup with no short circuit.
- **Clone vs near-clone**: only the optional-environment rule of FR-4 is an exact clone; the
  workspace rule differs (`is not None`, required) and must not be merged into it.
- **Precedence of missing labels** and the exact status text (FR-6..FR-9).
- **Log placement**: (a) / (b) before the environment check, (c) before `stop`; `None` vs `""`
  gating of (a) / (b).
- **Name collision**: reusing `_missing_reference` would break 4 callers (FR-1).
- **Live iteration**: snapshotting `_configurations` would change behaviour when a slot adds or
  removes keys (today `RuntimeError`) or replaces a value (today later rows see it); keep
  iterating the live dict.
- **Concurrent edits**: PYPOST-1626 may split the module (land first or follow its layout;
  caps never raised); PYPOST-1622 replaces the `getattr` at `:823`; PYPOST-1647 overlaps on
  `stop` locking. None is In Progress. Last module change `ab9f7ee4` (PYPOST-1565); re-check
  before Step 4.
- **Test flakiness**: existing suites start real servers on free ports; the new suite must not.

## Q&A

- **Q:** Why refactor without a behaviour change? **A:** Epic PYPOST-1648 targets
  maintainability debt (`F-P1-003`); behaviour fixes are separate issues (Jira NFR-1).
- **Q:** Is PYPOST-1717 available? **A:** Yes, merged at `024814c4`;
  `make complexity-report` at `117eeeb5` reproduces 169 / 40 / 4.
- **Q:** Are PYPOST-1654 / PYPOST-1655 (logging / broad catches) affected? **A:** No: the
  method has no `try` and no ERROR / WARNING log; the PYPOST-1672 notes list only PYPOST-1626,
  PYPOST-1647, and PYPOST-1621 for this row.
- **Q:** Are Jira comments relevant? **A:** The issue has no comments (checked 2026-12-11).
