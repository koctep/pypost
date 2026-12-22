# PYPOST-1769 — Smoke failure diagnostics

- **Dry runs** — Check the target, return code and captured Make output.
  Current stamps should omit pip. Missing or stale stamps should print the
  expected extra. Compare the stamp timestamp with both the initialization
  marker and `pyproject.toml`. A dry run leaves the workspace unchanged.
- **Isolation** — Inspect the failing workspace path. Both extra stamps
  should be absent after bare setup and present after `make test`. If a
  filtering case sees a prior failure file, check fixture teardown. Leave
  the shared environment template untouched.
- **Timing** — Repeat the [16-case measurement](30-development.md) with
  comparable caches and fresh temporary directories. Compare user plus
  system CPU. Investigate repeated installs if CPU exceeds 10.9068 seconds.

Existing assertions and Make output provide test diagnostics. Production
logging and metrics are unchanged.
