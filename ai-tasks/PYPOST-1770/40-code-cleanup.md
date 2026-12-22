# PYPOST-1770 — Cleanup review

- Removed three legacy classes and repeated document setup. Shared immutable
  text fixtures serve the CI checks. Resolver and service state remain local
  to each case.
- Updated the workflow helper import registry and both live developer guides.
  No obsolete module references remained outside historical task records.
- Retained explicit timeout markers for every migrated case. No application
  code or lint allowances changed.

`make lint` and all 25 targeted tests passed. The full test and coverage
runs were in progress at review time.
