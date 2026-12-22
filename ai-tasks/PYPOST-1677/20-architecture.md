# PYPOST-1677 — Sprint decomposition

## Research

The scope comes from [PYPOST-1644](https://pypost.atlassian.net/browse/PYPOST-1644).
Repository inspection shows that `tests/makefile_test_helpers.py` already uses
`SharedVenvManager`. The full install has a separate workspace.
`tests/test_pypost_1261_failing_repro.py` combines three legacy test classes
with a ticket-specific regression. The shared Qt helper in
`tests/helpers/qt_wait.py` exports `wait_until`.

## Implementation plan

1. **Smoke setup** — Reuse the existing manager across four affected suites,
   retaining isolated writes, stamp invalidation and real installation checks.
   Compare aggregate user plus system CPU for identical baseline and revised
   workloads under equivalent cache conditions. Require at least 40% savings.
2. **Regression organization** — Move stable repro, ticket and documentation
   checks into feature suites. Convert legacy classes in the migrated set to
   pytest. Map original cases to destinations and verify equivalent assertions.
3. **Waits and skips** — Replace polling sleeps and Qt delays with bounded
   condition checks. Inventory intentional delays separately. Document the
   six audited skip conditions, their triggers and how to enable each test,
   accounting for any skips already removed. Verify success and timeout paths.

Each child must preserve timeout markers on all tests and pass `make test`,
`make test-cov` and `make lint`. Step 3 is N/A — no behavioral change occurs
when creating planning records.

## Architecture

`PYPOST-1644 → three independent stories → sprint 2138`

Separate stories allow independent verification of CPU savings, test coverage
and timing behavior. Each receives the epic parent, scope, acceptance evidence
and a positive Fibonacci estimate in `customfield_10016`. Record the returned
keys. Add those keys to the active sprint and compare the complete key set
against JQL results filtered by project, parent and sprint. Check each estimate
before closing PYPOST-1677.

## Q&A

**How can a retry avoid duplicate work?** Inspect existing epic children and
reuse matching keys before creating missing stories.
