# PYPOST-1720: Development (Step 4)

Base: detached HEAD `3632f8e5`. Design: `20-architecture.md` (followed as written). `git log`
re-checked: no change to the module or the registry since `3632f8e5` (PYPOST-1660 / PYPOST-1661
not landed).

## Changes

- `pypost/core/mcp_worker_process.py`
  - `worker_main(conn: Any) -> None` keeps its name, signature, docstring and place. Body:
    `logging.basicConfig(level=logging.WARNING)` first, `session = _WorkerSession(conn)` (before
    the `try`, like the original state init), `session.run()`, the fatal handler
    (`logger.exception("mcp_worker_fatal")`, guarded `WORKER_ERROR` send, `raise`) and the
    guarded `conn.close()` in `finally`, all unchanged in text and `try` extent.
  - New private class `_WorkerSession` after `worker_main`: state (`store`, `impl`,
    `hang_mode`, `stop_flag`, `serve_thread`), one `threading.Lock` per session, and the
    dispatch table `_handlers: dict[str, Callable[[dict[str, Any]], bool]]` of 7 bound methods.
    `send` replaces the `_send_ipc` closure verbatim and is the only sender (passed to
    `_run_uvicorn`, captured by the activity-log lambda, used by all handlers and the fatal
    path). `run` / `_step` keep the FR-5 order (hang sleep, `poll(0.2)`, `recv`, same
    `(EOFError, OSError, BrokenPipeError)` guard, non-dict skip); `_handle` runs the version
    gate then `self._handlers.get(message_type(message))` (unknown / missing type → `True`,
    silent); `_reject_version` keys on `self.store is None`. One `_handle_<type>` per message;
    each returns `True` (keep receiving) or `False` (leave: `STOP`, pre-`START` rejection).
  - New module helpers after the class: `_snapshot_fields`, `_build_impl` (class choice, proxy
    settings, `TemplateService`, `McpActivityLog`, DEBUG log, construction with late-bound
    suppliers over the one store object), `_proxy_settings`.
  - Broad catches: the `UPDATE_TOOLS` `except Exception` keeps the same `try` extent (decode,
    `register_tools`, `ACK` send inside); the fatal handler, its inner send guard and the
    `close` guard are unchanged in `worker_main`. No `try` added or widened.
  - `DEBUG_ABORT`: `os._exit(1)` then `return True` (reached only if `os._exit` is patched to
    return, matching the old fall-through). The unreachable `if self.hang_mode` in `STOP` is
    kept (Step 2 decision).
  - Two local narrowing copies (`impl = self.impl` in `_handle_update_tools`,
    `store = self.store` in `_handle_update_variables`) mirror the original locals; no
    behavioural effect. No new imports; module stays Qt-free; no module-level mutable state.
- `function-complexity-caps.toml`: `worker_main` lowered `45 / 5 -> 4 / 2`;
  `worker_main.<locals>._send_ipc` key removed (closure gone; replaced by
  `_WorkerSession.send`); 16 helper keys added with cap equal to the measured value, each with
  a `# PYPOST-1720: ...` comment and `# Target: PYPOST-1720.` No other key changed; no cap
  raised.
- Tests: none edited (the two Step 3 files and all existing tests unchanged).

## Measured complexity

`make complexity-report MODULE=pypost/core/mcp_worker_process.py` (before: `worker_main`
209 / 45 / 5, `worker_main.<locals>._send_ipc` 6 / 2 / 2):

| Qualname | LOC | CC | ND |
| --- | --- | --- | --- |
| `worker_main` | 18 | 4 | 2 |
| `_WorkerSession.__init__` | 17 | 1 | 0 |
| `_WorkerSession.send` | 7 | 2 | 2 |
| `_WorkerSession.run` | 4 | 2 | 1 |
| `_WorkerSession._step` | 16 | 5 | 2 |
| `_WorkerSession._handle` | 10 | 3 | 1 |
| `_WorkerSession._reject_version` | 22 | 2 | 1 |
| `_WorkerSession._handle_start` | 21 | 6 | 1 |
| `_WorkerSession._handle_update_tools` | 22 | 5 | 2 |
| `_WorkerSession._handle_update_variables` | 12 | 2 | 1 |
| `_WorkerSession._handle_heartbeat` | 8 | 1 | 0 |
| `_WorkerSession._handle_stop` | 11 | 4 | 1 |
| `_WorkerSession._handle_debug_abort` | 9 | 2 | 1 |
| `_WorkerSession._handle_debug_hang` | 9 | 2 | 1 |
| `_snapshot_fields` | 9 | 4 | 0 |
| `_build_impl` | 36 | 5 | 1 |
| `_proxy_settings` | 11 | 3 | 0 |

All equal the Step 2 estimates. Unregistered, unchanged: `_debug_ipc_allowed` 1 / 0,
`_SnapshotStore.__init__` / `.update` 1 / 0, `_run_uvicorn` 4 / 2,
`_run_uvicorn.<locals>.startup_with_notify` 3 / 1.

## Log call sites (FR-10)

7 sites, text / level / arguments verbatim; new lines in `mcp_worker_process.py` (after Step 5):
`mcp_worker_fatal` `:156` (was 347), `mcp_worker_ipc_version_rejected` `:243` (was 186),
`mcp_worker_update_tools_failed` `:298` (was 282), `mcp_worker_variables_updated` `:315`
(was 301), `mcp_worker_debug_opcode_rejected` DEBUG_ABORT `:346` (was 330) / DEBUG_HANG
`:356` (was 339), `mcp_worker_template_service_initialized` `:399` (was 247);
`logging.basicConfig` `:151` (unchanged).

**For PYPOST-1654 (`TD-9`)**: the `mcp_worker_update_tools_failed` ERROR (`logger.error`, no
`exc_info`) is now at `pypost/core/mcp_worker_process.py:298`, in
`_WorkerSession._handle_update_tools` (audit listed old `:280`; `:282` at `3632f8e5`).

## Gates

- `td-log run test --task PYPOST-1720 -- make test PYTEST_ARGS="<15 files>"`:
  `test_mcp_worker_main_characterization.py` 67 passed (unchanged file);
  `test_mcp_worker_main_complexity.py` 3 passed (was 3 red); `test_check_function_complexity.py`
  99, `test_makefile_complexity_gate.py` 15, `test_mcp_ipc_protocol_version_repro.py` 7,
  `test_mcp_ipc_heartbeat_watchdog_repro.py` 6, `test_pypost_1563_failing_repro.py` 9,
  `test_mcp_process_proxy_repro.py` 4, `test_mcp_process_resource_limits_repro.py` 7,
  `test_mcp_process_tool_refresh_repro.py` 5, `test_mcp_process_isolation_repro.py` 6,
  `test_mcp_process_isolation_port_hold_repro.py` 1, `test_mcp_process_reconfigure_repro.py` 12,
  `test_mcp_process_stress_10x.py` 5 passed (real subprocesses);
  `test_mcp_process_autorestart_repro.py` 6 passed, 1 failed (pre-existing, below).
- **Pre-existing failure (not this change)**:
  `test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart`
  fails at test setup, `tests/test_mcp_process_autorestart_repro.py:939`
  `blocker.bind(("127.0.0.1", occupied_port))` → `OSError: [Errno 98] Address already in use`
  (the port is still held by `reserve_ephemeral_ports` until `ports.release()` two lines later),
  before any registry or worker call. Reproduced 3 / 3 alone, and identically with the
  `3632f8e5` module swapped back in (then restored byte-identical). Needs its own Jira issue per
  failing-tests triage (no Jira writes in this step; left to the orchestrator).
- `make check-complexity`: `47 entries checked, 0 violations`.
- `make lint`, `make typecheck` (mypy baseline OK, 175 known errors, unchanged),
  `make check-baseline-metrics`, `make verify-ai-tasks`: exit 0.
