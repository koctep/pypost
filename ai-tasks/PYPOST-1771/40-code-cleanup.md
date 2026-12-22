# PYPOST-1771 — Wait migration cleanup

## Imports and lint

Removed obsolete polling imports and duplicate listener loops. The
`mcp_live_server.wait_for_port` re-export preserves existing caller imports.
No `QTest.qWait` calls remain under `tests/`. Pruning removed only W391 in
`test_mcp_builtin_startup.py` and E302 in `test_server_bind_host_integration.py`.
`make lint` passed, including documentation and relative links.

## Coverage checks

Existing timeout markers remain intact. The new port readiness check has a
five-second marker and exercises both timeout and success. All 27 agent cases
passed across the default and slow selections. The [targeted checks](30-development.md)
also cover the ordered presenter failure. Full test and coverage runs were
pending at this review.
