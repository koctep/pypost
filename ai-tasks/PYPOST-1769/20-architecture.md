# PYPOST-1769 — Smoke workspace design

## Research

`tests/makefile_test_helpers.py` already materializes the shared base through
`SharedVenvManager`. The class-scoped workspace retains installation stamps
between cases. In `test_makefile_target_install_test.py` the minimal install
writes both stamps before the bare test runs. Filtering also repeats four
installs and leaves synthetic failures behind.

## Architecture

`SharedVenvManager → private workspace → _run_make → recipe or dry-run output`

Reuse the existing bounded base preparation. Mutate only private workspaces.
Keep the four modules, all 16 case names and explicit timeouts of at most
60 seconds to preserve the PYPOST-1262 split and PYPOST-1555 parallel budgets.

- **Installation** — Give bare and real installation scenarios fresh state.
  Exercise actual dependency installation, imports and test execution.
- **Filtering** — Register markers before a single real class install. Isolate
  generated test files per case so order cannot affect marker or argument checks.
- **Stamp suites** — Set current, absent and stale stamp states explicitly.
  Pass `-n` to `_run_make` to inspect actual Make decisions for each extra
  without repeatedly invoking pip. Retain prerequisite checks. Real installation
  tests provide separate execution coverage.

## Implementation plan

First add an absent dev stamp assertion before the bare test runs `make test`.
Run the minimal installation case followed by the bare case in the same class.
The second case should fail on the leftover stamp. Then isolate installation
state, share filtering setup and streamline stamp checks. Repeat the ordered
pair, all 16 workload cases and the PYPOST-1262 invariants. Compare aggregate
CPU against the requirements budget and run the quality gates.

## Q&A

**Why avoid a single writable environment?** A prior installation can mask
broken automatic setup and a previous failing test file can alter selection.
