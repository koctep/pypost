# PYPOST-1771 — Wait diagnostics

Keep the four presenter cases in file order to exercise teardown between
cases. Run the helper and port suites to check delayed progress, timeout
details and the transition from a reserved port to a listening socket.

```bash
make test WORKERS=2 PYTEST_ARGS='tests/test_tabs_presenter_response_display.py -m "not slow"'
modules="tests/test_ui_wait.py tests/test_mcp_live_server_port_bind_repro.py"
make test WORKERS=2 PYTEST_ARGS="$modules -m \"not slow\""
```

- For `UiWaitTimeoutError`, inspect `condition`, `timeout_s` and diagnostics.
  A listener timeout identifies the host and port. Check server startup
  and failed bind signals before adjusting deadlines.
- For a late body mismatch, inspect chunk buffer and timer cleanup. A native
  exit during the next case warrants checking widget lifetime and deferred
  deletion in the preceding case.

Existing pytest output and wait-helper diagnostics cover these test changes.
Production logs and metrics are unchanged.
