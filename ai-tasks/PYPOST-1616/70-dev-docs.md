# PYPOST-1616: Dev Docs

## Updates

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/maintainability_audit.md` | **Updated** — added `PYPOST-1616` report and debt links, a current executive summary (`333` modules / `70,191` LOC; `12` findings: `0 P0`, `4 P1`, `5 P2`, `3 P3`; all `4` static Make gates green), the `TD-1`–`TD-12` → `PYPOST-1646`–`PYPOST-1657` follow-up table, reused tickets (`PYPOST-1626`, `PYPOST-1635`, `PYPOST-1645`), a concurrency and Qt lifecycle conventions section, and current `FILE_CAPS` headroom, complexity hotspots, and exception-handling inventory. Corrected stale or wrong facts: the `make lint` composition, CI lint parity (now `PYPOST-1635`), the cap-check command (`make check-baseline-metrics`), the PYPOST-687 `make lint` baseline row (`FAIL`, 4 errors, not `PASS`), resolved cap breaches (`PYPOST-728`), the fold-scanner status (`PYPOST-732`, partial), and sibling-audit labels | Keep the developer-facing maintainability summary aligned with the 2026-12-06 codebase and its tracked follow-ups, and keep the `PYPOST-687` baseline as historical context |
| `doc/dev/README.md` | **Updated** — Audits index label for `maintainability_audit.md` changed to `(PYPOST-687 / PYPOST-1616)` | Let developers find both the baseline and the re-audit from the dev docs index; same pattern as `PYPOST-1613`–`PYPOST-1615` |

*Scope notes:*

- Per `AC-8`, there were no edits under `pypost/`, `tests/`, `scripts/`, or `.github/`. No new
  `doc/dev/` page was added.
- `doc/dev/static_type_checking.md` still cites `180` known `mypy` errors (live: `175`). Fixing it
  is in the scope of [PYPOST-1657](https://pypost.atlassian.net/browse/PYPOST-1657) (`TD-12`), so
  this step left that file unchanged. `maintainability_audit.md` notes the drift and points to the
  ticket.
- The Code Audit Hub table in `doc/dev/documentation_audit.md` was not changed. That matches the
  sibling audits `PYPOST-1613`–`PYPOST-1615`, which left the hub table alone too.
- Every follow-up is documented as open. The doc does not describe any remediation as done unless
  the audit verified it (the `PYPOST-687` items).

## Key Maintainer Takeaways

- **Full audit report:** [30-audit-report.md](30-audit-report.md)
- **Developer-facing summary:**
  [doc/dev/maintainability_audit.md](../../doc/dev/maintainability_audit.md)
- **Gates are green, guardrails are tight:** `make lint`, `make typecheck` (`175` frozen errors),
  `make check-baseline-metrics`, and `make verify-ai-tasks` all pass. `15 / 18` `FILE_CAPS`
  entries are under 10% headroom and `3` are at 0%, so a one-line change to
  `collection_item_dispatch.py`, `core/qt/worker.py`, or `collections_presenter.py` fails the
  cap gate.
- **P1 risks are in production concurrency and complexity:** unsafe `QThread` disposal
  (`F-P1-001`), blocking work and Qt emits under locks (`F-P1-002`), functions up to `CC=79` /
  `ND=10` (`F-P1-003`), and low adoption of `adaptive_thread_join` (`4` sites) and
  `CancellationToken` (`3 / 14` `QThread`s) (`F-P1-004`).
- **PYPOST-687 delta:** `7` of `13` recommendations are Resolved and `6` are Partially Resolved.
  `except Exception` density rose from `1.77` to `2.91` per kLOC, and functions `>= 80` LOC rose
  from `12` to `84`.

## Follow-up Jira Links

- **New Debt issues ([60-tech-debt.md](60-tech-debt.md)):**
  - `TD-1` (High — `F-P1-001`, `F-P1-004`):
    [PYPOST-1646](https://pypost.atlassian.net/browse/PYPOST-1646)
  - `TD-2` (High — `F-P1-002`):
    [PYPOST-1647](https://pypost.atlassian.net/browse/PYPOST-1647)
  - `TD-3` (High — `F-P1-003`):
    [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648)
  - `TD-4` (High — `F-P1-004`):
    [PYPOST-1649](https://pypost.atlassian.net/browse/PYPOST-1649)
  - `TD-5` (Medium — `F-P2-001`):
    [PYPOST-1650](https://pypost.atlassian.net/browse/PYPOST-1650)
  - `TD-6` (Medium — `F-P2-001`, `F-P3-003`):
    [PYPOST-1651](https://pypost.atlassian.net/browse/PYPOST-1651)
  - `TD-7` (Medium — `F-P2-002`):
    [PYPOST-1652](https://pypost.atlassian.net/browse/PYPOST-1652)
  - `TD-8` (Medium — `F-P2-003`):
    [PYPOST-1653](https://pypost.atlassian.net/browse/PYPOST-1653)
  - `TD-9` (Medium — `F-P2-004`, `F-P3-003`):
    [PYPOST-1654](https://pypost.atlassian.net/browse/PYPOST-1654)
  - `TD-10` (Medium — `F-P2-004`):
    [PYPOST-1655](https://pypost.atlassian.net/browse/PYPOST-1655)
  - `TD-11` (Medium — `F-P2-005`):
    [PYPOST-1656](https://pypost.atlassian.net/browse/PYPOST-1656)
  - `TD-12` (Low — `F-P3-001`, `F-P3-002`):
    [PYPOST-1657](https://pypost.atlassian.net/browse/PYPOST-1657)
- **Reused existing tickets:**
  [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626) (`MYPY_PATHS` onboarding,
  `>1,000` LOC splits),
  [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635) (CI `lint-tests` / `typecheck`
  parity), [PYPOST-1645](https://pypost.atlassian.net/browse/PYPOST-1645) (high-signal
  test-lint burn-down)
- **Cross-referenced Code Audit story:**
  [PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) (`Audit: observability and
  logging` — log-severity policy only)

## Related Docs

- [doc/dev/maintainability_audit.md](../../doc/dev/maintainability_audit.md) — published
  developer audit summary
- [doc/dev/static_type_checking.md](../../doc/dev/static_type_checking.md) — `mypy` baseline
  workflow (baseline count drift tracked in `PYPOST-1657`)
- [doc/dev/solid_audit.md](../../doc/dev/solid_audit.md) — `FILE_CAPS` refresh procedure
- [doc/dev/zombie_thread_registry.md](../../doc/dev/zombie_thread_registry.md) —
  `adaptive_thread_join` and zombie worker tracking
- [doc/dev/presenter_teardown.md](../../doc/dev/presenter_teardown.md) — `TeardownResult`
  teardown contract
