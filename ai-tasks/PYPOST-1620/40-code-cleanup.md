# PYPOST-1620: Code Cleanup Report

## Summary

**Strict audit-only scope (`AC-15`): Steps 1–7 change no tracked file. Zero edits under
`pypost/`, `tests/`, `scripts/`, `doc/`, build files, lock files, the license inventory, or CI.**

Steps 1–4 produced Markdown audit deliverables under `ai-tasks/PYPOST-1620/`
([00-roadmap.md](00-roadmap.md), [10-requirements.md](10-requirements.md),
[20-architecture.md](20-architecture.md), [30-audit-report.md](30-audit-report.md), and
[31-audit-evidence.md](31-audit-evidence.md)). Step 5 checked every one of them against
`lsr-markdown`:

- GFM table structure: column counts, separator rows, and unescaped `|` inside code spans;
- list spacing, bullet style, and ATX heading hierarchy;
- fenced-code languages, closed fences, and the blank lines around fences and tables;
- trailing whitespace, tabs, CR characters, final newlines, and merge-conflict markers;
- prose line length (`≤ 100` characters; table rows, fences, and link or URL lines exempt);
- relative links, anchors, and section cross-references (`§ N`, "report section N", appendices);
- ID formats, terminology, and count consistency across the report, the evidence, and the
  roadmap.

It also confirmed that the `21` Appendix G listings are byte-identical to their scratch sources
and that every Appendix H and `E-7` output listing still occurs verbatim in a scratch file.

Changes, all in `ai-tasks/PYPOST-1620/`:

- **Line length.** `21` prose lines in [30-audit-report.md](30-audit-report.md) and `12` in
  [31-audit-evidence.md](31-audit-evidence.md) rewrapped at spaces outside code spans. No word
  changed.
- **Final newline.** [30-audit-report.md](30-audit-report.md) ended with an extra blank line;
  removed.
- **Two exact factual fixes** (see "Factual Fixes"): the shared-name wording in report § 5 and the
  rounding of two `E-6` percentages.

No finding, severity, category, owner, citation, verdict, or delta state changed.
`make lint` and `make verify-ai-tasks` passed through `td-log` (see "Validation Results"), and the
working-tree diff of tracked files is empty.

## Linter Fixes

No Python source, test, script, `doc/`, build, lock, inventory, or CI file was modified.

- `td-log run test --task PYPOST-1620 -- make lint`: exit `0`; no fixes required.
- `td-log run test --task PYPOST-1620 -- make verify-ai-tasks`: exit `0`; no fixes required.
- `make typecheck` and `make test` were not re-run. They are outside this step's allowlist, no
  Python changed, and Step 4 Phase 0 recorded their results on the same tree (report § 3.2).

## Code Formatting

The audit Markdown was checked with read-only checkers in the session scratchpad
(`/tmp/claude-501/s/111847176385/scratchpad/p1620-s5/`: `check.py`, `links.py`, `gverify.py`,
`consist.py`, `wrap.py`), outside the repository and outside the `p1620/` source folder.
Pre-edit copies of the artifacts are in `p1620-s5/orig/`.

- [x] GFM tables: `124` tables (`0` + `8` + `29` + `71` + `16`). Every row has its header's
  column count, every separator row is valid, `0` unescaped `|` inside code spans in table rows,
  and every table has blank lines around it.
- [x] List spacing: a blank line between every paragraph and a following list; `-` bullets only;
  continuation lines aligned to the parent's content offset (wrapped list items keep it).
- [x] ATX heading hierarchy: one space after `#`, blank lines above and below, no skipped levels,
  no Setext headings (`14` + `18` + `68` + `117` + `26` headings outside fences).
- [x] Fenced code: `64` fences, all with a language and closed. `20-architecture.md` has `3`
  (`mermaid` `2`, `markdown` `1`); `30-audit-report.md` has `56` (Appendix G: `python` `18`,
  `bash` `3`, in four-backtick fences; Appendix H: `text` `35`); `31-audit-evidence.md` has `5`
  (`text`).
- [x] `0` tabs, `0` CR characters, `0` merge-conflict markers. Each file ends with exactly one
  newline after the fix.
- [x] Trailing whitespace: `0` outside fences. `18` lines inside verbatim output fences keep their
  trailing spaces because the listings are byte-faithful copies: report Appendix H.6 (now
  L4934–L4944, from `logs/03-summary.txt`) and H.7 (now L5054–L5059, from
  `out/pyside6-module-map.txt`); evidence `E-7.6` (now L946).
- [x] Prose line length: `0` prose lines over `100` characters after the fix. Exempt and left
  unchanged: table rows, fences, roadmap journal entries (`td-roadmap` convention), and `4` finding
  headings that cannot wrap (`F-P0-006` `130`, `F-P1-004` `130`, `F-P1-005` `124`, `F-P2-003`
  `103` characters; report L1000, L1053, L1069, L1165). Shortening them would change the finding
  titles, which § 16.1 and the cards repeat verbatim.
- [x] Relative links: all resolve (`8` in `00-roadmap.md` after the STEP 6 entry, `0` in
  `10-requirements.md`, `16` in `20-architecture.md`, `7` in `30-audit-report.md`, `8` in
  `31-audit-evidence.md`), including the report's `31-audit-evidence.md#…` anchors. The `9`
  external links in `20-architecture.md` were not fetched.
- [x] Section cross-references resolve to existing headings: the report's `§` references (`§ 1`
  to `§ 19`, sub-sections `3.2`–`3.5`, `6.1`, `6.3`–`6.5`, `7.2`, `7.3`, `10.2`, `11.2`, `11.3`,
  `16.1`, `17.1`–`17.3`), appendices `G`, `H.1`–`H.7`, and `I`; the "report section N" outputs
  named in `20-architecture.md` (sections `3`–`13`, `15`, `17`, and self-check results in
  section `4` and appendix `H`), all present in the report.
- [x] ID formats: one form per family — `F-Pn-NNN`, `TD-1`–`TD-12`, `CG-1`–`CG-8`, `J-1`–`J-98`
  (unpadded, contiguous), `C-001`–`C-156`, `E-1`–`E-7` with sub-tables, `DV-1`–`DV-7`,
  `M-1`–`M-23`, `S-1`–`S-8`, `SC-1`–`SC-8`, `FR-1`–`FR-14`, `AC-1`–`AC-15`, and the
  `PYPOST-691` IDs (`R-P1-001`–`R-P3-004`, `D-001`–`D-003`, `V-001`–`V-003`, `L-001`–`L-003`,
  `M-001`–`M-003`, `A-001`–`A-004`, `P-001`–`P-005`, `O-001`). No ID outside its range;
  `R-P3-005` appears only as the quoted Inaccurate claim of § 14 theme 5.
- [x] Terminology: one spelling each for `Unverifiable — no make target`,
  `Not run — network unavailable`, `Partially resolved`, "dev lock", `pip-audit`, "GitHub
  Actions", "PyPost". "lockfile" appears only in quoted Jira scope phrases and the test file name
  `tests/test_lockfile_verification.py`.
- [ ] Automatic Python code formatting (`N/A`: zero Python edits).

| Artifact | Tables | Fences | Headings | Relative Links | Edits Applied |
| --- | ---: | ---: | ---: | --- | --- |
| [00-roadmap.md](00-roadmap.md) | `0` | `0` | `14` | Valid (`8`) | `STEP 5` and `STEP 6` set to `[/]` with sub-items |
| [10-requirements.md](10-requirements.md) | `8` | `0` | `18` | Valid (`0`) | None |
| [20-architecture.md](20-architecture.md) | `29` | `3` | `68` | Valid (`16`) | None |
| [30-audit-report.md](30-audit-report.md) | `71` | `56` | `117` | Valid (`7`) | `21` prose lines rewrapped; § 5 shared-name wording; extra final blank line removed (`5136` → `5168` lines) |
| [31-audit-evidence.md](31-audit-evidence.md) | `16` | `5` | `26` | Valid (`8`) | `12` prose lines rewrapped; `E-6` share `34%` → `35%`, `27%` → `28%` (`930` → `971` lines) |
| [40-code-cleanup.md](40-code-cleanup.md) | `3` | `0` | — | Valid | Created in Step 5 |

Rewrapped lines (pre-edit line numbers):

- `30-audit-report.md`: L33, L35, L145, L229, L238, L441, L615, L709, L853, L895, L1022, L1460,
  L1499, L1536, L1559, L4485, L4581, L4817, L4839, L4918, L5034. The last seven are the prose
  introductions of Appendices G, H, and I, not listings.
- `31-audit-evidence.md`: L3, L17, L145, L149, L252, L290, L379, L448, L578, L592, L755, L788.

A whitespace-normalized comparison with `p1620-s5/orig/` shows that the two files differ only by
the three listed text edits; every other change is a line break. Review fix round 1 added a
fourth text edit: the `DV-7` row in the report now states that Step 5 rewrapped prose and rounded
two `E-6` shares by hand, so § 16–19 and `31-audit-evidence.md` no longer equal a fresh render.

## Verbatim Appendix Integrity

The `21` Appendix G listings were compared byte for byte with their sources under
`/tmp/claude-501/s/111847176385/scratchpad/p1620/`, before and after the edits:

| Listings | Fence | Result |
| --- | --- | --- |
| `scan/_guard_block.txt`, `scan/s1_decl_locks.py`, `s2_imports.py`, `s3_logs.py`, `s4_ci.py`, `s5_licenses.py`, `s6_package.py`, `s7_doc_claims.py`, `s8_history.py`, `sc2_prod_names.py`, `sc6_required_members.py`, `guard_probe.py` | `python` | Identical (`12` of `12`) |
| `bin/guard.sh`, `bin/reruns.sh`, `bin/run.sh` | `bash` | Identical (`3` of `3`) |
| `out/fixtures/imports/fx1.py`, `out/fixtures/resources/fx_res.py` | `python` | Identical (`2` of `2`) |
| `gen/claims.py`, `gen/findings.py`, `gen/gen_evidence.py`, `gen/gen_tail.py` | `python` | Identical (`4` of `4`) |

All `35` Appendix H `text` fences and the `5` `E-7` `text` fences still occur verbatim in a
scratch file (`out/tail.md`, `out/integrity-0.txt`, `out/sc1.txt`–`sc8.txt`,
`out/guard-probe.txt`, `out/pyside6-module-map.txt`, `logs/*.guard`, `logs/03-summary.txt`,
`logs/07-security-audit.log`, `logs/08-check-license-inventory.log`,
`logs/06-check-package-data.log`). No code or output inside any fence was changed, and no file
under `p1620/` was touched.

## Factual Fixes

Both fixes are exact, checked against the repository or by arithmetic, and change no finding.

1. **Report § 5 (now L347–L348), shared lock names.** The text said "`7` names appear in two
   locks". A read-only parse of the three committed locks gives `105` pins and `97` names: `6`
   names in two locks (`certifi`, `charset-normalizer`, `idna`, `platformdirs`, `requests`,
   `urllib3`) and `typing-extensions` in all three (`105` − `97` = `8` repeats). The text now
   reads "`7` names appear in more than one lock (`typing-extensions` in all three)". The `5`
   disagreements, § 6.4 ("`5` of `7` shared names"), and `F-P2-003` are unchanged.
2. **Evidence `E-6` summary (now L612, L617), "Inaccurate share".** The generator truncates
   (`*100//tot`, `gen/gen_evidence.py:279`, `:281`), so the column showed `34%` for
   `licensing.md` (`8` / `23` = `34.8%`) and `27%` for the total (`43` / `156` = `27.6%`), while
   report § 1 gives `28%` for the same total. Both cells now use rounding (`35%`, `28%`); the other
   four rows (`26%`, `17%`, `60%`, `0%`) are the same under either rule.

## Code Cleanup

Cleanup actions performed:

- Removed unused imports: `0` (`N/A`: `AC-15` forbids source edits; zero Python edits)
- Removed unused variables: `0` (`N/A`: zero Python edits)
- Removed commented-out code: `none` (`N/A`: zero Python edits)
- Removed debug prints: `none` (`N/A`: zero Python edits)
- Markdown artifact cleanup in `ai-tasks/PYPOST-1620/`: the line wraps, the final-newline fix, and
  the two factual fixes above.

## Cross-Reference Integrity

Read-only consistency checks (`consist.py` and targeted counts), with no defect beyond the two
fixes above:

- **Findings.** § 16.1 has `35` rows: `34` active (`6` P0, `7` P1, `16` P2, `5` P3) plus the
  withdrawn `F-P1-002`, matching § 1, the § 16.1 tally, and the roadmap. Each of the `35` cards
  matches its summary row on title, severity, category, coverage, and owner. Category counts
  (`9` Advisory, `6` CI, `1` Declaration, `2` Documentation, `3` License, `4` Lock, `4` Packaging,
  `2` Pinning, `3` Reproducibility) equal the § 16 header line.
- **Owners and TDs.** The § 18 finding sets equal the owner column of § 16.1 for `TD-1`–`TD-12`
  (`33` findings) plus `F-P2-011` in Step 8. Each TD priority equals its highest member severity.
  Each `CG-n` owner in § 17.2 is the TD that lists it in § 18.
- **Dedupe and ledger.** § 17.1 has one row per active finding (`34`), each coverage state equals
  § 16.1, and each cited `J-n` row names that finding. Appendix I has `98` contiguous rows; the
  § 17.3 kinds sum to `98`. The advisory rows `J-72`–`J-98` give `27` IDs (`1` + `3` + `5` + `15`
  + `3`), matching § 8 and the `31` rows minus `4` duplicates.
- **Claims.** The `156` `E-6` rows give per-document counts equal to § 14 (`100` Accurate, `43`
  Inaccurate, `13` Unverifiable); `F-P2-012` = `8` + `8` + `12` = `28`.
- **Evidence row counts.** `E-2` `97` names, `E-3.1` `10` jobs, `E-3.2` `65` steps, `E-4` `52`
  rows, `E-4.1` `4`, `E-5.1` `24` directories, `E-5.2` `24` files, `E-5.3` `65` load sites, `E-7`
  `26` runs: all equal the § 4.3 coverage contract.
- **Delta.** § 15.1 has `6` Resolved, `3` Partially resolved, `3` Regressed, `0` Not addressed,
  with `4` rows without a document status, as in § 1 and the roadmap.
- **Failing tests.** § 3.3: `11` files, `13` node IDs plus `2` file-level crashes; `513` =
  `495` + `11` + `7`.

## Validation Results

| Command | Exit Code | Key Output |
| --- | --- | --- |
| `td-log run test --task PYPOST-1620 -- make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; `flake8` clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `td-log run test --task PYPOST-1620 -- make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (561 completed tasks; 2 grandfathered legacy gaps)` |
| `git status --porcelain` (before and after) | `0` | Only `?? ai-tasks/PYPOST-1620/` and `?? ai-tasks/sprint-2129/` |
| `git diff --stat` | `0` | Empty: no tracked-file change |

Both gates ran after a passing stamp guard: `.venv/.venv-test-3.13` and `.venv/.venv-otel-3.13`
are newer than `pyproject.toml` and `.venv/.initialized-3.13`.

- [ ] All tests passed (`N/A` in Step 5: `make test` not re-run; Step 4 Phase 0 result on the
  same tree: exit `2`, `11` failing files, all in the expected `PYPOST-1619` set, report § 3.3)
- [ ] All tests have explicit timeout markers (`N/A`: zero test edits)
- [x] No merge conflicts
- [x] Markdown syntax, heading hierarchy, table column counts, fences, and relative links valid
- [ ] Types are correct (`N/A`: zero Python edits; `make typecheck` exit `0` in Step 4 Phase 0)

## Notes

- **Generated regions now differ from their generator output.** Before Step 5,
  [31-audit-evidence.md](31-audit-evidence.md) was byte-identical to
  `p1620/out/31-audit-evidence.md` (`gen/gen_evidence.py`), and report § 16 to the end was
  byte-identical to `p1620/out/tail.md` (`gen/gen_tail.py`). The generators are Appendix G
  listings and must stay byte-identical, so they were not edited. A re-render would undo the
  Step 5 line wraps, the extra final newline, and the `E-6` rounding (the `//` at
  `gen/gen_evidence.py:279`, `:281`).
- **Roadmap STEP 4 sub-item.** STEP 4 is `[x]`, but its first sub-item still reads
  "`[/]` Audit executed …; awaiting Step 4 review". By the `td-roadmap` rules a step agent does not
  rewrite earlier sub-items; the gate owner may append a correction.
- **Runs 27 and 28.** The roadmap records the final Step 4 gates as runs 27 (`lint`) and 28
  (`verify-ai-tasks`). Report § 3.5 and `E-7` stop at run 26 because they were rendered before
  those runs. This is not a contradiction and was left as is.
- Strict audit-only scope is preserved: no file outside `ai-tasks/PYPOST-1620/` was modified.
  `ai-tasks/sprint-2129/` and the git-ignored `/home/src/core` were not touched.
- `STEP 5` stays `[/]` in [00-roadmap.md](00-roadmap.md), awaiting review acceptance.
