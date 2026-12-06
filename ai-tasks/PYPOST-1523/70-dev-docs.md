# PYPOST-1523: Developer Documentation

## Documentation Updates

1. **Created [`doc/dev/zombie_thread_registry.md`](../../doc/dev/zombie_thread_registry.md)**:
   - Documented `ZombieThreadRegistry`, `ZombieWorkerSnapshot`, `ZombieShutdownReport`, and `get_zombie_thread_registry()` in `pypost/core/zombie_thread_registry.py`.
   - Documented the lazy daemon `threading.Timer` periodic reaper (`reap_interval=5.0s`), rate-limited warning diagnostics (`warning_interval=30.0s`), and snapshot-then-act locking design.
   - Documented `adaptive_thread_join(..., track_on_timeout=True)` auto-registration in `pypost/core/cancellation.py`.
   - Documented application-exit `shutdown(timeout=2.0)` hooks in `pypost/main.py`, `pypost/daemon.py`, and the `atexit` fallback, along with configuration defaults and troubleshooting guidance.
2. **Updated [`doc/dev/README.md`](../../doc/dev/README.md)**:
   - Added `Zombie Thread Registry and Reaper (PYPOST-1523)` under *Setup and architecture*.
3. **Updated [`doc/dev/mcp_concurrent_multiserver.md`](../../doc/dev/mcp_concurrent_multiserver.md)**:
   - Added a cross-reference under `adaptive_thread_join` step 5 describing `track_on_timeout=True` handoff to `ZombieThreadRegistry`.

## Verification

- `td-log run test --task PYPOST-1523 -- make lint`
- `td-log run test --task PYPOST-1523 -- make verify-ai-tasks`
