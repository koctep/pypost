# PYPOST-1721: Decompose `MCPServerRegistry.reconcile_references` into per-kind checks

## Research

- Input: `ai-tasks/PYPOST-1721/10-requirements.md` (FR-1..FR-12, NFR-1..NFR-6, AC-1..AC-6),
  approved at Step 1. Every invariant there is binding for this design.
- Code read at detached HEAD `117eeeb5`: `pypost/core/mcp_server_registry.py`,
  `reconcile_references` at lines 720-888; collaborators `stop` (`:301`), `upsert` (`:181`,
  calls `_validate_available_port`), `_ordinary_library_collection_resolves` (`:1181`, calls
  `get_connection` itself), `_missing_reference` (`:1230`, out of scope), `_set_status`
  (`:1695`, store → INFO → `_publish_instance_metrics` → emit). Constructor: keyword-only
  `collection_lookup`, `environment_lookup`, `metrics`, `library_service` (untyped),
  `builtin_view`, `execution_mode="thread"`.
- Baseline `make complexity-report MODULE=pypost/core/mcp_server_registry.py`:
  `reconcile_references` 169 / 40 / 4 (LOC / CC / ND); 72 qualnames in the module. Registry: only
  `...::MCPServerRegistry.reconcile_references` (`cc = 40`, `nd = 4`, `# Target: PYPOST-1721.`).
  Other over-limit functions of the module (`stop` 21 / 3, `refresh_collection` 18 / 4,
  `_reconfigure_process` 20 / 4, `_validate_replacement_references` 13 / 4) are unregistered and
  out of scope, so the red test must not assert the whole module.
- Reference plan `ai-tasks/PYPOST-1672/20-architecture.md` § DCF-5 (optional / required
  environment helpers, one helper per kind, kind dispatch, shared fail helper). Adopted with two
  changes: the dispatch is **not** named `_missing_reference` (name clash, FR-1), and the two
  workspace rules share one parameterised `_required_reference_resolves` (exact clone except the
  id set and lookup).
- Name check: no member of the module contains `unresolved_reference`, `_reference_resolves`,
  `_environment_resolves`, or `_connection_resolves`; the new names never contain the substring
  `_missing_reference`, so `grep` for the existing helper stays unambiguous.
- Gate rules (`doc/dev/function_complexity_gate.md`): `+1` per `if`, conditional expression,
  `for`; `+(n-1)` per `BoolOp`; comprehensions add no depth. Last module change `ab9f7ee4`
  (PYPOST-1565). Patterns: Extract Method, Replace Nested Conditional with
  Guard Clauses, Parameterize Method (Fowler); characterization before a legacy refactor
  (Feathers). The measuring tool is in-repo; no external research is needed.

## Implementation Plan

1. **Step 3** — add the characterization suite (green on `117eeeb5`) and the red complexity test
   (below). No production edit.
2. **Step 4** — re-check `git log` on the module and the registry (PYPOST-1626, PYPOST-1622,
   PYPOST-1647, PYPOST-1621); run `make complexity-report` (before); extract in this order,
   running the characterization suite after each: `_fail_unresolved_reference`,
   `_optional_environment_resolves`, `_required_reference_resolves`,
   `_library_connection_resolves`, the four per-kind helpers, `_unresolved_reference`; shrink
   the loop; report again (after); update the registry (§ Registry plan); record the measured
   helper list and AC-6 ordering in the roadmap; run `make check-complexity`, `make lint`,
   `make typecheck`, `make check-baseline-metrics`, `make test`.
3. Steps 5-8 as usual; Step 8 updates the owner row in `doc/dev/function_complexity_gate.md`
   (`reconcile_references` → Done with measured values).

**Mandatory — Failing Repro (next Step 3):** behaviour-preserving refactor, but not `N/A`:
production code changes and AC-1 is checkable. `td-25` forbids `xfail` / `skip`, so Step 3
delivers two files (as PYPOST-1718..PYPOST-1720):

- **Characterization suite (green)** —
  `tests/test_mcp_registry_reconcile_characterization.py` (new; the 7 covering files stay
  unchanged, AC-2). Passes on `117eeeb5` and unchanged after Step 4 (FR-12). Calls only the
  public `reconcile_references`; no server, port, thread, or qapp. Cases in § Test plan.
- **Red element** — `tests/test_mcp_registry_reconcile_complexity.py`. Loads
  `scripts/check_function_complexity.py` in-process (same loader as
  `tests/test_mcp_worker_main_complexity.py`) and asserts:
  1. `MCPServerRegistry.reconcile_references` measures `cc < 15`, `nd <= 3`, and its registry
     cap is `cc < 15`, `nd <= 3`;
  2. every measured qualname not in the frozen 72-name baseline set at `117eeeb5` (listed in
     the test) has a registry key, is `cc < 15` / `nd <= 3`, is `<=` its cap; at least one
     such qualname exists;
  3. `MCPServerRegistry._missing_reference` still exists (FR-1). "Untouched" is a Step 4
     review check: the diff from `117eeeb5` has no hunk inside `_missing_reference` (its
     LOC / CC / ND is 13 / 6 / 1, within caps and correctly unregistered). "Only this
     child's keys" (FR-11) stays a review check under the gate doc's Ratchet Policy, not a
     test assertion, so later splits and PYPOST-1626 do not break the test.

  It fails now for the intended reason (target 40 / 4, cap 40 / 4, no helper) and passes after
  Step 4. Module-level `pytestmark = pytest.mark.timeout(30)`.

Sequencing: research (this step) → characterization green + gate test red (Step 3) → helpers and
registry (Step 4) until both are green and the characterization file is unchanged.

## Architecture

### Module diagram

```mermaid
flowchart TD
    R["reconcile_references(ids...) -> bool: live loop, changed, return"]
    R --> U["_unresolved_reference: kind dispatch -> str | None"]
    R --> F["_fail_unresolved_reference: stop + _set_status failed"]
    U --> P["_proxy_unresolved_reference"]
    U --> B["_bundled_unresolved_reference"]
    U --> L["_library_unresolved_reference"]
    U --> W["_workspace_unresolved_reference"]
    P --> O["_optional_environment_resolves (FR-4)"]
    B --> O
    L --> O
    B --> BV["_builtin_view.list_entries()"]
    L --> C["_library_connection_resolves (getattr get_connection)"]
    L --> OL["_ordinary_library_collection_resolves (unchanged)"]
    W --> Q["_required_reference_resolves (static, x2)"]
    F --> S["stop (unchanged)"] & ST["_set_status (unchanged)"]
```

### Placement and contracts

- All helpers are private methods of `MCPServerRegistry`, placed directly after
  `reconcile_references` in the order of the table below, before `refresh_environment`
  (FR-1, NFR-4). No new module, import, lock (NFR-5), log event, or metric.
- A per-kind helper returns the **missing label** (`"environment"`, `"built-in collection"`,
  `"library"`, `"library collection"`, `"collection"`) or `None` when the row is kept. `None`
  means "untouched": no `stop`, no status, no signal.
- Collaborators are read as `self.<attr>` at call time (`self._environment_lookup`,
  `self._collection_lookup`, `self._builtin_view`, `self.library_service`, `self.stop`,
  `self._ordinary_library_collection_resolves`), so instance-level monkeypatching keeps working.
- No `try` anywhere: every exception propagates unchanged (FR-10).

### Target after the split

```python
def reconcile_references(
    self,
    valid_collection_ids: set[str] | None = None,
    valid_environment_ids: set[str] | None = None,
) -> bool:
    """<docstring verbatim>"""
    changed = False
    for instance_id, configuration in self._configurations.items():
        missing = self._unresolved_reference(
            instance_id, configuration, valid_collection_ids, valid_environment_ids
        )
        if missing is None:
            continue
        self._fail_unresolved_reference(instance_id, configuration, missing)
        changed = True
    return changed
```

### Helpers

Line numbers refer to `mcp_server_registry.py` at `117eeeb5`. CC / ND are estimates under the
gate rules; Step 4 measures them. `cfg` = `configuration: McpServerConfiguration`;
`env_ids` / `coll_ids` = `set[str] | None`.

| Helper (signature) | Responsibility | Original lines | Est. CC / ND |
| --- | --- | --- | --- |
| `reconcile_references(self, valid_collection_ids=None, valid_environment_ids=None) -> bool` | Unchanged name, keyword signature, docstring; `changed = False`; one pass over live `self._configurations.items()`; per row: label → `continue` on `None`, else fail + `changed = True`; `return changed` | 720-733, 758, 796, 852, 887-888 | 3 / 2 |
| `_unresolved_reference(self, instance_id: str, cfg, coll_ids, env_ids) -> str \| None` | Kind dispatch in FR-3 order: `server_type == "proxy"` → proxy; truthy `bundled_library` → bundled; truthy `library_id` → library; else workspace. Guard `if`s, each `return self._<kind>_unresolved_reference(...)` | 734, 762, 799, 855 | 4 / 1 |
| `_proxy_unresolved_reference(self, cfg, env_ids) -> str \| None` | `None` if `_optional_environment_resolves` else `"environment"` (FR-5) | 734-750 | 2 / 1 |
| `_bundled_unresolved_reference(self, instance_id: str, cfg, env_ids) -> str \| None` | `if cfg.environment_id is None:` DEBUG (a) verbatim; `env_valid = _optional_environment_resolves(...)`; `curated_paths = {e.collection_path for e in self._builtin_view.list_entries()}` (once per row, always, not hoisted); `coll_valid = cfg.library_collection_path in curated_paths`; both → `None`; `return "built-in collection" if not coll_valid else "environment"` (FR-6) | 762-787, 789 | 5 / 1 |
| `_library_unresolved_reference(self, instance_id: str, cfg, env_ids) -> str \| None` | `if cfg.environment_id is None:` DEBUG (b) verbatim; `env_valid` (FR-4, before any library call); `lib_valid = _library_connection_resolves(cfg)`; `coll_valid = False`; `if lib_valid: coll_valid = self._ordinary_library_collection_resolves(cfg)`; all three → `None`; `if not lib_valid: return "library"`; `if not coll_valid:` DEBUG (c) verbatim, `return "library collection"`; `return "environment"` (FR-7) | 799-821, 826-844 | 8 / 1 |
| `_workspace_unresolved_reference(self, cfg, coll_ids, env_ids) -> str \| None` | `coll_valid = _required_reference_resolves(cfg.collection_id, coll_ids, self._collection_lookup)`; then, as a separate statement (no short circuit), `env_valid = _required_reference_resolves(cfg.environment_id, env_ids, self._environment_lookup)`; both → `None`; `return "collection" if not coll_valid else "environment"` (FR-8) | 855-878, 880 | 4 / 1 |
| `_optional_environment_resolves(self, cfg, env_ids) -> bool` | FR-4 exact clone ×3: `environment_id = cfg.environment_id`; `if not environment_id: return True` (`None` and `""`); `if env_ids is not None: return environment_id in env_ids`; `return self._environment_lookup(environment_id) is not None` (one lookup, only when truthy) | 735-746, 769-780, 807-818 | 3 / 1 |
| `@staticmethod _required_reference_resolves(reference_id: str \| None, valid_ids: set[str] \| None, lookup: Callable[[str], object]) -> bool` | FR-8 required rule: `if reference_id is None: return False` (no lookup; `""` is not absent); `if valid_ids is not None: return reference_id in valid_ids`; `return lookup(reference_id) is not None` | 855-875 | 3 / 1 |
| `_library_connection_resolves(self, cfg) -> bool` | `if self.library_service is None: return False`; `get_connection = getattr(self.library_service, "get_connection", None)` (the PYPOST-1622 line moves here); `if not callable(get_connection): return False`; `return get_connection(cfg.library_id) is not None` (first `get_connection` call) | 820-825 | 3 / 1 |
| `_fail_unresolved_reference(self, instance_id: str, cfg, missing: str) -> None` | `self.stop(instance_id)`; then `self._set_status(instance_id, "failed", f"{instance_id} cannot run: missing {missing} for port {cfg.port}")` (FR-9); uses the loop's `cfg` object, not a re-read | 751-757, 788-795, 845-851, 879-886 | 1 / 0 |

Totals: target `CC 40 → ~3`, `ND 4 → 2`; every helper `CC <= 8`, `ND <= 1` (limits `< 15`,
`<= 3`). The three DEBUG logs stay in place with byte-identical format strings and argument
order; only `funcName` / `lineno` record attributes change (not part of any format).

### Invariants preserved

| Invariant | How it is kept |
| --- | --- |
| Kind order (FR-3) | `_unresolved_reference` tests proxy → bundled → library → workspace; bundled rows (`library_id == "pypost-examples"`) never reach the library helper |
| Live iteration, no snapshot (FR-3, FR-10) | Loop stays in the target over `self._configurations.items()`; adding / removing a key in a slot still raises `RuntimeError`; replaced values are seen by later rows |
| `changed` / return (FR-3) | Set only after `_fail_unresolved_reference` returns; `False` for no rows or all kept |
| Kept row untouched (FR-3) | Label `None` → `continue` before any side effect |
| Optional env rule (FR-4) | One helper, `not environment_id` short-circuits the lookup and treats `""` as absent |
| Bundled order (FR-6) | Log (a) only for `None` → env check → one `list_entries()` per row (also when env invalid) → label precedence collection > environment |
| Library order and counts (FR-7) | Log (b) → env lookup → `getattr` only if service set → `get_connection` only if callable → resolver only if library valid (second `get_connection` inside it) → precedence library > library collection (+ log (c)) > environment |
| Workspace (FR-8) | Collection then environment, both always evaluated; `None` skips its own lookup only; each id set independent |
| Failure step (FR-9) | `stop` then one `_set_status("failed", text)`; signals `stopped` → `failed`; two metrics publications per failed row (from unchanged `stop` / `_set_status`); log (c) emitted before `stop` |
| Exact status text (FR-9) | One f-string `"{id} cannot run: missing {missing} for port {port}"`; proxy's split literal yields the same text with `missing = "environment"` |
| No exception handling (FR-10) | No `try`; an exception leaves the row without `failed` and skips later rows |
| `_missing_reference` untouched (FR-1) | Not called, renamed, or moved; test asserts it exists; Step 4 review checks the diff has no hunk inside it |
| Public contract (AC-3) | Target signature / docstring / return unchanged; all new names private |

### Registry plan (`function-complexity-caps.toml`)

Only this child's keys change. Values are estimates; Step 4 writes the **measured** values.

- Lower `pypost/core/mcp_server_registry.py::MCPServerRegistry.reconcile_references` from
  `40 / 4` to the measured value (est. 3 / 2); comment `# PYPOST-1721: lowered 40 / 4 -> <cc> /
  <nd> after per-kind reference split (base 117eeeb5).`; keep `# Target: PYPOST-1721.`
- Add one key per helper, directly after the target entry: `MCPServerRegistry.
  _unresolved_reference`, `._proxy_unresolved_reference`, `._bundled_unresolved_reference`,
  `._library_unresolved_reference`, `._workspace_unresolved_reference`,
  `._optional_environment_resolves`, `._required_reference_resolves`,
  `._library_connection_resolves`, `._fail_unresolved_reference` (9 keys), each with
  `# PYPOST-1721: extracted from reconcile_references; measured <cc> / <nd> (base 117eeeb5).`
  and `# Target: PYPOST-1721.`
- No other key of the module is added; `_missing_reference`,
  `_ordinary_library_collection_resolves`, `stop`, `refresh_collection` stay unregistered.

### Test plan

Step 3 file `tests/test_mcp_registry_reconcile_characterization.py`; module-level
`pytestmark = pytest.mark.timeout(30)`; no waits, no ports, no qapp.

Harness (all in the test file):

- One shared `events: list[tuple]` records every observable step in order.
- `collection_lookup(id)` / `environment_lookup(id)`: append `("collection", id)` /
  `("environment", id)`, return a sentinel object for known ids, `None` otherwise, or raise a
  configured exception.
- `FakeBuiltinView.list_entries()`: appends `("list_entries",)`, returns
  `SimpleNamespace(collection_path=p)` items. `FakeLibraryService.get_connection(id)`: appends
  `("get_connection", id)`, returns a record (`SimpleNamespace(local_path=None)`) or `None`;
  variants: service `None`, no `get_connection` attribute, non-callable `get_connection = 5`.
  No `resolve_path` attribute.
- `_ordinary_library_collection_resolves` replaced per instance via `monkeypatch.setattr` with
  a recorder appending `("resolves", cfg.id)` and returning a configured `bool`, except in CH-6.
- `registry.stop` wrapped per instance (appends `("stop", id)`, then calls the real bound
  `stop`); `status_changed.connect(slot)` appends `("status", id, state, message)` (direct,
  synchronous); `metrics=FakeMetrics()` appends `("metrics", counts)`; a handler on logger
  `pypost.core.mcp_server_registry` appends `("log", levelname, getMessage())`; `caplog` at
  DEBUG checks `exc_info is None`.
- Registry: `MCPServerRegistry(collection_lookup=..., environment_lookup=...,
  metrics=..., library_service=..., builtin_view=...)` in default thread mode; rows added with
  `upsert` after `monkeypatch.setattr(registry, "_validate_available_port", lambda c: None)`
  (no OS port probe), or written into `registry._configurations` for validator-forbidden
  shapes (`model_construct` / `model_copy(update=...)`); `events.clear()` after seeding.

| ID | Case | Asserts | FR |
| --- | --- | --- | --- |
| CH-1 | No rows; rows all kept | `False`; no `stop` / `status` / `metrics` events | FR-3 |
| CH-2 | Proxy: env `None` / `""` / known / unknown × ids given / lookup | kept vs failed `"<id> cannot run: missing environment for port <port>"`; lookup only on lookup path with truthy id; none for `None` / `""` | FR-4, FR-5 |
| CH-3 | Bundled: env `None` / `""` / known / unknown × ids / lookup × curated path present / absent | log (a) only for `None` (not `""`), before the env lookup and `list_entries`; exactly one `("list_entries",)` per bundled row, also when env invalid; label `"built-in collection"` wins over `"environment"` | FR-4, FR-6, FR-9 |
| CH-4 | Library: service `None`; no attr; non-callable; `get_connection` → `None` | `"library"`; resolver not called; `get_connection` called once with `library_id`, after the env lookup, only in the last variant | FR-7 |
| CH-5 | Library: connection ok + resolver `False` (env valid and invalid); connection ok + resolver `True` + env invalid; all valid; env `None` | `"library collection"` with log (c) before `("stop", id)` in both env variants; `"environment"`; kept; log (b) with `instance_id`, `library_id` before any lookup | FR-7, FR-9 |
| CH-6 | Library with the real resolver (`library_selection` set, record `local_path=None`) | `get_connection` called twice in order, then `"library collection"` + log (c) | FR-7 |
| CH-7 | Workspace: ids / lookup / mixed (one set `None`); collection invalid; env invalid; both invalid; `collection_id None` and `environment_id None` / `""` via `model_construct` | `("collection", id)` before `("environment", id)`, both called even when the collection is invalid; `None` skips its own lookup only; `""` env looked up / matched; labels `"collection"` (wins) / `"environment"` | FR-8 |
| CH-8 | Kind order: proxy row with `bundled_library=True` and `library_id`; bundled row with `library_service` set | proxy rule only (no `list_entries`, no `get_connection`); bundled rule only (no `get_connection`, no resolver) | FR-3 |
| CH-9 | Four rows (kept, failed, kept, failed) in insertion order | `True`; per failed row, ignoring `log` events, exactly `stop` → `metrics` → `status(stopped, "")` → `metrics` → `status(failed, text)`; INFO `mcp_registry_stop_requested` and two `mcp_registry_status`; kept rows produce no event besides their lookups | FR-3, FR-9 |
| CH-10 | Exceptions: env lookup, `list_entries`, `get_connection`, resolver, wrapped `stop` raising on row 2 of 3 | exception propagates; row 1 effects present; row 2 has no `failed` status; row 3 has no event | FR-10 |
| CH-11 | Live dict: `failed` slot adds a key; `failed` slot replaces row 3's value with a new port | `RuntimeError`; replaced row evaluated from the new value (status text carries the new port) | FR-3, FR-10 |

Step 2 review additions (binding for Step 3):

- **CH-5 (library environment `""`)**: a library row with environment `""`: no DEBUG log (b),
  no environment lookup, row kept (pins the `None` vs `""` gate for library rows; CH-2 and
  CH-3 pin it for proxy and bundled).
- **CH-10 (`_set_status` raises)**: a `FakeMetrics` that raises on the `failed` publication:
  the exception propagates, nothing is returned, and the next row gets no event (FR-10).
- **Raising slot (Q&A)**: not tested. PySide6 does not pass slot exceptions back out of
  `emit`, so FR-10's slot clause is a known difference from runtime behaviour; the path is
  unchanged by this refactor.

Not pinned: a raising `status_changed` slot (PySide6 slot-exception handling is
binding-specific and `_set_status` / emission are unchanged). Existing suites run unchanged in
Step 4: the 7 covering files and `tests/test_check_function_complexity.py` (frozen fixture).

### Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Name clash with `_missing_reference` (4 callers, other texts) | New names use `unresolved_reference` / `_resolves`; test asserts `_missing_reference` exists; Step 4 review checks no hunk inside it |
| `list_entries()` hoisted out of the loop or skipped when env invalid | Called inside `_bundled_unresolved_reference` unconditionally; CH-3 counts calls per row |
| Library call order (env before `get_connection`, resolver only if valid) | Statement order in `_library_unresolved_reference`; CH-4..CH-6 |
| Optional and required env rules merged | Two helpers with different guards (`not id` vs `is None`); CH-2, CH-7 |
| Workspace short circuit introduced | Two separate assignments, then the `and`; CH-7 |
| Log (c) moved after `stop` | Emitted inside the library helper before returning the label; CH-5 |
| Loop iterates a copy | Loop stays verbatim in the target; CH-11 |
| PYPOST-1626 module split | Not started (To Do); helpers form one block after the target so the split moves them together; if it lands first, follow its layout and move registry keys accordingly (caps never raised) |
| PYPOST-1622 `getattr` at `:823` | Moves verbatim into `_library_connection_resolves`; PYPOST-1622 then edits one 3-CC helper; record the new line in the roadmap at Step 4 |
| PYPOST-1647 lock discipline | No lock added; `stop` keeps its own |
| mypy (`library_service` untyped, `lookup` callable) | `lookup: Callable[[str], object]` accepts both typed lookups; `make typecheck` in Step 4; module has no baseline entry |

### Alternatives considered

- **Dispatch named `_missing_reference` (PYPOST-1672 sketch)** — collides with the existing
  helper (FR-1). Rejected.
- **Per-kind helpers that also stop and set status** — would spread the fail block four times
  and move `changed` handling; returning a label keeps one fail step. Rejected.
- **Two workspace helpers (`_workspace_collection_valid`, `_required_environment_valid`)** —
  exact clones except id set and lookup; one static helper with a `lookup` parameter is
  smaller. Rejected.
- **Dispatch table keyed by kind** — kind is derived from three fields in priority order, not
  one key; a table would need its own resolver. Rejected.
- **Inline proxy check in the dispatch** — saves one method but breaks the one-helper-per-kind
  symmetry the story asks for. Rejected.

## Q&A

- **Q:** Why is Step 3 not `N/A`? **A:** Production code changes and AC-1 is checkable; `td-25`
  forbids `xfail` / `skip`, so the red part is the complexity assertion while the
  characterization suite stays green (FR-12).
- **Q:** Why does the red test use a frozen baseline set instead of "every function"? **A:**
  `stop`, `refresh_collection`, `_reconfigure_process`, and `_validate_replacement_references`
  exceed the limits today and belong to other work; asserting them would make the test
  unpassable by this child.
- **Q:** Why does the characterization suite wrap `stop` instead of stubbing it? **A:** The real
  `stop` emits the `stopped` signal and publishes metrics; wrapping records the call order
  while keeping those effects observable (FR-9).
- **Q:** Do moved log calls change output? **A:** Only `funcName` / `lineno`; message, level,
  logger name, and arguments are unchanged (FR-9).
