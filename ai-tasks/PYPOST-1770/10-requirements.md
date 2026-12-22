# PYPOST-1770 — Consolidate stable regression coverage

## Goals

Reduce the number of standalone test files while keeping regression checks
discoverable alongside the behavior they protect.

## User stories

- As a maintainer, I want one place to review related behavior and documentation
  checks without having to know historical issue numbers.
- As a reviewer, I need to trace each moved scenario and its assertions so I can
  identify lost coverage.

## Task description

Consolidate stable Python tests from `*_repro.py`, `test_pypost_*` and
repetitive documentation checks into domain suites. Modernize the legacy
classes in migrated modules, including the PYPOST-1261 regression.
Preserve existing behavior and unrelated tests.

## Definition of done

- Record original checks and destinations, verify equivalent assertions and
  demonstrate a net decrease in standalone test files.
- Convert migrated `unittest.TestCase` classes to pytest. Preserve setup,
  error handling, isolation and all regression scenarios.
- Maintain 100% explicit timeout marker coverage. Run `make test`,
  `make test-cov` and `make lint` with no new failures relative to baseline.

## Q&A

**What limits the migration?** Select stable checks with a clear domain
destination. Unrelated legacy classes remain outside this story.
