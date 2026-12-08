# PYPOST-1619: Code Cleanup Report

## Summary

**Strict audit-only scope (`AC-14`): zero edits under `pypost/`, `tests/`, `scripts/`, `doc/`,
build files, lock files, or CI. `doc/` is edited only in Step 8.**

Steps 1–4 produced Markdown audit deliverables under `ai-tasks/PYPOST-1619/`
([00-roadmap.md](00-roadmap.md), [10-requirements.md](10-requirements.md),
[20-architecture.md](20-architecture.md), [30-audit-report.md](30-audit-report.md), and
[31-audit-evidence.md](31-audit-evidence.md)). Step 5 checked every one of them against
`lsr-markdown`:

- GFM table structure: column counts, separator rows, and unescaped `|` inside code spans;
- list spacing, bullet style, and ATX heading hierarchy;
- fenced-code languages, closed fences, and the blank lines around fences and tables;
- trailing whitespace, tabs, CR characters, final newlines, and merge-conflict markers;
- prose line length (`≤ 100` characters; table rows and link or URL lines exempt);
- relative links, anchors, and section cross-references (`section N`, `§N`, `Appendix X`);
- ID formats and count consistency across § 1, § 2, § 5, § 6.2, § 13.2, § 14, § 15, and the
  roadmap.

It also confirmed that the `34` verbatim scanner listings in Appendix G are byte-identical to
their scratch sources.

The artifacts were clean except for one table defect in [30-audit-report.md](30-audit-report.md)
and two over-long prose lines in [10-requirements.md](10-requirements.md), all fixed:

- `30-audit-report.md` L1451 (`F-P2-013` card, Evidence row): an unescaped `|` inside the code
  span `` `mcp_registry: MCPServerRegistry | None = None` `` split the row into `3` cells under
  a `2`-column header. The pipe is now escaped as `\|`, which renders the same text.
- `10-requirements.md` L390 (`139` characters) and L549 (`119` characters): rewrapped at word
  boundaries (L390–L391 and L549–L550). No word changed.

No finding, severity, number, citation, verdict, or meaning changed. Two substantive
inconsistencies were found and are reported below without changes (see Notes). `make lint` and
`make verify-ai-tasks` passed through `td-log`, and the working-tree diff of tracked files is
empty.

## Linter Fixes

No Python source, test, script, `doc/`, build, or CI files were modified.

- `td-log run test --task PYPOST-1619 -- make lint`: exit `0`; no fixes required.
- `td-log run test --task PYPOST-1619 -- make verify-ai-tasks`: exit `0`; no fixes required.
- `make typecheck` was not re-run in Step 5. It is outside this step's allowlist, no Python
  changed, and Step 4 Phase 0 recorded exit `0` on the same tree (report § 3.2).

## Code Formatting

The audit Markdown artifacts were checked against `lsr-markdown` with read-only checkers kept in
the session scratchpad (`p1619-s5/check.py`, `p1619-s5/links.py`, `p1619-s5/gcheck.py`, outside
the repository). The table splitter follows the GFM rule that a backslash before `|` escapes it.

- [x] GFM tables: `148` tables (`0` + `8` + `32` + `89` + `19`). Every row has the same column
  count as its header after the fix, every separator row is valid, there are `0` unescaped `|`
  inside inline code spans in table rows after the fix, and every table has blank lines around
  it. Two `E-2` rows in `31-audit-evidence.md` (L1147, L1152) contain `\\|` in a `grep` oracle;
  under GFM the pipe is escaped, so both rows keep `10` cells (checked, left unchanged).
- [x] List spacing: a blank line between every paragraph and a following list; `-` bullets only;
  nested items aligned to their parent's content offset.
- [x] ATX heading hierarchy: one space after `#`, blank lines above and below, no skipped levels,
  and no Setext headings (`14` + `18` + `66` + `151` + `55` headings outside fences).
- [x] Fenced code: all `39` fenced blocks declare a language and are closed.
  `20-architecture.md` has `3` (`mermaid` `2`, `markdown` `1`). `30-audit-report.md` has `36`:
  `34` Appendix G listings in four-backtick fences (`python` `32`, `bash` `2`) and `2` `bash`
  blocks in Appendix H. All fences are surrounded by blank lines.
- [x] `0` trailing whitespace, `0` tabs, `0` CR characters, and `0` merge-conflict markers
  outside fences. Each file ends with exactly one newline.
- [x] Prose line length: `0` lines over `100` characters after the fix, outside tables, fences,
  and link or URL lines. Roadmap step entries stay single-line journal items by the `td-roadmap`
  convention, as in the precedent.
- [x] Relative links: all resolve (`5` in `00-roadmap.md`, `0` in `10-requirements.md`, `13` in
  `20-architecture.md`, `14` in `30-audit-report.md`, `1` in `31-audit-evidence.md`), and all
  `10` `31-audit-evidence.md#…` anchors used by the report resolve. The `6` external `https://`
  links in `20-architecture.md` are well-formed and were not fetched. Three more link-shaped
  strings in `30-audit-report.md` sit inside quoted claims of audited documents and are kept
  verbatim (see Notes).
- [x] Section cross-references resolve to existing headings:
  - `30-audit-report.md`: `17` local `section N[.N]` references (`2.6` ×2, `3.3`, `3.4`, `4`,
    `5` ×2, `5.2` ×2, `6.2`, `7`, `9.4` ×2, `10`, `10.3`, `12.2`, `14`), `10` bare `N.N`
    references in table cells (`3.3`, `5.2`, `9.1` ×2, `10.3`, `10.4`, `11.2`, `12.2` ×2,
    `14.4`), and `Appendix G` / `Appendix I` (`1` / `4`);
  - external: `mcp_process_supervisor_evaluation.md` `§2` and `§3` resolve to its `## 2.` and
    `## 3.` headings; `PYPOST-1618` section 3 exists;
  - `31-audit-evidence.md`: `4` references to `section 6.2` point to report § 6.2;
  - `00-roadmap.md`: `§5`, `§15`, `Appendix I`, and "report section 1" resolve;
  - `20-architecture.md`: "report section 10 and appendix `H`" resolves, but see Notes.
- [x] ID formats are consistent. One form is used for each ID family:
  - findings `F-Pn-NNN`: `F-P1-001`–`F-P1-012`, `F-P2-001`–`F-P2-040` (`F-P2-024` withdrawn),
    `F-P3-001`–`F-P3-055` (`F-P3-003` raised to `F-P2-038`); `F-P0-001` appears only as the
    `PYPOST-1614` sibling ID;
  - `TD-1`–`TD-12`, `DI-1`–`DI-12`, `J-01`–`J-83` (two-digit throughout), `E-1`–`E-9` with
    sub-tables `E-2.1`, `E-3.1`–`E-3.3`, `E-5.1`–`E-5.4`, `E-6.1`–`E-6.3`, `E-8.1`–`E-8.3`;
  - `C-1`–`C-9`, `SC-1`–`SC-7`, `M-1`–`M-25`, `S-1`–`S-8`, `G-1`–`G-34`, `FR-1`–`FR-13`,
    `AC-1`–`AC-14`, `R-1`–`R-10` plus `R-1x`, `L-1`–`L-5`, `X-1`–`X-12`, `A-1`–`A-6`,
    `O-1`–`O-9`, `FT-1`;
  - baseline IDs `R-P1-001`–`R-P3-004` and `D-001`–`D-011` plus `D-009b`; deviations `D-1`,
    `D-5`–`D-10` (`D-2`–`D-4` withdrawn).

  `0` malformed or wrongly padded IDs and `0` IDs out of their defined range. Ranges use
  `` `X`–`Y` `` with an en dash. These sites are bare or use other range forms by design:
  - definition sites: the bold `FR-n` labels in `10-requirements.md`, the `D-n` column of § 2.6,
    and the `S-1..S-8` label inside the `mermaid` diagram of `20-architecture.md`;
  - sibling-task IDs written after their task key (for example `PYPOST-1617` TD-10);
  - verbatim quotes of audited documents (`PYPOST-684` .. `PYPOST-689` at report L1761);
  - the raw "statements checked" column of § 6.2 and the generated `E-7` lists, which use plain
    text with `:a-b` ranges throughout (`ai-tasks/PYPOST-684..691`, `ADR-001..010`).
- [ ] Automatic Python code formatting (`N/A`: zero Python edits).

| Artifact | Tables | Fences | Headings | Relative Links | ID Format | Edits Applied |
| --- | --- | --- | --- | --- | --- | --- |
| [00-roadmap.md](00-roadmap.md) | `0` | `0` | Valid | Valid (`5`) | Valid | `STEP 5` set to `[/]` with summary sub-line; later `STEP 6` set to `[/]` with summary sub-line |
| [10-requirements.md](10-requirements.md) | `8` | `0` | Valid | Valid (`0`) | Valid | L390 and L549 rewrapped (now L390–L391, L549–L550); text unchanged |
| [20-architecture.md](20-architecture.md) | `32` | `3` | Valid | Valid (`13`) | Valid | None |
| [30-audit-report.md](30-audit-report.md) | `89` | `36` | Valid | Valid (`14`; `3` quoted) | Valid | L1451: `\|` escape inside a code span in a table row |
| [31-audit-evidence.md](31-audit-evidence.md) | `19` | `0` | Valid | Valid (`1`) | Valid | None |
| [40-code-cleanup.md](40-code-cleanup.md) | `3` | `0` | Valid | Valid | Valid | Created in Step 5 |

## Verbatim Appendix Integrity

The `34` Appendix G listings were compared byte for byte with their scratch sources under
`p1619/`, before and after the fix. Each occurs exactly once in
[30-audit-report.md](30-audit-report.md) as a four-backtick fence holding the whole file:

| Listings | Sources | Fence | Result |
| --- | --- | --- | --- |
| `G-1`–`G-15` | `scan/guard.py`, `md.py`, `s1_inventory.py`, `s2_s4_scan.py`, `s2_verify.py`, `s2_resolve.py`, `s3_refs.py`, `s3_confirm.py`, `s5_lint.py`, `s6_links.py`, `s7_shapes.py`, `s8_history.py`, `make_fixtures.py`, `p3_priority.py`, `gen_evidence.py` | `python` | Identical (`15` of `15`) |
| `G-16`, `G-17` | `gates.sh`, `flake_runs.sh` | `bash` | Identical (`2` of `2`) |
| `G-18`–`G-34` | `scan/oracle.py`, `s2v2_extract.py`, `s2v2_prom.py`, `s2v2_decisions.py`, `s2v2_resolve.py`, `show.py`, `rd.py`, `tscan.py`, `m11.py`, `s4_gate.py`, `s4_verify.py`, `apply_rework.py`, `oracle_repoint.py`, `oracle_tokens.py`, `verify_oracles.py`, `s5_gen.py`, `dumpfail.py` | `python` | Identical (`17` of `17`) |

No code inside any fence was reformatted, and no scratch source was touched. The Step 5
checkers live in a separate scratch folder (`p1619-s5/`), so the `p1619/` sources stay as listed.

## Code Cleanup

Cleanup actions performed:

- Removed unused imports: `0` (`N/A`: `AC-14` forbids source edits; zero Python edits)
- Removed unused variables: `0` (`N/A`: zero Python edits)
- Removed commented-out code: `none` (`N/A`: zero Python edits)
- Removed debug prints: `none` (`N/A`: zero Python edits)
- Markdown artifact cleanup in `ai-tasks/PYPOST-1619/`:
  - [30-audit-report.md](30-audit-report.md) L1451: escaped the `|` in
    `` `mcp_registry: MCPServerRegistry \| None = None` `` so the `F-P2-013` Evidence row has
    `2` cells like its header. Without the escape, GFM ends the cell at the pipe and drops the
    rest of the evidence into a third, headerless cell.
  - [10-requirements.md](10-requirements.md) L390 (`FR-8` bullet) and L549 (`Step 8` bullet):
    rewrapped two prose lines of `139` and `119` characters at word boundaries.
  - No audit content changed. Findings, severities, numbers, citations, verdicts, statuses, and
    evidence wording are unchanged from the accepted Step 4 artifacts apart from the escape
    character and the two line breaks above.

## Cross-Reference Integrity

Read-only consistency checks across the artifacts, with no form issue found:

- **Findings.** § 14.1 has `52` P1 and P2 rows (`12` P1, `39` P2, `F-P2-024` withdrawn) plus one
  range row. § 14.2 and § 14.3 have `52` cards: `51` with matching severity lines and the
  `F-P2-024` withdrawal stub. § 14.4 has `55` P3
  rows (`54` findings, `F-P3-003` raised). The total `105` (`0` P0, `12` P1, `39` P2, `54` P3)
  agrees in § 1.1, § 15, and the roadmap STEP 4 entries.
- **Owners.** Every card Owner field matches its § 14.1 or § 14.4 row. Every finding is listed
  once in § 15 "Owned findings" under the same `TD-n`. The recomputed ownership counts (`TD-1`
  `9`, `TD-2` `5`, `TD-3` `6`, `TD-4` `13`, `TD-5` `2`, `TD-6` `6`, `TD-7` `18`, `TD-8` `6`,
  `TD-9` `21`, `TD-10` `9`, `TD-11` `8`, Step 8 `2`) equal the § 15 ownership ledger.
- **Claims (`FR-2`).** The § 5.1 and § 5.2 totals (`1,762` / `1,621` / `110` / `31`) equal § 1,
  § 1.1, the roadmap, and the `1,762` `E-2` rows. The `C-9` per-file list sums to `68`, the
  rejections to `538` (`158` + `295` + `53` + `32`, equal to the `E-2.1` rows), the
  Unverifiable reasons to `31`, and NA to `205`. `TD-4` `77` = `110` − `32` (Prometheus) − `1`
  (`examples/README.md:7`, `F-P2-038`).
- **Narrative (`FR-3`).** The `31` § 6.2 rows give `2` Current, `8` Minor drift, `19` Drifted,
  `2` Misleading, as in § 1 and the roadmap. § 6.1 sums: `12,066` + `1,207` + `283` + `1,592` =
  `15,148`, and the kinds sum to `138`.
- **Lint and links (§ 10).** Area totals sum to `4,305` / `62` / `110` / `1` / `185` /
  `29 + 141` / `3` / `30`. Gate coverage gives `17` / `19` of `204` (§ 4 and § 10.4 agree).
- **Coverage (§ 13.2).** The `4` Covered items (`PYPOST-1554`, `PYPOST-1667` with `31` claims,
  `PYPOST-1657`, `PYPOST-1668`) match § 1.1, § 5.2, and § 15. The `83` Jira ledger rows match
  § 1.1, § 13.2, and Appendix I.
- **Delta (§ 12.2).** `3` Resolved, `7` Partially resolved, `2` Regressed, `0` Not addressed,
  `D-003` Partially resolved, as in § 1.1 and the roadmap.

## Validation Results

| Command | Exit Code | Key Output |
| --- | --- | --- |
| `td-log run test --task PYPOST-1619 -- make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; `flake8 --jobs=1 pypost/` clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `td-log run test --task PYPOST-1619 -- make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (560 completed tasks; 2 grandfathered legacy gaps)` |
| `git status --porcelain` | `0` | Only `?? ai-tasks/PYPOST-1619/` and `?? ai-tasks/sprint-2129/` (untracked) |
| `git diff --stat` | `0` | Empty: no tracked-file changes in `pypost/`, `tests/`, `scripts/`, `doc/`, build files, or CI |

- [ ] All tests passed (`N/A` in Step 5: `make test` not re-run. Step 4 Phase 0 ran it on this
  same unmodified tree: exit `2`, `14` failing files, `13` mapped to open keys and `1` to the
  failing-test candidate `FT-1`, report § 3.3.)
- [ ] All tests have explicit timeout markers (`N/A`: zero test edits)
- [x] No merge conflicts
- [x] Markdown syntax, heading hierarchy, table column counts, fences, and relative links valid
- [ ] Types are correct (`N/A`: zero Python edits; `make typecheck` exit `0` in Step 4 Phase 0)

## Notes

- **Substantive inconsistencies (reported, not changed):**
  1. [20-architecture.md](20-architecture.md) L619–L620 says the self-check results "go into
     report section 10 and appendix `H`". The report records them in § 2.4 (results) and
     Appendix H (commands only), and § 2.6 does not list this as a deviation. Placement only;
     every `SC-n` result is present.
  2. `ai-tasks/` folder count basis: § 11.2 and § 12.1 compare the `PYPOST-690` baseline `595`
     with `1,316` on disk / `1,315` tracked `PYPOST-*` folders. The `F-P3-034` row in § 14.4
     and `E-7` (`31-audit-evidence.md` L3355, L3361) give "now `1,318`" for the same `595`,
     which counts every `ai-tasks/` directory, including `_audit/` and `sprint-2129/`. The
     verdict does not change; Step 7 or the Step 8 hub refresh should use one basis.
     Orchestrator resolution: `F-P3-034` and `E-7` now use `1,315` tracked; § 2.6 gained
     `D-10` for the self-check placement (item 1). `E-7` L3355 and L3361 were edited by hand
     after generation; a re-run of `scan/gen_evidence.py` restores `1318` until its input is
     updated.
- **Line numbers.** Report line numbers in this file are as of Step 5; `D-10` later moved every
  line below L213 down by one (L1451 → L1452, L920 → L921, L1077 → L1078, L1370 → L1371).
- **Quoted link-shaped text.** `30-audit-report.md` L920 (`[PYPOST-696](…)`, an elided status
  link quoted from `architecture_audit.md`), L1077 (the `.cursor/` workflow link quoted from
  `doc/dev/setup.md:372`, the defect of `F-P1-002`), and L1370
  (`../dev/daemon.md`, quoted from `doc/user/getting-started.md:56`) are verbatim claims of the
  audited documents. They are evidence wording and were left unchanged.
- Strict audit-only scope is preserved: no files outside `ai-tasks/PYPOST-1619/` were modified.
  `ai-tasks/sprint-2129/` and the git-ignored `/home/src/core` were not touched.
- `STEP 5` remains `[/]` in [00-roadmap.md](00-roadmap.md), awaiting review acceptance.
- `make lint` checks Markdown only within its configured scope (`17` / `19` files). The task
  artifacts were checked by the scratchpad checkers described above.
