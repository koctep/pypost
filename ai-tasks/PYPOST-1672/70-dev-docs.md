# PYPOST-1672: Dev Docs

## Updates

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/maintainability_audit.md` | **TD-3 row** (`:61`, Key Findings & Follow-up Debt table): one sentence appended to the Scope cell: decomposed by [PYPOST-1672](https://pypost.atlassian.net/browse/PYPOST-1672) into `PYPOST-1717`–`PYPOST-1724`, with an in-page link to `#complexity-hotspots` | The row is where the page tracks PYPOST-1648; it said nothing about the decomposition |
| `doc/dev/maintainability_audit.md` | **Complexity Hotspots** (`:192`–`213`): the sentence "Decomposition is tracked in PYPOST-1648" is kept. After it: a short paragraph (planning task PYPOST-1672, `8` Debt children, sprint 2133, `31` SP, all open, link to the decomposition notes) and a `3`-item ordered list of the planned order with browse links for all `8` children and PYPOST-1647. The PYPOST-687 `_rewrite_environments` sentence is now its own paragraph, with its text unchanged | Readers of the hotspot table can see which child owns each function and in what order the children run |

Planned order on the page, copied from `ai-tasks/PYPOST-1648/decomposition-notes.md`
§ Execution Strategy:

1. [PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717) (`make check-complexity`)
   first. [PYPOST-1723](https://pypost.atlassian.net/browse/PYPOST-1723) (`_monitor_loop`
   characterization tests) runs in parallel and should land before PYPOST-1647 starts.
2. [PYPOST-1718](https://pypost.atlassian.net/browse/PYPOST-1718) `resolve`,
   [PYPOST-1719](https://pypost.atlassian.net/browse/PYPOST-1719) `_on_ssl_errors`,
   [PYPOST-1720](https://pypost.atlassian.net/browse/PYPOST-1720) `worker_main`,
   [PYPOST-1721](https://pypost.atlassian.net/browse/PYPOST-1721) `reconcile_references`,
   [PYPOST-1722](https://pypost.atlassian.net/browse/PYPOST-1722) `_McpServerEditor.__init__`.
3. [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) (`_monitor_loop`
   decomposition) only after [PYPOST-1647](https://pypost.atlassian.net/browse/PYPOST-1647) and
   PYPOST-1723 are Done.

*Scope notes:*

- No new `doc/dev/` page. The decomposition plan lives in
  `ai-tasks/PYPOST-1648/decomposition-notes.md` (Step 4), and the page links to it.
- No audit figure changed: the hotspot table, the `TD-3` Scope text before the new sentence,
  and the line "All items below are open" are unchanged. PYPOST-1648 and all `8` children are
  still open, so the page calls none of them done.
- `doc/dev/README.md` was not changed (no new page, and the Audits entry label still holds).
- The page already links `ai-tasks/` files (`../../ai-tasks/PYPOST-1616/...`, `:11`–`17`,
  `:172`), so the new link `../../ai-tasks/PYPOST-1648/decomposition-notes.md` uses the same
  style. The target exists and is not git-ignored, but it is still untracked: it must be
  committed with this task (COMMIT step) so the link resolves on `master`.
- The `TD-3` Scope cell lists three functions, while the epic covers six (the hotspot table
  lists five; `_on_ssl_errors` comes from `F-P1-003`). This is audit text and was not changed.
- No edits to `pypost/`, `tests/`, `scripts/`, `Makefile`, CI, other `doc/` files, or other
  `ai-tasks/` folders. No Jira writes in this step.

## Validation

Both commands ran from the repository root on 2026-12-09 after the doc edits.

| Command | Exit | Output |
| --- | ---: | --- |
| `td-log run test --task PYPOST-1672 -- make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; `flake8 --jobs=1 pypost/` clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `td-log run test --task PYPOST-1672 -- make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (562 completed tasks; 2 grandfathered legacy gaps)` |

`make lint` does not check `doc/dev/`, so the edited page was also checked read-only with shell
utilities (`awk`, `grep`, `ls`, `git check-ignore`). Nothing was written to the repository:

- `0` new non-table lines over `100` characters. The one longer non-table line (`:375`,
  `129` characters) was already there at `ef032ce3` (`:355`). The edited `TD-3` row is a table
  row and may be long;
- `0` trailing-whitespace lines;
- the relative link `../../ai-tasks/PYPOST-1648/decomposition-notes.md` resolves from
  `doc/dev/`, and `git check-ignore` reports it as not ignored. The anchor
  `#complexity-hotspots` matches the heading `## Complexity Hotspots` (`:180`);
- `git diff --stat` lists only `doc/dev/maintainability_audit.md` (`22` insertions,
  `2` deletions) among tracked files.

## Acceptance Checklist (Step 8)

- [x] `doc/dev/maintainability_audit.md` says that PYPOST-1648 has been decomposed
  (PYPOST-1672) in both places that track it: the `TD-3` row and the Complexity Hotspots
  paragraph.
- [x] All `8` child keys are listed with browse links, and the planned order is given:
  PYPOST-1717 first, PYPOST-1724 after PYPOST-1647 and PYPOST-1723.
- [x] No audit figure changed, and no child or epic is called done.
- [x] Lines are at most `100` characters outside tables. There are no `file://` links and no
  links into git-ignored paths, and every relative link and anchor resolves.
- [x] No new doc page was created.
- [x] `make lint` and `make verify-ai-tasks` exit `0`.
- [ ] User review of the documentation (`td-70-dev-docs` step 4). The gate owner handles this.

## Related Docs

- [doc/dev/maintainability_audit.md](../../doc/dev/maintainability_audit.md): maintainability
  audit summary (`TD-3` row, Complexity Hotspots)
- [ai-tasks/PYPOST-1648/decomposition-notes.md](../PYPOST-1648/decomposition-notes.md):
  decomposition plan for epic PYPOST-1648
- [60-tech-debt.md](60-tech-debt.md): Step 7 analysis (TD-2 sprint-2133 / PYPOST-1647 decision)
