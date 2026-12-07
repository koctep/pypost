# PYPOST-1618: Dev Docs

## Updates

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/performance_audit.md` | **Updated** — kept as the living performance-audit summary. Added the `PYPOST-1618` report, debt, and signal links (date 2026-12-07, base commit `35db8735`); a current executive summary (`18` findings: `1 P0`, `6 P1`, `4 P2`, `7 P3`, plus `5` covered by sibling keys; verdict HIGH RISK for large payloads and MCP lifecycle actions, LOW RISK at small sizes); a headline-measurement table (`detect_body_format` YAML `1,042 ms` / `11,773 ms` at `1 MB` / `10 MB`, peak `73.1×`, computed `3.57 GiB` at `50 MiB`; text log `3,895 ms`; fold scan sync below `512,000` characters with XML `500 KB` `3,695 ms` and compact JSON `505 KB` `1,016 ms`; import `3,805 ms`; MCP result `≥ 4.6 s`; MCP Stop `2 s` / restart `12 s`; Library close `1,000 ms`; History Clear/Delete `5,000 ms`; process-mode start `15 s` per worker; Copy as cURL `1,008 ms`; search `[370 ms, unknown]`; HTTP cap `2.0×`); the concurrency inventory; Phase 0 gate results; verified positive controls (§ 12.5); an 18-row finding → `TD-*` → Jira map; the `TD-1`–`TD-16` → `PYPOST-1678`–`PYPOST-1693` table with priority and one-line scope; suggested order; cross-referenced existing keys; known doc drift; **Performance Guidance for Developers** (recommended rules, each tied to its Debt issue); the refreshed **Thread Model** (`14` `QThread` subclasses, `13` `threading.Thread` sites in `8` modules, executor, `spawn` processes, `Popen`, asyncio loops); refreshed Request Hot Path, UI Responsiveness, Large Payload Handling, MCP Multi-Server, Git Library, Startup, Storage I/O, and Memory Bounds sections; **Reference Workload Profiles and Measurement Method** with the reproducibility note (§ 13 scratch harness sources, § 13.4 commands); **Observability Hooks** (existing histograms and guard signals, the stall-signal gap, the proposed `gui_operation_duration_seconds` and `gui_main_thread_budget_exceeded` from `PYPOST-1692`). Fixed the stale self-link `performance_audit.md#thread-model` (was `:36`): it now points to § 3 of the report (`#3-concurrency-and-lifecycle-inventory-ac-6`). Corrected stale facts (`F-P3-005`): `4` QThread modules / `5` workers (now `14` subclasses), "No max response size" and "HTTP response body: None (P1)" (now `50 MiB`), startup `load_collections` on Main (now async), `display_response` pretty-print "no size guard" (now `100 KB` guard), MCP threadpool "not configured" (now `Semaphore(4)`). Relabelled the `PYPOST-689` figures as a historical baseline with a then/now table (§ 11.1), a 12-row follow-up scorecard (`6` Resolved / `6` Partially resolved / `0` Regressed / `0` Not addressed), and the `7` unticketed items (`6` Not addressed / `1` Regressed). Related Audits labels updated to `PYPOST-684 / PYPOST-1613` … `PYPOST-688 / PYPOST-1617`, as `PYPOST-1617` did on its own page. Kept the cross-links to `request_execution.md`, `template_service.md`, `environment_storage_async.md`, and `observability_audit.md` | Keep the developer-facing performance summary aligned with the 2026-12-07 codebase and its tracked follow-ups (`10-requirements.md` Step 8; `F-P3-005` and the `R-P3-004` residual assign the `performance_audit.md` rewrite to this step), and keep `PYPOST-689` as historical context |
| `doc/dev/README.md` | **Updated** — Audits index label for `performance_audit.md` changed to `(PYPOST-689 / PYPOST-1618)` | Let developers find both the baseline and the re-audit from the dev docs index; same pattern as `PYPOST-1613`–`PYPOST-1617` |

Every number in `performance_audit.md` is copied from [30-audit-report.md](30-audit-report.md)
(§§ 1, 2.2, 2.4, 3.1–3.3, 4, 5.1–5.2, 6.1–6.2, 7, 8, 9.1–9.2, 10.1–10.3, 11.1–11.3, 12.1–12.5,
13), [50-observability.md](50-observability.md) (verified controls, conventions, gaps), or
[60-tech-debt.md](60-tech-debt.md) (`TD-*` rows and Jira keys, coverage matrix, `PYPOST-689`
residual table, dedupe table, suggested order). No figure was recomputed. Threshold values in the
doc (`100 KB` large-document, `500 KiB` (`512,000`-character) fold-scan sync, `50 MiB`
response cap, `250 ms` search debounce, `4` concurrent MCP
calls, thread execution mode, the WebSocket settings defaults) and the code names it uses
(`DEFAULT_MAX_RESPONSE_BYTES = 52_428_800`, `line_at_offset`, the `14`
`QThread` subclass names, `copy_request_for_isolated_tab`, `@lru_cache(maxsize=256)`, the
histogram names, `0` `CSafeLoader` uses) were re-checked read-only against `pypost/` at
`35db8735`. The `PYPOST-689` scorecard topic labels follow the titles in
[PYPOST-689/60-tech-debt.md](../PYPOST-689/60-tech-debt.md).

*Scope notes:*

- Per `AC-12`, there were no edits under `pypost/`, `tests/`, `scripts/`, `.github/`, the
  `Makefile`, or other build files. No new `doc/dev/` page was added.
- **Reviewed, no change needed in this step:**
  - `doc/dev/collection_tree_performance.md` is not changed. Its drift is part of `F-P3-005` and
    is owned by `TD-12` / [PYPOST-1689](https://pypost.atlassian.net/browse/PYPOST-1689), whose
    acceptance criteria include the doc and `tests/test_collection_tree_performance_doc.py`
    (§ 12.2 `F-P3-005`: "Step 8 (`performance_audit.md`) + proposed Debt item (tree doc)").
  - `doc/dev/response-streaming-display.md` (documents the `33 ms` debounce that `F-P3-001`
    questions) and `doc/dev/response_search.md` move with `TD-10` /
    [PYPOST-1687](https://pypost.atlassian.net/browse/PYPOST-1687).
  - `doc/dev/background_folding_scanner.md` moves with `TD-2` /
    [PYPOST-1679](https://pypost.atlassian.net/browse/PYPOST-1679).
  - `doc/prometheus_monitoring.md` is not changed; new instruments are documented by the issue
    that adds them, with the drift check of `PYPOST-1667`.
  - `performance_audit.md` lists the first two under **Known doc drift** and tells developers to
    treat the code as authoritative until the owning ticket lands.
- The Code Audit Hub table in `doc/dev/documentation_audit.md` and the "Related Audits" labels in
  the sibling audit pages were not changed, matching `PYPOST-1613`–`PYPOST-1617`.
- Every follow-up is documented as open. The doc describes a remediation as done only where the
  audit verified it (the `6` Resolved `PYPOST-689` items and the positive controls).
- `00-roadmap.md`: only the STEP 8 entry was edited (`[/]` and a summary sub-line); the
  orchestrator marks `[x]`. `ai-tasks/sprint-2129/` was not touched.

## Key Maintainer Takeaways

- **Full audit report:** [30-audit-report.md](30-audit-report.md)
- **Developer-facing summary:**
  [doc/dev/performance_audit.md](../../doc/dev/performance_audit.md)
- **Bounded data paths:** HTTP `50 MiB` cap (measured `2.0×` peak), WebSocket retention
  `5,000` / `64 MiB`, history `500`, startup loads off the main thread.
- **One failure shape:** a full-payload parse or scan on the Qt main thread with no size guard,
  or a guard above the size where the cost passes `100 ms`. The P0 is `detect_body_format`
  (`F-P0-001`, `PYPOST-1678`); the P1s are the fold scan, import apply, MCP result display, and
  three GUI-thread joins (MCP Stop/restart, Library close, History Clear/Delete).
- **PYPOST-689 delta:** `6` Resolved, `6` Partially resolved, `0` Regressed, `0` Not addressed;
  unticketed `6` Not addressed, `1` Regressed (config save fsync, compliant).

## Follow-up Jira Links

- **New Debt issues ([60-tech-debt.md](60-tech-debt.md)):**
  - `TD-1` (Highest — `F-P0-001`):
    [PYPOST-1678](https://pypost.atlassian.net/browse/PYPOST-1678)
  - `TD-2` (High — `F-P1-001`):
    [PYPOST-1679](https://pypost.atlassian.net/browse/PYPOST-1679)
  - `TD-3` (High — `F-P1-002`):
    [PYPOST-1680](https://pypost.atlassian.net/browse/PYPOST-1680)
  - `TD-4` (High — `F-P1-003`):
    [PYPOST-1681](https://pypost.atlassian.net/browse/PYPOST-1681)
  - `TD-5` (High — `F-P1-004`):
    [PYPOST-1682](https://pypost.atlassian.net/browse/PYPOST-1682)
  - `TD-6` (High — `F-P1-005`, `F-P1-006`):
    [PYPOST-1683](https://pypost.atlassian.net/browse/PYPOST-1683)
  - `TD-7` (Medium — `F-P2-001`):
    [PYPOST-1684](https://pypost.atlassian.net/browse/PYPOST-1684)
  - `TD-8` (Medium — `F-P2-002`):
    [PYPOST-1685](https://pypost.atlassian.net/browse/PYPOST-1685)
  - `TD-9` (Medium — `F-P2-003`):
    [PYPOST-1686](https://pypost.atlassian.net/browse/PYPOST-1686)
  - `TD-10` (Medium — `F-P2-004`, `F-P3-001`):
    [PYPOST-1687](https://pypost.atlassian.net/browse/PYPOST-1687)
  - `TD-11` (Low — `F-P3-002`):
    [PYPOST-1688](https://pypost.atlassian.net/browse/PYPOST-1688)
  - `TD-12` (Low — `F-P3-003`, `F-P3-004`, `F-P3-005`):
    [PYPOST-1689](https://pypost.atlassian.net/browse/PYPOST-1689)
  - `TD-13` (Low — `F-P3-006`):
    [PYPOST-1690](https://pypost.atlassian.net/browse/PYPOST-1690)
  - `TD-14` (Low — `F-P3-007`):
    [PYPOST-1691](https://pypost.atlassian.net/browse/PYPOST-1691)
  - `TD-15` (High — shared `gui_operation_duration_seconds` signal):
    [PYPOST-1692](https://pypost.atlassian.net/browse/PYPOST-1692)
  - `TD-16` (Low — `R-P3-001` residual):
    [PYPOST-1693](https://pypost.atlassian.net/browse/PYPOST-1693)
- **Fully cover the § 12.3 candidates:**
  [PYPOST-1647](https://pypost.atlassian.net/browse/PYPOST-1647),
  [PYPOST-1649](https://pypost.atlassian.net/browse/PYPOST-1649),
  [PYPOST-1646](https://pypost.atlassian.net/browse/PYPOST-1646),
  [PYPOST-1621](https://pypost.atlassian.net/browse/PYPOST-1621)
- **Partially cover a finding:**
  [PYPOST-1402](https://pypost.atlassian.net/browse/PYPOST-1402) (`F-P1-001`),
  [PYPOST-1400](https://pypost.atlassian.net/browse/PYPOST-1400) (`F-P3-007`),
  [PYPOST-1319](https://pypost.atlassian.net/browse/PYPOST-1319) (`F-P1-002` signal);
  sequencing: [PYPOST-1652](https://pypost.atlassian.net/browse/PYPOST-1652)
- **Pre-existing failing tests (`12` files, no new issue):** mapped to
  [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474),
  [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567),
  [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554),
  [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636),
  [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566),
  [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553), and
  [PYPOST-1552](https://pypost.atlassian.net/browse/PYPOST-1552)
  ([30-audit-report.md](30-audit-report.md) § 12.4).

## Validation

Both commands ran from the repository root on 2026-12-07 after the doc edits.

| Command | Exit | Output |
| --- | ---: | --- |
| `td-log run test --task PYPOST-1618 -- make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; `flake8 --jobs=1 pypost/` clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `td-log run test --task PYPOST-1618 -- make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (559 completed tasks; 2 grandfathered legacy gaps)` |

`make lint` checks `doc/user/` and `README` files, not `doc/dev/`. The relative links and anchors
in `doc/dev/performance_audit.md` and `doc/dev/README.md` were therefore also checked with a
read-only `python3 -I` script kept outside the repository: every target file and every
`#anchor` resolves (`0` broken), including the new report anchor
`#3-concurrency-and-lifecycle-inventory-ac-6`.

`git diff --stat HEAD -- pypost/ tests/ scripts/ Makefile pyproject.toml .github/` is empty.

## Acceptance Checklist

- [x] `doc/dev/performance_audit.md` has a current `PYPOST-1618` state: finding counts by
  severity, headline measurements, inventory, verified positive controls, and the `PYPOST-689`
  delta (`6` / `6` / `0` / `0`; unticketed `6` / `1`).
- [x] Follow-up issue map: each of the `18` findings → owning `TD-*` → `PYPOST-1678`–`PYPOST-1691`,
  plus `TD-15` / `PYPOST-1692` and `TD-16` / `PYPOST-1693`, as stated in
  [60-tech-debt.md](60-tech-debt.md); existing keys cross-referenced.
- [x] Thread model refreshed to current code; the stale self-link replaced by a link to § 3 of the
  report.
- [x] Reference workload profiles, measurement method, and reproducibility note (§ 13) included.
- [x] Developer guidance limited to rules the report supports; observability hooks include the
  proposed `gui_operation_duration_seconds` (`PYPOST-1692`) and the existing histograms.
- [x] `PYPOST-689` content relabelled as a historical baseline; stale baseline claims corrected.
- [x] Links to `ai-tasks/PYPOST-1618/` use `../../ai-tasks/PYPOST-1618/...` from `doc/dev/`; the
  cross-links to `request_execution.md`, `template_service.md`, `environment_storage_async.md`,
  and `observability_audit.md` are kept.
- [x] `doc/dev/README.md` Audits entry reads `Performance and Scalability Audit (PYPOST-689 /
  PYPOST-1618)`.
- [x] `AC-12`: no edits to `pypost/`, `tests/`, `scripts/`, `Makefile`, CI, or build files;
  `ai-tasks/sprint-2129/` untouched; only the STEP 8 roadmap entry edited.
- [x] `make lint` and `make verify-ai-tasks` exit `0` through `td-log`.

## Related Docs

- [doc/dev/performance_audit.md](../../doc/dev/performance_audit.md) — published developer
  audit summary
- [doc/dev/collection_tree_performance.md](../../doc/dev/collection_tree_performance.md) — tree
  refresh performance (drift tracked in `PYPOST-1689`)
- [doc/dev/response-streaming-display.md](../../doc/dev/response-streaming-display.md) — streaming
  display (throttle change tracked in `PYPOST-1687`)
- [doc/dev/background_folding_scanner.md](../../doc/dev/background_folding_scanner.md) — fold
  scanner (threshold change tracked in `PYPOST-1679`)
- [doc/dev/observability_audit.md](../../doc/dev/observability_audit.md) — sibling
  observability audit (`PYPOST-1617` signal owners)
