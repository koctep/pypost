# PYPOST-1619: Audit — documentation and ADR alignment

## Research

### Audit scope and authoritative baselines

`PYPOST-1619` is a **strictly read-only, evidence-based audit** of PyPost documentation: the
accuracy, freshness, completeness, and discoverability of `204` tracked Markdown files, the ADR
index, the Markdown and link gates, and the AI task artifact check. It also measures the delta
against `PYPOST-690`. Per [10-requirements.md](10-requirements.md) (`AC-14`, Explicit Non-Goals),
no file under `pypost/`, `tests/`, `scripts/`, build files, lock files, CI workflows,
`ai-tasks-artifacts-baseline.json`, or any other `ai-tasks/` folder is modified, and `doc/` is
edited only in Step 8 (only `doc/dev/documentation_audit.md` and the `doc/dev/README.md` Audits
entry).

This document is the "architecture" of the audit. It defines the phases, the read-only scanners,
the claim and reference models, the Markdown rule set, the rubrics, and the interfaces between
phases. It follows the structure of the accepted
[PYPOST-1618/20-architecture.md](../PYPOST-1618/20-architecture.md) and
[PYPOST-1617/20-architecture.md](../PYPOST-1617/20-architecture.md): numbered phases, numbered
methods `M-n`, scanners kept outside the repository and pasted verbatim into the report appendix,
a criteria-only severity rubric with tie rules, a four-state delta rubric with precedence, a
deferred-item ledger, and an explicit Step 3 decision.

| Reference | Role in `PYPOST-1619` |
| --- | --- |
| [doc/dev/documentation_audit.md](../../doc/dev/documentation_audit.md) | Published `PYPOST-690` summary and Code Audit hub (`130` lines). Its hub table lists only `PYPOST-684`–`PYPOST-691` (`:39`–`:46`) and it still states `141` Python files (`:19`). Refreshed only in Step 8 |
| [ai-tasks/PYPOST-690/30-audit-report.md](../PYPOST-690/30-audit-report.md) | Historical snapshot (`2026-06-12`, `233` lines). Rubric at `:32`: P1 onboarding blocker, P2 discoverability or consistency, P3 minor hygiene. Findings summary table at `:193`–`:208` (`D-001`–`D-011` plus `D-009b`) |
| [ai-tasks/PYPOST-690/60-tech-debt.md](../PYPOST-690/60-tech-debt.md) | `12` follow-ups `R-P1-001`–`R-P3-004`. The `Jira:` lines of `R-P1-002` (`PYPOST-766`) and `R-P2-006` (`PYPOST-772`) sit under the next priority heading; the mapping used here is the one in [10-requirements.md](10-requirements.md). Commit `be1c1e9c` (`PYPOST-766 create ADR index`) confirms `R-P1-002` = `PYPOST-766` |
| [doc/adr/README.md](../../doc/adr/README.md) | Index-only ADR model, `10` rows `ADR-001`–`ADR-010`, last changed by `be1c1e9c` on `2026-07-14`. "How to add a decision" step 1 names `ai-tasks/<JIRA-ID>/20-architecture.md` as the task record |
| `scripts/lint_user_docs.py`, `scripts/check_user_docs_links.py` | The only Markdown gates (`PYPOST-1020`, `PYPOST-1021`). Their rules are the base of the `FR-7` rule set |
| `scripts/verify_ai_task_artifacts.py`, `ai-tasks-artifacts-baseline.json` | The artifact check audited by `FR-8` |
| `ai-tasks/PYPOST-1613/`–`ai-tasks/PYPOST-1618/` | Sibling findings and `60-tech-debt.md` key boundary (next section) |
| `/home/.claude/skills/_shared/failing-tests-triage.md` | Failing-test triage rule used by Phase 0 (`AC-12`) |
| `/home/.claude/skills/lsr-markdown/SKILL.md` | Workflow Markdown standard used by the agents of this repository. It lives outside the repository and is used only as a named source for extra rules that the in-repository sources do not state (see the Markdown rule set) |

### Cross-audit coordination boundaries (`PYPOST-1612`)

Every key below was checked in this step with `grep -c "PYPOST-<key>"
ai-tasks/PYPOST-<sibling>/60-tech-debt.md` (`1` or `2` hits each). `ai-tasks/PYPOST-1620/` does not
exist yet.

| Source | Keys (cross-reference only) | Owned by `PYPOST-1619` | Phase |
| --- | --- | --- | --- |
| `PYPOST-1613` (architecture) | `PYPOST-1621`–`PYPOST-1626`; ADR conformance verdicts (`ADR-004` Drifted; `ADR-001`, `ADR-002`, `ADR-005` Mostly Conforming) | `F-P2-006` (deferred, not ticketed): ADR rows, `architecture.md` count, `HistoryPresenter`, `testability.md` table. Whether ADR records reflect the conformance verdicts | 6, 10 |
| `PYPOST-1614` (security) | `PYPOST-1627`–`PYPOST-1634`; candidate owners of the code side of `F-P3-001`: `PYPOST-1628` (TD-2, adds `-F /dev/null`), `PYPOST-1629` (TD-3, wires the overlay codec), `PYPOST-1631` (TD-5, proxy and WebSocket MCP sanitization) | `F-P3-001` (deferred, not ticketed), sub-item by sub-item | 3, 10 |
| `PYPOST-1615` (testing) | `PYPOST-1635`–`PYPOST-1645` | Test-path references in docs (`R-9`); failing-test triage | 0, 3 |
| `PYPOST-1616` (code quality) | `PYPOST-1646`–`PYPOST-1657`; `PYPOST-1657` owns the `doc/dev/static_type_checking.md` error count | Nothing deferred | 10 |
| `PYPOST-1617` (observability) | `PYPOST-1658`–`PYPOST-1669`; `PYPOST-1667` owns `doc/prometheus_monitoring.md` drift; `PYPOST-1668` owns the `doc/dev/logging.md` event catalog | Claims of `doc/prometheus_monitoring.md` are still verdicted (`AC-3`) but not re-ticketed | 2, 10 |
| `PYPOST-1618` (performance) | `PYPOST-1678`–`PYPOST-1693`; `PYPOST-1679`, `PYPOST-1687`, `PYPOST-1689` own named `doc/dev/` performance pages | Nothing deferred | 10 |
| `PYPOST-1620` (open) | Dependency and supply-chain docs (`dependencies_audit.md`, `licensing.md`, lock and license inventory docs) | Links and formatting only | 7, 10 |

The coverage states and the matching rule are defined in "Dedupe, Jira query ledger, and ticket
consolidation" under `Architecture`.

### Verified repository and tooling inventory (Step 2 snapshot, `2026-12-08`)

Every number below was produced in this step at commit `4727e37c` with read-only commands
(`git ls-files`, `git log`, `grep`, `sed`, `wc`) and two throwaway probes run as
`timeout 60 python3 -I <probe>.py /home/src` from
`/tmp/claude-501/s/111847176385/scratchpad/p1619/`: `link_probe.py` (relative link targets,
`doc/dev/README.md` coverage) and `roadmap_shapes2.py` (roadmap shapes; it replaced a first
`roadmap_shapes.py` whose shapes overlapped). The probes are
prototypes, not evidence: Step 4 rewrites them as the scanners `S-1`–`S-8` and reports its own
numbers. Drift between Step 2 and Step 4 is reported, not hidden.

#### 1. Inventory by area (`204` files)

| Area (`FR-1`) | Files | Rule | Accuracy scope |
| --- | ---: | --- | --- |
| `doc/user/` | 16 | `git ls-files 'doc/user/*.md'` | `FR-2` |
| Operator documents | 2 | `doc/mcp_integration.md`, `doc/prometheus_monitoring.md` | `FR-2` |
| Root | 3 | `README.md`, `doc/README.md`, `AGENTS.md` | `FR-2` (`README.md`, `doc/README.md`), `FR-3` (`AGENTS.md`) |
| `doc/dev/` (excluding `tech-debt/`) | 169 | `git ls-files 'doc/dev/*.md'` (`177`) minus `doc/dev/tech-debt/` (`8`) | `FR-3` |
| `doc/dev/tech-debt/` | 8 | historical pages | None (inventory, lint, links, reachability only) |
| `doc/adr/` | 1 | `doc/adr/README.md` | `FR-6` (full reading) |
| Other | 5 | `examples/README.md` (`FR-2`); `config/test/README.md`, `tests/fixtures/legacy_collections/README.md`, `tech-debt-diff.md` (`FR-3`); `ai-tasks/00-tech-debt-consolidated.md` (`FR-8` conventions, `FR-4` mechanical) | See column 2 |
| **Total** | **204** | `197` under `doc/` + `7` outside | |

`CLAUDE.md` does not exist and is not tracked. The `FR-2` set has `21` files (`2,496` lines; the
`16` User Guide pages have `1,591`). The `FR-3` mechanical set has `173` files. The `FR-4` set is
the inventory minus the `8` tech-debt pages (`196`). Excluded tracked Markdown: `ai-sprints/`
(`12`), `ai-tasks/_audit/` (`4`), and every `ai-tasks/PYPOST-*/` file.

#### 2. Documentation gates

| Gate | Definition | Files |
| --- | --- | --- |
| `make lint` | `Makefile:240`–`243`: `flake8` on `pypost/`, then `scripts/lint_user_docs.py` and `scripts/check_user_docs_links.py` with default targets; depends on `lint-tests` | Format `17`, links `19` |
| `make lint-docs` | `Makefile:227`–`229`: both scripts, default targets | Format `17`, links `19` |
| `make check-docs-links` | `Makefile:231`–`232`: link script, default targets | Links `19` |
| Format targets | `lint_user_docs.py:19`–`22`: `doc/user/*.md` + `doc/README.md` | `17` |
| Link targets | `check_user_docs_links.py:17`–`24`: format targets + `README.md` + `examples/README.md` | `19` |
| CI | `.github/workflows/test.yml:132`–`136` runs `flake8`, `lint_user_docs.py`, `check_user_docs_links.py` directly. No CI step runs `lint-tests` or `verify_ai_task_artifacts.py` (`grep` over `.github/workflows/*.yml`) | Same `17` / `19` |
| `make check` | `Makefile:251`: `lint test verify-ai-tasks` | — |

Facts the rule engine must respect:

- `lint_user_docs.py` skips only fenced code for the line-length, heading, and bullet rules. Its
  docstring (`:5`) says table rows are also exempt from the line-length rule, but the code
  (`:39`–`:54`) does not exempt them. The audit applies the rules **as implemented**.
- Fence tracking toggles on any line whose stripped text starts with three backticks or three
  tildes (`:39`–`:41`), without matching fence length or type.
- `check_user_docs_links.py` checks inline links only (`:26`), skips `file:` targets as external
  (`:27`), does not skip fenced code, and resolves targets on disk, not in git. Its slug function
  (`:30`–`:38`) turns runs of whitespace **and underscores** into one hyphen, which differs from
  the GitHub algorithm (see External guidance).

#### 3. Markdown rule sources

| Source | In repository | Content |
| --- | --- | --- |
| `scripts/lint_user_docs.py` | Yes (enforced) | Line length `≤ 100` outside fences, no trailing whitespace, ATX headings with a space after `#`, no Setext headings, `-` bullets |
| `doc/dev/user_guide.md:56`–`58` | Yes (summary, not enforced) | ATX headers, hyphen lists, line length `≤ 100`, UTF-8 LF, no trailing whitespace, fenced code with a language tag, clear link text. Defers to `.cursor/lsr/do-markdown.md` |
| `.cursor/lsr/do-markdown.md` | No | `.cursor` is git-ignored (`.gitignore:48`). The local `.cursor/` directory is empty: the file is absent even on the audit machine |
| `FR-7` minimum list | Requirements | Heading levels without skips, one list marker style, a language on every fence, blank lines around headings, fences, and tables, UTF-8 with LF, descriptive link text |
| `lsr-markdown` skill | No (workflow standard) | Adds: one consistent hierarchy from `h1`, alt text on images, spaces not tabs for indentation, nested lists indented by 2 or 4 spaces |

The `user_guide.md:56`–`58` rules **not** enforced by `lint_user_docs.py` are: UTF-8, LF line
endings, a language tag on fenced code, and clear link text.

#### 4. Link and index indicators (`link_probe.py`)

| Measure | Step 2 | Note |
| --- | ---: | --- |
| Relative file targets that do not exist (whole inventory, outside fences, repository link pattern) | 21 in 10 files | `17` in `8` `doc/dev/` files (Step 1 indicator, exact) plus `tech-debt-diff.md` (`3`) and `ai-tasks/00-tech-debt-consolidated.md` (`1`) |
| Largest | `doc/dev/tech_debt_jira_sync.md` 5, `doc/dev/testing.md` 5 | `testing.md:8`, `:133`, `:1207` link `../../.cursor/lsr/do-testing.md` |
| `file://` links | 418 in 20 files | All `doc/dev/`; every one starts with `file:///home/src` |
| Root-absolute link targets | 0 | |
| `doc/dev/` files (excluding `README.md`) not linked from `doc/dev/README.md` | 21 of 176 | Step 1 indicator, exact (for example `mcp.md`, `variable_autocomplete.md`, `ui_theme_tokens.md`) |

#### 5. AI task artifact verifier and roadmap shapes

| Fact | Evidence |
| --- | --- |
| `make verify-ai-tasks` | Exit `0`: `ai-tasks artifacts baseline OK (560 completed tasks; 2 grandfathered legacy gaps)` (`td-log` run in this step) |
| Grandfathered gaps | `PYPOST-88`, `PYPOST-89`, both `60-tech-debt.md` (`ai-tasks-artifacts-baseline.json`) |
| Completion rule | `verify_ai_task_artifacts.py:42`–`69`: a collapsed `STEP 1-8` line, or `STEP <n>:` lines `1`–`8` all `[x]`. Only `[x]` and `[ ]` marks match; a `[/]` line or a step without a colon is invisible |
| Audit-file rule | `CODE_AUDIT_TASKS` = `PYPOST-684`–`PYPOST-689` (`:40`) |
| Folder scan | `collect_violations` iterates the **filesystem** (`:87`), so untracked folders count: `1,316` folders on disk, `1,315` tracked (the extra one is this task's untracked folder) |
| Folders without `00-roadmap.md` | `10`: `PYPOST-312`, `369`, `371`, `573`, `574`, `756`, `1284`, `1312`, `1335`, `1407` |
| Documented home | `doc/dev/ai_task_artifacts_verification.md` (`194` lines); `:89` says the verifier is part of `make check` (true, `Makefile:251`) |

Roadmap shapes from `roadmap_shapes2.py` (ordered first-match shapes of `M-21`; indicator only;
Step 4 recomputes with `S-7`). `569` folders have steps `1`–`7` `[x]` and no verifier-parseable
`STEP 8:` line; `3` of them (`PYPOST-1216`, `1217`, `1435`) have a `- [/] **STEP 8:` line, which
blocks the Seven-step shape, so they fall under Partial.

| # | Shape | Folders | Bucket split | Example |
| ---: | --- | ---: | --- | --- |
| 1 | No roadmap | 10 | Indeterminate `10` | `PYPOST-312` |
| 2 | Complete (verifier) | 560 | — (matches the verifier count) | `PYPOST-1000` |
| 3 | Collapsed open | 0 | — | — |
| 4 | No step lines | 60 | Indeterminate `60` | `PYPOST-333` |
| 5 | Nonstandard syntax | 76 | Closed-unrecognized `4`, Open `6`, Indeterminate `66` | `PYPOST-1142` |
| 6 | Seven-step | 566 | Closed-unrecognized `566` | `PYPOST-101` |
| 7 | Partial | 13 | Closed-unrecognized `3` (`PYPOST-1100`, `1216`, `1217`: `COMMIT` `[x]`), Open `10` (includes this task's untracked folder and `PYPOST-1435`) | `PYPOST-1100` |
| 8 | Missing step line(s) / Other | 31 | Closed-unrecognized `1` (`PYPOST-1417`: steps `1`–`4` and `6`–`8` `[x]`, no `STEP 5` line, `COMMIT` `[x]`), Indeterminate `30` | `PYPOST-1417` |
| | **Total** | **1,316** | Filesystem count (`1,315` tracked) | |

#### 6. ADR index and major changes in git history

| Fact | Evidence |
| --- | --- |
| Index created | `be1c1e9c` `2026-07-14` (`git log -- doc/adr/README.md`, only commit) |
| Modules added since `2026-07-14` | `185` (`git log --since=2026-07-14 --diff-filter=A --name-only -- 'pypost/*.py' \| sort -u`) of `333` live (`git ls-files 'pypost/*.py'`) |
| `doc/dev/` guides added since `2026-07-14` | `113` |
| Entry points | `pyproject.toml` `[project.scripts]`: `pypost`, `pypost-agent-ui-mcp`, `pypost-daemon` |
| First commits of named changes | `PYPOST-1046` `80d5c04c` `2026-08-21`; `PYPOST-1127` `6413a278` `2026-08-22`; `PYPOST-1222` `26202ebe` and `PYPOST-1223` `d1c79b20` `2026-08-28`; `PYPOST-1410` `567f62a1` `2026-10-15`; `PYPOST-1437` `90dbc9bc` and `PYPOST-1438` `88a12bae` (evaluation) `2026-10-17`; `PYPOST-1439` `495b460b` `2026-11-05` (first feature commit; the first commit that mentions the key is `3fa5cf6b`, a docs link on `2026-10-17`); `PYPOST-1466` `f4e53847` `2026-11-07`; `PYPOST-1523` `d7f0f5c3` `2026-12-06`; `PYPOST-579` `76ceaf7a` `2026-06-12`; `PYPOST-787` `3bb6daad` `2026-07-14` |
| Candidate guides | `daemon.md`; `websocket_architecture.md`; `git_library_service.md`, `library_manager_ui.md`, `library_manifest_and_overlay.md`; `mcp_concurrent_multiserver.md` (mentions `PYPOST-1410`); `mcp_process_isolation.md`; `zombie_thread_registry.md`; `agent_lifecycle.md`, `agent_ui_actions_mcp.md`. No `doc/dev/` file name contains `otel`, `cancel`, or `standalone` except `mcp_standalone_wire_ipc_stress.md` |

#### 7. Tooling and environment

| Item | Verified state |
| --- | --- |
| `td-log` | `/usr/local/bin/td-log` |
| Allowlisted targets (`AC-11`) | `help` (`Makefile:29`), `test` (`:164`), `lint-docs` (`:227`), `check-docs-links` (`:231`), `lint` (`:240`), `typecheck` (`:245`), `verify-ai-tasks` (`:248`), `check-mcp-fixtures` (`:259`, `--check`), `check-ci-duration-evidence` (`:271`, `--check`), `check-baseline-metrics` (`:278`, `--check`) |
| `PYTEST_ARGS` | `Makefile:26` default, used by `test` at `:173` |
| Venv stamps | System `python3` `3.13.5` → names `*-3.13` (`Makefile:13`, `:19`–`21`). `.venv/.initialized-3.13` `2026-10-10`; `.venv/.venv-test-3.13` and `.venv/.venv-otel-3.13` `2026-12-04`; `pyproject.toml` `2026-10-15`. The stamp rules (`Makefile:44`, `:48`) are satisfied, so allowlisted targets install nothing |
| `pypost/main.py` CLI flags | No `add_argument` call. Flags exist only in `pypost/daemon.py` and `pypost/agent/ui_actions_mcp.py` |
| Working tree | Untracked `ai-tasks/PYPOST-1619/` and `ai-tasks/sprint-2129/` only (`git status --porcelain`) |

#### 8. Step 1 indicator reconciliation

| Step 1 indicator | Step 2 verified | Note |
| --- | --- | --- |
| `204` inventory files (`197` under `doc/`) | `204` (`197`) | Exact |
| `177` `doc/dev/` (`8` tech-debt), `16` user, `1` ADR, `3` top of `doc/` | Same | Exact |
| `21` of `176` `doc/dev/` files missing from the table of contents | `21` of `176` | Exact |
| `17` broken relative links in `8` `doc/dev/` files | `17` in `8` | Exact; whole inventory `21` in `10` |
| `418` `file://` links in `20` files; `0` root-absolute | `418` in `20`; `0` | Exact |
| `1,315` folders, `10` without a roadmap, `560` completed | `1,315` tracked (`1,316` on disk), `10`, `560` | The verifier counts on-disk folders |
| `141`-module count in `architecture.md` vs `333` live | `doc/dev/architecture.md:9` "As of 2026-06-12 (141 Python modules)"; `333` | Exact |
| `HistoryPresenter` in `presenter_architecture.md` | `:25` (diagram), `:88` (table, `file://` link); no `class HistoryPresenter` in `pypost/` | Exact |
| `D-003` (managers missing from the `testability.md` table) | `HistoryManager`, `RequestManager`, `MCPServerManager` now appear at `testability.md:31`, `:33`, `:34` | Indicates a fix; Step 4 scores it |
| `-F /dev/null` drift (`PYPOST-1614` `F-P3-001`) | `git_library_service.md:202` documents it; `grep -- '-F /dev/null' pypost/core/git_auth.py` finds nothing | Exact |

### External guidance (web research)

- **markdownlint rule names.** The extra rules below are aligned with markdownlint rule IDs so
  that a follow-up gate can adopt an off-the-shelf linter: `MD001` heading-increment, `MD003`
  heading-style, `MD004` ul-style, `MD009` no-trailing-spaces, `MD010` no-hard-tabs, `MD013`
  line-length, `MD022` blanks-around-headings, `MD025` single-h1, `MD031`
  blanks-around-fences, `MD040` fenced-code-language, `MD041` first-line-heading, `MD045`
  no-alt-text, `MD058` blanks-around-tables, `MD059` descriptive-link-text (default prohibited
  texts "click here", "here", "link", "more"). Sources:
  [markdownlint README](https://github.com/DavidAnson/markdownlint/blob/main/README.md),
  [markdownlint MD059](https://github.com/DavidAnson/markdownlint/blob/main/doc/md059.md).
- **Heading anchors.** GitHub does not publish its slug algorithm. The common reference
  implementation (`github-slugger`) lowercases, removes punctuation except `-` and `_`, turns each
  space into `-` (no collapsing), and adds `-1`, `-2` to repeated slugs. The repository's own
  `slugify` differs on underscores, runs of spaces, and duplicates. Sources:
  [github-slugger](https://npmjs.com/package/github-slugger),
  [Pandoc on GitHub-style identifiers](https://pandoc.org/demo/example33/7.2-headings-and-sections.html),
  [pulldown-cmark-toc slug source](https://docs.rs/crate/pulldown-cmark-toc/0.7.0/source/src/slug.rs).
- **ADR format.** The classic ADR record holds Title, Status, Context, Decision, and Consequences.
  An index row that links to a feature guide holds the first two only. The index-format decision
  under `Architecture` therefore checks where Context and Consequences live today. Source:
  [Michael Nygard: Documenting Architecture Decisions](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions).

### Documentation audit topology

```mermaid
flowchart TB
    subgraph inputs ["Repository inputs (read-only)"]
        INV["204 Markdown files (21 FR-2, 173 FR-3, 8 tech-debt, ADR index, consolidated debt)"]
        CODE["pypost/ (333 modules), Makefile, pyproject.toml, scripts/, .github/workflows/"]
        HIST["git history (ADR index 2026-07-14, 185 new modules since)"]
        TASKS["ai-tasks/ (1,315 tracked folders), baseline JSON"]
        BASE["PYPOST-690 baseline, sibling 1613-1618 findings and keys"]
    end

    subgraph tools ["Instruments"]
        MK["make help / test / lint / lint-docs / check-docs-links / typecheck / verify-ai-tasks / check-*"]
        SC["Read-only scanners S-1..S-8 (python3 -I -B, outside repo, stdlib only)"]
        RD["Full reading (FR-2 docs, narrative priority set, ADR index)"]
        GIT["git ls-files / log / show (read-only)"]
    end

    subgraph phases ["Audit phases"]
        P0["0 Gates"] --> P1["1 Inventory"] --> P2["2 FR-2 claims"]
        P1 --> P3["3 FR-3 refs + narrative"] --> P4["4 Freshness"]
        P1 --> P5["5 Completeness"] --> P6["6 ADR"]
        P1 --> P7["7 Lint + links"]
        P0 --> P8["8 Artifact drift"]
        P2 --> P4
        P3 --> P6
        P7 --> P5
        P2 --> P9["9 690 delta"]
        P4 --> P9
        P6 --> P9
        P7 --> P9
        P8 --> P9
        P9 --> P10["10 Deferred + dedupe"] --> P11["11 Synthesis"]
    end

    inputs --> tools --> phases
    P11 --> RPT["30-audit-report.md + 31-audit-evidence.md"]
```

---

## Implementation Plan

### Phase-to-requirement traceability matrix

Report section numbers refer to the outline under `Architecture`.

| Requirement | Phase | Methods | Report section |
| --- | --- | --- | --- |
| `FR-1` Inventory; `AC-2` | 1 | `M-2`, `M-3`, `M-4` | 4; evidence file `E-1` |
| `FR-2` User and operator accuracy; `AC-3` | 2 | `M-5`, `M-6` | 5; `E-2` |
| `FR-3` Developer docs and agent rules; `AC-4` | 3 | `M-7`, `M-8` | 6; `E-3` |
| `FR-4` Freshness; `AC-5` | 4 | `M-9`, `M-10`, `M-11`, `M-12` | 7 |
| `FR-5` Completeness and onboarding; `AC-6` | 5 | `M-4`, `M-13`, `M-14`, `M-15` | 8 |
| `FR-6` ADR coverage and format; `AC-7` | 6 | `M-16`, `M-17` | 9 |
| `FR-7` Lint, links, anchors, gates; `AC-8` | 7 | `M-18`, `M-19`, `M-20` | 10; `E-4`, `E-5` |
| `FR-8` Artifact drift; `AC-9` | 8 | `M-21`, `M-22` | 11; `E-6` |
| `FR-9` `PYPOST-690` delta; `AC-10` | 9 | `M-23` | 12 |
| `FR-10` Deferred items and dedupe; `AC-13` (deferred part) | 10 | `M-24` | 13 |
| `FR-11` Severity and cards; `AC-13` (rubric part) | 11 | `M-25` | 14 |
| `FR-12` Deduplicated follow-ups; `AC-13` (consolidation part) | 11 (Step 7 / Phase D) | `M-24`, `M-25` | 15 |
| `FR-13` Evidence and triage; `AC-11`, `AC-12` | 0, all | `M-1`, scanner contract | 2, 3, appendices |
| `AC-1` Report structure | 11 | Report outline | 1–16 |
| `AC-14` Audit-only discipline | 0, every phase gate | Integrity controls | 2, 3 |

### Jira scope coverage

| Jira scope item | Requirement | Phase | Report section |
| --- | --- | --- | --- |
| Inventory of the audited documents | `FR-1` | 1 | 4 |
| Accuracy of `doc/user/`, operator documents, `README.md` | `FR-2` | 2 | 5 |
| Accuracy of `doc/dev/` | `FR-3` | 3 | 6 |
| Freshness | `FR-4` | 4 | 7 |
| ADR completeness and currency | `FR-6` | 6 | 9 |
| Markdown lint and relative link checks | `FR-7` | 7 | 10 |
| Onboarding gaps and feature completeness | `FR-5` | 5 | 8 |
| `make verify-ai-tasks` artifact drift | `FR-8` | 8 | 11 |
| `PYPOST-690` baseline delta | `FR-9` | 9 | 12 |
| Deferred items and dedupe | `FR-10` | 10 | 13 |
| Findings in `ai-tasks/PYPOST-1619/` | `FR-11`, `FR-13` | 11 | 1–14, 16 |
| Follow-up Jira issues | `FR-12` | 11 (Step 7 / Phase D) | 15 |

### Per-area check matrix

Every inventory file gets `FR-1` and `FR-7`. The other checks apply as follows. "Mechanical"
means `M-7` reference resolution; "full" means every line is read.

| Area | `FR-2` claims | `FR-3` mechanical | `FR-3` narrative | `FR-4` | `FR-5` | `FR-6` | `FR-8` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `doc/user/` (16), operator (2), `README.md`, `doc/README.md`, `examples/README.md` | Full | — (claims cover it) | — | Yes | Feature coverage, onboarding | — | — |
| `doc/dev/` non-tech-debt (169) | — | Every file | Priority set (31) | Yes | Guide coverage, index | Linked guides | Convention docs |
| `AGENTS.md`, `config/test/README.md`, `tests/fixtures/legacy_collections/README.md`, `tech-debt-diff.md` | — | Every file | `AGENTS.md` only | Yes | Onboarding (`AGENTS.md`) | — | `AGENTS.md` |
| `doc/adr/README.md` | — | `M-7` applied too | Full (under `FR-6`) | Yes | Onboarding hop | Full | — |
| `ai-tasks/00-tech-debt-consolidated.md` | — | `M-7` applied too | — | Mechanical only | — | — | Conventions |
| `doc/dev/tech-debt/` (8) | — | — | — | — | Reachability only | — | — |

### Narrative priority set (`FR-3`)

Full narrative reading covers `31` files (`12,525` lines at `4727e37c`) plus the guide that Step 4
identifies as canonical for adaptive joins and cancellation tokens (candidate:
`doc/dev/http_transport_abort.md`, `189` lines, if `zombie_thread_registry.md` does not cover
them).

| Group | Files | Source |
| --- | --- | --- |
| Onboarding (8) | `doc/dev/README.md`, `setup.md`, `architecture.md`, `presenter_architecture.md`, `testability.md`, `testing.md`, `user_guide.md`, `AGENTS.md` | `FR-3` |
| Linked from `doc/adr/README.md` (8 new) | `solid_audit.md`, `environment_storage_async.md`, `doc/dev/mcp_integration.md`, `sensitive_data_masking_policy.md`, `mcp_trust_model.md`, `template_service.md`, `collection_tree_actions.md`, `request_execution.md` (`testability.md`, `testing.md` already listed) | `FR-3` |
| Guides for `FR-6` changes (10) | `daemon.md`, `websocket_architecture.md`, `git_library_service.md`, `library_manager_ui.md`, `library_manifest_and_overlay.md`, `mcp_concurrent_multiserver.md`, `mcp_process_isolation.md`, `zombie_thread_registry.md`, `agent_lifecycle.md`, `agent_ui_actions_mcp.md` | `FR-3` |
| Deferred items (1 new) | `mcp_proxy.md` (the others are already listed) | `FR-3` |
| **Step 2 additions (4)** | `ai_task_artifacts_verification.md`, `tech_debt_inventory.md`, `tech_debt_jira_sync.md`, `documentation_audit.md` | Reason below |

**Why the four additions:** the first three are the AI task conventions documents that `FR-8`
must compare line by line with the verifier and the folders, so they are read in full anyway, and
`tech_debt_jira_sync.md` holds `5` of the `17` broken `doc/dev/` links. `documentation_audit.md`
is the `PYPOST-690` summary and Code Audit hub that `R-P2-001` (`PYPOST-767`) targets and Step 8
rewrites; its current claims must be scored before Step 8 changes them. Every other `doc/dev/`
file gets mechanical checks only and is labelled "mechanical only" in the coverage table.

### Detailed inspection phases

#### Phase 0 — Preflight, gates, baseline test run, and triage (`AC-11`, `AC-12`, `AC-14`)

1. **Audit commit:** record `git rev-parse HEAD` as the audit commit. Every count, verdict, and
   `path:line` refers to it. If `HEAD` differs from `4727e37c`, Step 1 and Step 2 numbers are
   compared and the difference is explained.
2. **Integrity baseline:** `git --no-optional-locks status --porcelain` (expected: only
   `ai-tasks/PYPOST-1619/` and `ai-tasks/sprint-2129/` untracked) and `sha256sum
   ai-tasks-artifacts-baseline.json`, saved to `.../p1619/out/integrity-before.txt`.
3. **Stamp pre-check:** `python3 -V && ls -l --time-style=full-iso .venv/.initialized-3.13
   .venv/.venv-*-3.13 pyproject.toml`. Stop and report if the system Python is not `3.13`, the
   marker is missing, or a stamp is older than `pyproject.toml`, because the allowlisted targets
   would then create the venv or install packages.
4. **Baseline:** `td-log run test --task PYPOST-1619 -- make test`, **once**, on the unmodified
   tree (the task base commit). Record the exit code, duration, pass/fail/skip counts, and every
   failing node ID.
5. **Flake check:** for each failing node ID, `td-log run test --task PYPOST-1619 -- make test
   PYTEST_ARGS="<node id>"` **once**. Classify reproducible or flaky, with the observed pass/fail
   rate.
6. **Triage (`M-1`):** each failure gets a JQL entry in the Jira query ledger
   (`text ~ "<node id>"`, then the file). It is linked only to an open issue that names the same
   node ID or file; sibling-linked keys (`PYPOST-1474`, `1552`, `1553`, `1554`, `1566`, `1567`,
   `1636`) are checked first. Every other failure becomes a `NON-BLOCKER — pre-existing` row for
   `60-tech-debt.md` with the `AC-12` fields. A failing documentation or link test is also
   evidence for a Phase 7 finding. Nothing is fixed, skipped, or marked `xfail`.
7. **Other gates, once each, through `td-log`:** `help`, `lint`, `lint-docs`, `check-docs-links`,
   `typecheck`, `verify-ai-tasks`, `check-baseline-metrics`, `check-mcp-fixtures`,
   `check-ci-duration-evidence`. Exit codes and the "N files checked" lines go into report section
   3. `help` output is the oracle for `make` target claims.

#### Phase 1 — Inventory and index reachability (`FR-1`, `AC-2`)

1. Run `S-1` (`M-2`): enumerate the inventory and confirm `204` (or explain the recount).
2. Fill the attributes per file (`M-3`): area, audience, subject, last commit and date, format and
   link gate coverage.
3. Build the link graph from `S-6` output and compute reachability from the five indexes
   (`M-4`). List orphans and files reachable only through another non-index document.
4. Record that `CLAUDE.md` does not exist and list every inventory line that names `CLAUDE.md`
   (`git grep -n CLAUDE.md -- <inventory>`), with whether it expects the file to exist.
5. Output: inventory table (evidence file `E-1`), per-area summary, orphan list.

#### Phase 2 — User and operator claim verification (`FR-2`, `AC-3`)

1. Run `S-2` over the `21` `FR-2` files to produce claim candidates (`M-5`).
2. Read every `FR-2` file in full. Accept, reject (with reason), or add claims until every line
   has been considered. Record the counts auto-proposed, accepted, rejected, and added.
3. Verify each claim with the oracle of its type and give it exactly one verdict (`M-6`).
4. Claims of `doc/prometheus_monitoring.md` that fall in the `PYPOST-1667` scope keep their
   verdict; an Inaccurate one is marked `Covered by PYPOST-1667` and gets no new finding unless
   it is a different defect (different claim, section, or audience).
5. Output: claim ledger (`E-2`); counts per document and per claim type; share of Inaccurate
   claims per document and overall; candidate findings.

#### Phase 3 — Developer documents: mechanical references and narrative check (`FR-3`, `AC-4`)

1. Run `S-3` over the `173` `FR-3` files plus `doc/adr/README.md` and
   `ai-tasks/00-tech-debt-consolidated.md` (`M-7`). Confirm every `Broken` reference by hand
   before it becomes a candidate finding; record removed false positives with the reason.
2. Read the narrative priority set in full (`M-8`). Check every statement about current
   structure, behavior, commands, and workflow, and give each document a verdict.
3. The deferred-item documents get their sub-item verdicts here and feed Phase 10.
4. Output: per-file counts of checked and broken references by kind (`E-3`); narrative verdict
   table; candidate findings.

#### Phase 4 — Freshness (`FR-4`, `AC-5`)

1. Date every confirmed broken reference from Phase 3 and every Inaccurate code-related claim
   from Phase 2 with `M-9` (the commit that removed or renamed the target).
2. Run `S-4` for count and "as of" statements (`M-10`) and gate or CI claims (`M-12`); verify
   each.
3. Compute subsystem change dating for the `196` files (`M-11`). List each document whose
   subsystem changed in a major way after its last update with both dates; grade it only when a
   concrete stale claim is confirmed.
4. Output: stale content table (location, stale reference or figure, current state, commit),
   subsystem-change table.

#### Phase 5 — Completeness and onboarding (`FR-5`, `AC-6`)

1. Build the feature catalog from code and history and map each feature to the User Guide
   (`M-13`).
2. Build the subsystem list and map each subsystem to a developer guide (`M-14`); join with the
   `M-4` index coverage, including the `doc/dev/README.md` table of contents (`21` of `176` at
   Step 2).
3. Trace the onboarding path hop by hop (`M-15`), recording broken steps, missing steps, and
   every dependency on a path outside the repository (`.cursor/`, `.claude/`, skills, `td-log`,
   Jira MCP).
4. Output: feature coverage table (None / Partial / Full), subsystem guide table, onboarding
   trace.

#### Phase 6 — ADR coverage and format decision (`FR-6`, `AC-7`)

1. Assess `ADR-001`–`ADR-010` (`M-17`): status, link resolution (from `S-6`), guide currency
   (from the Phase 3 narrative verdicts), later changes to the decision's code, and the
   `PYPOST-1613` conformance verdict.
2. Discover major changes from git history (`M-16`) and apply the ADR-required rule. The named
   changes and the `PYPOST-1613` five subsystems are always rows.
3. Apply the index-format decision rule and state the decision as a remediation direction.
4. Output: ADR coverage matrix; one finding per missing ADR-required row; format decision.

#### Phase 7 — Markdown lint, links, anchors, and gate coverage (`FR-7`, `AC-8`)

1. Run `S-5` (`M-18`) over all `204` files: base rules `L-1`–`L-5` and extra rules `X-1`–`X-12`.
2. Run `S-6` (`M-19`) over all `204` files in parity mode and strict mode.
3. Before any `S-5` or `S-6` number is used, the scanner self-checks under "Scanner self-checks"
   must all pass; a failing check stops the phase until the scanner is fixed.
4. Count non-portable links (`file://`, root-absolute) per file.
5. Build the gate coverage matrix (`M-20`) from the script targets, the `Makefile`, and CI.
6. Output: per-file per-rule violation table (`E-4`), per-area totals, broken link and anchor
   list with causes (`E-5`), non-portable link counts, gate coverage matrix, self-check results.

#### Phase 8 — AI task artifact drift (`FR-8`, `AC-9`)

1. Take the exit code and output of the Phase 0 `make verify-ai-tasks` run.
2. Run `S-7` (`M-21`): replicate the completion rule, classify every folder's roadmap shape, split
   non-complete shapes into Open, Closed-unrecognized, and Indeterminate, and compute the
   artifacts the check would report if it recognized each Closed-unrecognized folder.
3. List audit tasks and whether the audit-file rule applies to them.
4. Diff the documented conventions against the script, the baseline, the folders, and CI
   (`M-22`).
5. Output: exit code, grandfathered gaps, shape table with counts (`E-6`), audit-file rule
   coverage, documented-versus-real difference list.

#### Phase 9 — `PYPOST-690` baseline delta (`FR-9`, `AC-10`)

1. Growth table (`M-23`): every `PYPOST-690` number against the Step 4 value with the same
   definition, or both definitions when they differ.
2. Score each of `R-P1-001`–`R-P3-004` with the four-state rubric, using landed-fix evidence
   (`git log --grep=PYPOST-<n>`, `git show --stat`) and current `path:line` evidence.
3. Re-check `D-003` with the same states.
4. Name the new surfaces `PYPOST-690` did not cover.

#### Phase 10 — Deferred items and sibling dedupe (`FR-10`, `AC-13`)

1. Fill the deferred-item ledger sub-item by sub-item from Phases 3 and 6.
2. Run every candidate finding through the dedupe matcher (`M-24`): coordination table, sibling
   `60-tech-debt.md` keys, `PYPOST-690` follow-ups, and open Jira issues (via the Jira query
   ledger).
3. Output: ledger, dedupe result per candidate (new, covered, partly covered, coordination only).

#### Phase 11 — Synthesis, severity, consolidation, and report (`FR-11`, `FR-12`, `AC-1`, `AC-13`)

1. Apply the severity rubric and fill a finding card for every confirmed gap (`M-25`).
2. Propose consolidated follow-up items `TD-n` so that every finding has exactly one owner.
3. Write `30-audit-report.md` and `31-audit-evidence.md`.
4. Integrity check (see controls) and `make lint` / `make verify-ai-tasks` through `td-log`, both
   exit `0`.

### Mandatory — Failing Repro (next Step 3)

**Step 3: N/A — no behavioral change (audit/analysis only).**

`PYPOST-1619` is a read-only documentation audit. Per [10-requirements.md](10-requirements.md)
(`AC-14`, Explicit Non-Goals), it changes no production code, tests, scripts, build files, lock
files, CI workflows, the artifact baseline, or (before Step 8) `doc/`. There is no runtime
behavior to change, so there is no desired behavior for a red test to assert. Adding a test under
`tests/` (for example a whole-inventory link check) would itself break `AC-14`, and changing the
documentation gates or the artifact verifier is remediation that belongs to follow-up issues.
The scratch scanners live outside the repository and are evidence, not tests. Every actionable
finding becomes a follow-up `Debt` issue in Step 7 / Phase D, and each of those tickets runs its
own Top-Down Step 3 (for example a red gate test that lints `doc/dev/`) before changing anything.

### Step 4 `make` runs

| Target | Runs | Purpose |
| --- | --- | --- |
| `test` | 1 | Baseline on the unmodified base commit (`AC-12`) |
| `test PYTEST_ARGS="<node id>"` | ≤ 1 per failing node ID | Flake classification (`AC-12`) |
| `help` | 1 | Oracle for `make` target claims (`C-1`, `R-5`) |
| `lint` | 1 in Phase 0, 1 at the end of the step | Gate result; `AC-14` end-of-step check |
| `lint-docs`, `check-docs-links` | 1 each | Gate behavior and "N files checked" evidence for `M-20`; self-check reference for `S-5` and `S-6` |
| `typecheck` | 1 | Evidence for documented error counts (cross-reference to `PYPOST-1657` only) |
| `verify-ai-tasks` | 1 in Phase 0, 1 at the end of the step | `FR-8` evidence; `AC-14` end-of-step check |
| `check-baseline-metrics` | 1 | Evidence for documented module caps (`solid_audit.md`, `R-P3-004`) |
| `check-mcp-fixtures`, `check-ci-duration-evidence` | 1 each | Evidence for MCP fixture and `testing.md` CI duration claims |

All runs use `td-log run test --task PYPOST-1619 -- make <target>`. Targets outside the `AC-11`
allowlist are never run, and `scripts/*.py` are never invoked directly.

### Steps 5–8 expectations

| Step | Artifact | Expected content |
| --- | --- | --- |
| 5 Code Cleanup | `40-code-cleanup.md` | No code to clean. Markdown hygiene of `ai-tasks/PYPOST-1619/*.md` against the same `L-`/`X-` rules, `make lint` and `make verify-ai-tasks` results, integrity check |
| 6 Observability | `50-observability.md` | No logging or metrics are added. Records documentation-gate and verifier observability gaps (for example the verifier's silent skip of unrecognized roadmap shapes) as inputs to Step 7, and confirms that the audit left no artifacts outside the scratch directory |
| 7 Technical Debt | `60-tech-debt.md` | Consolidated `TD-n` items with acceptance criteria and priority, each owning one or more findings; `PYPOST-690` residual items citing the original key; failing-test `NON-BLOCKER — pre-existing` rows; the dedupe ledger; the completed Jira query ledger. Keys are written back after Phase D |
| 8 Dev Docs | `doc/dev/documentation_audit.md`, `doc/dev/README.md` Audits entry | `PYPOST-1619` summary and Code Audit hub (`PYPOST-1613`–`PYPOST-1619`, `PYPOST-1620` pending with no report link), `PYPOST-690` figures relabelled as the historical baseline; Audits entry `(PYPOST-690 / PYPOST-1619)` |

---

## Architecture

### Audit execution pipeline

```mermaid
flowchart LR
    P0["Phase 0<br/>Gates + triage"] --> P1["Phase 1<br/>Inventory"]
    P1 --> P2["Phase 2<br/>FR-2 claims"]
    P1 --> P3["Phase 3<br/>FR-3 refs + narrative"]
    P1 --> P5["Phase 5<br/>Completeness"]
    P1 --> P7["Phase 7<br/>Lint + links"]
    P0 --> P8["Phase 8<br/>Artifact drift"]
    P2 --> P4["Phase 4<br/>Freshness"]
    P3 --> P4
    P3 --> P6["Phase 6<br/>ADR"]
    P5 --> P6
    P7 --> P5
    P2 --> P9["Phase 9<br/>690 delta"]
    P4 --> P9
    P6 --> P9
    P7 --> P9
    P8 --> P9
    P9 --> P10["Phase 10<br/>Deferred + dedupe"]
    P10 --> P11["Phase 11<br/>Synthesis"]
    P11 --> RPT["30-audit-report.md<br/>31-audit-evidence.md"]
    RPT --> TD["60-tech-debt.md + Jira (Phase D)"]
    RPT --> DOC["doc/dev/documentation_audit.md (Step 8)"]
```

Phase 0 runs first, because the gate outputs are evidence. Phase 1 gives the inventory every
later phase iterates. The `S-6` link graph from Phase 7 feeds the reachability part of Phases 1
and 5, so `S-6` runs at the start of Phase 1 and its findings are reported in Phase 7. Phases 2,
3, 7, and 8 are independent of each other and may run in parallel subagents. Phase 4 needs
Phases 2 and 3; Phase 6 needs the Phase 3 narrative verdicts and the Phase 5 subsystem list.
Phase 9 needs all of them, and Phase 11 needs everything. Step 4 subagents do not call Jira
(see the Jira query ledger).

### Audit modules and interfaces

| Module | Phase | Responsibility | Inputs | Outputs (interface) |
| --- | --- | --- | --- | --- |
| Gate Runner | 0 | Allowlisted targets, failing-test triage (`M-1`) | `Makefile`, `td-log` | Gate table, failing node IDs, triage rows, JQL ledger entries |
| Inventory Builder | 1 | `M-2`, `M-3` (`S-1`) | `git ls-files`, `git log`, gate script targets | Inventory record: `path`, `area`, `audience`, `subject`, `last_commit`, `last_date`, `fmt_gate`, `link_gate` |
| Link Resolver | 1, 7 | `M-19` (`S-6`), graph for `M-4` | Inventory, headings, `git ls-files` | Link record: `src`, `line`, `kind`, `target`, `class`, `anchor_status`, `cause` |
| Reachability Mapper | 1, 5 | `M-4` | Link records | `reachable_from`, `directly_indexed`, `orphan` per file |
| Claim Extractor and Verifier | 2 | `M-5` (`S-2`), `M-6` | `FR-2` files, code oracles | Claim record: `id`, `doc`, `line`, `type`, `text`, `verdict`, `evidence`, `reason` |
| Reference Resolver | 3 | `M-7` (`S-3`) | `FR-3` files, symbol index | Reference record: `doc`, `line`, `kind`, `token`, `status`, `resolved_to` |
| Narrative Reviewer | 3 | `M-8` | Priority set | Document verdict, claim discrepancies |
| Freshness Analyst | 4 | `M-9`–`M-12` (`S-4`) | Phase 2–3 outputs, `git log` | Stale record: location, figure, current state, commit; subsystem-change rows |
| Completeness Analyst | 5 | `M-13`–`M-15` | Code, history, inventory, reachability | Feature coverage, subsystem guides, onboarding trace |
| ADR Assessor | 6 | `M-16`, `M-17` (`S-8`) | ADR index, history, narrative verdicts, `PYPOST-1613` verdicts | ADR matrix rows, format decision |
| Markdown Rule Engine | 7 | `M-18` (`S-5`) | Inventory | Violation record: `path`, `line`, `rule` |
| Gate Coverage Mapper | 7 | `M-20` | Scripts, `Makefile`, CI | Gate matrix |
| Artifact Drift Analyst | 8 | `M-21` (`S-7`), `M-22` | `ai-tasks/`, verifier, baseline, convention docs | Shape table, hidden violations, difference list |
| Delta Reconciler | 9 | `M-23` | `PYPOST-690` artifacts, Phase 1–8 outputs | Growth table, `12`-row scorecard, `D-003`, new surfaces |
| Dedupe Matcher | 10 | `M-24` | Candidates, sibling keys, JQL ledger | Dedupe state per candidate, deferred ledger |
| Synthesis Engine | 11 | `M-25` | Everything | Findings, `TD-n` proposals, report |

### Scanner contract

| Aspect | Contract |
| --- | --- |
| Scanners | `S-1` inventory, `S-2` claim candidates, `S-3` references and symbol index, `S-4` freshness, `S-5` Markdown rules, `S-6` links and anchors, `S-7` roadmap shapes, `S-8` history clusters |
| Location | Sources in `/tmp/claude-501/s/111847176385/scratchpad/p1619/scan/`, outputs (JSON lines and text) in `.../p1619/out/`. Nothing is written inside `/home/src` |
| Interpreter | System `python3 -I -B` (standard library only; no `pypost`, no third-party import, so nothing from the repository is executed). Run from the scratch directory with the repository path as an argument, under `timeout 120` |
| Code analysis | `ast.parse` of source text for symbol, settings, metric, and argparse indexes. `pypost` is never imported |
| Subprocess | Only `git` with read-only subcommands (`ls-files`, `log`, `show`, `rev-parse`, `cat-file`, `ls-tree`, `check-ignore`), always with `--no-optional-locks` |
| Guard | Each scanner installs `sys.addaudithook` before any work. It raises on: the `open` event with a write, append, create, or update mode (or `O_WRONLY`, `O_RDWR`, `O_CREAT`, `O_TRUNC`, `O_APPEND` flags) for a path outside `.../p1619/out/`; `os.remove`, `os.rename`, `os.mkdir`, `os.rmdir`, `os.chmod`, `shutil.rmtree` outside `.../p1619/out/`; `socket.connect`, `socket.getaddrinfo`; `subprocess.Popen` whose executable is not `git` or whose subcommand is not in the list above |
| Network | None. `http`/`https` link targets are classified, never fetched |
| Reproducibility | Each output line carries the audit commit. Sources are pasted verbatim into report appendix `G`, with the exact command lines in appendix `H` |
| Integrity | Before and after each scanner session: `git --no-optional-locks status --porcelain` equals the Phase 0 baseline |

### Scanner self-checks

A scanner number is used only after every check below passes. The checks cover both directions:
the gate-file checks catch false positives, the verbatim-copy checks catch a re-implementation
that differs from the gates, and the seeded fixtures catch false negatives.

| ID | Scanner | Check | Expected |
| --- | --- | --- | --- |
| `SC-1` | `S-5` | Gate files: base rules `L-1`–`L-5` on the `17` format-gate files | `0` violations, as `make lint-docs` reports |
| `SC-2` | `S-5` | Verbatim copy: `S-5` embeds `lint_markdown_file` and its regexes from `scripts/lint_user_docs.py:24`–`:72` unchanged (source line range recorded) and runs both on all `204` files | The `L-1`–`L-5` records of `S-5` equal the copy's error list file by file and line by line |
| `SC-3` | `S-6` | Gate files: parity mode on the `19` link-gate files | `0` broken links or anchors, as `make check-docs-links` reports |
| `SC-4` | `S-6` | Verbatim copy: `S-6` embeds `slugify`, `extract_anchors`, `check_file_links`, `_LINK_PATTERN`, and `_EXTERNAL_SCHEMES` from `scripts/check_user_docs_links.py:26`–`:98` unchanged (source line range recorded) and runs the copy on all `204` files | Parity-mode records of `S-6` equal the copy's error list file by file and line by line |
| `SC-5` | `S-5` | Seeded fixtures: one fixture file per rule under `/tmp/claude-501/s/111847176385/scratchpad/p1619/out/fixtures/lint/`, each holding exactly one violation of its rule (`L-1`–`L-5`, `X-1`–`X-12`), plus one clean file that satisfies every rule | Each rule fixture gives exactly `1` record, of its own rule only; the clean file gives `0` |
| `SC-6` | `S-6` | Seeded fixtures under `.../p1619/out/fixtures/links/`: one link per class and cause (missing file, git-ignored path, outside repository, wrong relative depth, broken anchor, slug disagreement, `file://`, root-absolute, external, resolved link, resolved anchor). Classes that need the git index (git-ignored, tracked) are seeded as targets that already exist in the repository (for example a `.cursor/` path and `README.md`), never by writing into the repository. Each link fixture is scanned under a recorded virtual source path inside the repository (for example `doc/dev/_fixture_links.md`), so relative targets resolve against `/home/src`; only the outside-repository fixture points above the repository root | Exact count per class and cause: `1` each; the resolved link and anchor give `0` broken |
| `SC-7` | `S-7` | Verbatim copy of the completion rule (`verify_ai_task_artifacts.py:42`–`:69`) | Reproduces the `560` completed count of the Phase 0 `make verify-ai-tasks` run |

Fixtures are written only under the scratch `out/` directory, are listed in report appendix `G`
with their contents, and are deleted with the scratch directory after Step 4. The self-check
results (pass or fail, counts) go into report section 10 and appendix `H`.

### Deterministic method definitions

- **`M-1` Gate runner and triage:** the Phase 0 procedure. A failure is **reproducible** if its
  single re-run fails, **flaky** if it passes (rate `1/2` observed). A Jira issue **matches** only
  if it is open and its text names the same node ID or the same test file. Clusters: failures in
  one test file, or sharing one exception type and top frame, form one cluster and one issue.
- **`M-2` Inventory enumeration:** `git ls-files '*.md'`, minus paths starting with
  `ai-tasks/PYPOST-`, `ai-tasks/_audit/`, `ai-sprints/`, and `ai-tasks/sprint-`. Untracked files
  are never in the inventory. A difference from `204` is explained file by file (`git log
  --diff-filter=AD --name-status 4727e37c..HEAD -- '*.md'`).
- **`M-3` Inventory attributes:**
  - **Area:** `doc/user/`; `doc/dev/` (tech-debt pages flagged); `doc/adr/`; **operator**
    (`doc/mcp_integration.md`, `doc/prometheus_monitoring.md`); **root** (`README.md`,
    `doc/README.md`, `AGENTS.md`); **other** (the remaining `5`).
  - **Audience:** primary audience by default rule, with a recorded manual override: `doc/user/`,
    `README.md`, `doc/README.md`, `examples/README.md` → user; operator documents → operator;
    `doc/dev/` → contributor, except `*_audit.md`, `tech_debt_*.md`, `documentation_audit.md`,
    `doc/dev/tech-debt/` → maintainer; `doc/adr/README.md` → maintainer; `AGENTS.md` → agent;
    `config/test/README.md`, `tests/fixtures/legacy_collections/README.md` → contributor;
    `tech-debt-diff.md`, `ai-tasks/00-tech-debt-consolidated.md` → maintainer.
  - **Subject:** the first `#` heading, normalized to the `M-14` subsystem vocabulary.
  - **Last change:** `git log -1 --format='%h %ad' --date=short -- <path>`.
  - **Gate coverage:** format = path in `lint_user_docs.py` default targets; links = path in
    `check_user_docs_links.py` default targets; CI = same, because `test.yml:132`–`136` runs both
    scripts with defaults.
- **`M-4` Index reachability:** nodes are inventory files; edges are `S-6` links whose target
  resolves to a tracked inventory file (anchors ignored). Roots: `README.md`, `doc/README.md`,
  `doc/dev/README.md`, `doc/user/README.md`, `doc/adr/README.md`. **Directly indexed** = linked
  from a root. **Reachable** = a path from any root (breadth-first). **Orphaned** = not reachable.
  Table-of-contents coverage of `doc/dev/README.md` is reported separately (direct links only),
  for comparison with `PYPOST-690` (`30` of `60` missing).
- **`M-5` Claim extraction:** a **claim** is one atomic statement in an `FR-2` file that can be
  checked against the code at the audit commit. Types: `C-1` command, `make` target, CLI entry
  point or flag; `C-2` file or directory path, including data and settings locations; `C-3`
  settings key, default, or allowed value; `C-4` metric name, label, or metrics endpoint; `C-5`
  MCP transport, port, tool name, or agent configuration element; `C-6` numeric limit or
  threshold; `C-7` menu path, dialog name, or hotkey; `C-8` count; `C-9` behavior: what the
  product does in response to a stated user action. Counting rules: one claim per occurrence
  (same text in two places = two claims, verdicts must agree); a command line in a fence = one
  `C-1` claim per command; a configuration example = one claim per element (transport, host and
  port, path, each tool name, each settings key); a menu path = one `C-7` claim for the whole path.
  `S-2` proposes candidates (inline code, fence lines, `make `, `pypost`, `--flag`, `localhost:`
  and port numbers, `pypost_` metric names, `Ctrl+`/`Shift+`/`Alt+` sequences, `>`-separated
  menu paths, bold UI labels, numbers with units). The full reading then accepts, rejects (reason
  code: not a claim, external fact, example placeholder, duplicate span), or adds claims.
  **No sampling:** every verifiable claim in every `FR-2` file is in the ledger.
- **`M-6` Claim verification:** oracles per type: `C-1` `make help` output and `Makefile` rules,
  `pyproject.toml` `[project.scripts]`, `add_argument` literals (AST); `C-2` `git ls-files` for
  repository paths, the `platformdirs`/path expressions in `config_manager.py` and the daemon
  config for data paths; `C-3` pydantic model fields, defaults, `Literal`/`Enum` values and
  validators in `pypost/models/settings.py` and the other settings models; `C-4` instrument
  definitions in `metrics_registry.py` and `metrics_otel.py`, the endpoint in `metrics_server.py`;
  `C-5` `mcp_streamable_http.py`, `mcp_legacy_sse.py`, registry defaults, and tool registration
  code; `C-6` module constants and settings defaults; `C-7` `QAction`/`addAction` texts, menu
  construction, `setShortcut`/`QKeySequence`, window titles (labelled "by code reading"); `C-8`
  the scanner command that recomputes the count; `C-9` the code path that handles the action.
  Verdicts:
  - **Accurate:** the oracle shows the same name, value, or behavior. Evidence: document
    `path:line` and oracle `path:line` (or `make help` line).
  - **Inaccurate:** the oracle contradicts the claim, or the named item does not exist. Evidence:
    both locations plus the true current value.
  - **Unverifiable:** the claim cannot be decided from code at the audit commit or allowlisted
    `make` output. Reason codes: `U-RUNTIME` (needs a running app, display, or timing), `U-EXT`
    (behavior of a third-party client, Prometheus server, or operating system), `U-VAGUE` (too
    unspecific to falsify), `U-DYNAMIC` (value computed at runtime from inputs the audit cannot
    fix). The record states what was searched.
  A value whose default is an expression is Accurate only if the documented value is what the
  expression yields on every supported platform; a platform-dependent value documented for one
  platform is Accurate for that platform when the document says so. **Share of Inaccurate** =
  Inaccurate / all claims, and Inaccurate / (Accurate + Inaccurate); both are reported per
  document, per type, and overall.
- **`M-7` Mechanical reference resolution:** `S-3` builds indexes from the audit commit: tracked
  paths; module paths; an AST symbol index of `pypost/`, `scripts/`, `tests/` (classes,
  functions, methods as `Class.method`, module-level and class-level assignments); a settings
  field index; a metric name index (string constants matching `pypost_[a-z0-9_]+`); `Makefile`
  targets; `[project.scripts]`; argparse flags; test node IDs (file plus `test_*` function).
  Reference kinds, taken from inline code spans and link targets outside fences, plus fence lines
  that start with `make ` or `python`: `R-1` repository path (contains `/` with a known top-level
  directory, or ends in `.py`, `.md`, `.json`, `.toml`, `.yml`, `.yaml`, `.txt`); `R-2` dotted
  `pypost.` module; `R-3` class name (CamelCase token); `R-4` function or method (`name()`,
  `Class.method`, `module.func`); `R-5` `make <target>`; `R-6` script (`scripts/<name>`); `R-7`
  settings key (snake_case token in a sentence or table row that contains "setting", "settings",
  "config", or a settings dialog name); `R-8` metric name; `R-9` test path or node ID. Status:
  **Resolved**; **Broken** (no match); **Ambiguous** (bare file name or symbol with more than one
  match; counted, not broken); **External** (`R-3`/`R-4` tokens that are Python builtins or names
  imported from non-`pypost` modules anywhere in `pypost/`, collected from `ImportFrom` nodes; not
  counted as checked). Bare file names resolve when the base name is unique among tracked files.
  Every Broken reference is confirmed by hand (`git grep`) before it is a candidate finding.
  Coverage per file: references found, checked (Resolved + Broken + Ambiguous), Broken.
- **`M-8` Narrative check:** full reading of each priority-set document. Every statement about
  current structure, behavior, commands, counts, or workflow is checked like an `M-6` claim
  (types `C-1`–`C-9` reused) and every discrepancy is recorded. **Document verdict**, derived from
  its confirmed discrepancies after the rubric: **Current** (none), **Minor drift** (only `P3`),
  **Drifted** (at least one `P2`), **Misleading** (at least one `P1` or `P0`). Sibling-covered
  discrepancies count toward the verdict and are marked covered.
- **`M-9` Stale reference dating:** for a confirmed broken path, `git log --diff-filter=DR
  --name-status --format='%h %ad' --date=short -- <path>` (first hit) gives the removing or
  renaming commit and the new name. For a broken symbol, `git log -S'<symbol>' --format='%h %ad
  %s' --date=short -- pypost/ scripts/ tests/` (most recent commit where the count dropped to
  zero). **Category rule:** if history shows the target existed after the document line was
  written (`git log -L` or `git blame` date of the line), the defect is **Freshness**; if it never
  existed, it is **Accuracy**.
- **`M-10` Count and "as of" statements:** `S-4` flags lines matching a number followed by a
  counted noun (`modules`, `files`, `tests`, `test files`, `documents`, `docs`, `lines`, `LOC`,
  `classes`, `servers`, `tools`, `metrics`, `instruments`, `targets`, `folders`, `tasks`, `rows`),
  and lines with "as of", "currently", "at the time of writing", or an ISO date in a present-tense
  sentence. Each one is recomputed with a stated command. **Historical label:** a statement is
  historical only if it sits under a heading containing "History", "Historical", "Changelog", or
  "Archive", is struck through, or names itself a historical baseline next to the current figure.
  An "as of <date>" statement in a document that describes the current system, without a current
  figure next to it, is presented as current and is graded.
- **`M-11` Subsystem change dating:** each `FR-4` document's **subsystem paths** are the code
  paths it references most (top `R-1`/`R-2` targets from `M-7`, by count; at least the paths named
  in its first section), recorded per document. A **major change** after the document's last
  change is a commit touching those paths that adds or deletes a module, changes at least `200`
  lines in them (`git log --numstat`), or carries a `feat` type with a Jira key. Each document
  with a major change is listed with its last-change date and the first and last major-change
  commits. A document is graded only through a confirmed stale claim; the listing alone is not a
  finding.
- **`M-12` Gate and CI claim verification:** `S-4` flags lines that name a gate, script, or target
  together with "CI", "GitHub Actions", "workflow", "pipeline", "pre-commit", "`make check`",
  "enforced", or "runs on". Each is checked against `.github/workflows/*.yml` steps and the
  `Makefile` recipes. Step 2 facts: CI runs the two doc scripts and `flake8`; it does not run
  `lint-tests` or `verify_ai_task_artifacts.py`.
- **`M-13` Feature catalog and User Guide coverage:** user-visible features are collected from
  code (top-level menus and their actions, `QDialog` subclasses opened from menus, tab types,
  settings dialog sections, entry points, built-in MCP tools) and from `feat` commits since
  `2026-06-12` grouped by Jira key. A feature is **major** if it has its own entry point, top-level
  menu, tab type, dialog opened from a menu, or settings section. Coverage per feature: **Full**
  (task-level steps in `doc/user/`), **Partial** (mentioned, or only a pointer to developer or
  operator docs), **None**. Mapping uses keyword search of the feature's UI labels in `doc/user/`
  and is confirmed by reading.
- **`M-14` Subsystem guide coverage:** subsystems are the `pypost/` subpackages and the stem
  clusters used by the siblings (`mcp`, `git`/`library`, `daemon`, `websocket`, `agent`, `metrics`,
  `template`, `collection`, `environment`, `history`, `cancellation`/`zombie`, `encryption`,
  `settings`). A subsystem **has a guide** if at least one `doc/dev/` file's subject (`M-3`) is
  that subsystem. Guides not linked from any index come from `M-4`.
- **`M-15` Onboarding trace:** fixed hops: `O-1` `README.md` → install; `O-2` run the GUI and the
  daemon; `O-3` run the tests; `O-4` quality gates (`make lint`, `make check`); `O-5` developer
  hub `doc/dev/README.md`; `O-6` architecture (`architecture.md`, `presenter_architecture.md`,
  `testability.md`); `O-7` ADR index; `O-8` task workflow (`doc/dev/setup.md`, `AGENTS.md`); `O-9`
  testing rules (`testing.md`). For each hop: the link chain used, whether each command exists
  (`make help`, `Makefile`, `pyproject.toml`; `install` and `run*` are read, never run), whether
  each link resolves, and every dependency outside the repository (git-ignored `.cursor/` and
  `.claude/`, home-directory skills, `td-log`, Jira MCP). A hop is **Broken** (instruction fails),
  **Missing** (no document gives it), **External-dependent**, or **OK**.
- **`M-16` Major change discovery:** `S-8` builds candidates for the whole history, with priority
  after `2026-07-14`: (a) entry points added to `[project.scripts]` (`git log -p --
  pyproject.toml`); (b) runtime dependencies and optional extras added; (c) module clusters added
  (`--diff-filter=A`, grouped by subpackage and stem prefix); (d) commits that first introduce
  `subprocess`, `multiprocessing`, `socket`, `threading.Thread`, or a new listener in a cluster
  (`git log -S`); (e) new persisted files or storage locations; (f) `doc/dev/` guides added for a
  subsystem. Candidates are clustered into changes with originating Jira keys (commit subjects),
  first and last dates, and a canonical guide. The named changes, the `PYPOST-1613` five subsystems,
  and the OpenTelemetry backend (`PYPOST-579`, `PYPOST-787`) are always rows.
- **`M-17` ADR row assessment:** per existing row: status as written; link status from `S-6` (Jira
  links are external and not fetched); guide currency = the guide's `M-8` verdict; **later
  changes** = `M-16` changes after `2026-07-14` touching the decision's code; **conformance** =
  the `PYPOST-1613` verdict. Row state: **Current** (record matches the decision and its code),
  **Needs update** (later change or Drifted/Mostly Conforming verdict not reflected), **Superseded**
  (decision replaced). The ADR-required rule and the format decision rule are defined below.
- **`M-18` Markdown rule engine:** `S-5` applies the rule set below to every inventory file and
  emits one record per violation. Per-file and per-area totals per rule, plus the number of files
  with zero violations.
- **`M-19` Link and anchor resolver:** `S-6`, rules below.
- **`M-20` Gate coverage matrix:** rows: `doc/user/`, `doc/README.md`, `README.md`,
  `examples/README.md`, `doc/dev/` (non-tech-debt), `doc/dev/tech-debt/`, `doc/adr/`, operator
  documents, `AGENTS.md`, other. Columns: `make lint` (format, links), `make lint-docs` (format,
  links), `make check-docs-links`, CI (format, links). Each cell cites the script target line, the
  `Makefile` line, or `test.yml` line, and is confirmed by the "N files checked" lines from Phase
  0.
- **`M-21` Verifier replica and roadmap shapes:** `S-7` copies `_COLLAPSED_STEP_RE`,
  `_STEP_LINE_RE`, `is_roadmap_completed`, `STANDARD_FILES`, `AUDIT_FILES`, and
  `CODE_AUDIT_TASKS` verbatim (with source line numbers) and must reproduce the `560` completed
  count of the Phase 0 run, else it is fixed first. Terms: a **parseable step line** matches the
  verifier's `_STEP_LINE_RE` (mark `[x]` or `[ ]`, `STEP <n>:` with a colon); a **checkbox step
  line** is any line `- [<any mark>] STEP <n>`, with or without bold markers or a colon. **Shapes**
  are assigned in this order, first match wins, so every folder gets exactly one:
  1. **No roadmap:** no `00-roadmap.md`.
  2. **Complete:** `is_roadmap_completed` is true.
  3. **Collapsed open:** a collapsed `STEP 1-8` line marked `[ ]`.
  4. **No step lines:** no checkbox step line at all.
  5. **Nonstandard syntax:** checkbox step lines exist, but none is parseable.
  6. **Seven-step:** parseable steps `1`–`7` are all `[x]` and there is **no checkbox `STEP 8`
     line of any kind** (any mark, colon or not). A `STEP 8` line of any form blocks this shape
     (for example `PYPOST-1435`, `1216`, `1217` with `- [/] **STEP 8:`).
  7. **Partial:** at least one checkbox step line is marked `[ ]` or `[/]`.
  8. **Missing step line(s) / Other:** everything else, for example every present step line
     `[x]` but a step number in `1`–`8` absent (`PYPOST-1417`: no `STEP 5` line).

  **Buckets**, applied to every non-Complete folder in this order: **Closed-unrecognized** if
  `COMMIT` is `[x]`, or every checkbox step line is `[x]` and steps `1`–`7` are all present;
  **Open** if a checkbox step line (or a collapsed line) is `[ ]` or `[/]`; **Indeterminate**
  otherwise (no step lines, no roadmap, no marks that decide). For each Closed-unrecognized
  folder, the artifacts the check would report if it treated the folder as complete are
  computed with the copied file lists. Folders tracked versus on disk are reported separately. Jira
  status is not used; the orchestrator may refine Indeterminate rows in
  Step 7 through the Jira query ledger.
- **`M-22` Conventions-versus-reality diff:** every statement about required artifacts,
  completion, the baseline, Step 3 `N/A` notes, where the check runs, and the audit-file rule in
  `doc/dev/ai_task_artifacts_verification.md`, `doc/dev/setup.md`, `AGENTS.md`,
  `doc/dev/tech_debt_inventory.md`, `doc/dev/tech_debt_jira_sync.md`, and
  `ai-tasks/00-tech-debt-consolidated.md` is checked against the script, the baseline, the
  folders, the `Makefile`, and CI. Each difference is a candidate **Artifact drift** finding.
- **`M-23` Growth metrics and delta scoring:** growth rows (Step 2 values for reference; Step 4
  recounts). Each Step 4 value uses the `PYPOST-690` definition where its report states one;
  otherwise both definitions are shown. Scoring uses the delta rubric below.

  | Growth row | `PYPOST-690` baseline | Step 2 value |
  | --- | --- | --- |
  | `FR-1` area `doc/user/` | Not measured in `PYPOST-690` (it counted `3` user documentation files in total) | `16` |
  | `FR-1` area operator documents | Not measured in `PYPOST-690` as an area | `2` |
  | `FR-1` area root | Not measured in `PYPOST-690` | `3` |
  | `FR-1` area `doc/dev/` (excluding `tech-debt/`) | `60` Markdown files excluding `README.md`, `tech-debt/` listed separately (`ai-tasks/PYPOST-690/30-audit-report.md:40`–`41`); whether the `60` includes `tech-debt/` is re-checked in Step 4 | `169` (`168` excluding `README.md`) |
  | `FR-1` area `doc/dev/tech-debt/` | `8` (`ai-tasks/PYPOST-690/30-audit-report.md:41`) | `8` |
  | `FR-1` area `doc/adr/` | `0` (no ADR directory) | `1` |
  | `FR-1` area other | Not measured in `PYPOST-690` | `5` |
  | Total inventory | Not measured in `PYPOST-690` | `204` |
  | User documentation files | `3` | `19` (`16` + `doc/README.md`, `doc/mcp_integration.md`, `doc/prometheus_monitoring.md`) |
  | `doc/dev/README.md` table-of-contents gap | `30` of `60` | `21` of `176` |
  | Python modules | `141` | `333` |
  | `ai-tasks/` folders | `595` | `1,315` tracked |
  | Folders with `00-roadmap.md` | `590` | `1,305` tracked |
  | Folders with `60-tech-debt.md` | `519` | Step 4 |
  | Folders treated as completed by the verifier | Not measured (no verifier) | `560` |
  | ADR rows | `0` | `10` |

- **`M-24` Dedupe matcher and Jira query ledger:** defined under "Dedupe, Jira query ledger, and
  ticket consolidation".
- **`M-25` Severity, cards, and consolidation:** defined under the severity rubric and the
  consolidation rules.

### Markdown rule set (`FR-7`)

#### Base rules (as implemented in `scripts/lint_user_docs.py`)

Fence tracking is the script's own: a line whose stripped text starts with three backticks or
three tildes toggles "in fence". The audit reproduces it exactly, so the self-check against `make
lint-docs` holds.

| ID | Rule | Scope | Source line | markdownlint |
| --- | --- | --- | --- | --- |
| `L-1` | Line length `≤ 100` characters | Outside fences; table rows **not** exempt (code behavior). The report also counts how many `L-1` hits are table rows or link-only lines | `:50`–`:54` | `MD013` |
| `L-2` | No trailing space or tab | Every line, including fences | `:43`–`:45` | `MD009` |
| `L-3` | ATX heading has a space after the `#` run | Outside fences; regex `^#+[^ \t\n#]` | `:24`, `:57`–`:60` | `MD018` |
| `L-4` | No Setext headings | Outside fences; a `===`/`---` line (3 or more) after a non-blank line | `:25`, `:61`–`:64` | `MD003` |
| `L-5` | Unordered list items use `-` | Outside fences; `*` or `+` bullets are violations. This is also the `FR-7` "one list marker style" rule: the repository's one style is `-` (`user_guide.md:57`) | `:26`–`:27`, `:66`–`:70` | `MD004` |

#### Extra rule list (Step 2, required by `FR-7`)

Fences for the extra rules are parsed by CommonMark rules (an opening run of `3` or more backticks
or tildes, closed by a run of the same character at least as long). The difference from the base
fence tracking is reported where it changes a base-rule result.

| ID | Rule | Detection | Source | markdownlint |
| --- | --- | --- | --- | --- |
| `X-1` | Heading levels do not skip | A heading whose level is more than one deeper than the previous heading in the file | `FR-7`, `lsr-markdown` | `MD001` |
| `X-2` | One top-level heading, first | Exactly one `#` heading, and it is the first heading in the file | `lsr-markdown` (hierarchy starts at `h1`) | `MD025`, `MD041` |
| `X-3` | Blank lines around headings | An ATX heading not preceded by a blank line (unless line 1) or not followed by a blank line (unless end of file) | `FR-7`, `lsr-markdown` | `MD022` |
| `X-4` | Blank lines around fenced code | An opening fence not preceded by a blank line (unless line 1), or a closing fence not followed by a blank line (unless end of file). Fences inside list items are counted in a separate sub-total | `FR-7` | `MD031` |
| `X-5` | Blank lines around tables | A table (a `\|` row followed by a delimiter row, and its continuation rows) not preceded or not followed by a blank line | `FR-7` | `MD058` |
| `X-6` | Every fenced code block has a language | An opening fence with an empty info string (`text` is an accepted language for plain output) | `FR-7`, `user_guide.md:58` (not enforced by the script) | `MD040` |
| `X-7` | UTF-8 encoding | The file does not decode as strict UTF-8, or starts with a byte-order mark | `FR-7`, `user_guide.md:57` (not enforced) | — |
| `X-8` | LF line endings | The file contains a `\r` byte | `FR-7`, `user_guide.md:57` (not enforced) | — |
| `X-9` | Descriptive link text | Link text that is empty, or that equals (case-insensitive, after removing backticks, surrounding punctuation, and whitespace) one of: `here`, `click here`, `there`, `link`, `this link`, `this`, `this page`, `more`, `read more` | `FR-7`, `user_guide.md:58` (not enforced), `lsr-markdown` | `MD059` (superset of its defaults) |
| `X-10` | Images have alt text | `![](...)` with empty alt text, or an `<img>` without a non-empty `alt` | `lsr-markdown` | `MD045` |
| `X-11` | No hard tabs outside fences | A tab character in a line outside fences | `lsr-markdown` ("Do not use tabs") | `MD010` |
| `X-12` | Fences are closed | A fence still open at end of file. This also makes every base-rule result after it unreliable, which the report notes per file | Prerequisite of the base fence tracking | — |

**Application rules:**

- Every rule applies to every inventory file, including `doc/dev/tech-debt/` pages (`FR-7`).
- Violations are counted per occurrence, reported per file and per rule, with per-area totals and
  the number of clean files per area.
- The user documentation rules in `user_guide.md:56`–`58` are stated for `doc/user/`. Applying
  them to the whole inventory is the `FR-7` decision; the per-area totals let a reader separate
  the areas that the summary covers from those it does not.
- Rule violations are graded as **Lint** findings (`P3`), aggregated per rule and area (see
  finding granularity). A violation that makes a page unusable or a claim wrong (an unclosed fence
  that swallows the rest of a page, a Setext line that turns a sentence into a heading) is graded
  by its reader effect.

### Link and anchor resolution rules (`M-19`)

1. **Extraction (strict mode):** inline links and images `[text](target "title")`, reference
   definitions `[id]: target`, autolinks `<scheme:...>`, and HTML `href`/`src` attributes, outside
   fenced code and inline code spans. URL-encoded targets are decoded. **Parity mode** uses the
   repository pattern (`check_user_docs_links.py:26`), no fence exclusion, the repository slug,
   and on-disk resolution, to reproduce the gate.
2. **Classes:** `external` (`http`, `https`, `mailto`; counted, never fetched); `file-url`
   (`file://`, non-portable; the report also states whether the path minus the `/home/src` prefix
   is a tracked file, which tells whether a mechanical rewrite fixes it); `root-absolute` (target
   starts with `/`; non-portable); `relative`; `same-file anchor` (`#...`).
3. **Relative resolution:** the target is joined to the source file's directory and normalized.
   **Resolved** = a tracked file, or a directory that contains tracked files. **Local-only** =
   exists on disk but is untracked or git-ignored (`git check-ignore`), for example `.cursor/` or
   `.claude/` paths; broken for every clone. **Missing** = does not exist. **Outside repository**
   = normalizes outside `/home/src`. Links into `ai-tasks/`, `ai-sprints/`, and `ai-tasks/_audit/`
   are resolved the same way and also counted in their own category.
4. **Anchors:** resolved for Markdown targets only, against GitHub-style slugs (lowercase, remove
   punctuation except `-` and `_`, each space to `-`, `-1`/`-2` for repeated headings, Markdown
   link syntax and inline code markers stripped from the heading text) plus explicit HTML `id` and
   `name` attributes. Anchors to non-Markdown files (for example `file.py#L10`) are counted as
   "line anchor, not checked". Every anchor whose GitHub slug and repository slug resolutions
   differ is listed as a slug disagreement.
5. **Causes** for broken links, used to group findings: missing file (renamed or removed, dated by
   `M-9`), git-ignored path, outside repository, wrong relative depth (target exists at another
   depth), broken anchor, slug disagreement.

### ADR-required rule and index-format decision

**ADR-required rule.** A change found by `M-16` is ADR-required if it meets at least one
criterion, and it is not only an extension inside an existing ADR's decision:

| Code | Criterion |
| --- | --- |
| `A-1` | Adds a process, runtime mode, or entry point |
| `A-2` | Adds or changes a concurrency, lifecycle, supervision, or cancellation model used by more than one component |
| `A-3` | Adds an external runtime dependency, external binary (for example a `git` subprocess), or optional backend |
| `A-4` | Adds or changes a trust boundary, network listener, IPC channel, or persisted storage or secret format |
| `A-5` | Adds a cross-cutting pattern other modules must follow (for example a registry or token protocol) |
| `A-6` | Replaces or materially changes the decision recorded by an existing row (then the existing row needs an update or a superseding row) |

A change that adds features within an existing architecture (a new dialog, a new tool in an
existing registry) is not ADR-required. Each matrix row lists the criteria codes it meets, or
"none" with the reason. Every ADR-required change without a row is a `P1` **ADR** finding
(`FR-11`). A change that meets only `A-6` (an existing row is outdated) is graded `P2` ("an ADR
row that no longer matches the decision it records"), unless the change replaces the decision and
no superseding row exists, which is a missing ADR-required row (`P1`).

**Index-format decision rule.** The index-only model (`doc/adr/README.md:3`–`4`) is judged on
three checks:

1. **Rationale:** for every ADR-required change, a current guide states the decision's context,
   the alternatives considered, and its consequences.
2. **Lifecycle:** the index can record status changes, dates, and supersession (today it has
   `ID`, `Decision`, `Status`, `Primary references` only).
3. **Currency:** no linked guide has a Drifted or Misleading `M-8` verdict.

Outcomes, stated as a remediation direction. The first matching row wins (precedence **full
records > hybrid > keep index-only**), so every combination of check results has one outcome:

| Order | Condition | Outcome |
| ---: | --- | --- |
| 1 | Check 1 fails for more than half of the rows and changes in the matrix | **Full records** for every row |
| 2 | Check 1 fails for at least one ADR-required change, **or** check 3 fails for more than half of the guides linked from the index | **Hybrid**: index plus full ADR records for decisions whose rationale is not in a current guide, and for future ADR-required changes; plus a guide-refresh item per Drifted or Misleading guide |
| 3 | Check 1 passes and check 3 fails for at most half of the linked guides | **Keep index-only** with lifecycle columns, plus one guide-refresh item per Drifted or Misleading linked guide |
| 4 | Checks 1 and 3 pass | **Keep index-only**, adding lifecycle columns if check 2 fails |

### Severity rubric (`P0`–`P3`)

#### Base rubric and definitions

The rubric is the `FR-11` table in [10-requirements.md](10-requirements.md). It judges what a
reader experiences when following the document as written. Step 2 fixes these terms:

- **Primary path:** install, run (GUI and daemon), test, MCP agent setup, metrics scraping, and
  the task workflow (`FR-11`). Everything else documented is a **secondary path**.
- **Major architectural change:** an ADR-required change (`A-1`–`A-6`).
- **Major user-visible feature:** a major feature as defined in `M-13`.
- **Presented as current / historical:** as defined in `M-10`.

#### Refinements (recorded reasons)

1. **False assurance about a security control.** A document that states a security control
   exists when the code does not apply it (for example SSH isolation or at-rest encryption) is
   `P1` when a reader on a primary path would act on it (configure, deploy, or expose something),
   otherwise `P2`. It is `P0` only when following the document's own instructions disables or
   weakens a control or exposes a secret. *Reason:* the `P0` row describes harm caused by
   following instructions; a false statement about a control is a different mechanism, and
   grading every overstated control as `P0` would rank descriptive drift above broken primary
   paths.
2. **Non-portable absolute links.** `file://` links resolve only on the machine that wrote them, so
   they are graded as broken links (`P2`), one aggregated finding per root cause.
3. **Unrecognized roadmap shapes.** A shape that lets a closed folder with missing artifacts pass
   is "a verifier gap that lets an incomplete task folder pass" (`P2`), even when the folder is
   historical.

#### Tie and evidence rules

1. **Highest row wins.** One finding, one severity.
2. **Primary-path escalation is explicit:** a broken link or stale statement is `P1` only when it
   sits on a primary-path step and makes that step fail or mislead (for example a broken link in
   the onboarding test instructions); otherwise the `P2` row applies.
3. **Evidence over inference:** a severity needs the `path:line`, `make` output, or git evidence
   for the reader effect. Unverifiable claims are never findings; an Unverifiable claim on a
   primary path is listed in the coverage table instead.
4. **Dated documents:** a claim presented as current is graded even if the document is dated
   (`FR-11`); clearly historical content is not graded as stale.
5. **Sibling coverage:** a covered candidate gets no severity of its own and appears as
   `Covered by <key>`; a partly covered one is graded only on its residual.
6. **`PYPOST-690` residuals:** a residual of a Partially resolved or Regressed follow-up is a new
   finding graded from scratch, citing the original key.
7. **Category:** exactly one per finding. When several fit: **ADR** for index and record defects;
   **Accuracy** or **Freshness** by the `M-9` category rule for wrong claims and references;
   **Completeness** for missing coverage; **Onboarding** for `M-15` hop defects; **Artifact drift**
   for `FR-8`; **Link** for link and anchor defects; **Lint** for formatting.

#### Finding granularity

- Accuracy and freshness: one finding per defect per document (several lines of the same wrong
  claim in one document are one finding with all locations).
- ADR: one finding per missing ADR-required row; one per existing row that needs an update.
- Lint: one finding per rule per area, with the per-file counts in `E-4`.
- Links: one finding per cause per area (for example "links into git-ignored `.cursor/`" across
  `doc/dev/`), with every instance in `E-5`; `file://` links are one finding.
- Gate coverage: one finding per uncovered area class (format, links), or one combined finding if
  the same remediation closes both.
- Artifact drift: one finding per verifier gap or per documented-versus-real difference.

#### Mapping from the `PYPOST-690` P1–P3 scale

`PYPOST-690` defined its scale in one line (`30-audit-report.md:32`). Its ratings are shown next
to the new ones for comparison only and **are not converted**: every re-checked item is rated
from scratch.

| `PYPOST-690` level | Definition | Comparable `PYPOST-1619` level | Notes |
| --- | --- | --- | --- |
| — | No `P0` level | `P0` | Only from the new `P0` row |
| P1 | Onboarding blocker or missing structural document | `P0` (no documented install, run, or test path), `P1` (wrong primary-path instruction, missing ADR-required row), or `P2` (a guide missing from its index) | `D-001` (table of contents) would now be `P2`; `D-006` (no ADR index) maps to the `P1` missing-row criterion |
| P2 | Discoverability or consistency gap | `P2` | |
| P3 | Minor hygiene | `P3` | |

### Delta-status rubric against `PYPOST-690`

`FR-9` and `AC-10` require exactly one of four states for each of the `12` follow-ups. `D-003`
uses the same states. New surfaces are a separate list, not a fifth state.

**Original scope** of a follow-up: the documents, rows, or links named in its finding and
remediation text, as they existed when its fix landed. **Current scope:** the original scope plus
items of the same class added since (for example every current `doc/dev/` file for `R-P1-001`;
every current `*_audit.md` for `R-P2-001`, `R-P2-003`, `R-P3-003`).

**Landed-fix evidence:** a commit found by `git log --grep=PYPOST-<n>` whose `git show --stat`
touches the original scope. A task folder or a Jira status of `Done` alone is not evidence.

| State | Definition | Verification rule |
| --- | --- | --- |
| **Resolved** | The target state holds today for the whole current scope | Current `path:line` evidence for every item of the current scope |
| **Partially resolved** | The target state holds for the original scope (or part of it), but not for the whole current scope, or the fix was only partly implemented | Evidence of what holds plus at least one gap, each with `path:line` |
| **Regressed** | Landed-fix evidence exists, the target state held for the original scope at the landed commit (`git show <commit>:<path>`), and the original scope is now worse (an item removed, a link broken, a statement reverted) | Landed commit, the state at that commit, and the current `path:line` |
| **Not addressed** | No landed fix touched the original scope, and the target state does not hold | Original location, unchanged in effect |

**Precedence:** Regressed over Partially resolved over Not addressed. A table of contents that
listed every file at the landed commit and has since lost an entry is Regressed; one that still
lists every original file but misses files added later is Partially resolved (the decayed-fix
case in the requirements Q&A). If a target document was removed or replaced, the state is judged
on the replacement, which is cited. Jira status is recorded next to the state but never decides
it. For `D-003` (no ticket), "landed fix" means any commit that changed the composition table.

### Deferred-item accounting ledger (`FR-10`, `AC-13`)

Step 4 fills the last two columns; no row may be left empty.
[10-requirements.md](10-requirements.md) (coordination table, `PYPOST-1614` row) allows a `F-P3-001`
sub-item to be marked covered only where a `PYPOST-1627`–`PYPOST-1634` key already owns the
**document update**. The related keys `PYPOST-1628`, `PYPOST-1629`, and `PYPOST-1631` (`PYPOST-1614`
TD-2, TD-3, TD-5) own only code changes (their acceptance criteria name no document; Step 4 re-reads
them to confirm). Unless that check finds a document update in a key's text, `DI-9`–`DI-12` are
therefore **Partly covered** or **Coordination only** (by the rule under "Coverage states"): the
documentation defect stays a graded finding that names the key, and its `TD-n` owner gets an
acceptance criterion to re-check and update the document after the key lands.

| ID | Source | Sub-item | Phase | Candidate owner | Resolution |
| --- | --- | --- | --- | --- | --- |
| `DI-1` | `PYPOST-1613` `F-P2-006` | No ADR row: headless daemon | 6 | — | Step 4 |
| `DI-2` | `PYPOST-1613` `F-P2-006` | No ADR row: agent in-process lifecycle and UI attach IPC | 6 | — | Step 4 |
| `DI-3` | `PYPOST-1613` `F-P2-006` | No ADR row: collection library manager and Git library service | 6 | — | Step 4 |
| `DI-4` | `PYPOST-1613` `F-P2-006` | No ADR row: WebSocket client, stream, and MCP probe | 6 | — | Step 4 |
| `DI-5` | `PYPOST-1613` `F-P2-006` | No ADR row: process-isolated MCP workers and supervisor | 6 | — | Step 4 |
| `DI-6` | `PYPOST-1613` `F-P2-006` | `doc/dev/architecture.md:9` `141` modules vs `333` | 3, 4 | — | Step 4 |
| `DI-7` | `PYPOST-1613` `F-P2-006` | `HistoryPresenter` in `presenter_architecture.md:25`, `:88` | 3, 4 | — | Step 4 |
| `DI-8` | `PYPOST-1613` `F-P2-006` | `testability.md` composition table omits `MainWindow(mcp_registry=...)` | 3 | — | Step 4 |
| `DI-9` | `PYPOST-1614` `F-P3-001` | `git_library_service.md:202` documents `-F /dev/null` | 3 | Related code key `PYPOST-1628` (Partly covered / Coordination only) | Step 4 |
| `DI-10` | `PYPOST-1614` `F-P3-001` | `library_manifest_and_overlay.md:278`–`282` at-rest overlay encryption vs `secrets_codec=None` callers | 3 | Related code key `PYPOST-1629` (Partly covered / Coordination only) | Step 4 |
| `DI-11` | `PYPOST-1614` `F-P3-001` | `mcp_proxy.md` omits the proxy response sanitization gap | 3 | Related code key `PYPOST-1631` (Partly covered / Coordination only) | Step 4 |
| `DI-12` | `PYPOST-1614` `F-P3-001` | `mcp_trust_model.md` omits the proxy and WebSocket sanitization gaps | 3 | Related code key `PYPOST-1631` (Partly covered / Coordination only) | Step 4 |

**`DI-10` severity note:** the guide states that overlay secrets are encrypted at rest when a codec
is configured, while production callers pass `secrets_codec=None`. By refinement 1 and the
highest-row-wins rule, `DI-10` is `P0` if the document tells readers to store secrets in the
overlay (following it as written then leaves a secret in plaintext on disk); otherwise refinement
1 grades it `P1` or `P2`.

### Dedupe, Jira query ledger, and ticket consolidation (`M-24`, `M-25`)

#### Coverage states

| State | Rule | Effect |
| --- | --- | --- |
| **Covered** | An existing key owns the same defect **including the document update**: same document, same claim or section, same audience effect, and the key's text or acceptance criteria name the document change | No severity; `Covered by <key>`; the card quotes what the key's text says |
| **Partly covered** | A key owns some instances or sections of the document defect, **or** owns only the code change that would make the document's claim true (for example `PYPOST-1628` adding `-F /dev/null`) without owning the document update | Finding graded on the residual (for a code-only key: the whole document defect); cross-reference to the key; the owning `TD-n` re-checks and updates the document after the key lands |
| **Coordination only** | A key touches the same document or code but a different defect | New finding that names the key and says what differs |
| **New** | No key matches | New finding |

A key that owns only a code change never makes a documentation finding Covered: the key could be
closed another way, and the document would stay wrong. The finding keeps its severity, names the
key, and its `TD-n` gets an acceptance criterion to re-check and update the document after the key
lands. When the code key's remediation does not touch the documented behavior at all, the state is
Coordination only.

#### Matching order

1. The coordination table above and the sibling `60-tech-debt.md` files (local `grep` by
   document path and symbol).
2. The `PYPOST-690` follow-ups: a defect a follow-up targeted is scored in the delta and, when
   Partially resolved or Regressed, becomes a new item citing the original key.
3. Open Jira issues: through the Jira query ledger.

#### Jira query ledger

Step 4 subagents make **no Jira calls**. Every query Step 4 needs is written as a ledger row
(query, purpose, finding or failure IDs, result). The orchestrator runs the rows through the Jira
MCP server in Step 7, before Phase D (or earlier, if it chooses to give Step 4 Jira access), and
fills the result column. Row kinds:

- failing-test triage: `text ~ "<node id>"`, then `text ~ "<test file>"`;
- document dedupe: `project = PYPOST AND statusCategory != Done AND text ~ "<document path>"`, then
  the base name;
- status confirmation of every referenced key (`PYPOST-765`–`PYPOST-776`, sibling keys, candidate
  owners);
- Indeterminate roadmap folders that matter to a finding.

Dedupe results that depend on an unrun row are marked **provisional** in the report and are made
final in Step 7. If the Jira MCP server is down or fails authentication, the orchestrator stops
and reports (`AGENTS.md` hardstop); Step 4 does not work around it.

#### Consolidation into follow-up items (`FR-12`)

1. Group findings by **root cause** first (one gate, one verifier gap, one generator of `file://`
   links), then by **document area or subsystem** (for example the Git library guides, the User
   Guide MCP pages).
2. Each finding has exactly one owner: one `TD-n`, an existing key (`Covered by`), or the Step 8
   refresh. Step 8 may own only findings about `doc/dev/documentation_audit.md` and the
   `doc/dev/README.md` Audits entry.
3. Each `TD-n` gets: title, priority (highest owned severity: `P0` Highest, `P1` High, `P2`
   Medium, `P3` Low), owned finding IDs, affected documents, acceptance criteria that can be
   checked (for example "`make lint-docs` checks `doc/dev/`; `0` broken relative links in
   `doc/dev/`"), the distinct-from note for every sibling key it touches, and the original key for
   `PYPOST-690` residuals.
4. Split a `TD-n` that spans unrelated subsystems or more than about one sprint of work; merge
   items that the same change closes.
5. The orchestrator creates the `Debt` issues under epic `PYPOST-1612` in Phase D and writes the
   keys back into `60-tech-debt.md`; the report's finding rows link them.

### Target `30-audit-report.md` structure (Step 4)

Bulky generated tables go to a companion file, `ai-tasks/PYPOST-1619/31-audit-evidence.md`
(sections `E-1`–`E-6`), so that the report stays readable. The report summarizes each table and
links to its evidence section. Scanner sources and commands stay in the report appendix
(`AC-11`).

1. **Header and executive summary (`AC-1`):** audit commit, date, scale, gate results, top
   findings by severity, `PYPOST-690` scorecard summary, ADR verdict, verdict, and the **Jira
   scope coverage map** (Jira scope item → `FR` → report section, one row per row of the map in
   [10-requirements.md](10-requirements.md)).
2. **Scope, non-goals, boundaries, methodology (`AC-1`, `AC-11`):** per-area check matrix,
   priority set, `M-1`–`M-25`, rule set, rubrics, **coverage honesty table** (files and claims
   checked mechanically, by full reading, and not checked; areas labelled "mechanical only").
3. **Gate results and failing-test triage (`AC-12`, `AC-14`):** every `make` run with exit code,
   failing node IDs, flake classification, triage verdicts, integrity check results.
4. **Documentation inventory (`FR-1`, `AC-2`):** per-area summary, orphans, `CLAUDE.md`; full
   table in `E-1`.
5. **User and operator accuracy (`FR-2`, `AC-3`):** claim counts per document and type, Inaccurate
   share, Unverifiable reasons, findings; full ledger in `E-2`.
6. **Developer documents and agent rules (`FR-3`, `AC-4`):** reference counts per file (`E-3`),
   narrative verdicts for the priority set.
7. **Freshness (`FR-4`, `AC-5`):** stale content table, subsystem-change table, gate-claim checks.
8. **Completeness and onboarding (`FR-5`, `AC-6`):** feature coverage, subsystem guides, index
   coverage, onboarding trace.
9. **ADR coverage (`FR-6`, `AC-7`):** coverage matrix, missing-row findings, format decision.
10. **Markdown lint, links, and gates (`FR-7`, `AC-8`):** rule set, per-area totals, broken links
    and anchors by cause, non-portable links per file, slug disagreements, gate coverage matrix;
    per-file tables in `E-4` and `E-5`.
11. **AI task artifact drift (`FR-8`, `AC-9`):** exit code, grandfathered gaps, shape table
    (`E-6`), hidden violations, audit-file rule coverage, documented-versus-real differences.
12. **`PYPOST-690` delta (`FR-9`, `AC-10`):** growth table, `12`-row scorecard, `D-003`, new
    surfaces.
13. **Deferred items and dedupe (`FR-10`, `AC-13`):** deferred ledger, dedupe table, `Covered by`
    list, Jira query ledger state.
14. **Prioritized findings (`FR-11`):** summary table, then finding cards by severity.
15. **Remediation directions and proposed follow-up items (`FR-12`):** `TD-n` preview with owned
    findings, ownership ledger, index-format direction.
16. **Appendix:** `G` scanner sources verbatim, `H` exact commands, `I` Jira query ledger.

#### Finding card template

```markdown
#### F-P<n>-<NNN> — <one-line title>

| Field | Content |
| --- | --- |
| ID | F-P<n>-<NNN> |
| Title | <one line> |
| Severity | P<n> (rubric row; refinement or tie rule used, if any) |
| Category | Accuracy / Freshness / Completeness / Onboarding / ADR / Lint / Link / Artifact drift |
| Location | `<path>:<line>` (all locations, or path and section) |
| Claim | <what the document says, quoted or summarized> |
| Evidence | <what is true: `path:line`, `make` output, or git history; claim or reference IDs> |
| Audience and impact | <who is affected, what goes wrong when following the document> |
| Remediation direction | <high-level, enough to scope a ticket, no patch text> |
| Cross-reference | <PYPOST-690 item and delta state / sibling finding or key and what differs / —> |
| Owner | <TD-n (Step 7) and Jira key after Phase D / existing key / Step 8 refresh> |
```

`NNN` is sequential within each severity, assigned when the severity is final. Sibling finding
IDs are always written with their task key (for example `PYPOST-1613` `F-P2-006`), because the
same IDs exist in sibling reports.

#### `PYPOST-690` scorecard template

| Follow-up | Jira | Finding | `PYPOST-690` level | Jira status | Landed fix | Delta state | Current evidence | Residual finding |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `R-P1-001` | `PYPOST-765` | `D-001` | P1 | Step 7 (JQL) | Step 4 | Step 4 | Step 4 | Step 4 |

All `12` rows are present, followed by one row for `D-003`.

### Non-intrusiveness and audit integrity controls

- **Make-only for repository operations:** gates run as `td-log run test --task PYPOST-1619 --
  make <target>`, allowlisted targets only (`AC-11`). No raw `pytest`, `flake8`, `mypy`, `pip`, or
  direct `scripts/*.py` runs. `--update-baseline` is never used. Read-only `git`, `grep`, `sed`,
  `wc`, full reading, and the guarded scanners outside the repository are inspection, not
  repository operations.
- **No application launch and no network:** the GUI, daemon, MCP servers, and agent sidecar are
  not started; `install` and `run*` recipes are read, not run; external links are not fetched.
- **Writes:** Steps 2–7 write only under `ai-tasks/PYPOST-1619/`; scanners write only under
  `/tmp/claude-501/s/111847176385/scratchpad/p1619/out/`. Step 8 writes only
  `doc/dev/documentation_audit.md` and the `doc/dev/README.md` Audits entry.
- **Integrity check at every phase gate and step end:** `git --no-optional-locks status
  --porcelain` shows nothing but `?? ai-tasks/PYPOST-1619/` and `?? ai-tasks/sprint-2129/`;
  `git diff --stat` is empty (through Step 7); `sha256sum ai-tasks-artifacts-baseline.json`
  matches the Phase 0 value; `git status --porcelain -- ai-tasks/sprint-2129/` is unchanged.
- **End of every step:** `make lint` and `make verify-ai-tasks` through `td-log`, both exit `0`
  (`AC-14`).
- **Evidence hygiene:** every number in the report comes from a Step 4 run at the audit commit;
  Step 1 and Step 2 numbers appear only as the comparison snapshot.

### Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Claim extraction misses claims or over-counts | `AC-3` coverage wrong | Scanner candidates plus mandatory full reading; counting rules in `M-5`; auto-proposed, accepted, rejected, and added counts reported |
| UI claims cannot be checked without a display | Wrong verdicts on menus and hotkeys | Checked against menu, action, and shortcut code, labelled "by code reading"; visual-only claims are `U-RUNTIME` |
| Symbol references produce many false Broken results | Inflated `AC-4` counts | External-name allowlist from `ImportFrom` nodes; Ambiguous status; every Broken result confirmed by hand before it is a finding |
| Scanner disagrees with the repository gates, or misses violations | Lint or link numbers not trusted | `SC-1`–`SC-7`: gate-file checks (`0` on the `17` and `19` gate files), verbatim copies of the gate functions compared on all `204` files, seeded fixtures with exact expected counts per rule and link class, and the verifier replica reproducing `560` |
| Anchor results depend on the renderer | Disputed broken anchors | GitHub-style slugs as the reference, repository slug as parity, every disagreement listed |
| Severity inflation from mechanical defects | Report dominated by lint | Aggregation per rule and area; lint is `P3`; links `P2` unless a primary-path step fails |
| Overlap with sibling keys | Duplicate tickets | Coverage states, matching order, Jira query ledger, distinct-from notes |
| Jira unavailable in Step 4 | Dedupe and triage incomplete | Jira query ledger; provisional marks; orchestrator completes in Step 7; hardstop if the MCP server fails |
| `HEAD` moves before Step 4 | Numbers differ from Step 1–2 | Audit commit recorded in Phase 0; differences explained |
| `make test` reinstalls packages if stamps go stale | Network use, breaks `AC-11` | Phase 0 stamp pre-check; stop and report |
| A scanner writes into the repository or opens a socket | Breaks `AC-14` | Audit-hook write, network, and process guard; integrity check before and after |
| This task's own folder affects `make verify-ai-tasks` | Unexpected failure when its roadmap reaches all `[x]` | It has `00`, `10`, `20` now and will have `40`, `50`, `60` before Steps 5–7 close; `30` is not required for it (`CODE_AUDIT_TASKS` excludes it), so the check passes once Step 7 is done |
| Large report | Hard to review | Companion `31-audit-evidence.md` for generated tables; summaries in the report |

---

## Q&A

| Question | Answer |
| --- | --- |
| Why is Step 3 `N/A — no behavioral change (audit/analysis only)`? | The task changes no runtime behavior, and `AC-14` forbids edits to `tests/`. A red test would break the audit boundary. Each follow-up ticket writes its own failing repro in its own Step 3. |
| Is anything sampled? | No. Every verifiable claim in the `21` `FR-2` files and every mechanical reference in the `173` `FR-3` files is checked. The only partial coverage is narrative reading outside the priority set, which is a defined set, not a sample, and is labelled "mechanical only" in the coverage table. |
| Which documents were added to the narrative priority set, and why? | `ai_task_artifacts_verification.md`, `tech_debt_inventory.md`, `tech_debt_jira_sync.md` (the `FR-8` conventions documents, read in full anyway) and `documentation_audit.md` (the `PYPOST-690` summary and hub that Step 8 rewrites). See "Narrative priority set". |
| What is the extra Markdown rule list? | `X-1` heading levels without skips, `X-2` one first `h1`, `X-3` blank lines around headings, `X-4` around fences, `X-5` around tables, `X-6` language on every fence, `X-7` UTF-8, `X-8` LF, `X-9` descriptive link text, `X-10` image alt text, `X-11` no hard tabs, `X-12` closed fences. "One list marker style" is the base rule `L-5` (`-`). `X-6`–`X-9` are the `user_guide.md:56`–`58` rules that `lint_user_docs.py` does not enforce. |
| Why apply the line-length rule to table rows when the script's docstring says they are exempt? | The gate as implemented does not exempt them (`lint_user_docs.py:50`–`54`), and `FR-7` names the rules of the script. The report separately counts table-row hits so a follow-up can decide on an exemption. |
| Why GitHub-style anchors instead of the repository slug? | The repository function says it imitates GitHub but differs on underscores, runs of spaces, and duplicates. GitHub is the reference reader; the repository slug is kept as a parity mode and every disagreement is listed. |
| How are Jira lookups handled when Step 4 agents must not call Jira? | Through the Jira query ledger: Step 4 writes the queries; the orchestrator runs them in Step 7 before Phase D (or earlier if it grants access). Results that depend on them are provisional until then. |
| Ambiguity: [10-requirements.md](10-requirements.md) (Constraints) says Step 4 and Step 7 confirm the status of every referenced key through Jira, but Step 4 agents make no Jira calls. | Step 4 relies on no key status: every result that depends on a status (`PYPOST-690` Jira status column, sibling and candidate-owner keys, failing-test matches, dedupe against open issues) is marked **provisional**. The confirmation is the orchestrator's run of the Jira query ledger, which it may do during or after Step 4 and must do before Step 7 completes (before Phase D). Delta states never depend on Jira status. |
| Ambiguity: `AC-12` puts failing-test JQL in the Step 4 run, but Jira calls are an orchestrator action. | Resolved by the ledger: the triage rule is applied in Step 4 with all evidence collected, and the JQL match is completed by the orchestrator. A failure stays `NON-BLOCKER — pre-existing` until a matching open issue is found. |
| Ambiguity: `FR-8` asks to split non-complete shapes into open and closed tasks, but Jira status is unavailable. | A third bucket, Indeterminate, holds folders whose marks decide nothing (no roadmap, no step lines, and nonstandard or incomplete step lists without `[ ]`, `[/]`, or `COMMIT` `[x]`; `166` at Step 2). The split rule uses repository evidence only (`M-21`); the orchestrator may refine Indeterminate rows in Step 7. |
| Ambiguity: `ai-tasks/00-tech-debt-consolidated.md` and `doc/adr/README.md` are in neither `FR-2` nor `FR-3`. | `doc/adr/README.md` is read in full under `FR-6` and gets `M-7`. The consolidated debt file gets `M-7`, the `FR-4` mechanical checks, and the `FR-8` conventions comparison. |
| Ambiguity: when is a wrong reference Accuracy and when Freshness? | By git history (`M-9`): it existed after the line was written → Freshness; it never existed → Accuracy. |
| Ambiguity: does a document that overstates a security control meet the `P0` row ("weakens a security control")? | Refinement 1: `P1` when a primary-path reader would act on it, otherwise `P2`; `P0` only when following the document's own instructions weakens a control or exposes a secret. Reason recorded under the rubric. |
| How do `PYPOST-690` ratings map onto the new rubric? | Shown for comparison, not converted (table under the rubric). Notably `D-001` would now be `P2` ("a guide missing from its index"). |
| What separates Regressed from Partially resolved for a decayed table of contents? | Regressed if an item of the original scope was lost after the fix landed; Partially resolved if the original scope still holds and only later items are missing. |
| Why can Step 8 own so few findings? | `AC-14` limits Step 8 to `doc/dev/documentation_audit.md` and the `doc/dev/README.md` Audits entry; every other fix goes to a follow-up item. |
| Why a companion `31-audit-evidence.md`? | The inventory (`204` rows), the claim ledger, and the per-file lint and link tables would make the report hard to read. They are generated data; the report keeps summaries and links. Both files live under `ai-tasks/PYPOST-1619/`, so `AC-14` holds. |
| Step 1 said the process-isolated MCP workers landed `2026-11-05`; git shows `PYPOST-1438` on `2026-10-17`. | Both hold: `PYPOST-1438` (`88a12bae`, `2026-10-17`) was the evaluation and stress tests; `PYPOST-1439` (`495b460b`, `2026-11-05`) landed the supervisor isolation. The ADR matrix cites both. |
| Who creates the follow-up Jira issues? | The orchestrator, in Phase D after Step 7, as consolidated `Debt` issues under epic `PYPOST-1612`. Keys are written back into `60-tech-debt.md` and linked from the finding rows. |
