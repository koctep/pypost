# PYPOST-1619: Audit — documentation and ADR alignment

## Goals

The last documentation and ADR alignment audit (`PYPOST-690`, 2026-06-12) looked at a much
smaller documentation set. It counted `60` Markdown files under `doc/dev/` (`30` missing from the
`doc/dev/README.md` table of contents), `3` user documentation files, and `595` `ai-tasks/`
folders. There was no ADR index. It found `11` problems (`D-001`–`D-011`, plus `D-009b`) with a
P1–P3 rubric and filed `12` follow-ups (`R-P1-001`–`R-P3-004`, Jira `PYPOST-765`–`PYPOST-776`).
One of them created the ADR index `doc/adr/README.md` (commit `be1c1e9c`, `PYPOST-766`).

Since then the product and its documentation have grown a lot. A quick Step 1 count at `4727e37c`
finds:

- `197` Markdown files under `doc/`: `177` in `doc/dev/` (`8` of them in `doc/dev/tech-debt/`),
  `16` in `doc/user/`, `1` in `doc/adr/`, and `3` at the top of `doc/`;
- `204` tracked Markdown files in the inventory scope of this audit (see In Scope);
- `1,315` `ai-tasks/PYPOST-*` folders, `10` of them without `00-roadmap.md`; `make
  verify-ai-tasks` treats only `560` of them as completed, so it checks the artifacts of fewer
  than half of the folders;
- `21` of the `176` `doc/dev/` files (excluding `README.md`) not linked from `doc/dev/README.md`;
- `17` relative links in `8` `doc/dev/` files that point to paths that do not exist in the
  repository (for example `../../.cursor/lsr/do-testing.md` in `doc/dev/testing.md`); the files
  checked by `make lint` have `0`.

These numbers are indicators only, and Step 4 recounts them.

The ADR index has `10` rows (`ADR-001`–`ADR-010`) and was last changed on `2026-07-14`. Every
major architectural change below landed after that date, and none has an ADR row:

- the headless daemon (`PYPOST-1046`, 2026-08-21);
- the WebSocket client stack (`PYPOST-1127`–`PYPOST-1138`, 2026-08-22 onward);
- Git-backed collection libraries (`GitLibraryService` with a `git` subprocess, `PYPOST-1222`,
  2026-08-28; library manager and connections `PYPOST-1223`, `PYPOST-1278`, `PYPOST-1409`,
  `PYPOST-1424`);
- standalone MCP server execution without a workspace environment (`PYPOST-1410`, 2026-10-15) and
  process-isolated MCP workers under a supervisor (`PYPOST-1438`, `PYPOST-1439`, 2026-11-05, with
  heartbeat, memory ceiling, and restart policy `PYPOST-1466`, `PYPOST-1468`, `PYPOST-1469`);
- adaptive thread joins and cancellation tokens (`PYPOST-1437`, 2026-10-17) and the zombie thread
  registry with its periodic reaper (`PYPOST-1523`, 2026-12-06).

Two sibling audits under epic `PYPOST-1612` found documentation drift and passed it to this story
without ticketing it: `PYPOST-1613` `F-P2-006` (missing ADR rows for `5` post-`PYPOST-684`
subsystems, stale module count in `doc/dev/architecture.md`, a non-existent `HistoryPresenter` in
`doc/dev/presenter_architecture.md`, and a gap in the `doc/dev/testability.md` composition table)
and `PYPOST-1614` `F-P3-001` (security-relevant drift in `doc/dev/git_library_service.md`,
`doc/dev/library_manifest_and_overlay.md`, `doc/dev/mcp_proxy.md`, and
`doc/dev/mcp_trust_model.md`).

Without a refreshed audit, these risks stay invisible:

- Users and operators follow commands, settings, defaults, or metric names that no longer match
  the product, and lose time or configure it wrongly.
- New contributors cannot find the current architecture, the reasons behind major decisions, or a
  working onboarding path, and they re-learn decisions from code and old task folders.
- Documentation quality gates cover only a small part of the documentation, so broken links and
  formatting drift grow unnoticed in `doc/dev/` and `doc/adr/`.
- The AI task artifact check passes while task folders drift from the documented workflow.

This audit gives maintainers, contributors, users, and product owners an evidence-based, current
view of documentation accuracy, freshness, completeness, and ADR coverage, measured against
`PYPOST-690`. The result is prioritized follow-up Jira issues that do not duplicate work already
ticketed by the sibling audits under epic `PYPOST-1612`.

## Programming Language

The codebase is Python, and the audited artifacts are Markdown. This is a strictly read-only
audit and analysis task. No production, test, script, build, or runtime configuration changes are
in scope. The deliverables are:

- structured Markdown findings under `ai-tasks/PYPOST-1619/`;
- a refreshed developer documentation audit summary and Code Audit hub (deferred to Step 8);
- follow-up Jira issues for remediation (Step 7 / closeout).

## User Stories

- As a **new contributor**, I want one working onboarding path from `README.md` to setup,
  architecture, the quality gates, and the task workflow, so that I can build, test, and change
  PyPost without asking someone or reading old task folders.
- As a **maintainer**, I want an ADR record for each major architectural change, with its status
  and links to the current guide, so that I can see why the system is shaped the way it is before
  I change it.
- As a **user**, I want the User Guide to describe the features the product actually has, with
  correct menu paths, settings, defaults, and hotkeys, so that I can follow it step by step.
- As an **operator** connecting agents over MCP or scraping metrics, I want
  `doc/mcp_integration.md` and `doc/prometheus_monitoring.md` to match the real transports,
  ports, settings, and metric names, so that my configuration works the first time.
- As a **documentation owner**, I want to know which documents the `make` quality gates check for
  formatting and links and which they do not, so that gaps are closed on purpose.
- As a **workflow owner**, I want the AI task artifact conventions, the `make verify-ai-tasks`
  check, and the real `ai-tasks/` folders to agree, so that the check means what the docs say.
- As a **tech-debt owner**, I want a measurable delta against `PYPOST-690` and prioritized,
  deduplicated follow-up Jira issues, so that I can schedule documentation work.

## Definition of Done

- [ ] Structured audit findings are recorded under `ai-tasks/PYPOST-1619/`. They contain an
  executive summary, explicit scope and non-goals, a methodology summary, the documentation
  inventory, a `PYPOST-690` delta, an ADR coverage matrix, prioritized findings, and remediation
  directions. A reader can follow them without local repository context.
- [ ] Every scope item of the Jira description is assessed. Each one maps to at least one
  functional requirement below and to at least one section of the audit report.
- [ ] Each of the `12` `PYPOST-690` follow-ups (`PYPOST-765`–`PYPOST-776`) is scored Resolved,
  Partially resolved, Regressed, or Not addressed, with repository evidence.
- [ ] The `2` items deferred to this story (`PYPOST-1613` `F-P2-006`, `PYPOST-1614` `F-P3-001`)
  are each resolved as findings or explicitly marked as covered by an existing ticket.
- [ ] Actionable remediation items are tracked as follow-up Jira `Debt` issues linked from the
  audit deliverables. They do not duplicate tickets created by `PYPOST-1613`–`PYPOST-1618` or
  other open Jira issues.
- [ ] Every test failure seen in the Step 4 `make test` run on the unmodified tree is triaged per
  `AC-12`.
- [ ] Production code (`pypost/`), automated tests (`tests/`), helper scripts (`scripts/`), build
  and lock files, CI workflows, `ai-tasks-artifacts-baseline.json`, and every `ai-tasks/` folder
  other than `ai-tasks/PYPOST-1619/` stay unmodified for the whole task. `doc/` stays unmodified
  through Step 7 and is refreshed only in Step 8.

## Task Description

**Problem:** Documentation was added one feature at a time. Each task wrote its own
`doc/dev/<topic>.md` and sometimes a User Guide page, but no one has checked the documentation as
a whole since `PYPOST-690`. In that time the number of developer documents roughly tripled, the
user-facing documentation grew from `3` files to `19` (`16` in `doc/user/` plus the `3` at the top
of `doc/`), and several architectural changes landed without ADR rows.
The `make` documentation gates were added for the User Guide only (`PYPOST-1020`, `PYPOST-1021`).

**Business intent:** Make PyPost documentation trustworthy and usable. A user, operator, or
contributor who follows the documents should get the documented result. Major decisions should be
recorded where newcomers look for them. Quality gates should cover what they claim to cover.
Remaining gaps should become prioritized, schedulable, non-duplicated backlog work.

### Jira Scope Coverage Map

| Jira scope item | Scope item | Requirement |
| --- | --- | --- |
| Scope (1) | Inventory of the audited documents | `FR-1` |
| Scope (1) | Accuracy of `doc/user/`, `doc/mcp_integration.md`, `doc/prometheus_monitoring.md`, `README.md` | `FR-2` |
| Scope (1) | Accuracy of `doc/dev/` | `FR-3` |
| Scope (1) | Freshness (stale references to removed or renamed code) | `FR-4` |
| Scope (2) | ADR completeness and currency (Git libraries, standalone MCP, cancellation and zombie reaper, other major changes) | `FR-6` |
| Scope (3) | Markdown lint and relative link checks | `FR-7` |
| Scope (3) | Onboarding gaps and feature completeness | `FR-5` |
| Scope (3) | `make verify-ai-tasks` artifact drift | `FR-8` |
| Context | `PYPOST-690` baseline delta | `FR-9` |
| Context | Items deferred by sibling audits and dedupe | `FR-10` |
| Deliverable 1 | Findings in `ai-tasks/PYPOST-1619/` | `FR-11`, `FR-13` |
| Deliverable 2 | Follow-up Jira issues for remediation | `FR-12` |

### In Scope

- **Documentation inventory (`204` files at `4727e37c`):**
  - every Markdown file under `doc/` (`197`): `doc/README.md`, `doc/mcp_integration.md`,
    `doc/prometheus_monitoring.md`, `doc/user/` (`16`), `doc/dev/` (`177`, including
    `doc/dev/tech-debt/`), and `doc/adr/README.md`;
  - the root `README.md` and `AGENTS.md` (there is no `CLAUDE.md`; the audit records its absence);
  - other tracked Markdown outside `doc/` that a contributor reads: `examples/README.md`,
    `config/test/README.md`, `tests/fixtures/legacy_collections/README.md`, `tech-debt-diff.md`,
    and `ai-tasks/00-tech-debt-consolidated.md`.
- **Tracked Markdown excluded from the `204`:** the `ai-tasks/PYPOST-*/` task folders (point-in-time
  task records; checked only for workflow conformance in `FR-8`), `ai-sprints/` (`12` files), and
  `ai-tasks/_audit/` (`4` files: three `PYPOST-*-2026-03-27.md` reports and
  `PYPOST-git-jira-audit.md`). They are link targets only (`FR-7`) and are not inventoried.
- **AI task conventions documents:** `doc/dev/ai_task_artifacts_verification.md`,
  `doc/dev/setup.md` (task workflow and roadmap template), `doc/dev/tech_debt_inventory.md`,
  `doc/dev/tech_debt_jira_sync.md`, `ai-tasks/00-tech-debt-consolidated.md`, and the `AGENTS.md`
  operating rules, checked against `scripts/verify_ai_task_artifacts.py`,
  `ai-tasks-artifacts-baseline.json`, and the real `ai-tasks/` folders.
- **Accuracy:** claims in the documents compared with the code at the audit commit: commands,
  `make` targets, file and module paths, classes and functions, settings keys and their defaults,
  metric names and labels, CLI entry points and flags, ports, limits, transports, menu paths,
  hotkeys, and counts.
- **Freshness:** references to removed or renamed code, outdated counts and "as of" statements,
  and documents not updated after a major change in their subsystem.
- **Completeness and onboarding:** user-visible features without user documentation, subsystems
  without developer documentation, `doc/dev/README.md` table of contents coverage, and the
  onboarding path from `README.md` through setup, architecture, quality gates, and the task
  workflow.
- **ADR coverage:** the `10` existing `doc/adr/README.md` rows (status, links, currency), and
  missing rows for the named changes (Git libraries, standalone and process-isolated MCP,
  cancellation and the zombie reaper) and for every other major change found in git history since
  the index was created.
- **Markdown lint and link integrity:** formatting against the repository Markdown rules, relative
  file links, and section anchors for the whole inventory, including `doc/dev/` and `doc/adr/`,
  plus the coverage of the existing `make` documentation gates.
- **AI task artifact drift:** the `make verify-ai-tasks` result, its grandfathered gaps, the folders
  and roadmap shapes it does not check, and the difference between its documented and real
  behavior.
- **Baseline delta against `PYPOST-690`:** growth since `PYPOST-690`, the closure status of every
  `PYPOST-690` follow-up, the unticketed `PYPOST-690` finding `D-003`, and new surfaces that
  `PYPOST-690` did not cover.
- **Deliverables:** structured audit findings in `ai-tasks/PYPOST-1619/`, prioritized follow-up
  Jira issues (Step 7 / closeout), and a refreshed `doc/dev/documentation_audit.md` with the Code
  Audit hub (Step 8).

### Delta Context vs `PYPOST-690`

`PYPOST-690` (summarized in `doc/dev/documentation_audit.md`, full report
`ai-tasks/PYPOST-690/30-audit-report.md`) recorded the following:

- `60` `doc/dev/` files with `30` missing from the table of contents, `3` user documentation
  files, `141` Python modules, `595` `ai-tasks/` folders, `590` with `00-roadmap.md`, and `519`
  with `60-tech-debt.md`.
- Findings `D-001`–`D-011` plus `D-009b`, using a P1–P3 rubric (P1 onboarding blocker or missing
  structural document, P2 discoverability or consistency gap, P3 minor hygiene).
- Stale checks sampled only the `PYPOST-684` PASS set plus `solid_audit.md` and `testability.md`.
- `12` follow-ups in `ai-tasks/PYPOST-690/60-tech-debt.md`:

| Follow-up | Finding | Topic | Jira |
| --- | --- | --- | --- |
| `R-P1-001` | `D-001` | Expand the `doc/dev/README.md` table of contents | `PYPOST-765` |
| `R-P1-002` | `D-006` | Create the ADR index at `doc/adr/README.md` | `PYPOST-766` |
| `R-P2-001` | `D-007` | Maintain the Code Audit hub in `documentation_audit.md` | `PYPOST-767` |
| `R-P2-002` | `D-002` | Refresh the `solid_audit.md` MainWindow narrative | `PYPOST-768` |
| `R-P2-003` | `D-007` | Standardize audit dev-doc follow-up tables | `PYPOST-769` |
| `R-P2-004` | `D-008` | Link the root `README.md` to developer documentation | `PYPOST-770` |
| `R-P2-005` | `D-009` | Add the tech debt inventory to the dev README table of contents | `PYPOST-771` |
| `R-P2-006` | `D-009b` | Document `ai-tasks` artifact completion expectations | `PYPOST-772` |
| `R-P3-001` | `D-010` | Add `prometheus_monitoring.md` to the dev README table of contents | `PYPOST-773` |
| `R-P3-002` | `D-005` | Cross-link user and developer MCP guides | `PYPOST-774` |
| `R-P3-003` | `D-011` | Add sibling audit links to `test_audit.md` | `PYPOST-775` |
| `R-P3-004` | `D-004` | Regenerate the `baseline-metrics` snapshot | `PYPOST-776` |

- `D-003` (`testability.md` composition table omits managers) had no follow-up.
- In `ai-tasks/PYPOST-690/60-tech-debt.md`, the `Jira:` lines for `R-P1-002` and `R-P2-006` sit
  under the next priority heading. The mapping above comes from the order of the items; Step 4
  confirms it against the Jira summaries.
- Task folders `ai-tasks/PYPOST-765/`–`ai-tasks/PYPOST-776/` all exist. A folder or a Jira status
  of `Done` is not evidence that a fix is complete or still holds. For example,
  `doc/dev/documentation_audit.md` (`R-P2-001`) still lists only `PYPOST-684`–`PYPOST-691`, while
  `doc/dev/README.md` already links the `PYPOST-1613`–`PYPOST-1618` refreshes.

`PYPOST-1619` re-measures every dimension that continues from `PYPOST-690`, scores each follow-up,
and extends the scope to full-inventory accuracy, the User Guide, operator documents, ADR
currency, documentation gate coverage, and AI task artifact drift.

### Cross-Boundary Coordination with Sibling Audits (`PYPOST-1612`)

This task is part of Code Audit epic `PYPOST-1612`. The sibling audits created `Debt` keys in
these ranges: `PYPOST-1613` → `PYPOST-1621`–`PYPOST-1626`, `PYPOST-1614` → `PYPOST-1627`–
`PYPOST-1634`, `PYPOST-1615` → `PYPOST-1635`–`PYPOST-1645`, `PYPOST-1616` → `PYPOST-1646`–
`PYPOST-1657`, `PYPOST-1617` → `PYPOST-1658`–`PYPOST-1669`, and `PYPOST-1618` → `PYPOST-1678`–
`PYPOST-1693`. Each sibling also refreshed its own `doc/dev/*_audit.md` summary in Step 8.

| Source | Item | Handling in `PYPOST-1619` |
| --- | --- | --- |
| `PYPOST-1613` `F-P2-006` | Missing ADR rows for daemon, agent lifecycle and attach IPC, collection and Git library manager, WebSocket stack, process-isolated MCP workers; `doc/dev/architecture.md` module count `141` vs `333`; `HistoryPresenter` in `presenter_architecture.md`; `testability.md` composition table | **Deferred to this story, not ticketed.** Must be resolved as findings (`FR-6`, `FR-4`, `FR-10`). |
| `PYPOST-1614` `F-P3-001` | Drift in `git_library_service.md` (`-F /dev/null`), `library_manifest_and_overlay.md` (`LocalOverlayManager` encryption), `mcp_proxy.md`, `mcp_trust_model.md` | **Deferred to this story, not ticketed.** Must be resolved as findings, or marked covered where a `PYPOST-1627`–`PYPOST-1634` key already owns the document update (`FR-10`). |
| `PYPOST-1613` ADR conformance | `ADR-004` Drifted; `ADR-001`, `ADR-002`, `ADR-005` Mostly Conforming (`doc/dev/architecture_audit.md`) | Code conformance stays with `PYPOST-1613` and its keys. This audit checks only whether the ADR records reflect it. |
| `PYPOST-1616` `TD-12` | `doc/dev/static_type_checking.md` error count | Covered by `PYPOST-1657`; cross-reference only. |
| `PYPOST-1617` `TD-10` | `doc/prometheus_monitoring.md` drift and a drift check | Covered by `PYPOST-1667`; cross-reference only. |
| `PYPOST-1617` `TD-11` | `doc/dev/logging.md` event catalog | Covered by `PYPOST-1668`; cross-reference only. |
| `PYPOST-1618` `TD-2`, `TD-10`, `TD-12` | `background_folding_scanner.md`; `response-streaming-display.md` and `response_search.md`; `collection_tree_performance.md` | Covered by `PYPOST-1679`, `PYPOST-1687`, `PYPOST-1689`; cross-reference only. |
| `PYPOST-1613`–`PYPOST-1618` Step 8 | `doc/dev/architecture_audit.md`, `security_audit.md`, `test_audit.md`, `maintainability_audit.md`, `observability_audit.md`, `performance_audit.md` | Content owned by each sibling. This audit checks only links, anchors, formatting, hub listing, and claims that contradict current code. |
| `PYPOST-1620` (open) | Dependency and supply-chain documentation (`dependencies_audit.md`, `licensing.md`, lock and license inventory docs) | Owned by `PYPOST-1620`. Links and formatting only; content is a cross-reference note. |

A new finding in a document that a sibling key already covers is allowed only when it describes
a different defect (a different claim, section, or audience).

### Explicit Non-Goals (Out of Scope)

- **No code, script, or configuration changes:** no edits to `pypost/`, `tests/`, `scripts/`,
  `Makefile`, `pyproject.toml`, lock files, `.github/`, or `ai-tasks-artifacts-baseline.json`.
  Changing the documentation gates or the artifact verifier is remediation for follow-up issues.
- **No documentation fixes before Step 8:** `doc/`, `README.md`, and `AGENTS.md` are not edited in
  Steps 1–7. In Step 8 only `doc/dev/documentation_audit.md` and the `doc/dev/README.md` Audits
  entry are refreshed; every other documentation fix goes into a follow-up issue.
- **No writing of ADRs:** the audit decides which ADRs are missing and whether the index-only
  format is still adequate. Writing ADR records is remediation.
- **No edits to other task folders:** `ai-tasks/sprint-2129/`, `ai-tasks/PYPOST-*` folders other
  than `ai-tasks/PYPOST-1619/`, `ai-tasks/_audit/`, and `ai-sprints/` are read only.
- **No accuracy audit of historical records:** `ai-tasks/PYPOST-*/` artifacts, `ai-sprints/`,
  `ai-tasks/_audit/`, and the `doc/dev/tech-debt/` pages are point-in-time records. None of them
  gets the accuracy or freshness checks of `FR-2`–`FR-4`. The `ai-tasks/PYPOST-*/` folders are
  checked only for workflow conformance (`FR-8`); `ai-sprints/` and `ai-tasks/_audit/` only as
  link targets of current documents. The `doc/dev/tech-debt/` pages stay in the inventory (`FR-1`),
  the lint and link checks (`FR-7`), and the index reachability check.
- **No re-audit of sibling content:** the sibling `*_audit.md` summaries and the documents owned
  by sibling keys are not re-audited for their topic (see the coordination table).
- **No code-quality judgement:** whether the code conforms to an ADR is `PYPOST-1613` scope. This
  audit judges whether the documentation tells the truth about the code.
- **No translation, style rewrite, or screenshots:** prose style, tone, and images are out of scope
  unless they make a claim wrong or a page unusable.
- **No external link checks:** `http`/`https` targets are not fetched. Relative links and anchors
  are resolved, and absolute `file://` and root-absolute links are counted as non-portable
  (`FR-7`) without being resolved.

## Functional Requirements

- **FR-1 (Documentation Inventory):** The audit must list every file in the inventory scope and
  give for each one:
  - its area (`doc/user/`, `doc/dev/`, `doc/adr/`, operator documents, root, other);
  - its audience (user, operator, contributor, maintainer, agent);
  - the subsystem or feature it describes;
  - the last commit and date that changed it;
  - whether `make lint` checks its formatting and whether it checks its links;
  - whether it is reachable from `README.md`, `doc/README.md`, `doc/dev/README.md`,
    `doc/user/README.md`, or `doc/adr/README.md`, or is orphaned.

  It must record that `CLAUDE.md` does not exist and whether any document expects it.
- **FR-2 (Accuracy of User and Operator Documents):** For `doc/user/` (`16` files),
  `doc/mcp_integration.md`, `doc/prometheus_monitoring.md`, `doc/README.md`, `README.md`, and
  `examples/README.md`, the audit must check every verifiable claim against the code at the audit
  commit:
  - commands, `make` targets, and CLI entry points and flags;
  - file and directory paths, including data and settings locations;
  - settings keys, their defaults, and allowed values;
  - metric names, labels, and the metrics endpoint;
  - MCP transports, ports, tool names, and agent configuration examples;
  - limits and thresholds stated as numbers;
  - menu paths, dialog names, and hotkeys.

  Each claim is recorded as Accurate, Inaccurate, or Unverifiable. The
  `doc/prometheus_monitoring.md` drift already owned by `PYPOST-1667` is only cross-referenced.
- **FR-3 (Accuracy of Developer Documents and Agent Rules):** For every `doc/dev/` file except
  the `doc/dev/tech-debt/` pages, and for `AGENTS.md`, `config/test/README.md`,
  `tests/fixtures/legacy_collections/README.md`, and `tech-debt-diff.md`, the audit must check
  every mechanically verifiable reference in every file: code paths, module,
  class, and function names, `make` targets, script names, settings keys, metric names, and test
  paths. It must also do a full narrative check of a priority set:
  - the onboarding documents (`doc/dev/README.md`, `setup.md`, `architecture.md`,
    `presenter_architecture.md`, `testability.md`, `testing.md`, `user_guide.md`, `AGENTS.md`);
  - the guides linked from `doc/adr/README.md`;
  - the guides for the architectural changes named in `FR-6`;
  - the documents named in the deferred items `PYPOST-1613` `F-P2-006` and `PYPOST-1614`
    `F-P3-001`.

  Step 2 may add documents to the priority set and must record why.
- **FR-4 (Freshness):** The audit must find stale content across the inventory except the
  `doc/dev/tech-debt/` pages:
  - references to code, settings, `make` targets, scripts, or files that were removed or renamed;
  - counts, sizes, and "as of" statements that no longer match the repository (for example the
    `141`-module count in `doc/dev/architecture.md` against `333` live modules);
  - documents whose subsystem changed in a major way after the document was last updated, judged
    from git history;
  - claims that a gate or check runs where it does not (for example in CI).
- **FR-5 (Completeness and Onboarding):** The audit must report:
  - user-visible features with no User Guide coverage (for example Git library sync, commit, and
    push, and standalone MCP servers), and features with only partial coverage (for example the
    headless daemon, which `doc/user/getting-started.md:56`–`57` mentions only with a pointer to
    the developer guide `doc/dev/daemon.md`), judged from the feature list in code and git history;
  - subsystems with no developer guide, and guides that are not linked from any index
    (`doc/dev/README.md` table of contents coverage, `21` of `176` files missing at Step 1);
  - the onboarding path traced end to end from `README.md` to setup, running the app, the quality
    gates, architecture, ADRs, and the task workflow, with every broken step, missing step, and
    dependency on files outside the repository (for example links into the git-ignored `.cursor/`
    and `.claude/` directories).
- **FR-6 (ADR Coverage and Currency):** The audit must produce an ADR coverage matrix that lists:
  - each existing row `ADR-001`–`ADR-010` with its status, whether its links resolve, whether its
    linked guide is current, and whether the record reflects later changes or the `PYPOST-1613`
    conformance verdict;
  - each named architectural change: Git-backed collection libraries; standalone MCP server
    execution and process-isolated MCP workers with supervision; adaptive joins, cancellation
    tokens, and the zombie thread registry and reaper;
  - each other major change found in git history that has no ADR row, with priority to changes
    after `2026-07-14` (at least the headless daemon, the WebSocket stack, and agent lifecycle and
    attach IPC), and any earlier major change missing from the index (for example the
    OpenTelemetry metrics backend, `PYPOST-579`, made optional in `PYPOST-787`);
  - for each change: whether an ADR row exists, the canonical guide, the originating Jira keys,
    and whether an ADR is required.

  It must also decide whether the index-only ADR format declared in `doc/adr/README.md` is still
  adequate, and state the decision as a remediation direction, not as written ADRs.
- **FR-7 (Markdown Lint and Link Integrity):** For the whole inventory, the audit must report:
  - formatting violations, per file and per rule, against a named rule set: the rules of
    `scripts/lint_user_docs.py`, plus an explicit extra rule list that Step 2 must write out (at
    least heading levels without skips, one list marker style, a language on every code fence,
    and blank lines around headings, fences, and tables, UTF-8 with LF line endings, and
    descriptive link text). The only in-repository statement of Markdown rules is the summary in
    `doc/dev/user_guide.md:56`–`58`, which defers to `.cursor/lsr/do-markdown.md`, a path that is
    not in the repository;
  - every relative file link that does not resolve, and every section anchor that does not
    resolve, including links into `ai-tasks/`, into git-ignored paths, and to files outside the
    repository;
  - every absolute link (`file://` URLs and root-absolute paths) as non-portable, with counts per
    file (Step 1 indicator: `418` `file://` links on `366` lines in `20` `doc/dev/` files, for
    example `doc/dev/presenter_architecture.md:10`, `:18`; `0` root-absolute Markdown links);
  - the coverage of the existing gates: today `make lint` and `make lint-docs` check formatting
    of `doc/user/*.md` and `doc/README.md` only (`17` files), and link checks cover those files
    plus `README.md` and `examples/README.md` (`19` files); `doc/dev/`, `doc/adr/`,
    `doc/mcp_integration.md`, `doc/prometheus_monitoring.md`, and `AGENTS.md` are not checked;
  - whether CI runs the same documentation gates as `make lint`.
- **FR-8 (AI Task Artifact Drift):** The audit must run `make verify-ai-tasks` and report:
  - its result and the grandfathered gaps in `ai-tasks-artifacts-baseline.json` (`2` at Step 1:
    `PYPOST-88` and `PYPOST-89`, both missing `60-tech-debt.md`);
  - folders the check skips (no `00-roadmap.md`: `10` at Step 1) and roadmap shapes it treats as
    not complete, with counts (the check reports `560` completed tasks at Step 1), split into
    genuinely open tasks and closed tasks whose roadmap shape the check does not recognize;
  - which audit tasks get the audit-file rule (today only `PYPOST-684`–`PYPOST-689`, so
    `PYPOST-690`, `PYPOST-691`, and `PYPOST-1613`–`PYPOST-1620` are checked as standard tasks);
  - every difference between the documented conventions
    (`doc/dev/ai_task_artifacts_verification.md`, `doc/dev/setup.md`, `AGENTS.md`, the tech debt
    documents) and the real check and folders, including where the check is said to run.
- **FR-9 (`PYPOST-690` Baseline Delta):** The audit must:
  - score each of the `12` follow-ups `R-P1-001`–`R-P3-004` (`PYPOST-765`–`PYPOST-776`) as exactly
    one of **Resolved**, **Partially resolved**, **Regressed**, or **Not addressed**, with
    repository evidence of the current state (`path:line`, command output, or git history);
  - re-check the unticketed finding `D-003`;
  - report growth in the inventory metrics (files per area, table of contents coverage,
    `ai-tasks/` folders and artifact completeness, ADR rows);
  - name the new surfaces that `PYPOST-690` did not cover.
- **FR-10 (Deferred Items and Sibling Dedupe):** The audit must resolve `PYPOST-1613` `F-P2-006`
  and `PYPOST-1614` `F-P3-001` item by item: each sub-item becomes a finding, or is marked covered
  with the owning key. It must check each candidate finding against the coordination table and
  against open Jira issues, and record the result (new, covered, partly covered, or coordination
  only).
- **FR-11 (Severity and Finding Cards):** Every finding uses the severity rubric and the finding
  card below. The rubric judges what a reader experiences when following the document as written.

  | Severity | Definition for documentation |
  | --- | --- |
  | `P0` | Following the document as written causes data loss, exposes a secret, or weakens a security control; or no documented path lets a new contributor install, run, or test the product. |
  | `P1` | A wrong or missing instruction on a primary path (install, run, test, MCP agent setup, metrics scraping, the task workflow) that fails or misleads: wrong command, `make` target, settings key, default, metric name, port, or CLI flag. Also: any major architectural change that `FR-6` judges ADR-required and that has no ADR row; a major user-visible feature with no User Guide coverage. |
  | `P2` | Stale or incomplete content on a secondary path; a broken link or anchor; a guide missing from its index; a documentation gate that does not cover a document area; a verifier gap that lets an incomplete task folder pass; an ADR row that no longer matches the decision it records. |
  | `P3` | Hygiene: formatting, outdated counts or dates with no effect on what a reader does, link text, duplicated or misplaced content. |

  When more than one row applies, the highest severity applies. A claim presented as current is
  graded by this rubric even if it sits in a dated document.
  Content clearly labelled as historical is not graded as stale. Step 2 maps the `PYPOST-690`
  P1–P3 ratings onto this rubric and may refine a definition with a recorded reason.

  Each finding card gives:

  | Field | Content |
  | --- | --- |
  | ID | `F-P<n>-<NNN>` |
  | Title | One line |
  | Severity | `P0`–`P3` per the rubric |
  | Category | Accuracy, Freshness, Completeness, Onboarding, ADR, Lint, Link, or Artifact drift |
  | Location | Document `path:line` (or path and section) |
  | Claim | What the document says, quoted or summarized |
  | Evidence | What is true, with `path:line`, `make` output, or git history |
  | Audience and impact | Who is affected and what goes wrong for them |
  | Remediation direction | High-level, enough to scope a ticket, no patch text |
  | Cross-reference | `PYPOST-690` item, sibling finding or key, or `—` |
  | Owner | `TD-<n>` follow-up, existing key, or Step 8 refresh |

- **FR-12 (Deduplicated Follow-Ups):** The audit must define actionable items for follow-up Jira
  `Debt` issues only where the item is not already ticketed. Items are consolidated by document
  area or root cause so that each finding is owned by exactly one ticket. Partially resolved or
  Regressed `PYPOST-690` follow-ups become new items that cite the original key. Each item has
  acceptance criteria and a priority.
- **FR-13 (Evidence and Triage Discipline):** Every count, inventory row, claim verdict, and delta
  score comes from repeatable repository inspection, git history, or an allowed `make` target, as
  set out in `AC-11`. Every pre-existing test failure is handled by the triage rule in `AC-12`.

## Non-Functional Requirements

- **Evidence-based accuracy:** every verdict cites the document location and the code, command
  output, or git evidence it was checked against. The Step 1 indicator counts are recounted in
  Step 4.
- **Coverage honesty:** the report states how many claims and files were checked mechanically,
  how many by full reading, and which were not checked. A sampled area is labelled as sampled.
- **Reader impact first:** severity follows what a reader experiences when following a document,
  not the size of the textual difference.
- **Clarity and self-containment:** a contributor who does not know every subsystem can follow
  the findings. Each finding separates a confirmed gap from compliant practice.
- **Traceability:** every finding names its document, its `PYPOST-690` delta status where one
  applies, any sibling cross-reference, and its follow-up Jira issue or existing ticket.
- **No duplication:** no follow-up repeats a defect already ticketed by `PYPOST-1613`–`PYPOST-1618`,
  by a `PYPOST-690` follow-up, or by another open Jira issue.
- **Strict non-intrusiveness:** the audit leaves code, tests, scripts, build files, CI, other task
  folders, and `doc/` unmodified until Step 8. No command writes to the repository outside
  `ai-tasks/PYPOST-1619/`.
- **Proportionality:** review depth follows reader impact. Primary user, operator, and onboarding
  paths and the deferred items get the most attention.

## Constraints and Assumptions

- This is a documentation audit under epic `PYPOST-1612` (Story, `8` SP, Medium). No fixes, test
  edits, or tooling changes are allowed within `PYPOST-1619`.
- `PYPOST-690` (`ai-tasks/PYPOST-690/` and `doc/dev/documentation_audit.md`) is the historical
  baseline.
- The sibling audit artifacts under `ai-tasks/PYPOST-1613/`–`ai-tasks/PYPOST-1618/` and their Jira
  keys define the boundary of what is already found or ticketed.
- All repository commands run through `make` targets on the `AC-11` allowlist, wrapped as
  `td-log run test --task PYPOST-1619 -- make <target>`. `pytest`, `flake8`, `mypy`, and `pip` are
  never invoked directly (`AGENTS.md`). Reading files, `git log`, `git show`, and text search are
  allowed because they change nothing.
- The audit has no interactive display. User Guide claims about the UI are checked against the
  code that builds menus, dialogs, labels, and shortcuts, and are labelled "by code reading".
- Jira statuses are not available during Step 1. Step 4 and Step 7 confirm the status of every
  referenced key through Jira before relying on it.
- Step 1 defines goals, requirements, scope boundaries, and acceptance criteria only. Step 2 owns
  the inspection method, the claim extraction method, the sampling plan, the `PYPOST-690` rating
  mapping, and the delta rubric definitions.

## Main Entities and Interactions (Business View)

| Entity | Description |
| --- | --- |
| Document | A Markdown file in the inventory, with an area, an audience, and a subject. |
| Claim | A statement in a document that can be checked: a command, path, setting, default, metric, flag, count, or behavior. |
| Reader path | A sequence of documents a reader follows to reach a goal (install, run, test, connect an agent, scrape metrics, contribute). |
| Index | A page that makes documents discoverable: `README.md`, `doc/README.md`, `doc/user/README.md`, `doc/dev/README.md`, `doc/adr/README.md`. |
| Architectural change | A major change in how the system is built, found in git history and code. |
| ADR record | A row in `doc/adr/README.md` (and any future record) stating a decision, its status, and its guide. |
| Documentation gate | A `make` target or CI step that checks documents for formatting or links. |
| AI task artifact set | The files a task folder must contain, as documented and as checked by `make verify-ai-tasks`. |
| `PYPOST-690` baseline and delta | The historical documentation audit and the four-state score for each of its follow-ups. |
| Sibling audit ticket | A remediation issue that `PYPOST-1613`–`PYPOST-1618` already created. It is cross-referenced, not duplicated. |
| Audit finding and follow-up Jira issue | A prioritized documentation gap with its reader impact, plus the `Debt` ticket that tracks its remediation. |

**Interaction overview (business):**

1. A reader follows a reader path through indexes and documents and acts on their claims.
2. Each claim either matches the code and history or misleads the reader; each architectural
   change either has an ADR record or leaves its reasons undocumented.
3. Documentation gates and the artifact check catch some drift automatically; the rest goes
   unnoticed.
4. Comparing the observed state with `PYPOST-690`, and setting aside sibling audit tickets, gives
   prioritized findings and non-duplicated follow-up Jira issues.

## Acceptance Criteria (Audit Deliverables)

| ID | Criterion |
| --- | --- |
| AC-1 | Structured audit artifacts exist under `ai-tasks/PYPOST-1619/`. They contain an executive summary, explicit scope and non-goals, a methodology overview, the documentation inventory, the ADR coverage matrix, the `PYPOST-690` delta, prioritized findings, and remediation recommendations. Every row of the Jira scope coverage map points to at least one report section. |
| AC-2 | The inventory covers all `204` in-scope files (or the Step 4 recount, with the difference explained) with area, audience, subject, last change, gate coverage, and index reachability. Orphaned documents are listed. The absence of `CLAUDE.md` is recorded (`FR-1`). |
| AC-3 | Every verifiable claim in the `FR-2` documents is listed with its verdict (Accurate, Inaccurate, Unverifiable) and evidence. The report gives the claim count per document and per claim type, and the share of Inaccurate claims. `PYPOST-1667` is cross-referenced, not re-ticketed (`FR-2`). |
| AC-4 | Every `doc/dev/` file except the `doc/dev/tech-debt/` pages, plus `AGENTS.md`, `config/test/README.md`, `tests/fixtures/legacy_collections/README.md`, and `tech-debt-diff.md`, has its mechanically verifiable references checked, with counts of checked and broken references per file. Every document in the `FR-3` priority set has a full narrative verdict (`FR-3`). |
| AC-5 | Except for the `doc/dev/tech-debt/` pages, stale content is listed with the document location, the stale reference or figure, the current state, and the commit that made it stale where git history shows it. Documents whose subsystem changed after their last update are listed with both dates (`FR-4`). |
| AC-6 | The completeness assessment lists user-visible features without User Guide coverage and those with only partial coverage, subsystems without a developer guide, and documents missing from every index. The onboarding path is traced step by step with each broken or missing step and each dependency on a path outside the repository (`FR-5`). |
| AC-7 | The ADR coverage matrix lists `ADR-001`–`ADR-010` and every named and discovered major change with: ADR row present or missing, canonical guide, originating keys, link status, and whether an ADR is required. Every missing required ADR is a finding. The index-only format decision is stated (`FR-6`). |
| AC-8 | Formatting violations (counted per rule against the `FR-7` rule set: the `scripts/lint_user_docs.py` rules plus the Step 2 extra rule list), broken relative links, broken anchors, and non-portable absolute links (`file://` and root-absolute, counted per file) are reported for the whole inventory with per-area totals. The gate coverage table lists each area with whether `make lint`, `make lint-docs`, `make check-docs-links`, and CI check it (`FR-7`). |
| AC-9 | The artifact drift section gives the `make verify-ai-tasks` exit code, the grandfathered gaps, the skipped folders and roadmap shapes with counts, the audit-file rule coverage, and each documented-versus-real difference (`FR-8`). |
| AC-10 | The delta scores each of the `12` follow-ups (`PYPOST-765`–`PYPOST-776`) as exactly one of Resolved, Partially resolved, Regressed, or Not addressed with evidence, re-checks `D-003`, reports inventory growth against the `PYPOST-690` figures, and names new uncovered surfaces (`FR-9`). |
| AC-11 | Evidence discipline holds. Each claim cites `path:line`, git history, or a named `make` output. Repository commands use only this allowlist of existing `make` targets, through `td-log`: `test`, `lint`, `lint-docs`, `check-docs-links`, `typecheck`, `verify-ai-tasks`, `check-baseline-metrics`, `check-ci-duration-evidence`, `check-mcp-fixtures`, and `help`. These targets change no tracked file (`make test` and `make typecheck` write only git-ignored caches such as `.pytest_cache/` and `.mypy_cache/`), make no network calls, and are used only while the `venv-test` / `venv-otel` stamps are newer than `pyproject.toml`, so they install nothing. Targets that write files, install packages, call the network, or start the app are not used, for example `install`, `lock*`, `check-lock*`, `check-license-inventory`, `security-audit`, `check-package-data`, `test-slow`, `baseline-metrics`, `generate-*`, `refresh-ci-duration-evidence`, `lint-tests-prune`, and `run*`. `scripts/verify_ai_task_artifacts.py --update-baseline` is never run. Any scratch script lives outside the repository, only reads the repository, makes no network calls, and has its source included in the report appendix. |
| AC-12 | Failing-test triage follows `failing-tests-triage.md`. `make test` runs once in Step 4 through `td-log` on the unmodified tree, which is the task base commit and therefore the baseline run. Its exit code and failing node IDs are recorded. Each failing node ID may be re-run once with `make test PYTEST_ARGS="<node id>"` to tell flaky failures from reproducible ones; a flaky failure records its observed pass/fail rate. A failure is linked to an existing open Jira issue (JQL `text ~ "<node id>"`) only if that issue names the same node ID or file. Every other failure is recorded in `60-tech-debt.md` as `NON-BLOCKER — pre-existing` and filed in Phase D as a `Debt` issue (labels `tech-debt`, `failing-test`) with the full node IDs (one per line), the repro command as run, the base commit, a per-test failure excerpt (assertion or exception plus the last ~15 lines of output), the suspected cause in one line or `root cause not investigated`, and the task key `PYPOST-1619`; one issue per failure cluster, priority from impact. No failure is fixed, skipped, or marked `xfail`. A failing documentation or link test is also evidence for a finding. |
| AC-13 | Every finding uses the `FR-11` severity rubric and finding card. The deferred items `PYPOST-1613` `F-P2-006` and `PYPOST-1614` `F-P3-001` are resolved sub-item by sub-item. Actionable items that are not already ticketed are consolidated into follow-up `Debt` items, each finding owned by exactly one item, none duplicating a sibling key, a `PYPOST-690` follow-up, or an open Jira issue found by JQL on the document path. Each item is created as a Jira `Debt` issue under epic `PYPOST-1612` (Phase D), and its key is written back into `60-tech-debt.md` and linked from the report's finding rows (`FR-10`, `FR-12`). |
| AC-14 | Audit-only discipline holds. `pypost/`, `tests/`, `scripts/`, build and lock files, `.github/`, `ai-tasks-artifacts-baseline.json`, and every `ai-tasks/` folder other than `ai-tasks/PYPOST-1619/` stay unmodified for the whole task. `doc/` is edited only in Step 8, and only `doc/dev/documentation_audit.md` and the `doc/dev/README.md` Audits entry. Apart from files that were already untracked before the task started (for example `ai-tasks/sprint-2129/`), `git status` at each step shows changes only under `ai-tasks/PYPOST-1619/` (and the two Step 8 documents). `make lint` and `make verify-ai-tasks` exit `0` at the end of every step. |

## Workflow Notes for Later Steps

- **Step 2 (Architecture)** must define:
  - the claim extraction and verification method per claim type, and the sampling plan where a
    full check is not proportionate;
  - the priority set for full narrative reading (`FR-3`), with any additions justified;
  - the method for finding major changes in git history for `FR-6`, and the rule for "ADR
    required";
  - how the `PYPOST-690` P1–P3 ratings map onto the `FR-11` rubric;
  - exact definitions of the four delta states;
  - the scope of any scratch scripts and the `make` targets run in each phase.
- **Step 3 (Failing Repro):** prepared rationale: `Step 3: N/A — no behavioral change (audit/
  analysis only)`. The task changes no runtime behavior, and `AC-14` forbids edits to `tests/`.
  Each follow-up ticket runs its own Top-Down Step 3.
- **Step 7 (Technical Debt):** consolidated `Debt` items with acceptance criteria. The orchestrator
  creates the Jira issues in Phase D and writes the keys back into `60-tech-debt.md`.
- **Step 8 (Dev Docs):** refresh `doc/dev/documentation_audit.md` as the `PYPOST-1619` summary and
  Code Audit hub (adding the completed `PYPOST-1613`–`PYPOST-1618` and the current
  `PYPOST-1619`, and listing `PYPOST-1620` as pending with no report link), with `PYPOST-690`
  figures relabelled as the historical baseline, and update the `doc/dev/README.md` Audits entry to
  `(PYPOST-690 / PYPOST-1619)`.

## Q&A

There was no user available during Step 1. Each answer below is a documented default decision
that later steps may revisit only with recorded justification.

| Question | Answer |
| --- | --- |
| Is there a prior documentation audit? | Yes: `PYPOST-690` (2026-06-12), summarized in `doc/dev/documentation_audit.md`. It is the baseline for `FR-9`. A search of `ai-tasks/` for "documentation audit", "ADR", and `doc/adr` finds no later documentation-wide audit; the sibling audits only touched documents in their own topics. |
| Why re-audit documentation after `PYPOST-690`? | The documentation set roughly tripled, the ADR index has not changed since `2026-07-14` while five or more major changes landed, two sibling audits deferred drift to this story, and the `make` gates check `17`–`19` of `204` files. |
| Will `PYPOST-1619` fix documentation? | No. Only the audit summary and hub (`doc/dev/documentation_audit.md`) and the `doc/dev/README.md` Audits entry are refreshed in Step 8. All other fixes go into follow-up Jira issues (`AC-14`). |
| Does "ADR" mean full ADR files? | `doc/adr/README.md` is an index that links each decision to a guide and a Jira key. The audit judges coverage against that model and decides whether it is still adequate (`FR-6`). It does not write ADRs. |
| Which `make` targets may be used? | Only the `AC-11` allowlist: `test`, `lint`, `lint-docs`, `check-docs-links`, `typecheck`, `verify-ai-tasks`, `check-baseline-metrics`, `check-ci-duration-evidence`, `check-mcp-fixtures`, and `help`. `typecheck` and `check-baseline-metrics` give evidence for documented counts; `help` lists the real targets for `make` target claims. |
| Are `ai-tasks/` artifacts checked for accuracy? | No. They are historical records, like `ai-sprints/`, `ai-tasks/_audit/`, and `doc/dev/tech-debt/`. Task folders are checked for workflow conformance (`FR-8`) and as link targets from current documents. |
| How are overlaps with sibling audits handled? | Keys in the coordination table are cross-referenced only. A finding in the same document is new only if it describes a different defect. The two deferred items are resolved here because no sibling ticketed them. |
| Does Jira `Done` count as Resolved for a `PYPOST-690` follow-up? | No. Each score comes from the current repository state. A fix that landed and later decayed (for example a table of contents that fell behind again) is scored Partially resolved or Regressed. |
| What happens to failing tests? | They are triaged per `AC-12` and `failing-tests-triage.md`. Sibling audits linked failures to `PYPOST-1474`, `PYPOST-1552`, `PYPOST-1553`, `PYPOST-1554`, `PYPOST-1566`, `PYPOST-1567`, and `PYPOST-1636`; a failure is linked to one of them only if it names the same node ID or file and is still open. Nothing is fixed. |
| Who creates the follow-up Jira issues? | The orchestrator, in Phase D after Step 7, as consolidated `Debt` issues under epic `PYPOST-1612`. Keys are written back into `60-tech-debt.md`. |
| Why is Step 3 `N/A`? | The task changes no runtime behavior, and `AC-14` forbids edits to `tests/`. Each follow-up ticket writes its own failing repro where one applies. |
