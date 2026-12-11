# PYPOST-1720: Step 3 — Failing Repro

Base: detached HEAD `3632f8e5`. No production code (`pypost/`) or
`function-complexity-caps.toml` edits.

## Files

- `tests/test_mcp_worker_main_characterization.py` — CH-1..CH-22 (67 items), green on
  `3632f8e5`; must pass unchanged after Step 4.
- `tests/test_mcp_worker_main_complexity.py` — red AC-1 gate (3 items).

Both: module `pytestmark = pytest.mark.timeout(30)`; no subprocess, pipe, socket, uvicorn or
real wait. `worker_main(FakeConn)` runs in the test thread. Harness (per
`20-architecture.md` § Test plan and Step 2 review additions):

- `FakeConn(script)`: `poll` records its timeout and pops `IDLE` (→ `False`), `Fail(exc, on=)`,
  `Do(fn)` (runs `fn`, → `False`) or a message; an empty script raises `EOFError` from `poll`.
  `send` records attempts, the lock-held flag and an optional one-shot failure per type.
- `mcp_worker_process.threading` → namespace with `FakeThread` (records kwargs, start, join;
  optional synchronous target) and a recording `Lock` factory (real locks); patched module
  attributes `_run_uvicorn`, `MCPServerImpl`, `MCPProxyServerImpl` (unrelated fakes); spies
  wrapping the real `_SnapshotStore`, `decode_tools`, `TemplateService`, `McpActivityLog`.
- `os._exit` → raises `AbortCalled(BaseException)` (or returns, CH-22); `time.sleep` raises
  `HangSlept(BaseException)` only for `3600`, else delegates; `logging.basicConfig` recorder.
- One ordered `events` list (setup, poll / recv, spies, `log:<LEVEL>:<text>` from a handler on
  the module logger, sends, join, close). Records asserted via `caplog.at_level(DEBUG,
  logger="pypost.core.mcp_worker_process")` filtered by logger name (C1 / C3 / C5). The ERROR
  paths (`mcp_worker_update_tools_failed`, `mcp_worker_fatal`) are asserted exactly; no allowlist
  exists or is needed.

## Commands and results

- `td-log run test --task PYPOST-1720 -- make test
  PYTEST_ARGS="tests/test_mcp_worker_main_characterization.py"` → `67 passed` (run 3 times,
  stable; `--report-json` used once to read the per-item output).
- `td-log run test --task PYPOST-1720 -- make test
  PYTEST_ARGS="tests/test_mcp_worker_main_complexity.py"` → `3 failed` (below).
- `make lint` → OK; `make verify-ai-tasks` → OK.

Red output (intended reason only: `worker_main` measures and is capped at 45 / 5; no helper
extracted yet):

```text
test_live_module_functions_within_epic_caps: functions over the PYPOST-1648 caps:
  worker_main: CC 45 (need < 15), ND 5 (need <= 3)
test_registry_lowers_entry_cap_and_drops_closure_keys: worker_main: registry cap still 45 / 5
test_registry_registers_extracted_helpers_within_caps: registry not updated for PYPOST-1720:
  no helper extracted from worker_main (measures (45, 5))
```

The second test also requires no `worker_main.<locals>.*` registry key or measured closure (the
`_send_ipc` key / closure must go in Step 4); its first failing assert today is the 45 / 5 cap.
The third requires at least one non-baseline qualname, each registered with measured `<=` cap.

## Discrimination (mutation each case catches)

Reasoned by the executor (no `pypost/` edits in this step).

- **CH-1**: START order changed (snapshot / decode / `TemplateService` / `McpActivityLog` / DEBUG
  log / construct / `register_tools` / `Thread` / `start`); `daemon` dropped; wrong `target`;
  host / port / `stop_flag` / sender swapped in `args`; extra positional ctor args or kwargs;
  sender passed without the lock; `server_type=local` text changed; a reply sent on START.
- **CH-2**: `or` defaults changed (`"127.0.0.1"`, `0`, `"pypost-mcp-worker"`, empty snapshot);
  `int()` / `str()` coercion dropped; `""` host or name treated as set.
- **CH-3**: proxy settings defaults or coercions changed (`or ""`, `or {}`, `float`, 30.0); `or`
  added to `upstream_transport` (None would become default); headers not copied; proxy given
  `register_tools`; proxy kwargs leaked to local or missing; `server_type=proxy` text.
- **CH-4**: duplicate-START guard removed or keyed on `impl` / thread being re-created.
- **CH-5**: suppliers capturing values at START (late binding lost) or a second store; copies
  not fresh; `update` arguments or `or` defaults changed; DEBUG counts taken before update or
  logging values; ACK before log; ACK `correlating` changed.
- **CH-6**: guards on `store` / `impl` removed or a log / reply added when ignored.
- **CH-7**: proxy registering tools; ACK missing / wrong `correlating`; decode skipped for proxy.
- **CH-8**: ERROR text, level or `exc_info` changed; message instead of class name; log after
  reply; failure treated as fatal.
- **CH-9**: ACK send moved out of the `UPDATE_TOOLS` `try`.
- **CH-10**: nonce missing / defaulted; HEARTBEAT gated on START.
- **CH-11**: `stop_flag["stop"]` / `should_exit` not set; join timeout or order vs `EXITED`
  changed; loop continued after STOP; join attempted without a thread.
- **CH-12**: version gate keyed on anything but "START accepted"; before-START not leaving the
  loop; reply type / text changed; WARNING format or argument order changed.
- **CH-13**: unknown / `""` / reply types answered or logged; non-dict sent to the version gate
  (a list or str would produce `START_FAILED` and exit).
- **CH-14**: env check relaxed (truthy, stripped, `!= "0"`); WARNING literal changed; rejected
  opcode leaving the loop.
- **CH-15**: reply or log before `os._exit`; exit code changed; `os._exit` caught as fatal.
- **CH-16**: hang mode polling again, processing STOP, replying, or sleeping a different time.
- **CH-17**: exception tuple narrowed (EOF / OS / BrokenPipe from `poll` or `recv`); a log or
  reply on EOF; poll timeout not `0.2`; `False` poll treated as exit.
- **CH-18**: fatal log text / `exc_info` lost; reply missing or before log; exception wrapped or
  swallowed; fatal reply send error escaping.
- **CH-19**: `except Exception` widened to `BaseException`; `close` skipped or its error escaping.
- **CH-20**: swallowed send tuple narrowed or widened (`TypeError` must be fatal); a second lock
  or sender; `_run_uvicorn` / activity-log sends bypassing the lock; lock leaked after an error;
  `ACTIVITY_RECORDED` payload changed.
- **CH-21**: `basicConfig` moved after setup / first poll or its level changed.
- **CH-22**: `PYPOST_MCP_ALLOW_DEBUG_IPC` cached at start instead of read per message; return
  after a returning `os._exit` changed from continue to exit.
