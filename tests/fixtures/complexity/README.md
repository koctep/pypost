# Function Complexity Calibration Fixtures

Frozen calibration set for the per-function `CC` / `ND` gate
([PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717)). The test
`tests/test_check_function_complexity.py` measures these files and expects the audit values of
[PYPOST-1616](https://pypost.atlassian.net/browse/PYPOST-1616) (`F-P1-003`).

## Rules

- Each file is a verbatim copy of one function span at revision `ef032ce3`, extracted with
  `git show ef032ce3:<path> | sed -n '<start>,<end>p'`. The span runs from the `def` line (none
  of the six targets has decorators) to the function's `end_lineno`.
- A three-line provenance comment comes first. For methods, a bare class shell line
  (`class <Name>:`) follows, so the measured qualname matches the live registry key. Method
  bodies keep their original indentation, so LOC equals the original.
- The suffix is `.py.txt`: the spans reference names they do not define, so they must stay out
  of `lint-tests` (flake8), pytest collection, and mypy.
- These files never change when the PYPOST-1648 children refactor the live functions. The
  calibration test reads only these files, never `pypost/` or the live registry.

## Fixtures

Each entry: file, source path and line span at `ef032ce3`, target qualname, audit LOC / CC / ND.

- `variable_resolver_resolve.py.txt`: `pypost/core/variable_resolver.py` lines 43–309,
  `LibraryVariableResolver.resolve`, LOC 267, CC 79, ND 5.
- `mcp_process_supervisor_monitor_loop.py.txt`: `pypost/core/mcp_process_supervisor.py`
  lines 743–1082, `McpProcessSupervisor._monitor_loop`, LOC 340, CC 65, ND 10.
- `mcp_worker_process_worker_main.py.txt`: `pypost/core/mcp_worker_process.py` lines 149–357,
  `worker_main`, LOC 209, CC 45, ND 5.
- `mcp_servers_dialog_editor_init.py.txt`: `pypost/ui/dialogs/mcp_servers_dialog.py`
  lines 458–686, `_McpServerEditor.__init__`, LOC 229, CC 43, ND 4.
- `mcp_server_registry_reconcile_references.py.txt`: `pypost/core/mcp_server_registry.py`
  lines 720–888, `MCPServerRegistry.reconcile_references`, LOC 169, CC 40, ND 4.
- `websocket_transport_on_ssl_errors.py.txt`: `pypost/core/qt/websocket_transport.py`
  lines 88–150, `QtWebSocketTransport._on_ssl_errors`, LOC 63, CC 19, ND 6.

Nested defs inside the spans (measured separately, no audit value):

- `LibraryVariableResolver.resolve.<locals>.is_other_collection_var`
- `LibraryVariableResolver.resolve.<locals>._apply_entry`
- `worker_main.<locals>._send_ipc`

The audit `CC` of `resolve` (79) includes the four sort-key lambdas (`IfExp` inside `lambda`),
per the PYPOST-1717 lambda rule.
