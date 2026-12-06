# PYPOST-1613: Dev Docs

## Updates

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/architecture_audit.md` | **Updated** — refreshed with verified `PYPOST-1613` architecture & package boundaries audit findings, current 333-module & LOC/quality-gate inventory, `PYPOST-684` → `PYPOST-1613` delta table, and Jira Debt links | Keep developer-facing boundary audit documentation aligned with the 2026-12-06 codebase state and tracked remediation tickets while preserving historical `PYPOST-684` context |
| `doc/dev/README.md` | **Updated** — updated the Audits TOC label for `architecture_audit.md` to `(PYPOST-684 / PYPOST-1613)` | Ensure developers discover both the `PYPOST-684` baseline and the `PYPOST-1613` follow-up audit from the dev docs index |

*Note on scope:* Per `PYPOST-1613` audit-only boundaries, zero edits were made under `pypost/`,
`tests/`, or `scripts/`. Broader `doc/adr/README.md` (`ADR-011`–`ADR-015`) and `doc/dev/`
synchronization (`architecture.md` directory tree, `presenter_architecture.md` `HistoryPresenter`
ghost, `testability.md` table) remains cross-referenced to `PYPOST-1619` (`F-P2-006`).

## Key Points for Maintainers

- **Full audit report:** [30-audit-report.md](30-audit-report.md) (0 P0, 4 P1, 6 P2, 3 P3 across 333 modules)
- **Developer-facing summary:** [doc/dev/architecture_audit.md](../../doc/dev/architecture_audit.md)
- **Consolidated follow-up Debt tickets:** [60-tech-debt.md](60-tech-debt.md)
  - New Debt items (`TD-1`–`TD-6`):
    [PYPOST-1621](https://pypost.atlassian.net/browse/PYPOST-1621),
    [PYPOST-1622](https://pypost.atlassian.net/browse/PYPOST-1622),
    [PYPOST-1623](https://pypost.atlassian.net/browse/PYPOST-1623),
    [PYPOST-1624](https://pypost.atlassian.net/browse/PYPOST-1624),
    [PYPOST-1625](https://pypost.atlassian.net/browse/PYPOST-1625),
    [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626)
  - Reused open tickets & accepted/cross-referenced items:
    [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474),
    [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475),
    [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554),
    [PYPOST-1591](https://pypost.atlassian.net/browse/PYPOST-1591),
    [PYPOST-1592](https://pypost.atlassian.net/browse/PYPOST-1592),
    [PYPOST-1593](https://pypost.atlassian.net/browse/PYPOST-1593),
    [PYPOST-701](https://pypost.atlassian.net/browse/PYPOST-701),
    and [PYPOST-1619](https://pypost.atlassian.net/browse/PYPOST-1619)

## Boundary Rules (Quick Reference)

```text
main.py    →  ui/, core/, core/qt/, models/  (deferred attach IPC in agent/)
daemon.py  →  core/qt/, core/                (headless; no QtWidgets/QtGui/ui/agent)
agent/     →  main.py, ui/, core/, models/   (never imported by core/ui/daemon)
ui/        →  core/, core/qt/, models/
core/qt/   →  core/, models/                 (non-widget Qt glue only)
core/      →  models/                        (Qt-free business logic; 3 P1 exceptions tracked in PYPOST-1621)
models/    →  (stdlib / schema libs only)
```
