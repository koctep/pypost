# PYPOST-1619: Observability Implementation

**Task type:** audit only. This task is the documentation and ADR alignment audit. No files under
`pypost/`, `tests/`, `scripts/`, `doc/`, build files, or `.github/` were edited (`AC-14`,
[10-requirements.md](10-requirements.md)). The structure follows the accepted audit-only
precedent [PYPOST-1618/50-observability.md](../PYPOST-1618/50-observability.md).

## Logging Implementation

### Added Logs

None (`N/A`). `AC-14` forbids edits outside `ai-tasks/PYPOST-1619/` until Step 8, and Step 8 edits
only `doc/dev/documentation_audit.md` and `doc/dev/README.md`. No runtime logging was added or
changed. The step skill (`td-50-observability`) asks for "necessary logging added for key
operations". This task adds no operations and changes no execution path, so there is nothing new
to instrument. The deliverables are [30-audit-report.md](30-audit-report.md) and
[31-audit-evidence.md](31-audit-evidence.md).

For a documentation audit, the observability question is how maintainers find out that a
document has drifted from the code. This file records four things for Step 7 (`60-tech-debt.md`):

- the signals that detect documentation drift today (gates, tests, the artifact verifier) and
  their blind spots;
- the state of the documents that describe runtime observability (metrics, logging, the
  OpenTelemetry backend), with the key or candidate that owns each defect;
- for each of the `105` findings, grouped by owner, the signal that exists today, the signal its
  remediation should add, and an acceptance hook;
- where a signal is already owned by a sibling key (`PYPOST-1667`, `PYPOST-1668`, `PYPOST-1657`,
  `PYPOST-1635`, `PYPOST-1554`), the key, so the signal is referenced rather than proposed again.

### Log Structure

`N/A`: no new runtime logging. The runtime conventions are in
[doc/dev/logging.md](../../doc/dev/logging.md). Its inventory line (`logging.md:65`, "~330
`logger.*` calls across 47 modules"; now `1,383` in `175`, report § 13.2) is Covered by
`PYPOST-1668`.

The documentation gates have their own "log": one summary line per script, with no per-area
counts. `make lint` prints `Markdown lint OK (17 files checked).` and
`Relative link check OK (19 files checked).` (`scripts/lint_user_docs.py:99`,
`scripts/check_user_docs_links.py:125`), and `make verify-ai-tasks` prints
`ai-tasks artifacts baseline OK (560 completed tasks; 2 grandfathered legacy gaps)`
(`scripts/verify_ai_task_artifacts.py:209`–`213`). None of these lines says what was not checked.

## Metrics Implementation

### Performance Metrics

`N/A`: no new production performance metrics (`AC-14`).

### Business Metrics

`N/A`: no new production business metrics (`AC-14`).

### System Health Metrics

`N/A`: no new production system health metrics (`AC-14`).

## Monitoring Integration

Production telemetry, dashboards, alerting rules, and log aggregation are **`N/A`** for this
audit-only task.

- [ ] Prometheus metrics (`N/A`: audit-only scope, `AC-14`)
- [ ] Grafana dashboards (`N/A`: audit-only scope, `AC-14`)
- [ ] Alerting rules (`N/A`: audit-only scope, `AC-14`)
- [ ] Log aggregation (`N/A`: audit-only scope, `AC-14`)

### Verified Documentation-Drift Signals Today

**Sources.** Findings, counts, and delta states come from
[30-audit-report.md](30-audit-report.md). Every file, target, script, and test name below was
confirmed with a read-only `grep` or `ls` at `4727e37c` during Step 6. Paths are relative to the
repository root.

1. **Markdown gates (`make lint`, `make lint-docs`, `make check-docs-links`).**
   - Scope: `scripts/lint_user_docs.py:19`–`22` checks `doc/user/*.md` and `doc/README.md`
     (`17` files); `scripts/check_user_docs_links.py:17`–`24` adds `README.md` and
     `examples/README.md` (`19` files). That is `17` and `19` of the `204` inventory files
     (report § 4, § 10.4). Targets: `Makefile:227`–`232` and `:240`–`243`.
   - Both scripts glob `doc/user/*.md`, so a new User Guide page is gated automatically. Nothing
     checks that it is linked from `doc/user/README.md` (`builtin-mcp.md` passes both gates and is
     missing from the index, `F-P2-009`).
   - CI runs the two scripts directly in its lint step (`.github/workflows/test.yml:132`–`136`),
     on the same `19` files.
2. **Gate mirror tests in `make test`.** `tests/test_doc_user_markdown_lint.py:14` and
   `tests/test_doc_user_relative_links.py:14`–`18` run the same checkers on the same files. They
   add no coverage outside the User Guide.
3. **Documentation contract tests.** `20` test modules open paths under `doc/`, and `15` of them
   also name `doc/dev` (`grep -rlE "['\"]doc/|['\"]doc['\"]" tests --include=*.py`). They check
   that a page exists, is indexed, and contains keywords. They do not compare claims with code:
   `tests/test_websocket_docs.py` passes while `doc/user/websocket.md` has `35` Inaccurate claims
   (`F-P2-003`) and `doc/dev/websocket_architecture.md` describes modules and metrics that never
   existed (`F-P2-014`).
   - `tests/test_websocket_docs.py:91`–`92` assert that `websocket.md` contains `NDJSON` and
     `CSV`. These are the export formats that `F-P2-003` grades Inaccurate (the export menu
     offers JSON and plain-text transcripts only). The test pins the drifted text, so the
     `TD-4` correction must update it in the same change (see Notes).
4. **Snapshot drift tests that fire today.**
   `tests/test_solid_audit_baseline.py:34` (`test_markdown_snapshot_matches_current_metrics`,
   snapshot `ai-tasks/PYPOST-376/baseline-metrics.md`), and the two `PYPOST-1077` and
   `PYPOST-1287` artifact tests (report § 3.3) detect drift between recorded audit numbers and
   the code. They fail now and are owned by `PYPOST-1554`. Because `make test` already exits `2`
   with `14` failing files, a new drift failure is not distinguishable from the known ones.
5. **AI-task artifact verifier (`make verify-ai-tasks`).** It reports the completed count and
   the grandfathered gaps only. The `574` closed roadmaps it does not recognize (`159` would
   report missing files) and the audit-file rule fixed to `PYPOST-684`–`689`
   (`CODE_AUDIT_TASKS`, `scripts/verify_ai_task_artifacts.py:40`) produce no output
   (`F-P2-032`, `F-P2-033`). It runs in `make check` (`Makefile:251`), not in CI (`F-P2-034`).
6. **Other baseline gates with a documentation side.** `make typecheck` prints the mypy baseline
   (`175` known errors), which `static_type_checking.md` states as `180` (Covered by
   `PYPOST-1657`). `make check-baseline-metrics` (`Makefile:278`) checks module caps, not
   document text; it exits `0` while the `PYPOST-1554` snapshot test fails.

### Blind Spots

- **`185` of `204` files have no format, link, or anchor signal:** `doc/dev/` (`169`),
  `doc/dev/tech-debt/` (`8`), `doc/adr/` (`1`), the two operator documents, `AGENTS.md`, and `4`
  other files (report § 10.4, `F-P2-031`). Every broken link and anchor in the
  report, and every lint violation except those in `README.md` (link-gated but not
  format-gated: `F-P3-029`, `F-P3-030`), sits in this set.
- **Scope extension alone would still miss three defect classes.** These are properties of
  `scripts/check_user_docs_links.py` that `TD-6` and `TD-5` must address in their rules:
  - `file:` is in `_EXTERNAL_SCHEMES` (`:27`), so the `418` `file://` links (`F-P2-030`) would be
    skipped as external;
  - targets are resolved with `dest_path.exists()` (`:81`) against the working tree, not
    against `git ls-files`. A link into git-ignored `.cursor/` or `.claude/` (`F-P1-002`,
    `F-P2-026`) passes on any checkout that has the file. Both directories exist in this
    checkout; the `14` targets do not;
  - `slugify` (`:30`) disagrees with GitHub on `27` anchors (`F-P3-006`), which a wider scope
    would report as broken unless headings or the slug rule are normalized first.
- **No signal for content classes that need a rule, not a link check:** User Guide index
  coverage (`F-P2-009`), `doc/dev/README.md` TOC coverage (`21` gaps, `F-P2-010`), stale code
  references in `doc/dev/` (`137` confirmed after the Step 7 correction, found only by the audit
  scanner `S-3`), the
  ADR index (`10` missing rows, last change `2026-07-14`), and as-of counts (`283` `S-4` flags;
  `74` documents with a major subsystem change after their last update).
- **CI parity.** CI runs neither `lint-tests` nor `typecheck` (owned by `PYPOST-1635`) nor
  `verify-ai-tasks` (not in `PYPOST-1635`; `F-P2-034`, candidate `TD-11`).

### Documentation of Runtime Observability

| Document | Defect (report) | Owner | Step 6 note |
| --- | --- | --- | --- |
| `doc/prometheus_monitoring.md` | `376` claims, `32` Inaccurate (§ 5.2): `31` metric-catalog drift (default host, instrument counts, label values, disconnect reason `error`, OpenTelemetry statement, completeness) | Covered by `PYPOST-1667` (open, Step 7) | `PYPOST-1667` adds the drift `make` check and its own CI step; not re-proposed here |
| `doc/prometheus_monitoring.md:182` | Broken anchor `mcp_integration.md#connect-agent` (`F-P2-029`, P2) | `TD-6`; coordination with `PYPOST-1667` | Caught by the `TD-6` link check once the operator area is in scope |
| `doc/prometheus_monitoring.md` | `36` long lines (`F-P3-024`), trailing whitespace at `:132` (`F-P3-025`) | `TD-7` | Baseline from `TD-6`; the `PYPOST-1667` regeneration may rewrite the same lines |
| `doc/dev/README.md:54` | Links the Prometheus guide (`R-P3-001`, `PYPOST-773`, Resolved) | — | Kept reachable; a TOC check (`TD-8`) would guard it |
| `doc/dev/logging.md:65` | Event inventory "~330 calls in 47 modules" vs `1,383` in `175` | Covered by `PYPOST-1668` (open, Step 7) | Catalog drift check, if added, is in `PYPOST-1668` scope |
| `doc/adr/README.md:16` | `ADR-005` names the Prometheus facade only; no row for the OpenTelemetry backend (`F-P1-010`, P1) | `TD-2` | `TD-2` records the decision; `PYPOST-1667` makes it (wire or retire) |
| `doc/dev/websocket_architecture.md:86`, `:112`–`117` | `7` `pypost_websocket_*` metric names that never existed (`R-8`, `F-P2-014`) | `TD-8` | `tests/test_websocket_docs.py` only asserts that the page mentions "metrics" |
| `doc/dev/websocket_stream_inspector.md:242` | Graded as a missing metric (`F-P2-017`, `E-3.2`); Step 6 re-check: `pypost_ws_stream_match_count` is the Qt `objectName` `WS_STREAM_MATCH_COUNT` (`pypost/ui/widget_ids.py:86`), an `R-10` token, so likely a false positive | — (withdrawn from `F-P2-017`) | Flagged for Step 7: confirm, then correct `F-P2-017`, `E-3.2`, `R-8` `8`→`7`, `138`→`137`. Step 7: confirmed false positive; removed from `F-P2-017` and `E-3.2`, `R-8` now `7`, confirmed references `137` |
| `doc/dev/testing.md:2673` and `12` other references | Modules moved into `pypost/core/qt/`, including `pypost/core/qt/metrics.py`; the link targets the missing `pypost/core/metrics.py` (`F-P2-015`) | `TD-9` | — |
| `doc/dev/mcp_integration.md` | Stale names and anchors, including "`qt/metrics.py` implements `track_*`" (`F-P3-051`) | `TD-9` | — |

The metric-name drift has one natural signal: compare metric names in documents with the names
registered in `pypost/core/metrics_registry.py`. For `doc/prometheus_monitoring.md` that check is
`PYPOST-1667`. Extending the same name list to the `7` `R-8` references in
`doc/dev/websocket_architecture.md` is a coordination point for Step 7 (reuse, not a second check).

### Conventions for the Suggested Signals

These conventions keep the per-row text short. All names are indicative; Step 7 tickets fix them.

- **Make-only.** Each check is a `make` target, as [AGENTS.md](../../AGENTS.md) requires, and CI
  calls that target in a dedicated step (the rule `PYPOST-1667` already states for its drift
  check).
- **Inventory from git.** Checks enumerate tracked files (`git ls-files '*.md'`), not a glob, so
  the "N files checked" count equals the inventory (`204` today) and new areas are included.
- **Baseline first.** Legacy violations go into a committed baseline, as
  `scripts/check_test_lint_baseline.py` and `ai-tasks-artifacts-baseline.json` already do; the
  check fails only on new violations and reports fixed ones.
- **Output that shows coverage.** Keep the existing `<check> OK (N files checked)` line and add
  per-area counts and the count of skipped or unrecognized items (for example, roadmap shapes the
  verifier does not recognize). Failures print `path:line: message`.
- **No network.** External links stay unfetched, as in the audit (§ 10.3).

## Validation Results

- [x] Confirmed the audit-only posture (`AC-14`). The only Step 6 edits are
  `ai-tasks/PYPOST-1619/50-observability.md` and the STEP 6 entry in
  [00-roadmap.md](00-roadmap.md). `ai-tasks/sprint-2129/` was not touched
- [x] Indexed all `105` findings (`0` P0, `12` P1, `39` P2, `54` P3) by owner, exactly as § 14.1,
  § 14.4, and the § 15 ownership ledger record them
- [x] Confirmed every file, `make` target, script, and test name cited here with a read-only
  `grep` or `ls`
- [x] Checked each suggested signal against the scopes of `PYPOST-1667`, `PYPOST-1668`,
  `PYPOST-1657`, `PYPOST-1635`, and `PYPOST-1554` and replaced owned signals with the key
- [x] Ran the quality gates after the Step 6 edits, wrapped with
  `td-log run test --task PYPOST-1619`:
  - `make lint`: exit `0`
  - `make verify-ai-tasks`: exit `0`
- [ ] Logs are correctly formatted (`N/A`: no new logs)
- [ ] Metrics are collected correctly (`N/A`: no new metrics)
- [ ] Logging works in error scenarios (`N/A`: no new logging)
- [ ] Large data structures are not logged (`N/A`: no new logging)
- [ ] Production logging or metrics instrumentation added (`N/A`: audit-only scope, `AC-14`)

## Documentation Findings: Signals Today and Signals to Add

The table has one row per owner in § 15, covering all `105` findings once. The finding cards in
§ 14 hold the authoritative evidence. "Acceptance hook" is the check that shows the drift is gone
and stays gone. Where the § 15 acceptance criteria already define it, the hook repeats them. Step
6 adds no findings and changes no severity.

| Findings | Sev | Owner | Signal today (verified) | Signal the remediation should add | Acceptance hook |
| --- | --- | --- | --- | --- | --- |
| `F-P1-001`, `F-P2-008`, `F-P2-009`, `F-P2-038`, `F-P3-009`, `F-P3-049` | `1` P1, `3` P2, `2` P3 | `TD-3` | Gates format- and link-check every `doc/user/*.md`; no index-coverage check (`builtin-mcp.md` passes while unindexed); no check that a documented shortcut is bound | User Guide index check in the `lint-docs` scope: every `doc/user/*.md` is linked from `doc/user/README.md` | `TD-3` AC: `libraries.md` and a daemon page exist and are indexed; `make lint-docs` passes; the index check fails if a page is removed from the index |
| `F-P1-002`, `F-P2-026` | `1` P1, `1` P2 | `TD-5` | None for `doc/dev/`; the link checker's `.exists()` (`:81`) depends on the local checkout; code-span paths are never checked | Link and code-span rule that rejects targets that are not tracked or that sit under git-ignored directories (`.cursor/`, `.claude/`) | `TD-5` AC: `0` links or code-span paths into `.cursor/` or `.claude/`, reported by the extended check on a clean clone |
| `F-P1-003`–`F-P1-012`, `F-P2-022`, `F-P2-023`, `F-P2-025`, `F-P3-005` | `10` P1, `3` P2, `1` P3 | `TD-1`, `TD-2` | None; `doc/adr/README.md` is outside every gate and its staleness shows only in `git log` | Structural ADR check: every index row links an existing record and its task record, and lifecycle columns are filled. Whether a change needs an ADR stays a review decision | `TD-1` and `TD-2` AC: records exist for the `10` decisions; `ADR-002`, `004`, `005`, `007` amended; the index check passes; `architecture.md` links the index |
| `F-P2-001`–`F-P2-007`, `F-P2-039`, `F-P2-040`, `F-P3-001`, `F-P3-002`, `F-P3-054`, `F-P3-055` | `9` P2, `4` P3 | `TD-4` | Format and link gates only; `tests/test_websocket_docs.py` keyword checks pass and pin `NDJSON` and `CSV` (`:91`–`92`) | Settings tables checked against `AppSettings` (`pypost/models/settings.py:128`); contract test asserts the real export formats | `TD-4` AC: the `77` Inaccurate claims corrected and re-verified; the settings check fails on a key or default change; `tests/test_websocket_docs.py` passes without `NDJSON` or `CSV` |
| `F-P2-010`–`F-P2-014`, `F-P3-031` | `5` P2, `1` P3 | `TD-8` | None for `doc/dev/`; the contract test checks that `websocket_architecture.md` mentions "metrics" and "buffer" | `doc/dev/README.md` TOC coverage check; reference check for module, class, and metric names (shared with `TD-9`) | `TD-8` AC: `21` TOC gaps → `0` (or the TOC check exists); `0` confirmed stale references and `0` open `E-7` discrepancies in the `6` guides |
| `F-P2-015`–`F-P2-017`, `F-P3-004`, `F-P3-008`, `F-P3-010`, `F-P3-037`–`F-P3-045`, `F-P3-047`, `F-P3-048`, `F-P3-050`–`F-P3-053` | `3` P2, `18` P3 | `TD-9` | None; the `137` confirmed broken references (after the Step 7 correction) were found only by the audit scanner `S-3` | Repository reference check for backticked paths, test nodes, `make` targets, and metric names in `doc/dev/`, with a baseline; one Jira-link pattern for audit summaries | `TD-9` AC: an `S-3`-style check reports `0` confirmed broken references; the `R-P2-003` inline-URL pattern does not return |
| `F-P2-018`–`F-P2-021`, `F-P2-035`–`F-P2-037`, `F-P3-035`, `F-P3-036` | `7` P2, `2` P3 | `TD-10` | None; the security assurances are prose, and the code keys `PYPOST-1627`, `1628`, `1629`, `1631`, `1632` change behavior with no documentation signal | No mechanical signal; the code keys' changes are the trigger to re-read the guide | `TD-10` AC: each guide states the current behavior and is re-checked after the five code keys land |
| `F-P2-027`–`F-P2-031`, `F-P3-006` | `5` P2, `1` P3 | `TD-6` | `17` / `19` files gated; `file:` treated as external (`:27`); repository slug rule (`:30`) differs from GitHub on `27` anchors | Link and format checks over the tracked inventory; a `file://` rule; GitHub-parity anchors; committed legacy baseline; CI step | `TD-6` AC: `0` broken relative links and anchors in `204` files, `0` `file://` links, CI runs both checks |
| `F-P3-013`–`F-P3-030` | `18` P3 | `TD-7` | `L-1`–`L-5` for `17` files only | None beyond the `TD-6` baseline; its per-rule and per-area counts are the signal | `TD-7` AC: baseline `0` for `X-*`, `L-2`, `L-5`; `L-1` reduced by area |
| `F-P2-032`–`F-P2-034`, `F-P3-011`, `F-P3-012`, `F-P3-032`, `F-P3-033`, `F-P3-046` | `3` P2, `5` P3 | `TD-11` | `verify-ai-tasks` prints completed and grandfathered counts only; `574` unrecognized closed roadmaps and `159` hidden gaps are silent; not in CI | Verifier output with per-shape counts (recognized, unrecognized, open) and audit folders; CI step for `make verify-ai-tasks`; `make` target for the baseline refresh | `TD-11` AC: legacy shapes recognized and grandfathered, so the output shows `0` unrecognized closed roadmaps; CI runs the check or the documents stop claiming it |
| `F-P3-007`, `F-P3-034` | `2` P3 | Step 8 | None; present-tense snapshot counts in the hub | None; the Step 8 rewrite labels snapshot figures with their date | The Step 8 hub lists `PYPOST-1613`–`PYPOST-1619` with dated figures |

**Counts.** `11` rows cover `105` findings (`12` P1, `39` P2, `54` P3):

- `8` rows suggest a new or extended mechanical signal (`TD-1`/`TD-2`, `TD-3`, `TD-4`, `TD-5`,
  `TD-6`, `TD-8`, `TD-9`, `TD-11`).
- `TD-7` reuses the `TD-6` baseline; `TD-10` and Step 8 have no mechanical signal.
- `FT-1` is a failing test, not a documentation finding, and has no row. Step 7 found it
  already ticketed (`PYPOST-1338`, `PYPOST-1318`) and dropped candidate `TD-12`.

## Coordination with Sibling Keys

Signals in these scopes are referenced above, not proposed again. Scopes were read from
[PYPOST-1617/60-tech-debt.md](../PYPOST-1617/60-tech-debt.md) (`TD-10`, `TD-11`) and the
report's § 13.2 dedupe table.

| Key | Owner task | Owned signal used here | Referenced by |
| --- | --- | --- | --- |
| `PYPOST-1667` | `PYPOST-1617` `TD-10` | `doc/prometheus_monitoring.md` inventory regenerated from code, a `make` drift check on metric counts and names, its dedicated CI step, and the OpenTelemetry wire-or-retire decision | `31` Covered claims; `F-P2-029` (coordination); `F-P1-010` (`TD-2` records the decision); metric-name reuse for `R-8` |
| `PYPOST-1668` | `PYPOST-1617` `TD-11` | `doc/dev/logging.md` event catalog and its optional drift check with a CI step | `logging.md:65` (Covered) |
| `PYPOST-1657` | `PYPOST-1616` `TD-12` | mypy baseline count in `static_type_checking.md` | `static_type_checking.md:21`, `:25`, `:416`, `:421` (Covered) |
| `PYPOST-1635` | `PYPOST-1616` | CI parity for `lint-tests`, `typecheck`, and the test-guardrail scripts | CI blind spot; `verify-ai-tasks` in CI stays with `TD-11` |
| `PYPOST-1554` | failing-test key | Snapshot drift tests (`test_solid_audit_baseline.py` and the `PYPOST-1077`, `PYPOST-1287` artifact tests) | `R-P3-004` residual (Covered) |

The code keys `PYPOST-1627`, `1628`, `1629`, `1631`, and `1632` own code changes only (§ 13.1,
§ 13.2). They are the trigger for the `TD-10` re-read, not owners of a documentation signal.
`PYPOST-1679`, `1687`, and `1689` (`PYPOST-1618` performance docs) have no finding in this audit
and no signal row.

## `PYPOST-690` Delta (Observability View)

The table lists the delta rows that have a drift-detection aspect, with states as § 12.2 scores
them. Totals for the `12` follow-ups: Resolved `3`, Partially resolved `7`, Regressed `2`, Not
addressed `0`; `D-003` Partially resolved.

| Item | Delta state (§ 12.2) | Signal today (verified) | Observability residual |
| --- | --- | --- | --- |
| `R-P1-001` TOC (`PYPOST-765`) | Partially resolved | None. The TOC was complete at `8cb04bd1`; `21` gaps regrew with no signal | TOC coverage check → `TD-8` row (`F-P2-010`) |
| `R-P1-002` ADR index (`PYPOST-766`) | Partially resolved | None. The index exists but is outside every gate | Structural ADR check → `TD-1`, `TD-2` row |
| `R-P2-003` follow-up table pattern (`PYPOST-769`) | Regressed | None. The inline Jira URL pattern returned unnoticed | One link pattern → `TD-9` row (`F-P3-010`) |
| `R-P2-006` artifact expectations (`PYPOST-772`) | Partially resolved | `make verify-ai-tasks` in `make check` only | CI step or corrected documents → `TD-11` row (`F-P2-034`) |
| `R-P3-001` Prometheus in TOC (`PYPOST-773`) | Resolved | `doc/dev/README.md:54` links `../prometheus_monitoring.md` | No signal of its own; the `TD-8` TOC check would guard it. Catalog content is `PYPOST-1667` |
| `R-P3-004` baseline snapshot (`PYPOST-776`) | Regressed | `tests/test_solid_audit_baseline.py:34` fails today | The only delta row with a working drift signal; it fired, but inside an already red `make test`. Covered by `PYPOST-1554` |

The delta rows not listed have no drift-detection aspect beyond their content fix: `R-P2-001`,
`R-P2-002`, `R-P2-004`, `R-P2-005`, `R-P3-002`, `R-P3-003`, and `D-003`.

## Explicit Exclusions

- **No production change.** No logging, metrics, dashboards, alert rules, tests, scripts, docs,
  build files, or workflows were added or changed (`AC-14`).
- **No new findings and no severity change.** The `105` findings and their severities are those
  of § 14. Suggested signals are inputs for Step 7, not findings. The `tests/test_websocket_docs.py`
  observation is a coordination note for `TD-4`, not a finding.
- **Names are indicative.** Check and target names above are suggestions. Step 7 tickets fix the
  final names under the conventions above.
- **Sibling scopes are not re-ticketed.** `PYPOST-1667`, `PYPOST-1668`, `PYPOST-1657`,
  `PYPOST-1635`, and `PYPOST-1554` are referenced only. The `4` Covered items in § 13.2 get no
  signal row.
- **Runtime observability itself is out of scope.** Metric, log, and OpenTelemetry behavior in
  `pypost/` was audited by `PYPOST-1617`; this audit grades only the documents that describe it.
- **External links are not monitored.** The `1,869` external links (§ 10.3) were not fetched,
  and no signal is suggested for them.
- **Historical sets.** `ai-tasks/PYPOST-*` artifacts, `ai-sprints/`, and `ai-tasks/_audit/` are
  excluded from the signal design, as from the audit (`10-requirements.md`); `doc/dev/tech-debt/`
  is included only through the inventory, lint, and link rows.

## Audit Reproducibility

Repository commands ran only through `make`, wrapped with `td-log`, as
[AGENTS.md](../../AGENTS.md) requires. No raw `pytest`, `flake8`, `mypy`, or `pip` was used.

| Command | Purpose | Step 6 exit |
| --- | --- | ---: |
| `td-log run test --task PYPOST-1619 -- make lint` | `flake8` on `pypost/`, test-lint baseline, Markdown lint, relative-link check | `0` |
| `td-log run test --task PYPOST-1619 -- make verify-ai-tasks` | AI-task artifact integrity | `0` |

The signal inventory used only read-only `grep`, `sed -n`, and `ls` over tracked files (for
example `grep -n '_EXTERNAL_SCHEMES\|exists()' scripts/check_user_docs_links.py`,
`grep -n 'verify_ai_task\|check_test_lint_baseline' .github/workflows/test.yml`, and
`grep -n 'NDJSON\|CSV' tests/test_websocket_docs.py`). No file was written outside
`ai-tasks/PYPOST-1619/`.

Step 6 did not re-run `make test` or `make typecheck`. Their Phase 0 results on the same unmodified
tree stand (report § 3.2): `make test` exit `2` (`14` failing files, `13` mapped to open keys and
`1` to `FT-1`, which Step 7 mapped to `PYPOST-1338` and `PYPOST-1318`) and `make typecheck` exit
`0`.

## Completion Criteria

| Criterion | Status | Evidence |
| --- | --- | --- |
| Necessary logging added for key operations | `N/A` | No runtime code changed (`AC-14`). Existing drift signals are in § "Verified Documentation-Drift Signals Today" |
| Metrics added for critical indicators (if applicable) | `N/A` | No runtime code changed. The suggested checks are in the findings table, for Step 7 |
| File `50-observability.md` created and filled | Met | This file. Every template section is filled or marked `N/A` with a reason |
| Drift signals verified against the repository, with `file:line` | Met | Each cited name was confirmed by `grep` or `ls` at `4727e37c` |
| Findings index matches the report (`105`: `0` P0 / `12` P1 / `39` P2 / `54` P3) | Met | § "Documentation Findings: Signals Today and Signals to Add", against § 14 and § 15 |
| Runtime-observability documents mapped to owners | Met | § "Documentation of Runtime Observability" (`PYPOST-1667`, `PYPOST-1668`, `TD-2`, `TD-6`, `TD-7`, `TD-8`, `TD-9`) |
| Sibling keys referenced, not re-proposed | Met | § "Coordination with Sibling Keys" (`5` keys) |
| `PYPOST-690` delta matches § 12.2 (`3` / `7` / `2` / `0`; `D-003` Partially resolved) | Met | § "`PYPOST-690` Delta (Observability View)" |
| Quality gates run through `make` with `td-log` | Met | `make lint` `0`, `make verify-ai-tasks` `0` |
| Observability is ready for production | Met (unchanged) | No runtime code changed, so production observability is as before |
| `AC-14` holds | Met | Only `ai-tasks/PYPOST-1619/` changed |
| STEP 6 marked `[x]` by the acceptance gate owner | Pending | STEP 6 stays `[/]` in [00-roadmap.md](00-roadmap.md) until the review gate accepts it (`td-review`) |

## Notes

- **For Step 7 (`TD-4`).** `tests/test_websocket_docs.py:91`–`92` require `NDJSON` and `CSV` in
  `doc/user/websocket.md`. Correcting the `F-P2-003` export claim makes that test fail unless the
  same change updates it. The `TD-4` ticket should name the test in its affected files.
- **For Step 7 (`TD-5`, `TD-6`).** Extending `scripts/check_user_docs_links.py` to more files is
  not enough for the `file://` and git-ignored-target classes (`:27`, `:81`); the acceptance
  hooks above are written so that a scope-only change does not pass them.
- The cross-cutting gap is the same as in the sibling audits: one summary line per gate, with no
  count of what was skipped. The output convention above closes it for every new check at once.
- **For Step 7 (`F-P2-017`).** `websocket_stream_inspector.md:242` names an existing widget ID;
  re-grade it before ticketing `TD-9`. (Step 7: withdrawn from `F-P2-017`; see
  [60-tech-debt.md](60-tech-debt.md).)
