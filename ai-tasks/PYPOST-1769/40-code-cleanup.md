# PYPOST-1769 — Smoke test cleanup

## Fixture and lint review

Explicit fixture aliases removed unused imports and redefinition warnings.
`make lint-tests-prune` removed obsolete allowances only for the filtering and
installation modules. `make lint` passed. The four modules retain explicit
60-second timeout markers and their original 16 case names.

## Verification

The 16-case comparison and four PYPOST-1262 invariant checks passed. After
strengthening the bare scenario to check both dev and OTel stamps before and
after automatic installation, all four installation cases passed again.

The full `make test` run reported 530 passed, 10 failed and 8 skipped files.
Triage found no new failures attributable to this change. Coverage was still
running at this review.
