# PYPOST-1720: Decompose `worker_main` into per-message IPC dispatch handlers

## Research

- Input: `ai-tasks/PYPOST-1720/10-requirements.md` (FR-1..FR-12, NFR-1..NFR-6, AC-1..AC-6),
  approved at Step 1. Every invariant there is binding for this design.
- Code read at detached HEAD `3632f8e5`: `pypost/core/mcp_worker_process.py` (363 LOC),
  `worker_main` at lines 149-357; `_run_uvicorn` (70-146, out of scope) receives the sender as
  its 5th argument and writes `stop_flag["server"]`; `pypost/core/mcp_worker_ipc.py`
  (`message_type` always returns a `str`, `""` when missing).
- Baseline `make complexity-report MODULE=pypost/core/mcp_worker_process.py`: `worker_main`
  209 / 45 / 5 (LOC / CC / ND), `worker_main.<locals>._send_ipc` 6 / 2 / 2; the other 5 defs
  are `CC <= 4`, `ND <= 2` and unregistered. Registry: `worker_main` 45 / 5 and
  `worker_main.<locals>._send_ipc` 2 / 2, both `Target: PYPOST-1720`.
- Reference plan `ai-tasks/PYPOST-1672/20-architecture.md` § DCF-3: `_WorkerSession`,
  `receive`, `check_version`, dispatch table, per-message handlers, `_proxy_settings`,
  `_build_impl`. Adopted with the changes justified below.
- Gate rules (`doc/dev/function_complexity_gate.md`): each `x or y` is a `BoolOp` (`+1`); a
  conditional expression `+1`; lambda bodies count toward the enclosing `def`; `with` / `try`
  add depth; `try` adds no `CC`, each `except` `+1`. The `START` branch alone holds 9 `or`
  defaults, so they must be spread over helpers.
- Gates: no `FILE_CAPS` entry (`scripts/audit_baseline_metrics.py`) and no `mypy-baseline.json`
  entry for this module, so every helper must type-check clean. mypy has no
  `warn_unreachable`, so `return True` after `os._exit(1)` is accepted.
- Patch points used by existing tests (must stay module-global lookups at call time):
  `mcp_worker_process._run_uvicorn` (`test_pypost_1563_failing_repro.py:107`, `:464`;
  `test_mcp_ipc_protocol_version_repro.py:319`). The supervisor imports `worker_main` by name
  (`mcp_process_supervisor.py:23`, spawn at `:266`, `:1119`).
- Logging: the worker's `basicConfig` default format and the app format (`pypost/main.py:38`)
  carry no `funcName` / `lineno`; moved log calls change only those record attributes.
- Last module change `ab9f7ee4` (PYPOST-1565). Patterns: Extract Function, Replace Conditional
  with a dispatch table, Introduce Parameter Object (Fowler, *Refactoring*); characterization
  tests before a legacy refactor (Feathers). The measuring tool is in-repo; no external
  research is needed.

## Implementation Plan

1. **Step 3** — add the characterization suite (green on `3632f8e5`) and the red complexity test
   (§ Failing Repro). No production edit.
2. **Step 4** — re-check `git log` on the module and the registry (PYPOST-1660 / PYPOST-1661);
   run `make complexity-report` (before); extract in this order, running the characterization
   suite after each: `_WorkerSession` state + `send`, loop (`run` / `_step`), `_handle` +
   `_reject_version`, then one handler per message type, then `_snapshot_fields`,
   `_proxy_settings`, `_build_impl`; report again (after); update the registry (§ Registry
   plan); record the measured helper list, the new line of the `mcp_worker_update_tools_failed`
   ERROR (PYPOST-1654 `TD-9`) and AC-6 ordering in the roadmap; run `make check-complexity`,
   `make lint`, `make typecheck`, `make check-baseline-metrics`, `make test`.
3. Steps 5-8 as usual; Step 8 updates the owner row in `doc/dev/function_complexity_gate.md`
   (`worker_main` → Done with measured values; `_send_ipc` key replaced).

**Mandatory — Failing Repro (next Step 3):** behaviour-preserving refactor, but not `N/A`:
production code changes and AC-1 is checkable. `td-25` needs a red test and forbids `xfail` /
`skip`, so Step 3 delivers two files (as PYPOST-1718 / PYPOST-1719):

- **Characterization suite (green)** — `tests/test_mcp_worker_main_characterization.py` (new;
  the 2 covering files stay unchanged, AC-2). Passes on `3632f8e5` and unchanged after Step 4
  (FR-12). It calls `worker_main(fake_conn)` directly in the test thread; no subprocess, port,
  pipe, or uvicorn. Cases in § Test plan.
- **Red element** — `tests/test_mcp_worker_main_complexity.py`. Loads
  `scripts/check_function_complexity.py` in-process (`importlib`, same as
  `tests/test_websocket_transport_complexity.py`) and asserts:
  1. every function measured in the live module has `cc < 15` and `nd <= 3`;
  2. the registry entry `...::worker_main` has `cc < 15`, `nd <= 3`; no registry key and no
     measured qualname starts with `worker_main.<locals>.`;
  3. every measured qualname not in the 7-name baseline set at `3632f8e5` (`_debug_ipc_allowed`,
     `_SnapshotStore.__init__`, `_SnapshotStore.update`, `_run_uvicorn`,
     `_run_uvicorn.<locals>.startup_with_notify`, `worker_main`,
     `worker_main.<locals>._send_ipc`) has a registry key, at least one such qualname exists,
     and each measured value is `<=` its cap.

  It fails now for the intended reason (`worker_main` measures and is capped at 45 / 5; the
  `_send_ipc` closure and key exist; no helper exists) and passes after Step 4. Module-level
  `pytestmark = pytest.mark.timeout(30)`.

Sequencing: research (this step) → characterization green + gate test red (Step 3) → helpers and
registry (Step 4) until both are green and the characterization file is unchanged.

## Architecture

### Module diagram

```mermaid
flowchart TD
    W["worker_main(conn): basicConfig, outer try / except / finally, fatal handler, close"]
    W --> S["_WorkerSession(conn): store, impl, hang_mode, stop_flag, serve_thread, lock"]
    W --> R["_WorkerSession.run: while self._step()"]
    R --> ST["_step: hang sleep / poll / recv / non-dict skip"]
    ST --> H["_handle: version gate + dispatch table"]
    H --> RV["_reject_version (START_FAILED + leave / WORKER_ERROR + continue)"]
    H --> T["_handlers: dict[str, bound method]"]
    T --> HS["_handle_start"] & HT["_handle_update_tools"] & HV["_handle_update_variables"]
    T --> HB["_handle_heartbeat"] & HP["_handle_stop"] & HA["_handle_debug_abort"]
    T --> HH["_handle_debug_hang"]
    HS --> SF["_snapshot_fields"]
    HV --> SF
    HS --> BI["_build_impl"] --> PS["_proxy_settings"]
    HS --> U["threading.Thread(target=_run_uvicorn, ..., session.send)"]
    BI --> AL["McpActivityLog(on_append -> session.send)"]
```

### Placement and state

- `_WorkerSession` is a private class defined **after** `worker_main` (FR-1); module helpers
  `_snapshot_fields`, `_build_impl`, `_proxy_settings` follow it. Names resolve at call time.
- One session per `worker_main` call (NFR-4): no module-level mutable state; the module stays
  Qt-free; `worker_main` stays a picklable module-level function with the same signature and
  docstring. No new imports.
- `_WorkerSession.__init__(self, conn: Any) -> None` holds `conn`, `store: _SnapshotStore |
  None`, `impl: MCPServerImpl | MCPProxyServerImpl | None`, `hang_mode: bool`, `stop_flag:
  dict[str, Any] = {"stop": False, "server": None}`, `serve_thread: threading.Thread | None`,
  `_send_lock = threading.Lock()` (one per worker), and `_handlers`.
- `send(self, payload)` replaces the `_send_ipc` closure verbatim: `with self._send_lock:`
  `try: self.conn.send(payload)` `except (BrokenPipeError, OSError, EOFError): pass`. The bound
  method `self.send` is the only sender: passed to `_run_uvicorn`, captured by the activity-log
  lambda, used by every handler and by the fatal path (NFR-5).

### Dispatch: table of bound methods returning `bool`

`_handlers` is built in `__init__`:
`{"START": self._handle_start, "UPDATE_TOOLS": ..., "UPDATE_VARIABLES": ..., "HEARTBEAT": ...,
"STOP": ..., "DEBUG_ABORT": ..., "DEBUG_HANG": ...}`, typed
`dict[str, Callable[[dict[str, Any]], bool]]`. Every handler has the signature
`(self, message: dict[str, Any]) -> bool`; `True` = keep receiving, `False` = leave the loop.

- **Table over `if/elif`**: an `if/elif` chain over 7 types costs `CC 8` in `_handle`; the table
  costs `CC 2` (`.get` + `None` check) and makes PYPOST-1661 a one-entry, one-method addition.
  The types are distinct strings (`message_type` returns `str`), so lookup selects the same
  branch as the chain; an unknown or missing (`""`) type maps to `None` → `True` (silent,
  FR-7).
- **Built per instance, not module-level**: bound methods need `self`; a per-session dict keeps
  NFR-4 and stays mypy-checked (no `getattr` by name).
- **`bool`, not an enum**: the loop has exactly two control outcomes (continue / leave, FR-8).
  The other exits are side effects, not flow values: `os._exit(1)` never returns and skips
  `finally`; hang mode is state read by `_step`; fatal errors are exceptions. A third enum value
  would have no user. Docstrings name the convention.

### Helpers

Line numbers refer to `mcp_worker_process.py` at `3632f8e5`. CC / ND are estimates under the
gate rules; Step 4 measures them.

| Helper (signature) | Responsibility | Original lines | Est. CC / ND |
| --- | --- | --- | --- |
| `worker_main(conn: Any) -> None` | Unchanged name / signature / docstring. `logging.basicConfig(level=logging.WARNING)` first; `session = _WorkerSession(conn)` (before `try`, like the original state init); `try: session.run()`; `except Exception:` `logger.exception("mcp_worker_fatal")`, `try: session.send(make_message("WORKER_ERROR", message="fatal worker error"))` `except Exception: pass`, `raise`; `finally: try: conn.close()` `except Exception: pass` | 149-151, 166, 346-357 | 4 / 2 |
| `_WorkerSession.__init__(self, conn: Any) -> None` | Initial state (see § Placement), lock, `_handlers` table | 152-157 | 1 / 0 |
| `_WorkerSession.send(self, payload: dict[str, Any]) -> None` | Locked send; swallows only `BrokenPipeError` / `OSError` / `EOFError` (FR-4) | 157-164 | 2 / 2 |
| `_WorkerSession.run(self) -> None` | `keep_running = True; while keep_running: keep_running = self._step()` | 167 | 2 / 1 |
| `_WorkerSession._step(self) -> bool` | One iteration, FR-5 order: `if self.hang_mode: time.sleep(3600); return True` (comment kept); `try: if not self.conn.poll(0.2): return True; message = self.conn.recv()` `except (EOFError, OSError, BrokenPipeError): return False`; `if not isinstance(message, dict): return True`; `return self._handle(message)` | 168-181 | 5 / 2 |
| `_WorkerSession._handle(self, message: dict[str, Any]) -> bool` | `try: validate_message_version(message)` `except McpProtocolVersionError as exc: return self._reject_version(exc)` (call stays inside `except`, so exception context is unchanged); `handler = self._handlers.get(message_type(message))`; `None` → `True`; else `return handler(message)` | 183-185, 209 | 3 / 1 |
| `_WorkerSession._reject_version(self, exc: McpProtocolVersionError) -> bool` | WARNING `mcp_worker_ipc_version_rejected` verbatim; `if self.store is None:` send `START_FAILED` (f-string verbatim), `return False`; else send `WORKER_ERROR`, `return True` | 186-207 | 2 / 1 |
| `_WorkerSession._handle_start(self, message) -> bool` | `if self.store is not None: return True`; `store = _SnapshotStore(*_snapshot_fields(message))`; `self.store = store`; `tools = decode_tools(list(message.get("tools") or []))`; `host`, `port` verbatim; `impl = _build_impl(message, store, self.send)`; `self.impl = impl`; `if isinstance(impl, MCPServerImpl): impl.register_tools(tools)`; `self.serve_thread = threading.Thread(target=_run_uvicorn, args=(impl, host, port, self.stop_flag, self.send), daemon=True)`; `.start()`; `return True` | 211-221, 262-270 | 6 / 1 |
| `_snapshot_fields(message) -> tuple[dict[str, str], set[str], set[str]]` | `dict(message.get("variables") or {})`, `set(message.get("hidden_keys") or [])`, `set(message.get("overridable_keys") or [])` in that order; exact clone shared by `START` and `UPDATE_VARIABLES` | 214-216, 297-299 | 4 / 0 |
| `_build_impl(message, store: _SnapshotStore, send: Callable[[dict[str, Any]], None]) -> MCPServerImpl \| MCPProxyServerImpl` | Class choice (`== "proxy"`); `proxy_settings: dict[str, Any] = {}`, `if implementation is MCPProxyServerImpl: proxy_settings = _proxy_settings(message)`; `TemplateService()`; `McpActivityLog(on_append=lambda entry: send(make_message("ACTIVITY_RECORDED", entry=encode_activity_entry(entry))))`; DEBUG `mcp_worker_template_service_initialized` verbatim; construct with `name=str(message.get("name") or "pypost-mcp-worker")` and suppliers `lambda: dict(store.variables)`, `lambda: set(store.hidden_keys)`, `lambda: set(store.overridable_keys)` (late-bound reads of the one store object), template service, activity log, `**proxy_settings` | 222-261 | 5 / 1 |
| `_proxy_settings(message) -> dict[str, Any]` | The 4-key dict verbatim: `upstream_url` (`or ""`), `upstream_transport` (`cast(Literal[...], message.get(..., "streamable_http"))`, no `or`), `headers` (`or {}`), `timeout` (`float(message.get("timeout", 30.0))`) | 229-237 | 3 / 0 |
| `_WorkerSession._handle_update_tools(self, message) -> bool` | `if self.impl is None: return True`; the original `try` block verbatim (decode, `register_tools` only for `MCPServerImpl`, `ACK` send **inside** the `try`); `except Exception as exc:` ERROR `mcp_worker_update_tools_failed error=%s` (class name, no `exc_info`) then `WORKER_ERROR` `update_tools failed: {err_name}`; `return True` | 272-291 | 5 / 2 |
| `_WorkerSession._handle_update_variables(self, message) -> bool` | `if self.store is None: return True`; `self.store.update(*_snapshot_fields(message))`; DEBUG `mcp_worker_variables_updated` verbatim (sizes after update); `ACK` `correlating="UPDATE_VARIABLES"`; `return True` | 293-306 | 2 / 1 |
| `_WorkerSession._handle_heartbeat(self, message) -> bool` | `HEARTBEAT_PONG` with `nonce=message.get("nonce")`; `return True` | 308-314 | 1 / 0 |
| `_WorkerSession._handle_stop(self, message) -> bool` | `if self.hang_mode: return True` (kept, unreachable today); `stop_flag["stop"] = True`; `server = self.stop_flag.get("server")` → `should_exit = True`; `serve_thread.join(timeout=1.5)` if any; `EXITED`; `return False` | 316-326 | 4 / 1 |
| `_WorkerSession._handle_debug_abort(self, message) -> bool` | `if not _debug_ipc_allowed():` WARNING literal `...opcode=DEBUG_ABORT`, `return True`; `os._exit(1)`; `return True` (reached only if a test patches `os._exit` to return, matching today's fall-through) | 328-335 | 2 / 1 |
| `_WorkerSession._handle_debug_hang(self, message) -> bool` | Gate as above with literal `...opcode=DEBUG_HANG`; `self.hang_mode = True`; `return True` | 337-343 | 2 / 1 |

Totals: `worker_main` `CC 45 → ~4`, `ND 5 → 2`; every helper `CC <= 6`, `ND <= 2` (limits
`< 15`, `<= 3`). The two DEBUG gates stay separate: their log strings are distinct literals
(FR-10), so sharing them would need a `%s` argument and change the format string.

### Data flow

```python
def worker_main(conn: Any) -> None:
    """Top-level spawn target: IPC control loop + uvicorn serving."""
    logging.basicConfig(level=logging.WARNING)
    session = _WorkerSession(conn)
    try:
        session.run()
    except Exception:
        logger.exception("mcp_worker_fatal")
        try:
            session.send(make_message("WORKER_ERROR", message="fatal worker error"))
        except Exception:
            pass
        raise
    finally:
        try:
            conn.close()
        except Exception:
            pass
```

`_step` → `_handle` → handler returns `bool` up to `run`. Exceptions not caught by `_step`'s
receive guard, `send`, or `_handle_update_tools` propagate unchanged to `worker_main`.

### Invariants preserved

| Invariant | How it is kept |
| --- | --- |
| `basicConfig` first (FR-4, FR-10) | First statement of `worker_main`, before the session |
| One lock, one sender (FR-4, NFR-5) | `_send_lock` created once per session; `self.send` is passed to `_run_uvicorn` and the activity-log lambda; no other `conn.send` call |
| Swallowed vs raised send errors (FR-4) | `send` body verbatim; `TypeError` / `RuntimeError` from `conn.send` propagate |
| Loop order (FR-5) | `_step`: hang → `poll(0.2)` → `recv` → non-dict skip → version → dispatch |
| Hang mode never receives (FR-5, FR-7) | `hang_mode` checked first in every `_step`; sleeps and returns `True`; `time.sleep` looked up at call time |
| EOF / `OSError` / `BrokenPipeError` from `poll` or `recv` → normal exit | Same `try` extent and tuple in `_step`, returns `False` |
| Version gate before / after `START` (FR-6) | Runs before lookup on every dict; condition is `self.store is None` (not `impl` / thread) |
| Unknown / missing type silent (FR-7) | `.get` → `None` → `True`; no log, no reply |
| `START` once, call order (FR-7) | Guard on `store`; snapshot → tools → host / port → class → proxy settings → `TemplateService` → `McpActivityLog` → DEBUG log → construct → `register_tools` → `Thread(...).start()` |
| Late-bound suppliers (Risk) | Lambdas read `store.<field>` of the single store object at call time; `UPDATE_VARIABLES` mutates that object via `update` |
| `ACK` inside `UPDATE_TOOLS` `try` (FR-7) | `try` block moved verbatim; a raising `ACK` send yields the ERROR log + `WORKER_ERROR` |
| `STOP` semantics (FR-7) | flag → `should_exit` → `join(timeout=1.5)` → `EXITED` → `False`; works before `START` |
| `os._exit` skips `finally` (FR-7) | Called inside the handler; real `os._exit` ends the process, no `close`, no reply |
| `close()` on every other exit (FR-8, FR-9) | `finally` in `worker_main`, guard verbatim |
| Fatal path (FR-9) | `except Exception` in `worker_main` verbatim; `BaseException` skips log / reply, still closes |
| Log call sites (FR-10) | 7 sites, format strings / levels / argument order verbatim; `mcp_worker_fatal` stays in `worker_main`; others move into their handler (only `funcName` / `lineno` change; not in any format) |
| Patch points | `_run_uvicorn`, `threading.Thread`, `MCPServerImpl`, `MCPProxyServerImpl`, `decode_tools`, `os._exit`, `time.sleep` are module-global lookups at call time; none is bound as a default or class attribute |
| Public contract (AC-3) | `worker_main` unchanged; all new names private |

### Registry plan (`function-complexity-caps.toml`)

Only this child's keys change. Values are estimates; Step 4 writes the **measured** values.

- Lower `pypost/core/mcp_worker_process.py::worker_main` from `45 / 5` to the measured value
  (est. 4 / 2); comment `# PYPOST-1720: lowered 45 / 5 -> <cc> / <nd> after _WorkerSession /
  dispatch split (base 3632f8e5).`; keep `# Target: PYPOST-1720.`
- Remove `worker_main.<locals>._send_ipc` (the closure no longer exists; a stale key would fail
  as `not found`). Its replacement `_WorkerSession.send` carries
  `# PYPOST-1720: replaces worker_main.<locals>._send_ipc (seed 2 / 2); measured <cc> / <nd>.`
- Add one key per helper: `_WorkerSession.__init__`, `.send`, `.run`, `._step`, `._handle`,
  `._reject_version`, `._handle_start`, `._handle_update_tools`, `._handle_update_variables`,
  `._handle_heartbeat`, `._handle_stop`, `._handle_debug_abort`, `._handle_debug_hang`,
  `_snapshot_fields`, `_build_impl`, `_proxy_settings` (16 keys), each with
  `# PYPOST-1720: extracted from worker_main; measured <cc> / <nd> (base 3632f8e5).` and
  `# Target: PYPOST-1720.`
- No other key of the module is added (`_run_uvicorn` and friends stay unregistered).

### Test plan

Step 3 file `tests/test_mcp_worker_main_characterization.py`; module-level
`pytestmark = pytest.mark.timeout(30)`; no real waits.

Harness (all in the test file):

- `FakeConn(script)`: `poll(timeout)` records `timeout`, pops the next script item and returns
  `False` for an `IDLE` marker, raises an exception item, else stores the item for `recv` and
  returns `True`; an exhausted script raises `EOFError` from `poll`. `recv` returns the stored
  item or raises one marked `raise_on_recv`. `send(payload)` appends to `sent` or raises a
  configured exception for the n-th call. `close()` counts calls and may raise.
- `FakeThread` (patched as `mcp_worker_process.threading.Thread` via `monkeypatch.setattr`):
  records `target`, `args`, `daemon`, `start()` count, `join(timeout)` calls; optional
  `on_start` hook runs `target(*args)` synchronously.
- Fake `_run_uvicorn` (patched module attribute): records args; can set
  `stop_flag["server"]` to a fake server and call `send_ipc(...)`.
- `FakeLocalImpl` / `FakeProxyImpl` (patched as `MCPServerImpl` / `MCPProxyServerImpl`,
  unrelated classes): record constructor kwargs and `register_tools` calls; can raise.
- `os._exit` patched to raise `AbortCalled(BaseException)`; `time.sleep` patched to raise
  `HangSlept(BaseException)` only when `seconds == 3600`, otherwise delegate to the real
  `time.sleep`. Both bypass the fatal handler, so `close()` and the absence
  of extra sends are observable.
- Messages built with `make_message`; logs via `caplog.at_level(..., logger=
  "pypost.core.mcp_worker_process")` with exact `getMessage()` and level checks.

| ID | Case | Asserts | FR |
| --- | --- | --- | --- |
| CH-1 | `START` (local) with full payload, then EOF | one `FakeThread` with `target is _run_uvicorn`, `args[1:4] == (host, port, stop_flag dict)`, `args[4]` is the sender, `daemon=True`, started once; `register_tools(decoded)` once; no reply; `close` once; returns `None` | FR-7, FR-8 |
| CH-2 | `START` defaults (no host / port / name / tools / variables) | `"127.0.0.1"`, `0`, `name="pypost-mcp-worker"`, empty snapshot; local class | FR-7 |
| CH-3 | `START` proxy: explicit settings; and defaults (no `upstream_url` / transport / headers / timeout; `upstream_transport=None` passes through) | kwargs `upstream_url`, `upstream_transport`, `headers`, `timeout` exact (`""`, `"streamable_http"`, `{}`, `30.0`; `None` kept); `register_tools` never called; `template_service` / `activity_log` are fresh instances | FR-7 |
| CH-4 | Duplicate `START` | second ignored: one thread, one construction, no reply | FR-7 |
| CH-5 | `START`, `UPDATE_VARIABLES`, then suppliers called | `ACK` `correlating="UPDATE_VARIABLES"`; suppliers return the new values as fresh copies (mutating a result does not change the next); DEBUG `mcp_worker_variables_updated variable_count=2 hidden_count=1` before the `ACK`, no values in the text | FR-7, FR-10, NFR-6 |
| CH-6 | `UPDATE_VARIABLES` and `UPDATE_TOOLS` before `START` | no reply, no log, loop continues to a later `HEARTBEAT` reply | FR-7 |
| CH-7 | `UPDATE_TOOLS` local; proxy | `ACK` `correlating="UPDATE_TOOLS"`; local `register_tools` called with decoded tools, proxy not | FR-7 |
| CH-8 | `UPDATE_TOOLS` failure: `register_tools` raises `ValueError` | ERROR `mcp_worker_update_tools_failed error=ValueError` (`exc_info` is `None`) then `WORKER_ERROR` `update_tools failed: ValueError`; loop continues | FR-7, FR-10 |
| CH-9 | `UPDATE_TOOLS` whose `ACK` send raises `RuntimeError` (only that call) | ERROR log + `WORKER_ERROR` `update_tools failed: RuntimeError`; loop continues | FR-4, FR-7 |
| CH-10 | `HEARTBEAT` before `START`, with nonce and without | `HEARTBEAT_PONG` with `nonce` value / `None` | FR-7 |
| CH-11 | `STOP` before `START`; `STOP` after `START` with a fake server set by fake `_run_uvicorn` | `EXITED`, return, `close` once, no messages read after `STOP`; with server: `should_exit is True`, `stop_flag["stop"] is True`, `join(timeout=1.5)` once and before `EXITED` | FR-7, FR-8 |
| CH-12 | Version rejection before `START` (`v=99`); after `START` then `HEARTBEAT` | WARNING verbatim with `received_v` / `supported` / error; `START_FAILED` `Incompatible IPC protocol version: ...` and exit (later script items unread); after: `WORKER_ERROR` same text, then `HEARTBEAT_PONG` | FR-6, FR-10 |
| CH-13 | Unknown type, missing type, `ACK` type, non-dict (`None`, list, str) | no reply, no log record, loop continues | FR-5, FR-7 |
| CH-14 | `DEBUG_ABORT` / `DEBUG_HANG` with env unset and env `"true"` | WARNING literal per opcode, continue; `os._exit` / `time.sleep` not called | FR-7, FR-10 |
| CH-15 | `DEBUG_ABORT` allowed (env `"1"`) | `AbortCalled` raised with code `1`; no reply; no fatal log | FR-7 |
| CH-16 | `DEBUG_HANG` allowed, followed by `STOP` in the script | `time.sleep(3600)` called; `STOP` never read (no further `poll`); no `EXITED`; `close` once | FR-5, FR-7 |
| CH-17 | `EOFError` / `OSError` / `BrokenPipeError` from `poll`; `OSError` / `BrokenPipeError` from `recv`; `poll(False)` then EOF | return `None`, no reply, no log, `close` once; poll timeout `0.2` | FR-5, FR-8 |
| CH-18 | Fatal: `recv` raises `RuntimeError`; `START` with a raising impl constructor; also fatal reply send raising | `mcp_worker_fatal` with `exc_info`; `WORKER_ERROR` `fatal worker error` (or send error swallowed); original exception re-raised; `close` once | FR-9, FR-10 |
| CH-19 | `KeyboardInterrupt` from `recv`; `close()` raising `OSError` on a normal exit | interrupt re-raised, no log, no reply, `close` once; close error swallowed | FR-8, FR-9 |
| CH-20 | Send errors: `BrokenPipeError` / `OSError` / `EOFError` on `HEARTBEAT_PONG` vs `TypeError`; activity log: `START`, then `impl_kwargs["activity_log"].append(entry)`; sender passed to `_run_uvicorn` | swallowed → loop continues; `TypeError` → fatal path; `ACTIVITY_RECORDED` with `entry=encode_activity_entry(entry)`; replies from the `_run_uvicorn` sender land in the same `sent` list | FR-4, FR-7, NFR-5 |

Step 2 review additions (binding for Step 3):

- **CH-20 (lock)**: patch `mcp_worker_process.threading.Lock` with a recording factory; assert
  exactly one lock per `worker_main` call, and have `FakeConn.send` assert that lock is held for
  loop, `_run_uvicorn` and activity-log sends (NFR-5).
- **CH-1 / CH-3 (START order)**: record one ordered event list from spies wrapping the real
  `decode_tools`, `TemplateService`, `McpActivityLog`, plus the impl constructor,
  `register_tools`, `FakeThread.start` and the DEBUG record; assert the order listed under
  "`START` once, call order" and the exact `mcp_worker_template_service_initialized` text with
  `server_type=local` (CH-1) / `server_type=proxy` (CH-3) (NFR-1).
- **CH-21 (`basicConfig` first)**: a recorder on `logging.basicConfig` asserts it is called
  with `level=logging.WARNING` before the first `poll` (FR-4, FR-10).
- **CH-22 (DEBUG env per message)**: toggle the DEBUG env var between two `DEBUG_*` opcodes in
  one run; the first is rejected (WARNING) and the second acts (or the reverse), proving the
  variable is read per message (FR-7).

Existing suites run unchanged in Step 4: `test_mcp_ipc_protocol_version_repro.py`,
`test_pypost_1563_failing_repro.py`, the 6 supervisor suites, and
`tests/test_check_function_complexity.py` (frozen fixture, unaffected).

### Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Suppliers capture values at `START` | `_build_impl` lambdas read the store object at call time; CH-5 |
| Version gate keyed on `impl` / thread | `_reject_version` tests `self.store is None` verbatim; CH-12 |
| Second sender or lock | Single `send` method; CH-20 records the one `threading.Lock` per `worker_main` call and asserts it is held for loop, `_run_uvicorn` and activity-log sends |
| `ACK` moved out of the `UPDATE_TOOLS` `try` | Block moved verbatim; CH-9 |
| Dispatch returns wrong flow for `STOP` / hang / abort | `bool` contract; only `STOP` and pre-`START` rejection return `False`; CH-11, CH-15, CH-16 |
| `os._exit` patched to return changes flow | Handler returns `True` after `os._exit(1)`, like today's fall-through |
| Broad catches (PYPOST-1654 / 1655) | Same 4 `except Exception` sites and `try` extents; ERROR stays without `exc_info`; new line recorded for PYPOST-1654 |
| Patch points bound early | All collaborators looked up as module globals at call time; existing 1563 / version suites pin `_run_uvicorn` |
| mypy on `Optional` state | Handlers narrow `self.store` / `self.impl` via guards; suppliers close over a non-`None` local `store`; `make typecheck` in Step 4 |
| Concurrent edits (PYPOST-1660 / 1661) | Re-check `git log` before Step 4; 1660 touches only `worker_main`'s first line; 1661 adds a table entry |

### Alternatives considered

- **`if/elif` dispatch kept in `_handle`** — `CC 8`, within limits, but the table is cheaper
  and is the extension point PYPOST-1661 needs. Rejected.
- **Flow enum (`CONTINUE` / `EXIT`)** — no third outcome exists; `bool` is enough. Rejected.
- **Module-level dispatch table of unbound functions** — needs the class defined first and a
  module-level mapping; the per-instance dict is simpler and keeps NFR-4. Rejected.
- **`receive()` returning sentinels (PYPOST-1672 sketch)** — needs 2-3 sentinels (idle, EOF,
  non-dict) and re-checks in the loop; `_step` returning `bool` keeps FR-5 order in one place.
  Rejected.
- **Keep `_send_ipc` as a closure in `worker_main`** — handlers would need it threaded through;
  the session method is the natural owner of the lock. Rejected.
- **Share one DEBUG gate helper** — would change the literal log strings (FR-10). Rejected.
- **Drop the unreachable `if self.hang_mode` in STOP** — dead today, but removal is a behaviour
  edit outside a pure move; kept and left for Step 7. Rejected.

## Q&A

- **Q:** Why is Step 3 not `N/A`? **A:** Production code changes and AC-1 is checkable; `td-25`
  forbids `xfail` / `skip`, so the red part is the complexity assertion while the
  characterization suite stays green (FR-12).
- **Q:** Why not test the helpers directly? **A:** They do not exist before Step 4; FR-12
  requires the suite to pass on the original code, so `worker_main` is the entry point.
- **Q:** Does the gate calibration test break? **A:** No; it measures the frozen fixture
  `tests/fixtures/complexity/mcp_worker_process_worker_main.py.txt`, which is out of scope.
- **Q:** Do moved log calls change output? **A:** Only `funcName` / `lineno` record attributes,
  which neither the worker's `basicConfig` format nor `pypost/main.py` prints; message, level,
  and logger name are unchanged (FR-10).
