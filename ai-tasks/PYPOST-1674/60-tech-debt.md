# PYPOST-1674 — Technical debt analysis

## Shortcuts Taken

The [verified inventory](30-development.md) matches all 15 outcomes in the
[delivery plan](20-architecture.md). Each issue stays within the 8 SP limit.
No temporary workaround or deviation from the plan was needed.

## Code Quality Issues

Line counts in the plan are snapshots. After PYPOST-1748, PYPOST-1749 must remeasure
`collections_presenter.py` against its existing cap and PYPOST-1751 must measure
`collection_import_actions.py` before setting its new cap.

## Missing Tests

JQL confirmed each child's parent, sprint and estimate. This task changes no tests,
so no timeout markers are missing. PYPOST-1749 groups six extractions under one
10% headroom rule. Each module still needs its own regression evidence.

## Performance Concerns

The planning records change no runtime behavior or user controls. They introduce
no performance concerns or user documentation changes.

## Follow-up Tasks

All implementation work is already tracked. No new debt or planning blockers remain.

- [PYPOST-1748](https://pypost.atlassian.net/browse/PYPOST-1748) — two collection constructors.
- [PYPOST-1749](https://pypost.atlassian.net/browse/PYPOST-1749) — six module extractions.
- [PYPOST-1750](https://pypost.atlassian.net/browse/PYPOST-1750) — two MCP constructors.
- [PYPOST-1751](https://pypost.atlassian.net/browse/PYPOST-1751) — five new module caps.
