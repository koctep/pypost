# Documentation and ADR Alignment Audit

This page summarizes the PyPost documentation and ADR alignment audits: the current
**PYPOST-1619** re-audit (2026-12-08, audit commit `4727e37c`) and the prior **PYPOST-690**
audit (2026-06-12), which is kept below as a historical baseline. It is also the
[Code Audit Hub](#code-audit-hub) for every `*_audit.md` summary in `doc/dev/`.

Every figure on this page that can change is stated **as of `4727e37c`** (the commit the
PYPOST-1619 audit read), unless it is labelled as a `PYPOST-690` baseline value. Re-check a
figure against the report before you quote it as current.

## Audit Reports

- **Current audit (PYPOST-1619):**
  [ai-tasks/PYPOST-1619/30-audit-report.md](../../ai-tasks/PYPOST-1619/30-audit-report.md)
  | **Evidence tables:**
  [ai-tasks/PYPOST-1619/31-audit-evidence.md](../../ai-tasks/PYPOST-1619/31-audit-evidence.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-1619/60-tech-debt.md](../../ai-tasks/PYPOST-1619/60-tech-debt.md)
- **Historical baseline (PYPOST-690):**
  [ai-tasks/PYPOST-690/30-audit-report.md](../../ai-tasks/PYPOST-690/30-audit-report.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-690/60-tech-debt.md](../../ai-tasks/PYPOST-690/60-tech-debt.md)

**Audit date:** 2026-12-08 | **Audit commit:** `4727e37c` | **Epic:** `PYPOST-1612` (Code Audit,
sprint 2129) | **Scope:** accuracy of the User Guide, operator and developer documents, freshness,
onboarding, ADR coverage, Markdown lint and links, `make verify-ai-tasks` artifact drift, and the
`PYPOST-690` follow-up delta

## Executive Summary (PYPOST-1619)

As of `4727e37c`, the User Guide is right on its primary paths, and the developer guides are wrong
in predictable places: wherever a subsystem changed after its guide was written. Install, run,
test, and MCP agent setup instructions are accurate. The metrics scrape path and port
(`/metrics`, `9080`) are accurate, but the metric catalog in `doc/prometheus_monitoring.md` is not
(owned by `PYPOST-1667`).

The developer side has three structural gaps (report § 1):

- **The ADR index stops at 2026-07-14.** Ten ADR-required decisions have no row, six existing rows
  need an update, and only one decision has its rationale written down. The format decision is
  **full ADR records** (see [ADR Coverage](#adr-coverage)).
- **Contributor guides drifted from the code.** Of the `31` priority guides read in full, `2` are
  Current, `8` show Minor drift, `19` are Drifted, and `2` are Misleading; `137` confirmed broken
  code references remain in `39` files (as of `4727e37c`).
- **The task-workflow path leaves the repository.** `doc/dev/setup.md` links the workflow
  definition into a git-ignored directory, more guides link into git-ignored directories, and two
  external prerequisites of the workflow (the Jira MCP server and the `td-log` wrapper) are not
  documented in the repository (`F-P1-002`).

The major user-visible gap is the Library Manager (File menu, Libraries button, Git-backed
collection libraries), which has no User Guide page (`F-P1-001`).

The audit recorded **105 findings (0 P0, 12 P1, 39 P2, 54 P3)**. No finding blocks the audit
story. `103` findings are owned by eleven new Debt issues (`TD-1`–`TD-11`, see
[Remediation Map](#remediation-map)); the remaining two (`F-P3-007`, `F-P3-034`) were about this
page and are fixed by this refresh.

### Results at a Glance

All values as of `4727e37c` (report § 1.1).

- **Inventory:** `204` tracked Markdown files; `1,315` tracked `ai-tasks/` folders.
- **User and operator claims:** `1,762` in `21` files: `1,621` Accurate, `110` Inaccurate
  (`6.2%`), `31` Unverifiable.
- **Developer narrative:** `31` priority guides (`12,525` lines): `2` Current, `8` Minor drift,
  `19` Drifted, `2` Misleading.
- **Freshness:** `283` count, as-of, and gate flags judged one by one; `74` of `196` documents had
  a major subsystem change after their last update.
- **Findings:** `0` P0, `12` P1, `39` P2, `54` P3 (`105` total); `4` candidates Covered by
  existing keys.
- **`PYPOST-690` delta:** `3` Resolved, `7` Partially resolved, `2` Regressed, `0` Not addressed;
  `D-003` Partially resolved.
- **ADR:** `10` rows (`4` Current, `6` Needs update); `10` missing ADR-required rows; format
  decision: full records.
- **Gate coverage:** `make lint` format-checks `17` and link-checks `19` of the `204` files.
- **Outside the gates:** `153` files with at least one lint violation (`4,305` long lines); `18`
  broken relative links, `6` broken anchors, and `418` `file://` links in `20` guides.
- **Artifact verifier:** `make verify-ai-tasks` exits `0` (`560` completed tasks) but does not
  recognize `574` closed roadmaps, `159` of which would report missing artifacts.
- **Test gate:** `make test` exits `2` (`492` passed, `14` failed, `7` skipped of `513` files);
  every failing file maps to an open key (report § 3.3).
- **Follow-up issues:** `11` Debt issues, `PYPOST-1694`–`PYPOST-1704`, `78` SP.

### Top Findings

| ID | Severity | Title |
| --- | --- | --- |
| `F-P1-001` | P1 | Library Manager and Git collection libraries have no User Guide page |
| `F-P1-002` | P1 | Task-workflow onboarding depends on git-ignored files and undocumented tools |
| `F-P1-003`–`F-P1-012` | P1 | Ten ADR-required decisions have no ADR row |
| `F-P2-003` | P2 | `websocket.md`: badge, filters, export, probe fields, buffer settings |
| `F-P2-001` | P2 | `settings.md` WebSocket table: keys that do not exist, wrong defaults |
| `F-P2-014` | P2 | `websocket_architecture.md`: modules, classes, metrics that never existed |
| `F-P2-035` | P2 | `architecture.md` calls the post-request script runner a sandbox |
| `F-P2-032` | P2 | `make verify-ai-tasks` does not recognize `574` closed roadmaps |

## Code Audit Hub

The Code Audit summaries in `doc/dev/`, their current reports, and the reports they replace.
The second round (`PYPOST-1613`–`PYPOST-1620`) runs under epic `PYPOST-1612`. Status as of
2026-12-09.

1. **Architecture and Package Boundary Audit:** [architecture_audit.md](architecture_audit.md)
   - Current: [PYPOST-1613 report](../../ai-tasks/PYPOST-1613/30-audit-report.md) (completed)
   - Baseline: [PYPOST-684 report](../../ai-tasks/PYPOST-684/30-audit-report.md)
1. **Security and Secrets Handling Audit:** [security_audit.md](security_audit.md)
   - Current: [PYPOST-1614 report](../../ai-tasks/PYPOST-1614/30-audit-report.md) (completed)
   - Baseline: [PYPOST-685 report](../../ai-tasks/PYPOST-685/30-audit-report.md)
1. **Test Coverage and Quality Audit:** [test_audit.md](test_audit.md)
   - Current: [PYPOST-1615 report](../../ai-tasks/PYPOST-1615/30-audit-report.md) (completed)
   - Baseline: [PYPOST-686 report](../../ai-tasks/PYPOST-686/30-audit-report.md)
1. **Code Quality and Maintainability Audit:** [maintainability_audit.md](maintainability_audit.md)
   - Current: [PYPOST-1616 report](../../ai-tasks/PYPOST-1616/30-audit-report.md) (completed)
   - Baseline: [PYPOST-687 report](../../ai-tasks/PYPOST-687/30-audit-report.md)
1. **Observability and Logging Audit:** [observability_audit.md](observability_audit.md)
   - Current: [PYPOST-1617 report](../../ai-tasks/PYPOST-1617/30-audit-report.md) (completed)
   - Baseline: [PYPOST-688 report](../../ai-tasks/PYPOST-688/30-audit-report.md)
1. **Performance and Scalability Audit:** [performance_audit.md](performance_audit.md)
   - Current: [PYPOST-1618 report](../../ai-tasks/PYPOST-1618/30-audit-report.md) (completed)
   - Baseline: [PYPOST-689 report](../../ai-tasks/PYPOST-689/30-audit-report.md)
1. **Documentation and ADR Alignment Audit:** this page
   - Current: [PYPOST-1619 report](../../ai-tasks/PYPOST-1619/30-audit-report.md) (this audit)
   - Baseline: [PYPOST-690 report](../../ai-tasks/PYPOST-690/30-audit-report.md)
1. **Dependencies and Supply Chain Audit:** [dependencies_audit.md](dependencies_audit.md)
   - Current: [PYPOST-1620 report](../../ai-tasks/PYPOST-1620/30-audit-report.md) (completed)
   - Baseline: [PYPOST-691 report](../../ai-tasks/PYPOST-691/30-audit-report.md)
1. **SOLID and Maintainability Audit (legacy):** [solid_audit.md](solid_audit.md)
   - Report: [PYPOST-40 report](../../ai-tasks/PYPOST-40/30-audit-report.md)

Each audit's follow-up issues are listed in the `60-tech-debt.md` next to its report. Whether
audit summaries link Jira issues inline or only link `60-tech-debt.md` is an open convention
question (`F-P3-010`, owned by `TD-9`).

## ADR Coverage

The ADR index is [doc/adr/README.md](../adr/README.md) (report § 9). As of `4727e37c` it has `10`
rows (`ADR-001`–`ADR-010`) and has not changed since 2026-07-14:

- **Current (`4`):** `ADR-001`, `ADR-003`, `ADR-008`, `ADR-009`.
- **Needs update (`6`):** `ADR-002` (daemon composition root), `ADR-004` (multi-server registry
  and process execution mode), `ADR-005` (OpenTelemetry tracker), `ADR-007` (upstream MCP proxy
  on the inbound endpoint), and `ADR-006`, `ADR-010` (linked guides drifted).

Missing ADR-required decisions (`10`):

| Decision | Finding | Owner |
| --- | --- | --- |
| Headless daemon and dual runtime distribution | `F-P1-003` | `TD-1` |
| Agent UI sidecar, in-process lifecycle, attach IPC | `F-P1-004` | `TD-1` |
| Git collection libraries (`git` subprocess, manifest, overlay secrets) | `F-P1-005` | `TD-2` |
| WebSocket client, session engine, stream, MCP probe | `F-P1-006` | `TD-2` |
| Process-isolated MCP workers and supervisor | `F-P1-007` | `TD-1` |
| Standalone MCP execution without a workspace environment | `F-P1-008` | `TD-1` |
| Cancellation tokens, adaptive joins, zombie thread registry | `F-P1-009` | `TD-1` |
| OpenTelemetry metrics backend (optional extra) | `F-P1-010` | `TD-2` |
| `core/qt` Qt-integration layer and layer rules | `F-P1-011` | `TD-1` |
| Environment encryption at rest, key-source chain, envelope v2 | `F-P1-012` | `TD-2` |

**Format decision (report § 9.4):** the index-only format fails the rationale check for `18` of
`20` entries (only process isolation records context, alternatives, and consequences), the index
has no lifecycle columns, and `6` of `10` linked guides are Drifted. Each decision therefore gets
a full Markdown record under `doc/adr/` (context, alternatives, decision, consequences, status,
date, supersession), and the index becomes a table of those records. This is remediation work
(`TD-1`, `TD-2`); this audit wrote no ADR.

## Documentation Gates

As of `4727e37c` (report § 10.4), only part of the documentation is gated:

| Area | Format check | Link check |
| --- | --- | --- |
| `doc/user/`, `doc/README.md` | Yes | Yes |
| `README.md`, `examples/README.md` | No | Yes |
| `doc/dev/`, `doc/dev/tech-debt/`, `doc/adr/` | No | No |
| `doc/mcp_integration.md`, `doc/prometheus_monitoring.md`, `AGENTS.md` | No | No |

`make lint` and `make lint-docs` run both checks; `make check-docs-links` runs only the link check.
A clean `make lint` therefore says nothing about `doc/dev/` or `doc/adr/`, including this page.
Every broken link and anchor the audit found is in an ungated file (`F-P2-031`). Extending both
gates to the whole inventory is `TD-6`.

## Known Documentation Drift

Until the owning issue lands, treat the code as authoritative over these documents (as of
`4727e37c`; report §§ 6, 7, 9):

- [architecture.md](architecture.md) counts `141` Python modules (there are `333`) and calls the
  post-request script runner a sandbox (`TD-8`, `TD-10`).
- [presenter_architecture.md](presenter_architecture.md) documents a `HistoryPresenter` that never
  existed (`TD-8`).
- [websocket_architecture.md](websocket_architecture.md) describes modules, classes, and metrics
  that never existed; use [websocket_session_engine.md](websocket_session_engine.md) (`TD-8`).
- [testability.md](testability.md) omits `MainWindow(mcp_registry=...)` (`TD-8`).
- [mcp_proxy.md](mcp_proxy.md), [mcp_trust_model.md](mcp_trust_model.md),
  [git_library_service.md](git_library_service.md),
  [library_manifest_and_overlay.md](library_manifest_and_overlay.md), and
  [sensitive_data_masking_policy.md](sensitive_data_masking_policy.md) promise security controls
  the code does not provide (`TD-10`).
- [ai_task_artifacts_verification.md](ai_task_artifacts_verification.md) and
  [setup.md](setup.md) say CI runs the artifact check; CI does not run it (`TD-11`).
- In the User Guide, `settings.md` (WebSocket and encryption parts) and `websocket.md` hold most of
  the Inaccurate user claims (`TD-4`).

## Remediation Map

All items below are open. Each of the `105` findings has exactly one owner: one of the eleven
Debt issues, or this Step 8 refresh. Priorities follow the highest owned severity (P1 High, P2
Medium, P3 Low). Full scope and acceptance criteria are in
[ai-tasks/PYPOST-1619/60-tech-debt.md](../../ai-tasks/PYPOST-1619/60-tech-debt.md).

### Debt Issues

| Debt | Jira | Priority | SP | Findings |
| --- | --- | --- | ---: | ---: |
| `TD-1` | [PYPOST-1694](https://pypost.atlassian.net/browse/PYPOST-1694) | High | 8 | 9 |
| `TD-2` | [PYPOST-1695](https://pypost.atlassian.net/browse/PYPOST-1695) | High | 5 | 5 |
| `TD-3` | [PYPOST-1696](https://pypost.atlassian.net/browse/PYPOST-1696) | High | 5 | 6 |
| `TD-4` | [PYPOST-1697](https://pypost.atlassian.net/browse/PYPOST-1697) | Medium | 8 | 13 |
| `TD-5` | [PYPOST-1698](https://pypost.atlassian.net/browse/PYPOST-1698) | High | 5 | 2 |
| `TD-6` | [PYPOST-1699](https://pypost.atlassian.net/browse/PYPOST-1699) | Medium | 8 | 6 |
| `TD-7` | [PYPOST-1700](https://pypost.atlassian.net/browse/PYPOST-1700) | Low | 5 | 18 |
| `TD-8` | [PYPOST-1701](https://pypost.atlassian.net/browse/PYPOST-1701) | Medium | 8 | 6 |
| `TD-9` | [PYPOST-1702](https://pypost.atlassian.net/browse/PYPOST-1702) | Medium | 13 | 21 |
| `TD-10` | [PYPOST-1703](https://pypost.atlassian.net/browse/PYPOST-1703) | Medium | 5 | 9 |
| `TD-11` | [PYPOST-1704](https://pypost.atlassian.net/browse/PYPOST-1704) | Medium | 8 | 8 |
| **Total** | `11` issues (`4` High, `6` Medium, `1` Low) | | **78** | **103** |

`TD-9` (`PYPOST-1702`, `13` SP) is a split candidate: the reference check with its baseline plus
`F-P2-015`–`F-P2-017` (about `8` SP), then the narrative drift, `solid_audit.md`, and the
audit-summary link convention (about `5` SP).

### Scope and Owned Findings

- `TD-1`, ADR full records, part 1 (template, index, runtime and concurrency decisions):
  `F-P1-003`, `F-P1-004`, `F-P1-007`, `F-P1-008`, `F-P1-009`, `F-P1-011`, `F-P2-022`,
  `F-P2-023`, `F-P3-005`.
- `TD-2`, ADR full records, part 2 (subsystems and backends): `F-P1-005`, `F-P1-006`,
  `F-P1-010`, `F-P1-012`, `F-P2-025`.
- `TD-3`, User Guide completeness (libraries, daemon, index): `F-P1-001`, `F-P2-008`,
  `F-P2-009`, `F-P2-038`, `F-P3-009`, `F-P3-049`.
- `TD-4`, User Guide accuracy (settings, WebSocket, MCP tools, MCP Client, interface, hotkeys,
  templating, environments, examples): `F-P2-001`–`F-P2-007`, `F-P2-039`, `F-P2-040`,
  `F-P3-001`, `F-P3-002`, `F-P3-054`, `F-P3-055`.
- `TD-5`, self-contained contributor workflow: `F-P1-002`, `F-P2-026`.
- `TD-6`, Markdown gates over the whole inventory and link fixes: `F-P2-027`–`F-P2-031`,
  `F-P3-006`.
- `TD-7`, Markdown hygiene in the ungated documents: `F-P3-013`–`F-P3-030`.
- `TD-8`, onboarding architecture guides refresh: `F-P2-010`–`F-P2-014`, `F-P3-031`.
- `TD-9`, stale references, narrative drift, and audit-summary conventions in `doc/dev/`:
  `F-P2-015`–`F-P2-017`, `F-P3-004`, `F-P3-008`, `F-P3-010`, `F-P3-037`–`F-P3-045`,
  `F-P3-047`, `F-P3-048`, `F-P3-050`–`F-P3-053`.
- `TD-10`, security-control assurances and the MCP proxy reference in `doc/dev/`:
  `F-P2-018`–`F-P2-021`, `F-P2-035`–`F-P2-037`, `F-P3-035`, `F-P3-036`.
- `TD-11`, artifact verifier and convention documents: `F-P2-032`–`F-P2-034`, `F-P3-011`,
  `F-P3-012`, `F-P3-032`, `F-P3-033`, `F-P3-046`.
- **Step 8 refresh of this page:** `F-P3-007` (the hub did not list the second-round reports)
  and `F-P3-034` (the `PYPOST-690` figures were stated in the present tense). Both are resolved
  by this version: the hub lists `PYPOST-1613`–`PYPOST-1619` with `PYPOST-1620` pending, and the
  `PYPOST-690` figures appear only in the [historical baseline](#historical-baseline-pypost-690).
  `PYPOST-1620` has since been completed (2026-12-09), and the hub links its report.

**Suggested order:** start `TD-5`, `TD-3`, and `TD-1` together (independent High items on the
onboarding path). `TD-2` follows `TD-1`. `TD-6` follows `TD-5` and produces the baseline that
`TD-7` reduces. `TD-9` builds the reference check that `TD-8` reuses. `TD-4`, `TD-10`, and
`TD-11` are independent.

### Cross-referenced Existing Issues

These own part of a finding or a Covered candidate, so they were not re-ticketed (report § 13):

- **Covered (no finding raised):** `PYPOST-1554` (SOLID audit snapshot, the `R-P3-004`
  residual), `PYPOST-1667` (`31` metric-catalog claims in `doc/prometheus_monitoring.md`),
  `PYPOST-1657` (`static_type_checking.md` error count), `PYPOST-1668` (`logging.md` event
  catalog).
- **Partly covered, code only:** `PYPOST-1627`, `PYPOST-1628`, `PYPOST-1629`, `PYPOST-1631`,
  `PYPOST-1632`. The documentation part stays with `TD-10`, which re-checks each guide as these
  land.
- **Deferred by sibling audits and resolved here:** `PYPOST-1613` `F-P2-006` (ADR rows and three
  onboarding guides, now `F-P1-003`–`F-P1-007` and `F-P2-011`–`F-P2-013`) and `PYPOST-1614`
  `F-P3-001` (security drift in four guides, now `F-P2-018`–`F-P2-021`).
- **Pre-existing failing tests:** mapped to `PYPOST-1474`, `PYPOST-1567`, `PYPOST-1554`,
  `PYPOST-1636`, `PYPOST-1566`, `PYPOST-1553`, `PYPOST-1552`, and `PYPOST-1639`; the flaky
  import-profile budget tests to `PYPOST-1338` and `PYPOST-1318` (report § 3.3).

## How to Re-run the Audit

The method is written down in
[ai-tasks/PYPOST-1619/20-architecture.md](../../ai-tasks/PYPOST-1619/20-architecture.md)
(phases 0–11, methods `M-1`–`M-25`, the severity and delta rubrics, the ADR-required rule) and
in report § 2. Run every repository command through `make`:

```bash
# Gates and evidence used by the audit (the allowlist in 10-requirements.md AC-11)
make help                     # real target list, for checking documented make targets
make lint                     # test lint, flake8, Markdown format and link checks (gated only)
make lint-docs                # Markdown format and link checks (gated files only)
make check-docs-links         # relative links: doc/user/, README files, examples/README.md
make verify-ai-tasks          # ai-tasks artifact baseline
make typecheck                # mypy baseline count, for documented error counts
make check-baseline-metrics   # SOLID audit module inventory caps
make check-mcp-fixtures       # committed MCP test fixtures
make check-ci-duration-evidence
make test                     # fast suite; triage failures as in report section 3.3
```

The checks the gates do not cover (claim extraction, code-reference resolution, lint and links
over all `204` files, roadmap shapes) were done by read-only audit scanners `S-1`–`S-8`. They are
not repository tooling: their sources are kept verbatim in report § 16 (Appendix G) and in
[31-audit-evidence.md](../../ai-tasks/PYPOST-1619/31-audit-evidence.md) for reproducibility. The
repository versions are follow-up work: `TD-6` extends the format and link gates to the whole
inventory, and `TD-9` builds the code-reference check. After a re-run, score each open item with
the four-state delta rubric (Resolved, Partially resolved, Regressed, Not addressed) from the
current code, not from Jira status, and refresh this page.

## Historical Baseline (PYPOST-690)

**This section is a point-in-time record.** The figures below are the `PYPOST-690` values of
2026-06-12. They do not describe the current repository; the right-hand column gives the
PYPOST-1619 value as of `4727e37c` (report § 12.1).

In June 2026, `PYPOST-690` reported strong capability documentation and named three problems: an
incomplete `doc/dev/README.md` table of contents (P1), no ADR index (P1), and fragmented audit
cross-links (P2). It judged `architecture.md`, `request_execution.md`, `mcp_integration.md`, and
`template_service.md` aligned with the code of that time, `solid_audit.md` partially stale, and the
`testability.md` composition table incomplete (`D-003`). It raised twelve follow-ups (`2` P1, `6`
P2, `4` P3), tracked as `PYPOST-765`–`PYPOST-776`. It counted 141 modules (68 core, 61 ui, 6 models)
and 7 Code Audit tasks with the full 8-file set (684–689, partial 40).

| Metric | PYPOST-690 (2026-06-12) | PYPOST-1619 (as of `4727e37c`) |
| --- | ---: | ---: |
| `doc/dev/` Markdown files, excluding `README.md` and `tech-debt/` | 60 | 168 |
| `doc/dev/` guides missing from the table of contents | 30 of 60 | 21 of 168 |
| `doc/dev/tech-debt/` pages | 8 | 8 |
| `doc/adr/` files | 0 | 1 |
| User documentation files | 3 | 19 |
| Total documentation inventory | not measured | 204 |
| Python modules in `pypost/` | 141 | 333 |
| `ai-tasks/` folders | 595 | 1,315 tracked |
| Folders with `00-roadmap.md` | 590 | 1,305 |
| Folders with `60-tech-debt.md` | 519 | 1,221 |
| Folders with at most `2` Markdown files | 95 | 114 |

The `PYPOST-690` count of `60` was the `55` guides at commit `8cb04bd1` plus the tech-debt
summaries, which it listed separately. Since 2026-07-14, `113` guides and `185` modules were added
(as of `4727e37c`). Surfaces that `PYPOST-690` did not cover include the User Guide (`16` files),
`examples/README.md`, `AGENTS.md`, the two Markdown gates, `make verify-ai-tasks` and its
baseline, the ADR index itself, and the `418` `file://` links (report § 12.3).

### PYPOST-690 Follow-up Scorecard

States were decided from the code as of `4727e37c`, not from Jira status; all twelve keys are Done
in Jira (report § 12.2).

| Item | Jira | Topic | State | Residual owner |
| --- | --- | --- | --- | --- |
| `R-P1-001` | `PYPOST-765` | Dev README table of contents | Partially resolved | `TD-8` |
| `R-P1-002` | `PYPOST-766` | ADR index | Partially resolved | `TD-1`, `TD-2` |
| `R-P2-001` | `PYPOST-767` | Code Audit hub | Partially resolved | This refresh, `TD-9` |
| `R-P2-002` | `PYPOST-768` | `solid_audit.md` narrative | Partially resolved | `TD-9` |
| `R-P2-003` | `PYPOST-769` | Audit follow-up table pattern | Regressed | `TD-9` |
| `R-P2-004` | `PYPOST-770` | Root README link | Resolved | — |
| `R-P2-005` | `PYPOST-771` | Tech debt in the table of contents | Resolved | — |
| `R-P2-006` | `PYPOST-772` | Artifact expectations | Partially resolved | `TD-5`, `TD-11` |
| `R-P3-001` | `PYPOST-773` | Prometheus in the table of contents | Resolved | — |
| `R-P3-002` | `PYPOST-774` | MCP guide cross-links | Partially resolved | `TD-3` |
| `R-P3-003` | `PYPOST-775` | `test_audit.md` sibling links | Partially resolved | `TD-9` |
| `R-P3-004` | `PYPOST-776` | SOLID baseline snapshot | Regressed | Covered by `PYPOST-1554` |
| `D-003` | — | `testability.md` composition table | Partially resolved | `TD-8` |

Tally: `3` Resolved, `7` Partially resolved, `2` Regressed, `0` Not addressed.

Residual findings per item: `R-P1-001` → `F-P2-010`; `R-P1-002` → `F-P1-003`–`F-P1-012`,
`F-P3-005`; `R-P2-001` → `F-P3-007` (resolved by this refresh), `F-P3-008`; `R-P2-002` →
`F-P3-004`; `R-P2-003` → `F-P3-010`; `R-P2-006` → `F-P1-002`, `F-P2-034`, `F-P3-011`;
`R-P3-002` → `F-P3-009`; `R-P3-003` → `F-P3-008`; `D-003` → `F-P2-013`.

## Related Audits

Sibling Code Audit summaries (this page is the hub, see [Code Audit Hub](#code-audit-hub)).

- [Architecture and Package Boundary Audit (PYPOST-684 / PYPOST-1613)](architecture_audit.md)
- [Security and Secrets Handling Audit (PYPOST-685 / PYPOST-1614)](security_audit.md)
- [Test Coverage and Quality Audit (PYPOST-686 / PYPOST-1615)](test_audit.md)
- [Code Quality and Maintainability Audit (PYPOST-687 / PYPOST-1616)](maintainability_audit.md)
- [Observability and Logging Audit (PYPOST-688 / PYPOST-1617)](observability_audit.md)
- [Performance and Scalability Audit (PYPOST-689 / PYPOST-1618)](performance_audit.md)
- [Dependencies and Supply Chain Audit (PYPOST-691)](dependencies_audit.md)
