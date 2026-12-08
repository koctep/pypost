# PYPOST-1619: Dev Docs

## Updates

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/documentation_audit.md` | **Rewritten** as the living documentation-audit summary and Code Audit hub (`130` → `387` lines after review fix round 1). See the section list below | `10-requirements.md` Workflow Notes (Step 8), `20-architecture.md` step table (row 8), `AC-14`; `60-tech-debt.md` "Step 8 Refresh Items" assigns `F-P3-007` and `F-P3-034` to this step |
| `doc/dev/README.md` | **Updated** — Audits entry label changed to `Documentation and ADR Alignment Audit (PYPOST-690 / PYPOST-1619)` (`1` line) | Same pattern as the `PYPOST-1613`–`PYPOST-1618` entries |

Sections of the refreshed `documentation_audit.md`:

- **Audit Reports:** links to the `PYPOST-1619` report, evidence, and debt files and to the
  `PYPOST-690` report and debt file; audit date 2026-12-08, audit commit `4727e37c`, epic
  `PYPOST-1612`.
- **Executive Summary (PYPOST-1619):** the three structural gaps and the Library Manager gap
  (report § 1), `105` findings (`0` P0, `12` P1, `39` P2, `54` P3), a **Results at a Glance**
  list (report § 1.1, § 3.2, § 10, § 11), and the § 1.2 top findings.
- **Code Audit Hub:** the heading text is kept, so the `documentation_audit.md#code-audit-hub`
  links in the seven sibling summaries still resolve. Nine entries. `PYPOST-1613`–`PYPOST-1618`
  are listed as completed with links to their reports and their first-round baselines
  (`PYPOST-684`–`PYPOST-689`). `PYPOST-1619` is the current audit (baseline `PYPOST-690`).
  `PYPOST-1620` is pending with no report link; `PYPOST-691` is its baseline. The legacy
  `PYPOST-40` SOLID audit is also listed.
- **ADR Coverage:** row states (`4` Current, `6` Needs update), the `10` missing ADR-required
  decisions with finding and owner, and the § 9.4 full-records decision.
- **Documentation Gates:** the § 10.4 matrix. It states that a clean `make lint` does not cover
  `doc/dev/` or `doc/adr/`.
- **Known Documentation Drift:** documents where the code is authoritative until the owning
  `TD-*` lands (§§ 6, 7, 9).
- **Remediation Map:** `TD-1`–`TD-11` → `PYPOST-1694`–`PYPOST-1704` with browse links, priority,
  SP (total `78`), and owned-finding counts (total `103`). It also has the `TD-9` /
  `PYPOST-1702` split note, the owned finding IDs per item, the Step 8 ownership of
  `F-P3-007` and `F-P3-034`, the suggested order, and the cross-referenced existing keys
  (Covered, code-only partial cover, deferred sibling items, failing-test keys).
- **How to Re-run the Audit:** only `make` targets (the `AC-11` allowlist). The audit
  scanners are described as non-repository tooling, kept in report § 16 (Appendix G) and
  `31-audit-evidence.md`. Their repository versions are named as `TD-6` and `TD-9` work. No
  raw `python` or `pytest` command appears.
- **Historical Baseline (PYPOST-690):** marked as a point-in-time record and written in the past
  tense. It has a then/now table (`PYPOST-690` vs as of `4727e37c`, § 12.1), the § 12.3 new
  surfaces, and the `13`-row follow-up scorecard (§ 12.2: `3` Resolved / `7` Partially resolved /
  `2` Regressed / `0` Not addressed). Each row names its residual owner, and the residual
  finding IDs follow in a note.

Removed from the old page: the present-tense `PYPOST-690` summary, the stale "Stale vs Current Code"
table, the hub table that linked only first-round reports, the "ADR Alignment", "ai-tasks Artifact
Quality", and high-value-docs sections (their content is superseded by the `PYPOST-1619` figures;
the two `PYPOST-690` counts they held, 141 modules and 7 full Code Audit task sets, are kept in the
historical section), and the "Related Commands" block. That block held a raw `python3 -c` snippet
and a raw `find` count, which break the Make-only rule (`AGENTS.md`).

### Figure Sources

Every figure was copied from the `PYPOST-1619` artifacts. None was recomputed:

| Figure | Source |
| --- | --- |
| `105` findings (`0` / `12` / `39` / `54`), `4` Covered candidates | report § 1.1, § 15 ownership ledger |
| `1,762` claims (`1,621` / `110` / `31`, `6.2%`) in `21` files | report § 1, § 1.1 |
| `31` priority guides (`12,525` lines): `2` / `8` / `19` / `2`; `137` references in `39` files | report § 1, § 1.1 |
| `283` flags; `74` of `196` documents | report § 1.1, § 7.3 |
| `204` files, `1,315` tracked folders; `17` / `19` gated files | report header, § 4, § 10.4 |
| `153` files with violations, `4,305` long lines; `18` links, `6` anchors, `418` `file://` in `20` | report § 1, § 10.2, § 10.3 |
| `560` completed tasks; `574` unrecognized, `159` hidden | report § 3.2, § 11.1, § 11.2 |
| `make test` exit `2` (`492` / `14` / `7` of `513`) | report § 1.1, § 3.2 |
| ADR `10` rows (`4` / `6`), `10` missing, `18` of `20` fail rationale, `6` of `10` guides Drifted | report § 9.1–§ 9.4 |
| `PYPOST-690` delta `3` / `7` / `2` / `0`, scorecard rows and residual owners | report § 12.2, § 15 "Original key" |
| Then/now table (`60`→`168`, `30`→`21`, `3`→`19`, `141`→`333`, `595`→`1,315`, …); `113` guides, `185` modules | report § 12.1 |
| `TD-*` → Jira keys, SP (`78`), priority, `TD-9` split, owned findings per item | `60-tech-debt.md` "Jira issues (Phase D)", coverage matrix, accounting check |
| Cross-referenced keys | report § 3.3, § 13.1, § 13.2; `60-tech-debt.md` |

*Scope notes:*

- Per `AC-14`, only `doc/dev/documentation_audit.md`, the `doc/dev/README.md` Audits entry, and
  this file were edited in this step. No edits to `pypost/`, `tests/`, `scripts/`, `.github/`,
  the `Makefile`, build or lock files, other `ai-tasks/` folders, or `ai-tasks/sprint-2129/`.
- `00-roadmap.md` was not edited by this step; the orchestrator records STEP 8.
- The sibling `*_audit.md` pages, their "Related Audits" labels, and every other drifted document
  were not changed; they belong to `TD-1`–`TD-11`. In particular, the Documentation and ADR
  label in the sibling footers (`PYPOST-690`) is left as is, matching how
  `PYPOST-1613`–`PYPOST-1618` treated the pages they did not own.
- **Jira link convention:** `F-P3-010` (`TD-9`) leaves open whether audit summaries link Jira
  issues inline. The refreshed page puts browse links only in the `11`-row Debt Issues table, as
  the Step 8 brief asks. All other keys are plain code spans. The page also states that the
  convention is open under `TD-9`.
- Every follow-up is described as open. The page calls a fix done only for the two Step 8
  findings.

## Step 8 Findings Resolved

| Finding | Defect (report § 14.4) | Resolution in this step |
| --- | --- | --- |
| `F-P3-007` | The Code Audit hub "Full report" column linked only `PYPOST-684`–`691` and `PYPOST-40`. The `PYPOST-1613`–`1618` reports were not linked (`R-P2-001` / `PYPOST-767` residual) | The **Code Audit Hub** lists `PYPOST-1613`–`PYPOST-1618` (completed, each with its report link) and `PYPOST-1619` (current). `PYPOST-1620` is listed as pending without a link. Each topic also keeps its first-round baseline report, and the legacy `PYPOST-40` audit is kept |
| `F-P3-034` | `documentation_audit.md` stated the `PYPOST-690` snapshot in the present tense ("No `doc/adr/`"; `60` / `141` / `595`) | The `PYPOST-690` figures appear only under **Historical Baseline (PYPOST-690)**. That section is labelled a point-in-time record and is written in the past tense, with the current value as of `4727e37c` beside each figure (`168` / `333` / `1,315` tracked; ADR index exists with `10` rows). The page states that every changeable figure is "as of `4727e37c`" |

Audit defects deliberately not repeated on the refreshed page:

- every line is at most `100` characters, table rows included (`L-1`);
- only `-` bullets are used;
- headings are surrounded by blank lines and nest without skipping a level;
- the one fence has a language (`X-6`);
- there is no trailing whitespace;
- there are no `file://` links (`F-P2-030`) and no links into git-ignored paths (`F-P1-002`,
  `F-P2-026`);
- every relative link resolves;
- in-page anchors are plain-word headings, so the GitHub and repository slugs agree
  (`F-P3-006`);
- commands are `make` targets only (`F-P3-012`, `F-P3-032`);
- there is no claim that CI runs a check (`F-P2-034`);
- every changeable count carries its as-of commit (`M-10`, `M-12`).

## Key Maintainer Takeaways

- **Full audit report:** [30-audit-report.md](30-audit-report.md)
- **Developer-facing summary and hub:**
  [doc/dev/documentation_audit.md](../../doc/dev/documentation_audit.md)
- **User Guide:** right on primary paths; P2 accuracy backlog in `settings.md` and `websocket.md`
  (`TD-4`); no Library Manager page (`F-P1-001`, `TD-3`).
- **Architecture record:** the ADR index has not changed since 2026-07-14. `10` decisions are
  missing, and the format decision is full ADR records (`TD-1`, `TD-2`).
- **Gates:** `make lint` covers `17` / `19` of `204` files, so `doc/dev/` is ungated (`TD-6`,
  `TD-7`).
- **PYPOST-690 delta:** `3` Resolved, `7` Partially resolved, `2` Regressed, `0` Not addressed.

## Follow-up Jira Links

- `TD-1` (High, `8` SP): [PYPOST-1694](https://pypost.atlassian.net/browse/PYPOST-1694)
- `TD-2` (High, `5` SP): [PYPOST-1695](https://pypost.atlassian.net/browse/PYPOST-1695)
- `TD-3` (High, `5` SP): [PYPOST-1696](https://pypost.atlassian.net/browse/PYPOST-1696)
- `TD-4` (Medium, `8` SP): [PYPOST-1697](https://pypost.atlassian.net/browse/PYPOST-1697)
- `TD-5` (High, `5` SP): [PYPOST-1698](https://pypost.atlassian.net/browse/PYPOST-1698)
- `TD-6` (Medium, `8` SP): [PYPOST-1699](https://pypost.atlassian.net/browse/PYPOST-1699)
- `TD-7` (Low, `5` SP): [PYPOST-1700](https://pypost.atlassian.net/browse/PYPOST-1700)
- `TD-8` (Medium, `8` SP): [PYPOST-1701](https://pypost.atlassian.net/browse/PYPOST-1701)
- `TD-9` (Medium, `13` SP, split candidate):
  [PYPOST-1702](https://pypost.atlassian.net/browse/PYPOST-1702)
- `TD-10` (Medium, `5` SP): [PYPOST-1703](https://pypost.atlassian.net/browse/PYPOST-1703)
- `TD-11` (Medium, `8` SP): [PYPOST-1704](https://pypost.atlassian.net/browse/PYPOST-1704)

## Validation

Both commands ran from the repository root on 2026-12-08 after the doc edits.

| Command | Exit | Output |
| --- | ---: | --- |
| `td-log run test --task PYPOST-1619 -- make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; `flake8 --jobs=1 pypost/` clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `td-log run test --task PYPOST-1619 -- make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (560 completed tasks; 2 grandfathered legacy gaps)` |

`make lint` does not check `doc/dev/`, so the refreshed page was also checked read-only with shell
utilities (no Python, nothing written to the repository):

- `awk 'length($0)>100'` finds `0` long lines;
- `grep` finds `0` trailing-whitespace lines and `0` `*` bullets;
- all `41` distinct relative link targets exist;
- `git check-ignore` reports none of them as ignored;
- the `4` in-page anchors (`#code-audit-hub`, `#adr-coverage`, `#remediation-map`,
  `#historical-baseline-pypost-690`) match headings on the page;
- the `7` inbound `documentation_audit.md#code-audit-hub` links in `doc/dev/` still resolve.

`git diff --stat HEAD -- pypost/ tests/ scripts/ Makefile pyproject.toml .github/` is empty;
`git diff --stat HEAD -- doc/` lists only `doc/dev/README.md` and
`doc/dev/documentation_audit.md`.

## Acceptance Checklist (Step 8)

- [x] `doc/dev/documentation_audit.md` is the `PYPOST-1619` summary. It carries the report's
  exact counts, each changeable figure tagged "as of `4727e37c`" (`FR-11`–`FR-13` figures
  copied, not recomputed).
- [x] The Code Audit hub lists the completed `PYPOST-1613`–`PYPOST-1618` and the current
  `PYPOST-1619`, and lists `PYPOST-1620` as pending with no report link (`10-requirements.md`
  Step 8; `F-P3-007`).
- [x] `PYPOST-690` figures relabelled as the historical baseline, with the § 12.2 scorecard
  (`FR-9`, `AC-10`; `F-P3-034`).
- [x] Remediation map `TD-1`–`TD-11` → `PYPOST-1694`–`PYPOST-1704` with browse links and SP
  (`78`), and the `TD-9` / `PYPOST-1702` split candidate (`FR-12`, `AC-13`).
- [x] Re-run procedure uses `make` targets only (`AC-11` allowlist; `AGENTS.md` Make-only).
- [x] No `file://` links, no links into git-ignored paths, and all relative links resolve.
- [x] `doc/dev/README.md` Audits entry reads `Documentation and ADR Alignment Audit (PYPOST-690 /
  PYPOST-1619)`.
- [x] `AC-14`: `doc/` edits limited to the two Step 8 documents. No other task folder,
  source, test, script, build, or CI file was edited.
- [x] `make lint` and `make verify-ai-tasks` exit `0`.

## Related Docs

- [doc/dev/documentation_audit.md](../../doc/dev/documentation_audit.md): published
  documentation-audit summary and Code Audit hub
- [doc/adr/README.md](../../doc/adr/README.md): ADR index (records owned by `PYPOST-1694`,
  `PYPOST-1695`)
- [doc/dev/performance_audit.md](../../doc/dev/performance_audit.md): precedent second-round
  summary (`PYPOST-1618`)

## Review Fix Round 1

The Step 8 review found three gaps, fixed by the orchestrator: the "Related Audits" footer was
restored (with `PYPOST-1613`–`PYPOST-1618` keys), keeping this page among the hub pages with the
footer (`F-P3-008`, § 12.2); the `make lint-docs` description now says it runs both the format and
link checks (`Makefile`, report § 3.2); and the two dropped `PYPOST-690` figures were restored in
the historical section. The page grew from `373` to `387` lines.
