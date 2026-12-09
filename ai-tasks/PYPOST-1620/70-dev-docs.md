# PYPOST-1620: Dev Docs

## Updates

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/dependencies_audit.md` | **Rewritten** as the living dependencies and supply-chain audit summary (`151` → `549` lines). See the section list below | `10-requirements.md` Workflow Notes (Step 8), `AC-15`; `60-tech-debt.md` "Step 8 Refresh Item" assigns `F-P2-011` to this step |
| `doc/dev/README.md` | **Updated**: Audits entry label changed to `Dependencies and Supply Chain Audit (PYPOST-691 / PYPOST-1620)` (`1` line) | Same pattern as the `PYPOST-1613`–`PYPOST-1619` entries |
| `doc/dev/documentation_audit.md` | **Hub edits only** (`2` lines changed, `1` added): "Status as of" `2026-12-08` → `2026-12-09` (`:101`–`102`); the `PYPOST-1620` hub entry (`:126`) changed from `pending; no report yet` to a link to `ai-tasks/PYPOST-1620/30-audit-report.md` (completed); the Step 8 note of `PYPOST-1619` (`:257`–`261`) gained one sentence saying `PYPOST-1620` has since been completed | `10-requirements.md` Step 8; the earlier sentence of that note was true for the `PYPOST-1619` version and is kept |

Sections of the refreshed `dependencies_audit.md`:

- **Audit Reports:** links to the `PYPOST-1620` report, evidence, debt, and signals files and to
  the `PYPOST-691` report and debt file; audit date 2026-12-09, audit commit `87155c13`, epic
  `PYPOST-1612`. A sentence states that every changeable count is "as of `87155c13`".
- **Executive Summary (PYPOST-1620):** the report § 1 verdict, `34` active findings (`6` P0,
  `7` P1, `16` P2, `5` P3) plus `F-P1-002` withdrawn, the **Gate Results** table, a **Results at
  a Glance** list (inventory, locks, install paths, lock drift, advisories, licenses, CI,
  packaging, reproducibility, documentation), the § 1 top findings, and the verified positive
  controls.
- **Dependency Inventory:** the per-set table (§ 5), the `11`-row production table (constraints
  were Accurate in `E-6` `C-024`–`C-034` and are kept), the `10`-package `dev` and `2`-package
  `otel` extras, and the `5` undeclared direct imports (§ 7.3).
- **Install Paths and Locks:** `0` of `11` install paths read a lock (§ 6.3), lock drift and the
  `--upgrade` asymmetry, network in `make test`, cross-lock disagreement, markerless entries, and
  Dependabot history (§ 6.1, § 6.4, § 6.5).
- **Security Advisories:** the § 8 per-package table, the scan commands (local and CI), the
  scanner range, the unscanned sets, and the current exception process with its CI-only limit
  (`F-P3-005`) and the `TD-6` update duty (`60-tech-debt.md` Step 8 item).
- **Optional Dependency Groups, License Notes, CI and GitHub Actions, Packaging and Wheel
  Content, Build Reproducibility:** report § 9–§ 13. The heading `License Notes` is kept so the
  inbound link `licensing.md:217` → `dependencies_audit.md#license-notes` still resolves.
- **Documentation Accuracy:** the § 14 table (`156` claims) and the list of statements corrected
  on this page (`F-P2-011`).
- **Remediation Map:** `TD-1`–`TD-12` → `PYPOST-1705`–`PYPOST-1716` with browse links,
  priority, SP (total `79`), and owned-finding counts (total `33`, plus `F-P2-011` owned by this
  step); the `TD-3` / `PYPOST-1707` and `TD-4` / `PYPOST-1708` split candidates; owned finding
  IDs per item; the suggested order; the partly covering keys; the **Capability Gaps** table
  `CG-1`–`CG-8` with owners.
- **How to Re-run the Audit:** only `make` targets (the `AC-12` allowlist), grouped as offline,
  network (package index, `uv` on `PATH`), and network plus install (`security-audit`,
  `check-license-inventory` run their `install` prerequisite). Notes on the stamp rule, the
  collapsed `check-lock*` exit codes, the reused `build/` tree, the regeneration targets not to
  run, and the capability gaps. No raw `python`, `pip`, `pip-audit`, or `uv` command appears.
- **Historical Baseline (PYPOST-691):** marked as a point-in-time record and written in the past
  tense: the § 15.3 then/now table, a short past-tense summary (including the `mcp<2` advice,
  now in place), the `12`-row scorecard (§ 15.1: `6` Resolved / `3` Partially resolved / `3`
  Regressed / `0` Not addressed) with residual owners, the regressions, and the § 15.2 re-checked
  findings.
- **Related Work** (kept) and **Related Audits** with the hub link
  (`documentation_audit.md#code-audit-hub`); the sibling labels use the `PYPOST-68x /
  PYPOST-16xx` pattern.

Removed from the old page: the present-tense `PYPOST-691` executive summary and metric table, the
"MCP Stack" section with the June 2026 PyPI statement (`C-042`, Unverifiable and stale; its
advice is kept in the historical section), the `13`-row recommendation table with its status
column and priority counts, and the "Follow-ups … (no Jira links)" line. Their content is
superseded by the `PYPOST-1620` figures or moved to the historical section.

### Figure Sources

Every figure was copied from the `PYPOST-1620` artifacts. None was recomputed:

| Figure | Source |
| --- | --- |
| `34` active findings (`6` / `7` / `16` / `5`), `F-P1-002` withdrawn | report § 1, § 16.1 |
| Gate exits and messages; `make test` `513` / `495` / `11` / `7`, `0` new | report § 1, § 3.2, § 3.3 |
| `24` declared; `11` / `9` / `2`; `10` dev; `2` otel; `52` / `49` / `4` / `105` pins, `97` names | report § 5, § 4.3 |
| `0` of `11` install paths; `16` runtime and `13` dev versions differ | report § 6.3 |
| `53` vs `52`, `24` pins, `lazy-importer 0.1.0`; dev `14` pins | report § 1, § 6.1, § 6.2 |
| `5` of `7` shared names disagree; `0` of `105` hashes; Python `3.11` locks | report § 6.4 |
| `0` Dependabot commits; last production refresh `2f713d72` (2026-08-19) | report § 6.5 |
| `31` rows, `27` IDs, `5` packages, `0` suppressions; per-package IDs and fixes | report § 8 |
| `52` rows: `46` / `1` / `4` / `1`; `10` non-SPDX rows; `uvicorn` `0.52.3` vs `0.52.4` | report § 10.1 |
| `10` jobs, `65` steps, `28` `uses:` (`24` + `4`), `1` of `10` `permissions`, `6` `pip`, `8` `apt` | report § 11, § 4.3 |
| `19` packages, `24` directories, `6` not listed, `33` of `338` members, `2` of `3` scripts | report § 12, § 16.1 |
| `6` path verdicts (`5` not reproducible) | report § 13 |
| `156` claims (`100` / `43` / `13`, `28%`); per-document rows; this page `57` / `32` / `15` / `10` | report § 14, `E-6` |
| `PYPOST-691` delta `6` / `3` / `3` / `0`, scorecard rows, residual owners | report § 15.1, `60-tech-debt.md` |
| Then/now table (`15` → `11`, `2` → `10` jobs, …) | report § 15.3 |
| Then/now "Pinned direct" row: `1` (`pydantic>=2.0`, lower bound only), not "exactly pinned" | `ai-tasks/PYPOST-691/30-audit-report.md:16`, `:39`; deviates from report § 15.3 (`30-audit-report.md:837`), which labels it "exactly pinned" (Step 8 review fix) |
| `TD-*` → Jira keys, priority, SP (`79`), split candidates, owned findings per item | `60-tech-debt.md` "Jira issues (Phase D)", accounting check |
| `CG-1`–`CG-8` and owners | report § 17.2, `60-tech-debt.md` |
| Target prerequisites (`install` for `security-audit`, `check-license-inventory`; `uv` on `PATH`) | `Makefile:59`, `:92`, `:124`, `:253`, `:265` (read-only) |

*Scope notes:*

- Per `AC-15`, only `doc/dev/dependencies_audit.md`, the `doc/dev/README.md` Audits entry, the
  `doc/dev/documentation_audit.md` hub lines, and this file were edited in this step. No edits
  to `pypost/`, `tests/`, `scripts/`, `.github/`, the `Makefile`, build, lock, or license files,
  other `ai-tasks/` folders, or `ai-tasks/sprint-2129/`.
- `00-roadmap.md` was not edited by this step; the orchestrator records STEP 8.
- The "Related Audits" footers of the sibling pages, including the
  `Dependencies and Supply Chain Audit (PYPOST-691)` label at `documentation_audit.md:388`, were
  not changed: the Step 8 brief limits the hub page to three edits, and the sibling labels belong
  to `PYPOST-1702` (`TD-9` of `PYPOST-1619`), as `PYPOST-1619` left them.
- `doc/dev/licensing.md`, `setup.md`, and `testing.md` were not corrected here; their `28`
  inaccurate claims belong to `TD-11` (`PYPOST-1715`). The refreshed page says the code,
  `Makefile`, and workflow are authoritative until then.
- **Jira link convention:** browse links appear only in the `12`-row Debt Issues table, as in
  `PYPOST-1619`; the page states the convention is open (`PYPOST-1702`). Other keys, including
  the `PYPOST-691` follow-up keys, are plain code spans.
- Every follow-up is described as open. The page calls a fix done only for `F-P2-011`.

## Step 8 Finding Resolved

| Finding | Defect (report § 14, `E-6`) | Resolution in this step |
| --- | --- | --- |
| `F-P2-011` | `dependencies_audit.md`: `15` inaccurate claims (`C-001`, `C-002`, `C-003`, `C-008`, `C-012`, `C-018`, `C-020`, `C-021`, `C-035`, `C-036`, `C-039`, `C-044`, `C-055`, `C-056`, `C-057`) and `4` missing statuses (`R-P1-001`, `R-P2-004`–`R-P2-006`) | Page rewritten as the living `PYPOST-1620` summary with dated figures, the `TD-n` → Jira map, and `PYPOST-691` as the historical baseline (`60-tech-debt.md` Step 8 item). Each claim is corrected from the `E-6` evidence column, as below |

| Claim | Old statement | Now |
| --- | --- | --- |
| `C-001`, `C-002` | `13` direct production dependencies | `11` (and `15` at the `PYPOST-691` date, historical table) |
| `C-003` | `1` unpinned direct dep, `pydantic>=2.0` | `0` unbounded; `2` bounded ranges (`pydantic>=2.11,<3`, `mcp>=1.27,<2`) |
| `C-008` | Direct deps pinned to CI-tested versions | `9` exact + `2` ranges; every install, CI included, resolves ranges |
| `C-012` | Production lock CI verification remains local-only | CI job `check-lock` runs `make check-lock` |
| `C-018` | `make security-audit` requires `make install` first | It runs its `install` prerequisite itself |
| `C-020`, `C-021` | `pip-audit` pinned in `[dev]`; same scanner version locally and in CI | `pip-audit>=2,<4`, resolved at each install; versions can differ (`F-P2-010`) |
| `C-035`, `C-039` | Runtime transitive and dev versions installed from the locks | `0` of `11` install paths read a lock |
| `C-036` | `dev` extra of `7` packages | `10` packages, listed |
| `C-044` | PySide6: LGPL-3.0 | `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`; `PySide6_Addons` named |
| `C-055` | `R-P3-005` as a `PYPOST-691` recommendation (`PYPOST-809`) | Not a `PYPOST-691` item; `PYPOST-809` handled the unticketed `L-003` |
| `C-056` | Priority counts P1 2, P2 6, P3 4 beside a `13`-row table | `12` follow-ups (`2` / `6` / `4`) in the scorecard |
| `C-057` | Follow-ups have no Jira links | `PYPOST-777`–`PYPOST-788` named in the scorecard |
| Missing statuses | `R-P1-001`, `R-P2-004`–`R-P2-006` had no status | All `12` rows scored from repository evidence (§ 15.1) |

Also updated: `C-042` (Unverifiable, stale `mcp` v2 advice) moved to the historical section;
`C-015` (Dependabot "opens weekly PRs", Unverifiable) replaced by the config facts and `0`
Dependabot-authored commits; `C-023` (exception process, Accurate) kept with its CI-only limit
(`F-P3-005`) and the note that `TD-6` must update it.

Audit defects deliberately not repeated on the refreshed page:

- every line outside tables is at most `100` characters; `2` table rows (`:146`, `:479`) are
  longer (checked by character count);
- only `-` bullets are used; headings nest without skipping a level;
- the one fence has a language (`bash`); there is no trailing whitespace;
- there are no `file://` links and no links into git-ignored paths;
- every relative link resolves, and the in-page anchors are plain-word headings;
- commands are `make` targets only;
- every changeable count carries its as-of commit `87155c13`.

## Key Maintainer Takeaways

- **Full audit report:** [30-audit-report.md](30-audit-report.md)
- **Developer-facing summary:**
  [doc/dev/dependencies_audit.md](../../doc/dev/dependencies_audit.md)
- **P0 now:** `27` advisory IDs in `5` shipped packages (`TD-1`) and a wheel that cannot start the
  GUI (`TD-2`).
- **Locks:** `0` of `11` install paths read a lock (`TD-3`); the lock gates follow the live index
  (`TD-4`).
- **PYPOST-691 delta:** `6` Resolved, `3` Partially resolved, `3` Regressed, `0` Not addressed.

## Follow-up Jira Links

- `TD-1` (Highest, `5` SP): [PYPOST-1705](https://pypost.atlassian.net/browse/PYPOST-1705)
- `TD-2` (Highest, `5` SP): [PYPOST-1706](https://pypost.atlassian.net/browse/PYPOST-1706)
- `TD-3` (High, `13` SP, split candidate):
  [PYPOST-1707](https://pypost.atlassian.net/browse/PYPOST-1707)
- `TD-4` (High, `13` SP, split candidate):
  [PYPOST-1708](https://pypost.atlassian.net/browse/PYPOST-1708)
- `TD-5` (High, `8` SP): [PYPOST-1709](https://pypost.atlassian.net/browse/PYPOST-1709)
- `TD-6` (High, `5` SP): [PYPOST-1710](https://pypost.atlassian.net/browse/PYPOST-1710)
- `TD-7` (High, `5` SP): [PYPOST-1711](https://pypost.atlassian.net/browse/PYPOST-1711)
- `TD-8` (High, `8` SP): [PYPOST-1712](https://pypost.atlassian.net/browse/PYPOST-1712)
- `TD-9` (Medium, `5` SP): [PYPOST-1713](https://pypost.atlassian.net/browse/PYPOST-1713)
- `TD-10` (Medium, `5` SP): [PYPOST-1714](https://pypost.atlassian.net/browse/PYPOST-1714)
- `TD-11` (Medium, `5` SP): [PYPOST-1715](https://pypost.atlassian.net/browse/PYPOST-1715)
- `TD-12` (Low, `2` SP): [PYPOST-1716](https://pypost.atlassian.net/browse/PYPOST-1716)

## Validation

Both commands ran from the repository root on 2026-12-09 after the doc edits.

| Command | Exit | Output |
| --- | ---: | --- |
| `td-log run test --task PYPOST-1620 -- make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; `flake8 --jobs=1 pypost/` clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `td-log run test --task PYPOST-1620 -- make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (561 completed tasks; 2 grandfathered legacy gaps)` |

`make lint` does not check `doc/dev/`, so the three documents were also checked read-only with
shell utilities (`awk`, `wc -m`, `grep`, `git check-ignore`; nothing written to the repository):

- `dependencies_audit.md`: `0` non-table lines over `100` characters (`2` table rows longer),
  `0` trailing-whitespace lines, `0` `*` bullets, `0` `file://` occurrences;
- all `21` distinct relative link targets of `dependencies_audit.md` exist, and
  `git check-ignore` reports none of them as ignored; the `3` in-page anchors
  (`#documentation-accuracy`, `#capability-gaps`, `#historical-baseline-pypost-691`) match
  headings on the page;
- the inbound anchored links still resolve: `licensing.md:217` → `#license-notes` and the `7`
  inbound `documentation_audit.md#code-audit-hub` links in `doc/dev/`. Two unanchored prose
  section references do not: `setup.md:193` (§ MCP Stack, removed) and `testing.md:2262`
  (§ CVE Scanning, now § Security Advisories) name sections that no longer exist; repointing
  them belongs to `TD-11` (`PYPOST-1715`), since those files are outside Step 8 scope;
- deviation: one empty `python3 -` heredoc was run by mistake during the checks. It executed
  nothing, wrote nothing, and changed no result;
- `documentation_audit.md`: the new hub link target exists and is not ignored; the changed and
  added lines are within `100` characters. The one long line (`:327`) and the two prose
  mentions of `file://` (`:78`, `:348`) were there at `87155c13` and are outside the Step 8 edits;
- `README.md`: the changed line is `90` characters.

`git diff --stat HEAD -- pypost/ tests/ scripts/ Makefile pyproject.toml .github/ LICENSES/` is
empty; `git diff --stat HEAD -- doc/` lists only `doc/dev/README.md`,
`doc/dev/dependencies_audit.md`, and `doc/dev/documentation_audit.md`.

## Acceptance Checklist (Step 8)

- [x] `doc/dev/dependencies_audit.md` is the `PYPOST-1620` summary. It carries the report's exact
  counts, each changeable figure tagged "as of `87155c13`" (figures copied, not recomputed).
- [x] `F-P2-011` resolved: all `15` inaccurate claims corrected and all `12` `PYPOST-691`
  follow-ups scored, including the `4` that had no status.
- [x] `PYPOST-691` figures relabelled as the historical baseline, with the § 15.1 scorecard
  (`6` / `3` / `3` / `0`) and residual owners (`FR-11`).
- [x] Remediation map `TD-1`–`TD-12` → `PYPOST-1705`–`PYPOST-1716` with browse links, priority,
  and SP (`79`), and the `PYPOST-1707` / `PYPOST-1708` split candidates (`FR-12`).
- [x] Capability gaps `CG-1`–`CG-8` listed with owners (`FR-14`).
- [x] Re-run procedure uses `make` targets only and states which need the network or an
  install (`AC-12` allowlist; `AGENTS.md` Make-only).
- [x] No `file://` links, no links into git-ignored paths, all relative links resolve, lines
  within `100` characters; "Related Audits" footer with the hub link kept.
- [x] `doc/dev/README.md` Audits entry reads `Dependencies and Supply Chain Audit (PYPOST-691 /
  PYPOST-1620)`.
- [x] `doc/dev/documentation_audit.md`: only the hub status date, the `PYPOST-1620` entry
  (completed, report link), and the completion note on the `PYPOST-1619` Step 8 bullet changed.
- [x] `AC-15`: `doc/` edits limited to the three Step 8 documents. No other task folder, source,
  test, script, build, lock, or CI file was edited; `00-roadmap.md` untouched.
- [x] `make lint` and `make verify-ai-tasks` exit `0`.

## Related Docs

- [doc/dev/dependencies_audit.md](../../doc/dev/dependencies_audit.md): published dependencies
  and supply-chain audit summary
- [doc/dev/documentation_audit.md](../../doc/dev/documentation_audit.md): Code Audit hub
- [doc/dev/licensing.md](../../doc/dev/licensing.md): PySide6 distribution guidance
  (corrections owned by `PYPOST-1715`)
