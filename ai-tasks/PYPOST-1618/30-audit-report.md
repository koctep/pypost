# PYPOST-1618: Performance and Scalability Audit Report

- **Task:** `PYPOST-1618`, Audit: performance and scalability (Epic `PYPOST-1612`)
- **Audit date:** 2026-12-07 (Step 4 run; Step 2 snapshot the same day)
- **Base commit:** `35db87351c950114a3a931cfa5dffe26af7af6ed` (working tree unmodified except the
  untracked `ai-tasks/PYPOST-1618/` and `ai-tasks/sprint-2129/`)
- **Scope:** read-only audit of `pypost/` (`333` modules, `70,191` physical LOC) for main-thread
  responsiveness, payload scaling, folding and search, MCP multi-server operation, Git library
  operations, startup, storage and import, and the `PYPOST-689` delta.
- **Baseline:** [PYPOST-689/30-audit-report.md](../PYPOST-689/30-audit-report.md) (`2026-06-12`)
  and its `12` follow-ups `R-P1-001`–`R-P3-004` (`PYPOST-753`–`PYPOST-764`).
- **Plan followed:** [20-architecture.md](20-architecture.md), Phases 0–10, methods `M-1`–`M-14`,
  the criteria-only `P0`–`P3` rubric with one reachability adjustment, and the four-state delta
  rubric.
- **Non-intrusiveness (`AC-10`, `AC-12`):** zero edits outside `ai-tasks/PYPOST-1618/`. Repository
  commands ran only as `td-log run test --task PYPOST-1618 -- make <allowlisted target>`. Scanners
  and the `M-14` harness ran from the scratch directory with `python -I -B` in an `env -i`
  sandbox. `git status --porcelain` and a file-age check were identical before and after every
  harness session (section 13.5).

---

## 1. Executive Summary

PyPost bounds its biggest data paths well: HTTP bodies stop at a `50 MiB` cap (measured: a
`64 MiB` stream stops at the cap with `2.0×` peak memory), WebSocket retention stops at `5,000`
entries or `64 MiB`, history at `500` entries, and startup collection and history loads moved off
the main thread. Six of the twelve `PYPOST-689` follow-ups are Resolved.

The freezes now come from code that `PYPOST-689` did not cover. They all have the same shape: a
full-payload parse or scan on the Qt main thread with no size guard, or a guard set above the size
where the cost becomes visible.

- **Format detection fully parses unlabelled bodies on the main thread.** A `1 MB` YAML body
  served as `text/plain` takes `1.04 s`, and a `10 MB` text log takes `3.90 s` and is then
  misdetected as YAML. The YAML heuristic needs about `73×` the input in Python heap (measured
  at `100 KB`, `1 MB`, and `10 MB`). At the `50 MiB` cap that is `3.57 GiB`, which meets the
  computed memory-failure criterion (`F-P0-001`).
- **Folding scanners are quadratic, and documents below `500 KiB` are scanned on the main
  thread.** `line_at_offset` slices and counts the whole prefix for every bracket or tag.
  Measured:
  - on the main thread, XML `500 KB` takes `3.70 s` and compact JSON `505 KB` takes `1.02 s`;
  - on the background worker, a `1 MB` XML file takes `16.1 s` and `10 MB` JSON takes more than
    `180 s` (`F-P1-001`).
- **Collection import applies and persists on the main thread.** Measured: `3.81 s` for the
  `10 MB` import profile, before the tree rebuild (`F-P1-002`).
- **MCP tool results have no size cap and no display guard.** At `50 MiB`, at least `4.6 s` of
  Qt-free main-thread work runs before `setPlainText` (`F-P1-003`). This is also the uncovered
  path that leaves `R-P1-001` and `R-P2-001` Partially resolved.
- **Bounded waits on the main thread, counted at their timeouts (`M-5`):**
  - MCP server Stop takes `2 s`, and a tool-set restart takes `12 s` when a client is
    connected (verified from the uvicorn shutdown code, `F-P1-004`).
  - Closing the Library dialog during a Git operation takes `1 s` (`F-P1-005`).
  - History Clear or Delete during the deferred load takes `5 s` (`F-P1-006`).
  - In the non-default process mode, startup spawns workers one at a time with a `15 s` wait
    each (`F-P2-001`).

**Overall verdict: HIGH RISK for large payloads and MCP lifecycle actions, LOW RISK at small
sizes.**

- At the `100 KB` profile, almost every payload path stays below `100 ms`. The exception is the
  XML fold scan (`164 ms`).
- At `500 KB` and above, four default-settings payload paths freeze the GUI for a second or
  more.
- At `50 MiB`, a YAML body without a YAML `Content-Type` meets the computed memory-failure
  criterion.

| Severity | Count | Findings |
| --- | ---: | --- |
| **P0 — Critical** | **1** | Unguarded full-parse format detection on the main thread, with a computed memory failure at `50 MiB` YAML (`F-P0-001`). No observed memory failure, indefinite hang, or demonstrated crash or deadlock: the largest measured transient peak was `767 MB` (YAML detection at `10 MB`), below the `2.25 GiB` evidence floor. |
| **P1 — High** | **6** | Quadratic fold scan with synchronous main-thread scan below `500 KiB` (`F-P1-001`); collection import applied on the main thread (`F-P1-002`); uncapped, unguarded MCP result display (`F-P1-003`); MCP server Stop and tool-set restart on the main thread (`F-P1-004`); Library dialog close joins Git workers (`F-P1-005`); history Clear/Delete join the deferred load (`F-P1-006`) |
| **P2 — Medium** | **4** | Serial process-mode spawn on the main thread (`F-P2-001`); post-request script without timeout (`F-P2-002`, `P-005`); YAML conversion in Copy as cURL (`F-P2-003`); uncapped response search scans (`F-P2-004`) |
| **P3 — Low** | **7** | Streaming flush semantics and per-flush full copy (`F-P3-001`); full-file persistence rewrites (`F-P3-002`, `P-015`); tree full rebuild on structural change (`F-P3-003`); synchronous environment load (`F-P3-004`); performance doc drift (`F-P3-005`); nested `processEvents` spin-waits (`F-P3-006`); per-operation thread creation (`F-P3-007`) |
| **Covered by sibling keys** | **5** | `PYPOST-1647`, `PYPOST-1649` (2 entries), `PYPOST-1646`, `PYPOST-1621` (section 12.3) |

**`PYPOST-689` scorecard:**

- The `12` follow-ups: Resolved `6` (`R-P1-002`, `R-P2-002`, `R-P2-003`, `R-P2-005`, `R-P3-002`,
  `R-P3-003`), Partially resolved `6` (`R-P1-001`, `R-P2-001`, `R-P2-004`, `R-P2-006`, `R-P3-001`,
  `R-P3-004`), Regressed `0`, Not addressed `0`. `R-P2-004` is fixed for the Save path only.
- Unticketed items: `P-004` Not addressed (re-rated compliant), `P-005` Not addressed
  (`F-P2-002`), `P-015` Not addressed (`F-P3-002`). Of the four main-thread items, config
  load/save is Regressed (fsync added, still `2.9 ms`, compliant), the style scan is Not addressed
  (compliant), the environment load is Not addressed (`F-P3-004`), and `wait_idle` +
  `processEvents` is Not addressed (`F-P3-006`). Section 11.2 gives the exact counts.

**Gates (Phase 0, base commit):**

| Target (via `td-log`) | Exit | Result |
| --- | ---: | --- |
| `make test` | `2` | `513` files: `494` passed, `12` failed, `7` skipped; wall `324.96 s` |
| `make lint` | `0` | `Test lint OK (408 accepted legacy occurrences)`, flake8 clean, `Markdown lint OK (17 files checked)`, `Relative link check OK (19 files checked)` |
| `make typecheck` | `0` | `mypy baseline OK (175 known errors…)` |
| `make verify-ai-tasks` | `0` | `559 completed tasks; 2 grandfathered legacy gaps` |
| `make check-baseline-metrics` | `0` | up to date |
| `make check-mcp-fixtures` | `0` | `Committed MCP test fixtures are up to date.` |
| `make check-ci-duration-evidence` | `0` | up to date |

The `12` failing files all map to existing sibling keys (section 12.4). There are no new
failing-test Debt candidates.

---

## 2. Scope, Non-goals, Boundaries, Methodology

### 2.1 Sibling boundaries (`PYPOST-1612`)

| Sibling | Keys used here | Boundary applied |
| --- | --- | --- |
| `PYPOST-1613` architecture | `PYPOST-1621` (Qt in `core` MCP tools, `websocket_mcp_tools.py` `processEvents`) | Package boundaries are theirs; runtime cost is ours |
| `PYPOST-1614` security | `PYPOST-1627` (`post_script` trust gate), `PYPOST-1634` (masking of large or non-JSON bodies) | Trust and masking correctness are theirs; time and memory are ours |
| `PYPOST-1615` testing | `PYPOST-1636`, `PYPOST-1640`, `PYPOST-1644` | Test-suite speed is never a finding here |
| `PYPOST-1616` code quality | `PYPOST-1646` (QThread disposal), `PYPOST-1647` (snapshot-then-act, lock scope), `PYPOST-1649` (raw joins, QThread cancellation) | Lock scope and join hygiene are theirs; main-thread duration is ours |
| `PYPOST-1617` observability | `PYPOST-1661` (process-mode metrics), `PYPOST-1664` (MCP log volume) | Metric presence is theirs; render-metric coverage for `R-P3-001` is scored here |

### 2.2 Reference profiles and refinements

The profiles are the ones in the architecture:

- payload `100 KB`, `1 MB`, `10 MB`, `50 MiB`, and `64 MiB` (above the cap);
- streaming `≥ 100 msg/s` and `≥ 10,000` retained messages;
- collections `100` files with `5,000` requests, plus one collection with `1,000` requests;
- import `10 MB`; history `500` entries; MCP `10` servers; Git library `≥ 1,000` files.

Refinements:

1. **`500 KB` boundary inputs.** Fold scans are synchronous below `500 × 1024 = 512,000` characters
   (`fold_controller.py:20`, `:191`–`194`), so `MS-1` also measured `500,117`–`505,041`-byte
   inputs, which still take the synchronous branch.
2. **`10,000` retained WebSocket messages.** The retention default is `5,000` entries or `64 MiB`
   (`settings.py:164`–`172`), so `MS-4` measured `5,000` entries that fill the `64 MiB` budget
   (`66.9 MB` of payload text). The streaming row can only reach the retention cap.
3. **`MS-8` re-scoped.** MCP tool results do not cross the process-mode IPC pipe: the worker
   serves HTTP directly (`mcp_worker_process.py:265`). `MS-8` therefore measured the `START` and
   `UPDATE_TOOLS` tool payload (`encode_tools` + pickle) instead.
4. **Finding IDs.** Cards use `F-P<n>-<nnn>`, as in the sibling reports, instead of the
   architecture template's `PERF-NNN`. All card fields of the template are kept.

### 2.3 Flow catalog coverage

All flows `F-1`–`F-13` were traced. The catalog is not a severity input. Flow-to-section map:
`F-1`/`F-2` → 5, `F-3` → 5 and 6, `F-4` → 5, `F-5`/`F-6` → 6, `F-7` → 7, `F-8` → 8,
`F-9`/`F-10` → 9, `F-11`/`F-12` → 10, `F-13` → 3.

### 2.4 Methods

- **`M-1`/`M-2` inventory:** the Step 2 AST scanner `inv_scan.py` was re-run at the base commit
  with identical counts (source in 13.1).
- **`M-4` attribution:** each main-thread claim carries a hop list. The proof chains run from
  signal wiring in `main_window_signals.py`, or from `QThread.finished` and queued signals, to
  the site.
- **`M-5` bands, applied literally.** A bounded wait on the main thread counts at its timeout
  value, which is its worst case (`20-architecture.md`, `M-5`). That value is the blocking time
  of the wait. It is not the high end of a range, and rule 3 does not lower it.
  - Rule 3 (the low end of a range decides) applies only to genuine estimate ranges: unit cost
    × size from code analysis or a proxy.
  - Measured costs (`M-14`) beat estimates (rule 2).
  - Where a card cites the typical duration of the work being waited on, it does so as context
    only.
  - Every unit cost in an estimate names its source: an `MS-n` case, a review-round proxy in
    `results_r1.jsonl` (13.3), or "unknown" with a measurement acceptance criterion.
  - Review-round re-runs of existing `cases.py` cases (`sanitize 50MiB`, and memory passes of
    `detect_yaml 10MB` and `scan_yaml 10MB`) are appended to `out/results.jsonl` (13.3).
- **Opt-in per-request fields count as non-default settings** for the reachability adjustment.
  These are `post_script`, `body_type = "yaml"`, and `yaml_as_json` (`models.py:106`–`108`,
  defaults `""`, `"json"`, `False`). A request only has them when the user deliberately sets
  them. The rubric's "non-default setting" condition is about reaching the trigger, and these
  fields gate the trigger the same way a settings toggle does.
- **Shutdown waits** are scored as shutdown latency under `M-10`, not as freezes under `M-5`,
  because the window is closing.
- **`M-14` harness:**
  - **Sandbox:** `env -i` with `HOME`, `XDG_*` and `TMPDIR` in the scratch sandbox,
    `QT_QPA_PLATFORM=offscreen`, `timeout -k 5 180`, and `python -I -B`.
  - **Guards and limits:** audit-hook write, process, and network guards are installed before any
    `pypost` import; `RLIMIT_DATA` is `3 GiB` and inputs are capped at `64 MiB`.
  - **Runs:** `1` warm-up plus `5` timed runs, reporting the median with min and max. Memory is
    measured in a separate process (`tracemalloc` peak and `ru_maxrss` delta).
  - **Not exercised:** no Qt application object, MCP server, git subprocess, or app launch.
  - **At most one guard event per process** (only processes that import `urllib3`). `urllib3`
    probes IPv6 at import time with
    `sock.bind(("::1", 0))` (`urllib3/util/connection.py:127`, `:137`). The guard blocked it and
    `urllib3` caught the error. No network operation was part of any measured function.
- **Environment:** Linux `6.8.0-117-generic` `aarch64`, `6` CPUs, `6,051,764` kB RAM, Python
  `3.13.5`, PySide6 `6.11.1`, pydantic `2.14.0`. PyYAML ships `CSafeLoader`, but `pypost` never
  uses it (`grep -rn "CSafeLoader\|CLoader" pypost` = `0`). Load average at capture:
  `0.03 0.68 0.90`.

---

## 3. Concurrency and Lifecycle Inventory (`AC-6`)

### 3.1 Primitive counts (`M-2`, AST) and growth

| Primitive | Step 4 | `PYPOST-689` | Notes |
| --- | ---: | ---: | --- |
| `QThread` subclasses | `14` in `14` modules | `4` modules (`rg -l 'QThread'`) | Same definition today: `grep -rl QThread pypost` = `23` files |
| `threading.Thread` creation sites | `13` in `8` modules | `3` modules (`rg -l 'threading\.Thread'`) | Same definition today: `9` files (includes `cancellation.py`, typing only) |
| `ThreadPoolExecutor` | `1` (`mcp_server_registry.py:446`, `stop_all`) | `0` | New |
| `multiprocessing` | `get_context("spawn")` `mcp_process_supervisor.py:118`, `Process` `:265`, `:1118` | `0` | New (process mode) |
| `subprocess.Popen` | `1` (`git_service.py:207`) | `0` | New (Git library) |
| asyncio loops | `6` in `4` modules | not counted | uvicorn servers, agent UI server |
| Locks / acquisitions / Events | `30` in `20` modules / `168` sites in `25` modules / `13` | not counted | |
| `processEvents` / `time.sleep` / `.join` / `.wait` | `15`/`11` · `9`/`7` · `17`/`6` · `25`/`16` (calls/modules) | not counted | |

### 3.2 Lifecycle attribution of the `14` `QThread` subclasses

| Subclass | File | Created per | Cancellation (summary; full model in `PYPOST-1616` §7.2) |
| --- | --- | --- | --- |
| `RequestWorker` | `core/qt/worker.py:23` | HTTP send | Stop flag; retry backoff polls every `0.1 s` (`request_service.py:210`–`230`); post-script unbounded (`F-P2-002`) |
| `CollectionStorageWorker` | `core/qt/collection_storage_worker.py:12` | Startup or reload | None (`PYPOST-1649`) |
| `EnvironmentStorageWorker` | `core/qt/environment_storage_worker.py:14` | Encrypted env load or save | None (`PYPOST-1649`) |
| `EncryptionMigrationWorker` | `core/qt/encryption_migration_worker.py:18` | Settings migration | None (`PYPOST-1649`) |
| `PasteJsonFormatWorker` | `ui/widgets/paste_json_worker.py:14` | Paste over `100 KB` (`code_editor.py:33`) | Result discarded if stale |
| `ResponseMaskWorker` | `ui/widgets/response_mask_worker.py:19` | `50`–`100 KB` masked JSON | `requestInterruption` |
| `FoldScanWorker` | `ui/widgets/fold/fold_worker.py:21` | Each scan `≥ 500 KiB` | `requestInterruption`, checked every `1024` chars (JSON) or once per YAML document |
| `WebSocketProbeRunner` | `core/qt/websocket_probe_runner.py:184` | MCP WebSocket tool call | Deadline (`PYPOST-1649`) |
| `WebSocketStreamExportWorker` | `core/qt/websocket_stream_export_worker.py:23` | Export | None (`PYPOST-1649`) |
| `CollectionImportParseWorker` | `core/qt/collection_import_parse_worker.py:38` | Import file | Progress checkpoint |
| `LibraryOperationWorker` | `core/qt/library_operation_worker.py:19` | Git operation | `CancellationTokenSource` → process-tree terminate |
| `McpClientOutboundWorker` | `ui/presenters/mcp_client_worker.py:19` | MCP client call | Timeouts `3/10/25 s` (`mcp_client_service.py:20`–`22`) |
| `CollectionFetchWorker` | `ui/workers/collection_fetch_worker.py:18` | Library collection fetch | per `PYPOST-1616` §7.2 |
| `ManifestDiscoveryWorker` | `ui/workers/manifest_discovery_worker.py:18` | Manifest discovery | per `PYPOST-1616` §7.2 |

### 3.3 `threading.Thread` sites (`13`)

| Site | Role | Lifetime |
| --- | --- | --- |
| `agent/attach_ipc.py:296` | Agent attach accept loop | Session |
| `agent/attach_ipc.py:353` | One thread per attach client (`listen(5)` at `:280`) | Per client |
| `agent/ui_actions_mcp.py:372` | Agent UI uvicorn server | Session |
| `core/history_manager.py:87` | Deferred history load | Once |
| `core/history_manager.py:321` | Coalesced history save | Per save burst |
| `core/mcp_process_supervisor.py:145` | Supervisor monitor (`0.05 s` tick) | Supervisor |
| `core/mcp_process_supervisor.py:580` | Pipe demux, one per worker | Per worker |
| `core/mcp_process_supervisor.py:1077` | Auto-restart attempt | Per restart |
| `core/mcp_server_registry.py:539` | Reconfiguration watcher | Per reconfigure |
| `core/mcp_worker_process.py:265` | uvicorn inside the worker process | Worker |
| `core/metrics_server.py:197` | `/metrics` uvicorn | Session |
| `core/qt/mcp_server.py:151` | MCP proxy uvicorn | Per start |
| `core/qt/mcp_server.py:189` | MCP server uvicorn | Per start (restarted by `F-P1-004`) |

**Leak and zombie exposure:**

- Timed-out joins are handed to `ZombieThreadRegistry`, whose final shutdown is bounded by
  `shutdown(timeout=2.0)` (`zombie_thread_registry.py:190`; the doc agrees).
- Raw joins and missing `QThread` cancellation are `PYPOST-1649`.
- Unsafe `QThread` disposal is `PYPOST-1646`.
- This audit found no thread that can outlive its owner without a bounded join or a registry
  hand-off. The exception is `RequestWorker` while it runs a post-request script (`F-P2-002`).

---

## 4. Main-Thread Inventory (`AC-4`)

One row per main-thread site found by Phases 2–8.

- **Time** is measured (`MS-n`) where the logic is Qt-free. Otherwise it is a code-analysis range.
- **Band** follows `M-5`.
- **Hop list:** each site's proof chain to the main thread is in its card, or given inline here.

| # | Site | Trigger (hop) | Dimension | Guard | Time | Band | Outcome |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `fold_controller.py:189`–`205` `scan_text` | `display_response` → `ensure_scanned` (`response_view.py:419`, `:464`, `:473`, `:477`); `stream_view.py:552`; `mcp_result_view.py:143` | payload bytes | Sync below `512,000` chars; none above (worker) | XML `500 KB` **`3,695 ms`**; compact JSON `505 KB` **`1,016 ms`**; pretty JSON `505 KB` `797 ms`; YAML `500 KB` `455 ms`; XML `100 KB` `164 ms` (`MS-1`) | `≥ 1 s` | `F-P1-001` |
| 2 | `format_detector.py:16`–`95` `detect_body_format` | `response_view.py:391`, `stream_view.py:544`, `mcp_result_view.py:126` | payload bytes | Skipped only for JSON/YAML/XML `Content-Type` | YAML `1 MB` **`1,042 ms`**, `10 MB` **`11,773 ms`**; text log `10 MB` **`3,895 ms`**; JSON `50 MiB` `233 ms`; XML `10 MB` `172 ms` (`MS-2`); YAML peak `73×` input, computed `3.57 GiB` at `50 MiB` | `≥ 1 s`; computed memory failure (P0) | `F-P0-001` |
| 3 | `collection_import_actions.py:685`–`700` plan + apply + persist | `CollectionImportParseWorker.parse_completed` (queued) → `_on_parse_completed` `:625` → `_finish_import` `:676` | import bytes | None | `10 MB` **`3,805 ms`**; `2.5 MB` `482 ms` (`MS-6`, Qt-free part only) | `≥ 1 s` | `F-P1-002` |
| 4 | `mcp_client_presenter.py:435`–`464` (`_on_invoke_ok` → `_parse_invoke_payload` `json.loads` `:518` → `_sanitize_invoke_payload` `:562`–`587`) + `mcp_result_view.py:99`–`144` | Outbound worker result (queued) → `set_invoke_result` (`mcp_client_tab.py:271`–`279`) → `set_result` | payload bytes | None (no response cap) | `50 MiB` lower bound **`3,401 ms`** (`MS-2`; excludes `_sanitize_invoke_payload`) + **`1,206 ms`** `sanitize_text` pass (review round) ≈ `4.6 s`; `10 MB` `465 ms` (lower bound); `1 MB` `41 ms` (lower bound); all before `setPlainText` | `≥ 1 s` | `F-P1-003` |
| 5 | `qt/mcp_server.py:242`–`258` `update_tools` restart; `:193`–`233` `stop_server` | Restart: `request_saved` (`main_window_signals.py:77`) → `refresh_tools` (`mcp_controls_presenter.py:211`) → `refresh_collection` (`mcp_server_registry.py:582`) → `update_tools` (`:707`). Stop: `mcp_server_controller.py:333` → `registry.stop` (`:303`) | MCP server count | Join `2.0 s`; port wait `10 s` | `M-5` timeout value: Stop `2.0 s`; restart `12 s` per server (reached with a connected SSE client, verified from code) | `≥ 1 s` | `F-P1-004` |
| 6 | `mcp_server_registry.py:258` `start_enabled` (process mode) | `maybe_complete_startup_restore` (`main_window.py:175`/`182`) | MCP server count | `start_timeout` `15 s` each, serial | `M-5` timeout value `15 s` per worker (measured floor `N × 0.37 s`, `MS-10`) | `≥ 1 s` | `F-P2-001` (−1, non-default mode) |
| 7 | `tabs_presenter.py:1068`–`1072` → `curl_generator.py:89` YAML → JSON | Copy as cURL action | payload bytes | None | `1 MB` **`1,008 ms`**; `256 KB` `251 ms` (`MS-7`) | `≥ 1 s` | `F-P2-003` |
| 8 | `tabs_presenter_worker.py:196`–`207` chunk flush | Queued `chunk_received` → 33 ms single-shot timer | payload bytes | Debounce restarted on every chunk | `[38.5 ms, unknown]` per flush at `50 MiB`: `encode` `7.6 ms` (`MS-2`) + `toPlainText` proxy `30.9 ms` (review round) + `append_body` (Qt, unknown) | `< 100 ms` (low) | `F-P3-001` |
| 9 | `response_view.py:153`–`259` search | Keystroke (immediate `≤ 100 KB`; `250 ms` debounce above) | payload bytes | Count cap `1,000`, index cap `10,000` (large docs only) | No-match query, `50 MiB`: `[370 ms, unknown]` = copy proxy `30.9 ms` + 2 × find proxy `169.8 ms` (review round); `10 MB` ≈ `74 ms`; single match near the end (3 passes): ≈ `540 ms` / `110 ms` | `100 ms – < 1 s` (low) | `F-P2-004` |
| 10 | `storage.py:107`–`113` `save_collection` | Save (`request_manager.py:112`, `:134`, `:150`, `:195`, `:222`) | request count | None | `1,000` requests: median `42 ms` (`2.3`–`84.4`) (`MS-5`) | `< 100 ms` | `F-P3-002` |
| 11 | `collections_presenter.py:250`–`262` full rebuild | `refresh_tree` when ids change (import `:698`, delete, library refresh) | request count | Incremental path only for unchanged ids | `[6.8 ms, unknown]` at `5,100` items (`QStandardItem` proxy, review round; view and icons excluded) | `< 100 ms` (low) | `F-P3-003` |
| 12 | `env_presenter.py:245`–`247` sync load | Startup (`main_window.py:160`) and every `collections_changed` (`main_window_signals.py:37`) | environment count | Async only with encryption on | `load_environments`: `0.35 ms` (10), `1.64 ms` (100), `13.6 ms` (1,000) environments × 50 variables (review round) | `< 100 ms` | `F-P3-004` |
| 13 | `library_presenter.py:1006`–`1070` `cancel_all_operations` | Library dialog close (`library_dialogs.py:756`, `:766`) | active Git ops | Shared `1,000 ms` deadline | `M-5` timeout value `1,000 ms` (typical: within the `0.5 s` SIGTERM grace) | `≥ 1 s` | `F-P1-005` |
| 14 | `history_manager.py:154`, `:137` → `_ensure_loaded` `:194` → `_wait_for_pending_load` `:180`–`185` | History Clear/Delete while the deferred load runs | history body bytes | Join `5,000 ms` | `M-5` timeout value `5,000 ms` (load being waited on: `58 ms` at `500 × 100 KB`, `MS-7`) | `≥ 1 s` | `F-P1-006` |
| 15 | `config_manager.py:75`–`89` `save_config_strict` | Debounced UI state `300 ms` (`state_manager.py:29`) | settings size | Debounce | median `2.9 ms` (`0.9`–`27.1`), `4,645` B (`MS-7` add-on) | `< 100 ms` | Compliant (scorecard: Regressed, fsync) |
| 16 | `style_manager.py:52`–`70` `.qss` scan | `MainWindow` init (`main_window.py:93`) | style count (`2` files) | Constant | constant | `< 100 ms` | Compliant |
| 17 | `response_view.py:463`–`470` JSON pretty-print `< 100 KB` | `display_response` | payload bytes | `100 KB` guard | `1 MB` `5.8 ms`, so `< 1 ms` at `100 KB` (`MS-2`) | `< 100 ms` | Compliant |
| 18 | `response_view.py:449` sync mask `< 50 KB` | `display_response` with hidden fields | payload bytes | `50 KB` guard, worker to `100 KB` | `50 KB` `2.5 ms`; `100 KB` `5.7 ms` (`MS-3`) | `< 100 ms` | Compliant |
| 19 | `stream_view.py:801`–`804` stream search | Keystroke (no debounce) | retained bytes | Retention `64 MiB` / `5,000` | `5,000 × 13.4 KB`: `19.1 ms` (`MS-4`, Python predicate only) | `< 100 ms` | Compliant: bounded by retention |
| 20 | `websocket_stream.py` `build_stream_entry` | Each inbound message | message bytes | Incoming cap `8 MiB`; display truncation `256 KiB` | `8 MiB` `1.6 ms`; `100 × 10 KB` `0.43 ms` (`MS-3`) | `< 100 ms` | Compliant |
| 21 | `history_panel.py:194` filter | Keystroke | history entries | `500` cap | `0.016 ms` (`MS-4`) | `< 100 ms` | Compliant |
| 22 | `request_manager.py:50` `apply_loaded_collections` | Async load completion | request count | — | `5,000` requests `0.31 ms` (`MS-5`) | `< 100 ms` | Compliant |

**`processEvents` reentrancy review (`15` calls in `11` modules):**

| Site | Pattern | Bound | Outcome |
| --- | --- | --- | --- |
| `core/qt/environment_storage_gateway.py:89` | Spin-wait in `wait_idle` | `timeout_ms` (`QElapsedTimer`) | `F-P3-006` |
| `ui/presenters/collection_import_actions.py:167`, `:171`, `:293` | Spin-wait in `_wait_idle_until`; flush after teardown | Teardown budget `5,000 ms` (`collection_import_lifecycle_policy.py:35`) | `F-P3-006` |
| `ui/presenters/library_presenter.py:1068` | Flush after the cancel join | One call | `F-P3-006` |
| `ui/main_window.py:419` | Flush after the settings dialog closes | One call | `F-P3-006` |
| `ui/widgets/fold/fold_worker.py:64`, `ui/widgets/response_mask_worker.py:73` | `wait()` overridden to pump events | Caller timeout | `F-P3-006` |
| `core/websocket_mcp_tools.py:255` | Pump while waiting for the probe | `eff_dur + 3000 ms` | Covered by `PYPOST-1621` |
| `agent/lifecycle.py:168`, `:194`, `:242`; `agent/ui_actions.py:97`; `agent/ui_actions_mcp.py:160`; `agent/ui_wait.py:81` | Agent sidecar flushes (`:168` after `window.show()`) and a deadline loop | One call, or `timeout` | Agent-driven test tooling; no crash shown. Included in `F-P3-006` |

No reentrancy crash or deadlock is shown for any site, so rule 5 applies: `P3` hygiene. The
`test_env_dialog.py` native crash and the `test_response_search_flow_integration.py` deleted-object
errors (Phase 0) are test lifecycle failures under `PYPOST-1636`. They are not evidence about these
sites.

---

## 5. Large Payload Handling (`AC-2`)

### 5.1 Per transport

| Transport | Bound | Copies (`M-8`) | Main-thread steps | Verdict |
| --- | --- | --- | --- | --- |
| HTTP (`F-1`) | `DEFAULT_MAX_RESPONSE_BYTES = 52_428_800` (`http_client.py:42`), configurable (`settings.py:163`), passed at `tabs_presenter.py:863` | Worker: chunks → `list[str]` → join (`http_response_body_reader.py`), 2 transient `encode` copies (`http_client.py:388`, `:396`). Main: body `str`, `QString` at `setText`, `toPlainText` per fold scan or search | `detect_body_format` (row 2), fold scan below `512,000` chars (row 1), pretty-print below `100 KB`, search | Cap effective. Measured `64 MiB` input stops at `50 MiB`: `30.5 ms`, peak `104.9 MB` = `2.0×`. Display steps → `F-P1-001`, `F-P0-001` |
| SSE / chunked (`F-2`) | Same cap; the SSE probe stops at `5` events and `10 s` (`http_sse.py`) | One queued `chunk_received(str)` per chunk (`core/qt/worker.py`), buffered per tab | Flush: `append_body` + `toPlainText` + `encode` of the whole document (`tabs_presenter_worker.py:204`–`206`) | `F-P3-001` |
| WebSocket (`F-3`) | Incoming `8 MiB` (`websocket_transport.py:167`), retention `5,000` / `64 MiB`, display truncation `256 KiB`, sessions `8` (`settings.py:164`–`172`) | Raw text masked, then truncated (`build_stream_entry`); retained entry ≤ `256 KiB` display text | Entry build `1.6 ms` at `8 MiB`; the detail pane runs `detect_body_format` + `setPlainText` + `ensure_scanned` on ≤ `256 KiB` (`stream_view.py:531`–`552`) | Retention compliant. The detail pane inherits `F-P1-001`/`F-P0-001` up to `256 KiB` (XML `256 KiB` scan ≈ `1.07 s`, interpolated from `MS-1` quadratic scaling) |
| MCP result (`F-4`) | **None** (`mcp_client_service.py:134` serializes any result; timeouts only) | `body` str → `json.loads` (`_parse_invoke_payload`, `mcp_client_presenter.py:518`) → `_sanitize_invoke_payload` copy of every text block (`:562`–`587`) → content lines → join → second `sanitize_text` → `detect_body_format` parse → `json.loads` + `dumps(indent=2)` → `QString` | All of the above (`_on_invoke_ok` `:435`–`464` → `set_invoke_result` → `mcp_result_view.py:99`–`144`) | `F-P1-003` |

### 5.2 Scaling table (median ms, `MS-2`/`MS-3`; peak bytes from the separate `tracemalloc` pass)

Cell markers:

- **NM** = not measured. The reason and a linear extrapolation from the nearest measured size
  (per-MB rate in brackets) follow the marker.
- **n/a** = the size cannot reach that step.
- **CAP**: the HTTP path stops at the `50 MiB` cap (`http_client.py:42`), so the `64 MiB` column
  applies only to the uncapped MCP path (`F-P1-003`).
- **PLAN**: the size was not in the `MS-2`/`MS-3` size plan.

| Step | `100 KB` | `1 MB` | `10 MB` | `50 MiB` | `64 MiB` input |
| --- | ---: | ---: | ---: | ---: | ---: |
| `read_streamed_body` + 2 `encode` (worker) | NM, PLAN: ≈ `0.03` [`0.31 ms/MB`] | NM, PLAN: ≈ `0.3` | `3.1` | `31.9` (peak `104.9 MB`) | `30.5` (stops at cap) |
| `detect_body_format`, JSON body, non-JSON type | `0.23` | `2.6` | `36.6` (peak `32.9 MB`) | `233.3` | n/a on HTTP (CAP); MCP: NM, PLAN: ≈ `300` [`4.4 ms/MB`] |
| `detect_body_format`, YAML body | `98.0` (peak `7.9 MB`) | `1,042` (peak `78.9 MB`) | `11,773` (peak `767.0 MB`) | NM: one run would exceed the `30 s` per-run stop, and computed peak ≈ `3.83 GB` (`73.1×`, `F-P0-001`) exceeds `RLIMIT_DATA`: ≈ `59,000` [`1.12 s/MB`] | n/a on HTTP (CAP); MCP: NM, same reason, ≈ `75,000` |
| `detect_body_format`, text log | NM, PLAN: ≈ `37` [`0.37 s/MB`] | `378` (peak `21.0 MB`) | `3,895` | NM, PLAN: ≈ `19,500` | n/a on HTTP (CAP); MCP: NM, PLAN: ≈ `25,000` |
| `detect_body_format`, XML body | NM, PLAN: ≈ `1.4` [`13.8 ms/MB`] | `13.8` | `171.5` (peak `140.8 MB`) | NM, PLAN: ≈ `860` (computed peak ≈ `700 MB`) | n/a on HTTP (CAP); MCP: NM, PLAN: ≈ `1,100` |
| `json.loads` + `dumps(indent=2)` | NM, PLAN: ≈ `0.6` [`5.8 ms/MB`] | `5.8` | `68.2` (peak `45.6 MB`) | `396.9` | n/a on HTTP (pretty-print only below `100 KB`); MCP: NM, PLAN: ≈ `510` |
| `sanitize_text` | `1.5` | `16.0` | `181.4` (peak `59.3 MB`) | `1,206` (review round) | n/a on HTTP display; MCP: NM, PLAN: ≈ `1,540` [`23 ms/MB`] |
| MCP result pipeline (Qt-free part, lower bound: excludes `_sanitize_invoke_payload`) | `4.0` | `41.2` | `464.7` (peak `76.7 MB`) | `3,401` | NM, PLAN: ≈ `4,350` [`65 ms/MB`], plus ≈ `1,540` presenter sanitize |
| Size label `encode` per flush | NM, PLAN: ≈ `0.002` [`0.15 ms/MB`] | NM, PLAN: ≈ `0.02` | `0.23` | `7.6` | n/a: the streamed document stops at the `50 MiB` cap |

Memory amplification (`tracemalloc` peak over input) reaches `10×` or more on three detection
steps, all transient and on the main thread:

| Step | Amplification | Inputs |
| --- | ---: | --- |
| YAML detection | `73.1×` | `766,968,291` B / `10,485,882` B at `10 MB` |
| Text-log detection, which runs the YAML parser | `20.0×` | at `1 MB`; `10 MB` memory not measured |
| XML detection | `13.4×` | `140.8 MB` / `10.5 MB` |

All three are inside `F-P0-001`, which is rated higher. Every other step in the § 5.2 measurement
table stays below `10×` at the `10 MB` profile; the YAML fold scan (`61×`, § 6.1, `F-P1-001`) is rated
separately.

---

## 6. Folding, Editor Scanners, and Search (`AC-3`)

### 6.1 Flow cards (`M-9`)

| Flow | Thread | Trigger | Debounce / coalescing | Cap / threshold | Scaling | Measured | Doc |
| --- | --- | --- | --- | --- | --- | --- | --- |
| JSON fold scan | Main below `512,000` chars, worker above | Response load, stream entry, MCP result, text change | `200 ms` timer (`fold_controller.py:14`), but `ensure_scanned` runs immediately; generation counter | `500 KiB` sync threshold | **`O(n · b)`** (`b` = brackets): `line_at_offset` = `text[:offset].count("\n")` (`scan_utils.py:9`–`10`) at `json_structure_scanner.py:119`, `:128`, `:144`, `:159` | `100 KB` `40.0`; `505 KB` `797`; `1 MB` `3,429`; `10 MB` > `180,000` (bound hit) | `background_folding_scanner.md`: values Conform; cost Undocumented |
| Compact JSON fold scan | Same | Same | Same | Same | Same (more brackets per byte) | `100 KB` `48.6`; `505 KB` `1,016` (`0` multiline regions) | Same |
| XML fold scan | Same | Same | Same | Same | **`O(n · t)`** (`t` = tags): `xml_structure_scanner.py:82`, `:92` | `100 KB` `164`; `500 KB` `3,695`; `1 MB` `16,067` | Same |
| YAML fold scan | Same | Same | Same | Same | `O(n)`, about `0.93–1.1 s/MB`, pure-Python `SafeLoader` `compose_all`; interrupt checked **once per document** | `100 KB` `93`; `500 KB` `455`; `1 MB` `982` (peak `64.2 MB` = `61×`); `10 MB` `11,570` | Doc says per-document interrupt (Conforms); cost Undocumented |
| Fold visibility | Main | After each scan | — | — | `O(blocks)` `setVisible` loop (`fold_controller.py:138`–`170`) | Qt, unmeasured | — |
| Format detection | Main | Every display | — | Header short-circuit only | `O(n)` parse, YAML pure Python | Section 5.2 | Undocumented |
| Response search | Main | Keystroke | `250 ms` only above `100 KB` (`response_view.py:46`, `:82`–`85`) | Count `1,000`, index `10,000` (large docs) | 2 full `QTextDocument.find` passes when nothing matches; 3 when the only match is near the end | Proxy, no match: `[370 ms, unknown]` at `50 MiB`, ≈ `74 ms` at `10 MB`; single late match ≈ `540 ms` / `110 ms` (`F-P2-004`) | `response_search.md`: Conforms (`100 KB`, `250 ms`, `1000+`) |
| Stream search | Main | Keystroke | **None** (`stream_view.py:766`, `:801`) | Retention cap | `O(retained bytes)`, lowercasing per entry (`StreamQuery.matches`) | `19.1 ms` at the `64 MiB` budget | `websocket_architecture.md`: not stated |
| History filter | Main | Keystroke | None | `500` entries | `O(500)` | `0.016 ms` | — |
| Variable autocomplete | Main | Keystroke | — | `candidate_limit` `30` (`variable_autocomplete_line_edit.py:117`) | Prefix trie (`:41`–`49`) | — | `variable_autocomplete_performance.md`: Conforms |
| Strict render fallback | Worker | Render failure | — | One cached template (`template_service.py:183`–`217`) | Linear in placeholders | — | `strict_rendering_performance.md`: Conforms |
| Paste formatting | Main below `100 KB`, worker above | Paste | — | `100 KB` (`code_editor.py:33`) | `O(n)` | `< 1 ms` at `100 KB` (from `MS-2` `pretty_json`) | — |
| Collection tree search | — | — | — | — | No tree search or filter exists (`grep QSortFilterProxyModel` finds only `library_manager_panel.py` and `stream_view.py`) | — | — |

### 6.2 Doc conformance (`doc/dev/`)

| Document | Claim | Code | State |
| --- | --- | --- | --- |
| `background_folding_scanner.md:315`–`316` | `200 ms` debounce, `500 ms` teardown | `fold_controller.py:14`, `:288` | Conforms |
| `response_search.md:64`–`75` | `100 KB` threshold, `250 ms` debounce, `1000+` cap | `response_view.py:43`–`46` | Conforms |
| `response-streaming-display.md:15`, `:27`, `:52` | "Debounce interval (default 33)", coalesces fast chunks | `tabs_presenter_worker.py:182`–`194` | Conforms (the doc describes the debounce that `F-P3-001` questions) |
| `variable_autocomplete_performance.md` | Trie, limit `30` | `variable_autocomplete_line_edit.py:41`–`123` | Conforms |
| `strict_rendering_performance.md` | One cached template on failure | `template_service.py:183`–`217` | Conforms |
| `mcp_integration.md:113` | `asyncio.Semaphore` per server (`PYPOST-759`) | `mcp_server_impl.py:53`, `:125`, `:151` | Conforms |
| `zombie_thread_registry.md:18`, `:39` | `shutdown(timeout=2.0)` | `zombie_thread_registry.py:190` | Conforms |
| `collection_tree_performance.md:22`, `:28`, `:57` | `refresh_tree()` "clears and rebuilds the entire model"; Save → full model | `collections_presenter.py:248`–`250` tries the incremental path first (`PYPOST-758`) | **Drift** → `F-P3-005` |
| `performance_audit.md:19`–`57`, `:101`–`118` | `4` QThread modules; thread model lists `5` QThread workers; "HTTP response body: None (P1)"; startup `load_collections` on Main (P1) | `14` subclasses, process mode, executor, `50 MiB` cap, async load | **Drift** → `F-P3-005` (refreshed in Step 8) |

---

## 7. MCP Multi-Server (`AC-5`)

| Operation, `10` servers | Thread mode (default, `settings.py:141`) | Process mode (non-default) |
| --- | --- | --- |
| Start (`start_enabled`, `mcp_server_registry.py:258`) | Serial loop, but each `start` only starts a uvicorn thread (`qt/mcp_server.py:189`): non-blocking | Serial; each `start` holds `_reconfiguration_lock` and spawns a `spawn`-context process, then `_wait_started` (≤ `15 s`, `mcp_process_supervisor.py:312`, `:548`) on the calling (GUI) thread → `F-P2-001`. Lock part: `PYPOST-1647` |
| Stop all (`stop_all`, `:383`) | `ThreadPoolExecutor(min(N, 16))`, `10 s` timeout: parallel | Serialized by `_reconfiguration_lock` → Covered by `PYPOST-1647` |
| Reconfigure (tool-set change) | `update_tools`: stop (`adaptive_thread_join`, `2.0 s`) + port wait (`10 s`, `50 ms` polls) + start, on the GUI thread, serial per bound server → `F-P1-004` | `runner.update_tools` over IPC (`mcp_server_registry.py:632`) |
| Stop one server (UI Stop) | `stop_mcp_server` (`mcp_server_controller.py:327`–`333`) → `stop_server` join ≤ `2.0 s` on the GUI thread; the join runs out its `2.0 s` with a connected SSE client → `F-P1-004` | `registry.stop` under `_reconfiguration_lock` (`mcp_server_registry.py:303`–`310`) → `PYPOST-1647` |
| Inbound call queueing | `asyncio.Semaphore(4)` per server (`mcp_server_impl.py:53`), `run_in_threadpool` | Same, inside each worker |
| Supervision cost | — | Monitor tick `0.05 s`, memory sample `1.0 s`, heartbeat `2 s` / timeout `5 s`, stop budget `2.0 s`: `O(N)` per tick, trivial at `N = 10` |
| IPC sizes (`MS-8`) | — | `100` tools × `1 KB`: `114 KB`, `0.18 ms`; `1,000 × 1 KB`: `1.14 MB`, `2.1 ms`; `1,000 × 10 KB`: `10.35 MB`, `3.6 ms`. Tool results do not cross IPC |
| Graceful shutdown | uvicorn `Config` without `timeout_graceful_shutdown` (`qt/mcp_server.py:321`; uvicorn default `None`): open client connections hold shutdown until the join times out | Same in the worker |

**Isolation verdicts (`M-12`):**

| Shared resource | Verdict | Worst case to other servers / GUI |
| --- | --- | --- |
| GUI thread, thread mode start | Isolated | — |
| GUI thread, Stop and tool-set change | Bounded interference | GUI `2 s` per Stop, `12 s` per restarted server (`F-P1-004`) |
| GUI thread, process-mode start | Bounded interference | GUI `15 s × N` (`F-P2-001`) |
| Registry `_reconfiguration_lock`, process mode | Bounded interference | Covered by `PYPOST-1647` |
| Call-concurrency slots (`4` per server) | Isolated across servers; Bounded interference within a server (a slow tool holds a slot until its HTTP `request_timeout`) | Per server only |
| `stop_all` executor slots | Bounded interference | `10 s` |
| Supervisor monitor thread, IPC pipes | Isolated (one demux thread and pipe per worker, `mcp_process_supervisor.py:580`) | — |

The baseline MCP stress tests passed: `test_mcp_multiserver_stress_10x.py` and
`test_mcp_process_stress_10x.py`.

---

## 8. Git Library (`AC-6`)

| Aspect | Evidence | Verdict |
| --- | --- | --- |
| Timeouts | `git_service.py`: network operations `30 s` (`default_timeout`), local operations `5 s`, `communicate(timeout=t)` | Compliant |
| Cancel-to-stop (`M-10`) | Token → `_terminate_process_tree`: SIGTERM, `0.5 s` grace, then SIGKILL. Upper bound ≈ `0.5 s` + process exit | Compliant (bounded, `< 10 s`) |
| UI cancel | `cancel_operation` is non-blocking. Dialog-close teardown `cancel_all_operations` waits ≤ `1,000 ms` total on the GUI thread (`library_presenter.py:54`, `:1043`–`1070`), then `processEvents` | `F-P1-005` (`M-5`: `1,000 ms`); `F-P3-006` (pump) |
| Main-thread exposure of status | GUI calls use `refresh_status_async` (`library_dialogs.py:617`; `library_presenter.py:406`, `:1128`). The synchronous `refresh_status`/`select_library(refresh=True)` path (`:454`, `:468`) is used only by the synchronous API methods (`pull_library` `:618`, `commit_library` `:661`, `push_library` `:703`, `clone_library` `:770`, `switch_branch` `:795`). None of these has a caller outside the presenter (`grep` over `pypost/`) | Isolated |
| Status cost (worker) | `_last_modified` (`library_manager_service.py:304`–`313`): `rglob("*")` walks `.git` before filtering it out, then `stat` per file; plus a `git status` subprocess (`:265`–`266`) | `MS-9`: `1,000` content + `1,000` `.git` files `100.2 ms`; `5,000` + `5,000`: `170.0 ms`. Worker, no criterion → compliant (observation: skipping `.git` would cut the walk) |
| Discovery scaling | `discover_manifest` probes a fixed candidate list: `O(1)` | Compliant |
| Isolation (`M-12`) | One `LibraryOperationWorker` per operation (`library_presenter.py:960`); no shared lock across libraries | Isolated between operations; GUI thread Bounded interference (`1 s`) only at dialog close (`F-P1-005`) |

---

## 9. Startup (`AC-7`)

### 9.1 GUI critical path to first usable window (`M-11`)

| # | Hop | Mode | Dimension | Evidence |
| --- | --- | --- | --- | --- |
| 0 | Import `pypost.main` | sync | module graph | `MS-10`: median `729.5 ms` (`723.9`–`736.1`); `mcp` SDK subtree ≈ `181 ms`, `pypost.core.qt.mcp_server` cumulative `325 ms` (`-X importtime`) |
| 1 | `ConfigManager.load_config` (`main.py:73`) | sync | settings size | small file |
| 2 | `MetricsManager.start_server` (`main.py:85`) | deferred (thread, `metrics_server.py:197`) | — | — |
| 3 | `HistoryManager(defer_initial_load=True)` (`main.py:108`) | deferred | history entries | load on a daemon thread (`main_window_signals.py:98`): `58.3 ms` at `500 × 100 KB` (`MS-7`) |
| 4 | `StorageManager`, `RequestManager(defer_initial_load=True)` (`main.py:114`, `:118`) | sync, no I/O | — | — |
| 5 | `MainWindow` (`main.py:127`): `StyleManager` (`main_window.py:93`) | sync | style count `2` | constant |
| 6 | `load_collections_async` (`main_window.py:159`) | deferred (`CollectionStorageWorker`) | collections | `MS-5`: `100` files / `5,000` requests `32.1 ms` on the worker; GUI apply `0.31 ms` |
| 7 | `env.load_environments` (`main_window.py:160`) | sync when encryption is off | environment count | `F-P3-004` |
| 8 | `apply_settings` (`main_window.py:162`) | sync | — | — |
| 9 | `window.show()` (`main.py:162`), `AgentUiAttachHost` (`:166`, thread), `app.exec()` (`:182`) | first usable window | — | — |
| 10 | `maybe_complete_startup_restore` (`main_window.py:175`, `:182` → `main_window_lifecycle.py:40`–`50`): `restore_tabs`, `restore_tree_state`, `mcp_controller.start_enabled()` | deferred (after the event loop starts) but on the GUI thread | MCP server count | thread mode non-blocking; process mode → `F-P2-001` |

`pypost.ui.main_window` alone imports in `737.4 ms` (median). In-process timing of hops 1–9 needs
a `QApplication` and was not measured (no app launch). Step 7 should add an offscreen startup
budget test (measurement acceptance criterion, `F-P2-001` and `F-P3-004`).

### 9.2 Daemon to ready (`M-11`)

| # | Hop | Mode | Evidence |
| --- | --- | --- | --- |
| 0 | Import `pypost.daemon` | sync | `MS-10`: median `598.9 ms` (`595.0`–`605.0`) |
| 1 | `load_collections_snapshot_strict` (`daemon_runtime.py:105`), `load_environments_snapshot_strict` (`:108`) | sync | comparable to `MS-5` `load_collections` (`32.1 ms` at `5,000` requests) |
| 2 | Metrics listening (`:141`) | deferred (signal) | — |
| 3 | `registry.start_enabled()` (`:151`) | sync loop | thread mode non-blocking; process mode serial ≥ `0.37 s` import per worker (`MS-10` `pypost.core.mcp_worker_process` median `370.5 ms`) |
| 4 | **Daemon ready:** `daemon_ready` log at `daemon_runtime.py:179` (`_check_ready`, once metrics are listening and all enabled servers run) | — | — |

The daemon has no GUI, so its startup serialization affects time-to-ready only. It is a
consequence of `F-P2-001` and is not rated separately.

---

## 10. Storage, Serialization, Import (`AC-7`)

### 10.1 Per data type (`M-7`)

| Data | Reader (thread) | Writer (thread) | Write mode | Atomic | Indent | Measured |
| --- | --- | --- | --- | --- | --- | --- |
| Collections | `storage.py:147` sequential per file (worker at startup; `reload_collections` sync only on the import failure path, `collection_import_apply.py:100`) | `storage.py:107`–`113` (**main**) | full-file per collection | **No** (`open(..., "w")`) | `2` | load `100` files `32.1 ms`; save `1,000`-request file median `42.0 ms`; write amplification `964,419 B / 864 B` ≈ **`1,116×`** for one request edit |
| Environments | `storage.py` load (main when encryption is off; worker when on) | `storage.py:172`–`196` | full-file | Yes (`.json.tmp` + `os.replace`) | — | — |
| History | `history_manager.py:259`–`270` (daemon thread) | `history_manager.py:286`–`296` (daemon thread, coalesced) | full-file snapshot of up to `500` entries | **No** | `2` | load `58.3 ms` (peak `103.1 MB` = `2.0×`); save **`3,401 ms`** (`2,991`–`3,788`) for `51.4 MB`; amplification ≈ **`500×`** per appended entry |
| Settings | `config_manager.py:46` (main, startup) | `config_manager.py:75`–`89` (main, debounced `300 ms`) | full-file | Yes + file and directory fsync | `4` | save median `2.9 ms` |
| Library manifests | `find_and_read_manifest` in `inspect` (worker) | — | — | — | — | worker; not measured |
| MCP server configs | inside settings | inside settings | — | — | — | — |

### 10.2 YAML ↔ JSON (`MS-7`)

`convert_yaml_body_to_object` (pure-Python `SafeLoader`): `100 KB` `96.5 ms`, `256 KB` `251.4 ms`,
`1 MB` `1,008.1 ms` (peak `78.9 MB`). It runs on the worker for sends (`http_client.py:198`) and
on the **main thread** for Copy as cURL (`curl_generator.py:89`) → `F-P2-003`. YAML fold scan and
YAML detection have the same unit cost (section 6). PyYAML's `CSafeLoader` is available in the
venv but unused.

### 10.3 `10 MB` import profile (`MS-6`)

| Stage | Thread | `2.5 MB` (`55` collections, `2,750` requests) | `10 MB` (`217` collections, `10,850` requests) |
| --- | --- | ---: | ---: |
| Parse with the checkpoint parser (GUI path, `on_progress`) | worker | `115.8 ms` | `474.2 ms` (peak `50.3 MB` = `4.6×`) |
| Parse without checkpoint (reference) | — | — | `48.0 ms` |
| `plan_collection_import` + `apply_imported_collections` (incl. `save_collection` per collection), into a `5,000`-request workspace | **main** | `482.3 ms` (`272`–`1,142`) | **`3,805.4 ms`** (`2,785`–`5,055`) |
| `refresh_tree` full rebuild (`collection_import_actions.py:698`) | main | Qt, unmeasured | Qt, unmeasured |

The checkpoint parser costs `≈ 10×` the C parser, but it runs on the worker and makes the import
cancellable: compliant.

---

## 11. `PYPOST-689` Delta (`AC-8`)

### 11.1 Growth (`M-13`)

| `PYPOST-689` row | `PYPOST-689` | Step 4, same definition | Per kLOC now | Notes |
| --- | ---: | ---: | ---: | --- |
| `QThread` modules (`rg -l 'QThread'`) | `4` | `23` files | `0.33` | AST: `14` subclasses |
| `threading.Thread` modules (`rg -l 'threading\.Thread'`) | `3` | `9` files | `0.13` | AST: `13` creation sites in `8` modules |
| `render_string` references (`rg -c`) | `28` | `43` in `12` files | `0.61` | `39` call lines excluding definitions |
| History cap | `500` | `500` (`history_manager.py:26`) | — | unchanged |
| Large-document threshold | `100 KB` | `100 KB` (`response_view.py:43`), plus `50 KB` medium, `500 KiB` fold sync, `100 KB` paste | — | more thresholds |
| MCP activity cap | `100` | `100` (`mcp_activity_log.py:17`) | — | unchanged |
| Template render cost | `0.7 ms` per request (estimate) | not re-measured (`render_string` needs `TemplateService`; out of the `MS-1`–`MS-10` plan) | — | — |
| HTTP body bound | none (P1) | `50 MiB` | — | `R-P1-001` |

### 11.2 Scorecard

| Follow-up | Jira | Finding | `PYPOST-689` level | Jira status | Delta state | Current evidence | Residual finding |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `R-P1-001` | `PYPOST-753` | `P-003` | P1 | Done | **Partially resolved** | HTTP cap `http_client.py:42`, enforced in `read_streamed_body`; `MS-2`: `64 MiB` stops at `50 MiB`, `2.0×` peak. Equivalent path without the fix: MCP client responses (`mcp_client_service.py:134`, no cap) | `F-P1-003` |
| `R-P1-002` | `PYPOST-754` | `P-013` | P1 | Done | **Resolved** | `main.py:118` `defer_initial_load=True`; `main_window.py:159` → `CollectionStorageWorker`; GUI apply `0.31 ms` at `5,000` requests | — |
| `R-P2-001` | `PYPOST-755` | `P-008` | P2 | Done | **Partially resolved** | `response_view.py:405`–`419` skips pretty-print above `100 KB`. Equivalent path without it: `mcp_result_view.py:136`–`137` pretty-prints at any size (`MS-2`: `50 MiB` pipeline `3.40 s`). `mcp_result_view.py` is newer than the landed fix, so not Regressed | `F-P1-003` |
| `R-P2-002` | `PYPOST-756` | `P-006` | P2 | Done | **Resolved** | `sensitive_data_masking_policy.py:28`–`33` uses `ResolvedRequestFields` when present; `request_service.py:257`–`261` passes `resolved=resolved_fields`; re-render only when no resolved fields exist (allowed by the remediation text) | — |
| `R-P2-003` | `PYPOST-757` | `P-014` | P2 | Done | **Resolved** | `collections_presenter.py:357`–`363` → `try_load_async`; the sync branch is used only without a loader | — |
| `R-P2-004` | `PYPOST-758` | `P-009` | P2 | Done | **Partially resolved** | `collection_tree_incremental.py:61`–`80` updates in place when ids and order are unchanged (Save). Structural changes (import, delete, library collection changes) still `clear()` + rebuild (`collections_presenter.py:250`–`262`) | `F-P3-003` |
| `R-P2-005` | `PYPOST-759` | `P-012` | P2 | Done | **Resolved** | `mcp_server_impl.py:53` `Semaphore(4)`; documented `mcp_integration.md:113` | — |
| `R-P2-006` | `PYPOST-760` | `P-011` | P2 | Done | **Partially resolved** (not effective) | Landed as a single-shot `33 ms` timer restarted on every chunk (`tabs_presenter_worker.py:186`–`194`): a debounce, not the "flush at 16–50 ms" throttle in the remediation. A stream with gaps under `33 ms` never flushes until it pauses; each flush copies the whole document. Contrast `websocket_presenter.py:471`–`489` (start only if inactive) | `F-P3-001` |
| `R-P3-001` | `PYPOST-761` | `P-007` | P3 | Done | **Partially resolved** | Histogram recorded in `render_with_jinja` (`template_service_render.py:65`–`88`, used at `template_service.py:105`). The strict-conversion diagnostic render `template_service.py:217` compiles and renders without the metric | None: the residual meets no rubric criterion (metric coverage is not a time, memory, or doc-drift criterion). Noted for the observability owner |
| `R-P3-002` | `PYPOST-762` | blocking table | P3 | Done | **Resolved** | `main.py:108` deferred; `main_window_signals.py:98` `load_async` on a daemon thread; `58.3 ms` at the cap (`MS-7`) | — |
| `R-P3-003` | `PYPOST-763` | `P-010` | P3 | Done | **Resolved** | `response_view.py:322`–`324` returns early above `100 KB` | — |
| `R-P3-004` | `PYPOST-764` | inventory | P3 | Done | **Partially resolved** (not effective) | `performance_audit.md:32`–`57` documents `5` QThread workers and `4` thread roles; the current inventory is `14` subclasses, `13` thread sites, `1` executor, `spawn` processes, and `1` subprocess kind | `F-P3-005` |
| `P-004` retry sleep | — | `P-004` | P2 | unticketed | **Not addressed** | `request_service.py:210`–`230` unchanged: `0.1 s` stop-flag polling, cap `60 s`; worker occupancy still undocumented | None: re-rated compliant (worker; cancel-to-stop ≤ `0.1 s`) |
| `P-005` post-script | — | `P-005` | P2 | unticketed | **Not addressed** | `script_executor.py:92` `exec(script, {}, local_scope)`, no timeout | `F-P2-002` |
| `P-015` history save | — | `P-015` | P3 | unticketed | **Not addressed** | `history_manager.py:286`–`296` full snapshot, `indent=2`; `3.40 s` per save at the cap | `F-P3-002` |
| Config load and save | — | blocking table | P3 | unticketed | **Regressed** | Still on the main thread. Since `PYPOST-1280` (`7eba16f6`, `2026-09-06`) each save adds a file fsync and a directory fsync (`config_manager.py:85`–`89`), which is more work on the same path. Measured median `2.9 ms` (max `27.1 ms`) | None: below every criterion (debounced, constant size) |
| `StyleManager` scan | — | blocking table | P3 | unticketed | **Not addressed** | `style_manager.py:62` globs `2` `.qss` files, constant | None: compliant |
| `load_environments` sync (encryption off) | — | blocking table | P2 if many | unticketed | **Not addressed** | `env_presenter.py:245`–`247`; also re-run on every `collections_changed` (`main_window_signals.py:37`) | `F-P3-004` |
| `wait_idle` + `processEvents` | — | blocking table | P3 | unticketed | **Not addressed** | `environment_storage_gateway.py:75`–`95` unchanged in behaviour since the `PYPOST-693` move (`34b60ecb`) | `F-P3-006` |

**Totals for the `12` follow-ups:** Resolved `6` (`R-P1-002`, `R-P2-002`, `R-P2-003`, `R-P2-005`,
`R-P3-002`, `R-P3-003`), Partially resolved `6` (`R-P1-001`, `R-P2-001`, `R-P2-004`, `R-P2-006`,
`R-P3-001`, `R-P3-004`), Regressed `0`, Not addressed `0`.

**Unticketed (`7`):** Not addressed `6`, Regressed `1` (config save fsync).

### 11.3 New surfaces since `PYPOST-689`

| Surface | Covered in | Findings |
| --- | --- | --- |
| Folding scanners (JSON, YAML, XML) and format detection | 6 | `F-P1-001`, `F-P0-001` |
| WebSocket streams and stream view | 5, 6 | compliant retention; detail pane inherits `F-P1-001`/`F-P0-001` |
| MCP client result view | 5 | `F-P1-003` |
| Multi-server MCP registry, process mode, supervisor | 7 | `F-P1-004`, `F-P2-001`; `PYPOST-1647` |
| Git library | 8 | isolated between operations; `F-P1-005` (dialog-close join) |
| Collection import | 10.3 | `F-P1-002` |
| YAML serialization | 10.2 | `F-P2-003` |
| Daemon | 9.2 | consequence of `F-P2-001` |
| Agent sidecar threads | 3.3, 4 | `F-P3-006`, `F-P3-007` |

---

## 12. Prioritized Findings and Ownership Ledger (`AC-9`)

### 12.1 Summary

| ID | Severity | Title | Component / flow | Owner |
| --- | --- | --- | --- | --- |
| `F-P0-001` | P0 | `detect_body_format` fully parses unlabelled bodies on the main thread (computed memory failure at `50 MiB` YAML) | GUI folding / `F-1`, `F-3`, `F-4` | Immediate blocker (proposed Step 7) |
| `F-P1-001` | P1 | Quadratic fold scan; documents below `500 KiB` scanned on the main thread | GUI folding / `F-1`, `F-3`, `F-4`, `F-5` | Proposed Debt (Step 7) |
| `F-P1-002` | P1 | Collection import plan, apply, and persist on the main thread | GUI import / `F-12` | Proposed Debt (Step 7) |
| `F-P1-003` | P1 | MCP result: no size cap, full-payload passes on the main thread | GUI MCP client / `F-4` | Proposed Debt (Step 7) |
| `F-P1-004` | P1 | MCP server stop and tool-set restart block the main thread | MCP / `F-7` | Proposed Debt (Step 7) |
| `F-P1-005` | P1 | Library dialog close joins Git workers on the main thread | Git library / `F-8` | Proposed Debt (Step 7) |
| `F-P1-006` | P1 | History Clear and Delete join the deferred load on the main thread | GUI history / `F-11` | Proposed Debt (Step 7) |
| `F-P2-001` | P2 | Process-mode `start_enabled` spawns workers serially on the main thread | MCP / `F-7`, `F-9`, `F-10` | Proposed Debt (Step 7) |
| `F-P2-002` | P2 | Post-request script has no timeout; cancel-to-stop unbounded | Core / `F-1` | Proposed Debt (Step 7) |
| `F-P2-003` | P2 | Copy as cURL converts YAML bodies on the main thread | GUI / `F-1` | Proposed Debt (Step 7) |
| `F-P2-004` | P2 | Response search runs uncapped full-document scans on the main thread | GUI / `F-6` | Proposed Debt (Step 7) |
| `F-P3-001` | P3 | Streaming flush debounce never flushes continuous streams; full copy per flush | GUI / `F-2` | Proposed Debt (Step 7) |
| `F-P3-002` | P3 | Full-file, non-atomic rewrites for collections (main thread) and history | Core storage / `F-11` | Proposed Debt (Step 7) |
| `F-P3-003` | P3 | Collection tree full rebuild on structural changes | GUI / `F-11`, `F-12` | Proposed Debt (Step 7) |
| `F-P3-004` | P3 | Synchronous environment load on the main thread (encryption off) | GUI / `F-9`, `F-11` | Proposed Debt (Step 7) |
| `F-P3-005` | P3 | Performance doc drift (`performance_audit.md`, `collection_tree_performance.md`) | Docs | Step 8 refresh + Proposed Debt |
| `F-P3-006` | P3 | Nested `processEvents` spin-waits and flushes | GUI, agent | Proposed Debt (Step 7) |
| `F-P3-007` | P3 | Per-operation thread creation | GUI, agent | Proposed Debt (Step 7) |

### 12.2 Finding cards

#### F-P0-001 — `detect_body_format` fully parses unlabelled bodies on the main thread

- **Severity:** P0. Base P0 on the computed memory-failure criterion (b) (`20-architecture.md`,
  rubric definitions):
  - The measured per-unit cost of the YAML heuristic, as a `tracemalloc` peak over the input
    size, is nearly constant, falling slightly: `76.9×` at `100 KB`, `75.2×` at `1 MB`, and
    `73.1×` at `10 MB`. The `10 MB` figure is `766,968,291` B; its `ru_maxrss` delta is
    `1,145,964` KiB, which is `112×`.
  - At the `50 MiB` size the trigger needs, `73.1 × 52,428,800` B ≈ `3.83 GB` = `3.57 GiB`. The
    falling trend projects to about `71.6×` at `50 MiB` (≈ `3.75 GB` = `3.50 GiB`). That is
    still above `3 GiB`, so the criterion holds at the lowest per-unit figure.

  The main-thread block is also far above the P1 threshold:

  | Body | Size | Time |
  | --- | --- | ---: |
  | YAML | `1 MB` | `1,042 ms` |
  | YAML | `10 MB` | `11,773 ms` |
  | YAML | `50 MiB` | ≈ `59 s` (extrapolated) |
  | Text log | `10 MB` | `3,895 ms` |

  Reachability adjustment: none — default settings. The trigger is a response without a JSON,
  YAML, or XML `Content-Type` (for example `text/plain`) at `50 MiB`, which is within the cap
  and the profile, or an MCP text result (no cap).
- **Component / flow:** GUI folding / `F-1`, `F-3` (detail pane), `F-4`.
- **Driving input dimension:** payload bytes.
- **User-visible impact:** memory failure (computed ≈ `3.57 GiB` transient at `50 MiB` YAML); freeze; wrong format and highlighting for text logs.
- **Evidence:**
  - `format_detector.py:56`–`92` runs `json.loads` on any brace-wrapped body, `ET.fromstring` on
    any angle-wrapped body, and `yaml.safe_load` on any body with a newline and a `:`. There is
    no size guard.
  - Callers on the main thread: `response_view.py:391` (before the `100 KB` branch, so for every
    size up to the `50 MiB` cap), `stream_view.py:544`, and `mcp_result_view.py:126`.
  - `MS-2` (median of 5):

    | Body | Size | Time | Peak memory |
    | --- | --- | ---: | ---: |
    | YAML | `100 KB` | `98.0 ms` | `7.9 MB` |
    | YAML | `1 MB` | `1,042 ms` | `78.9 MB` |
    | YAML | `10 MB` | `11,773 ms` | `767.0 MB` (review-round re-run) |
    | Text log | `1 MB` | `378 ms` | `21.0 MB` |
    | Text log | `10 MB` | `3,895 ms` | not measured (memory pass not in the plan); ≈ `210 MB` at the `1 MB` ratio |
    | JSON | `50 MiB` | `233 ms` | not measured (memory pass not in the plan); ≈ `165 MB` at the `10 MB` ratio (`3.1×`) |
    | XML | `10 MB` | `172 ms` | `140.8 MB` |

  - Lines such as `... status: ok ...` make the whole log a valid YAML mapping, so the log is
    detected as YAML and then gets a YAML fold scan.
- **Bound or guard:** the header short-circuit only; the body heuristics have no size limit.
- **PYPOST-689 delta:** New surface (format detection did not exist in `PYPOST-689`).
- **Cross-audit note:** none. No sibling key touches `format_detector.py`.
- **Remediation direction:**
  - Detect from a bounded prefix and suffix, with no full parse on the main thread above a small
    threshold.
  - Defer a confirming parse to the fold worker.
  - Use `CSafeLoader`.
  - Treat `text/plain` with log-like lines as plain text.
- **Owner:** immediate blocker ticket (P0 remediation expectation), proposed in Step 7; measurement AC: `detect_body_format` peak memory below `2×` input and main-thread time below `100 ms` at `50 MiB`.

#### F-P1-001 — Quadratic fold scan; documents below `500 KiB` scanned on the main thread

- **Severity:** P1 (base P1: measured main-thread blocking `3,695 ms` ≥ `1 s`; reachability
  adjustment: none — default settings, an XML response of `500 KB` with an XML `Content-Type`,
  inside the `1 MB` profile).
- **Component / flow:** GUI folding / `F-1` (response display), `F-3` (stream detail pane), `F-4`
  (MCP result), `F-5`.
- **Driving input dimension:** payload bytes (Response payload row `100 KB`–`10 MB`).
- **User-visible impact:** freeze.
- **Evidence:**
  - `scan_utils.py:9`–`10` `line_at_offset` returns `text[:offset].count("\n")`. That is an
    `O(offset)` slice and count for every opening and closing bracket
    (`json_structure_scanner.py:119`, `:128`, `:144`, `:159`) and tag (`xml_structure_scanner.py:82`,
    `:92`).
  - Documents below `512,000` characters are scanned synchronously
    (`fold_controller.py:189`–`205`). `ensure_scanned` (`:127`–`133`) skips the `200 ms` debounce.
  - Hop: `display_response` (`response_view.py:363`) → `body_view.fold_controller().ensure_scanned()`
    (`:419`, `:464`, `:473`, `:477`) → `_run_scan`. Same hop from `stream_view.py:552` and
    `mcp_result_view.py:143`.
  - `MS-1` (median of 5):

    | Input | Size | Time |
    | --- | --- | ---: |
    | XML | `100 KB` | `164 ms` |
    | XML | `500 KB` | `3,695 ms` |
    | XML | `1 MB` | `16,067 ms` |
    | Compact JSON | `505 KB` | `1,016 ms` |
    | Pretty JSON | `100 KB` | `40 ms` |
    | Pretty JSON | `505 KB` | `797 ms` |
    | Pretty JSON | `1 MB` | `3,429 ms` |
    | Pretty JSON | `10 MB` | process bound hit (`timeout -k 5 180`, exit `124`) |
    | YAML | `500 KB` | `455 ms` |
    | YAML | `10 MB` | `11,570 ms` |

  - Time grows with size squared for JSON and XML (`10×` size → `86×`/`98×` time).
  - Other criteria are also met; the highest level applies (rule 1):
    - The worker path has no main-thread cost, but at `1 MB` XML it delays fold markers by `16 s`.
    - YAML cancel granularity is one document, so a superseded `10 MB` scan runs on for about
      `11.6 s`. That meets the P2 criterion "cancel bounded but > 10 s".
    - The YAML scan's `tracemalloc` peak ratio is `60.96×` at `10 MB`, `61.23×` at `1 MB`, and
      `61.49×` at `100 KB` (`639.2 MB`, `64.2 MB`, and `6.3 MB`). At the `50 MiB` HTTP cap
      these compute to `3.20`–`3.22` GB (`2.98`–`3.00` GiB).
      - Only the `100 KB` ratio crosses `3 GiB`, and only by about `0.08 %`.
      - The `ru_maxrss`-based figure (`80×` at `10 MB`) gives ≈ `3.9 GiB`.
      - This genuine estimate range crosses the line, so the low end (`60.96×`, `2.98 GiB`)
        decides under rule 3: no P0, and P1 stands. The upper estimate is P0, and Step 7
        carries a measurement AC for a peak-memory test at `50 MiB`.
    - A new `FoldScanWorker` is created per scan (`fold_controller.py:213`; see `F-P3-007`).
- **Bound or guard:**
  - The `500 KiB` sync threshold is above the size where the cost passes `100 ms` (XML is already
    `164 ms` at `100 KB`).
  - The worker has no size cap.
- **PYPOST-689 delta:** New surface (folding scanners).
- **Cross-audit note:** `PYPOST-1649` covers the `_cleanup_worker` `wait(500)`
  (`fold_controller.py:288`); the file is the same, but the resource (scan CPU) and trigger
  (display) differ. `PYPOST-1634` covers masking of large bodies; the resource differs.
- **Remediation direction:**
  - Compute line numbers from a single precomputed newline index (`bisect`) or a running counter,
    so that the scan becomes `O(n)`.
  - Lower the synchronous threshold to a measured budget, or always scan off the main thread.
  - Use `CSafeLoader` and per-event interrupt checks for YAML.
  - Add `MS-1` sizes as budget tests.
- **Owner:** proposed Debt item (Step 7); measurement AC: XML and compact JSON at `500 KB` under
  `100 ms` on the main thread.

#### F-P1-002 — Collection import plan, apply, and persist on the main thread

- **Severity:** P1 (base P1: measured `3,805 ms` for the `10 MB` import profile; reachability
  adjustment: none — default settings, the `10 MB` Import file row).
- **Component / flow:** GUI import / `F-12`.
- **Driving input dimension:** import bytes (`10,850` requests), existing request count (`5,000`).
- **User-visible impact:** freeze after the progress dialog finishes.
- **Evidence:**
  - Hop: `CollectionImportParseWorker.parse_completed` (queued to the GUI thread) →
    `_on_parse_completed` (`collection_import_actions.py:625`) → `_finish_import` (`:676`) →
    `plan_collection_import` (`:685`; deep `model_copy` of every incoming request,
    `collection_import.py:210`–`275`) → `apply_imported_collections` (`:687`;
    `apply_loaded_collections` + `save_collection` per collection, `collection_import_apply.py:79`–`95`)
    → `_refresh_tree()` (`:698`; full rebuild, Qt).
  - `MS-6` measured everything before `_refresh_tree`:

    | Import | Median | Range |
    | --- | ---: | --- |
    | `10 MB` | `3,805 ms` | `2,785`–`5,055 ms` |
    | `2.5 MB` | `482 ms` | `272`–`1,142 ms` |

  - The parse itself is on the worker (`474 ms`).
- **Bound or guard:** none on the apply stage.
- **PYPOST-689 delta:** New surface (collection import).
- **Cross-audit note:**
  - `PYPOST-1649` covers worker joins in this file (`:236`, `:273`). The symbol (`_finish_import`)
    and the resource (main-thread CPU and disk) differ.
  - `PYPOST-1640` (import teardown-latency test) is test-suite speed, not this path.
- **Remediation direction:**
  - Run plan and persistence on a storage worker (gateway pattern), then swap the resulting list
    into `RequestManager` on the GUI thread.
  - Insert tree nodes incrementally (see `F-P3-003`).
- **Owner:** proposed Debt item (Step 7).

#### F-P1-003 — MCP result: no size cap, full-payload passes on the main thread

- **Severity:** P1 (base P1: measured lower bound `3,401 ms` at `50 MiB` for the `set_result`
  Qt-free steps, plus a separately measured `1,206 ms` `sanitize_text` pass that stands in for
  `_sanitize_invoke_payload`, so at least `4.6 s` before `setPlainText`; reachability adjustment:
  none — default settings, and `50 MiB` is inside the profile. With no response cap, any MCP
  server that returns a large result reaches the trigger).
- **Component / flow:** GUI MCP client / `F-4`.
- **Driving input dimension:** payload bytes.
- **User-visible impact:** freeze; memory (`76.7 MB` transient peak at a `12.3 MB` wire size).
- **Evidence:**
  - `mcp_client_service.py:134` serializes any result. The only bounds are the timeouts at
    `:20`–`22`.
  - Main-thread hop:
    1. The `McpClientOutboundWorker` result is queued to the GUI thread.
    2. `_on_invoke_ok` (`mcp_client_presenter.py:435`) calls `_parse_invoke_payload` (`:445`),
       which runs `json.loads(body)` (`:518`).
    3. `_sanitize_invoke_payload` (`:562`–`587`) runs `sanitize_text` (`:548`–`553`, with the
       environment values and hidden keys) over every text block and runs
       `_sanitize_json_value` over `structuredContent`.
    4. `set_invoke_result` (`:463`–`464` → `mcp_client_tab.py:271`–`279`) calls `set_result`
       (`mcp_result_view.py:99`).
    5. `set_result` runs the steps below, then `setPlainText` and `ensure_scanned` (`:142`–`143`;
       this hits `F-P1-001` below `500 KiB`):
       - `json.dumps(structured, indent=2)` (`:116`);
       - a second `sanitize_text` on the joined text (`:122`);
       - `detect_body_format` (`:126`);
       - `json.loads` + `json.dumps(indent=2)` (`:136`–`137`).
  - Measurements:
    - `MS-2` `mcp_result` covers `json.loads` + `set_result` Qt-free steps (`1 MB` `41.2 ms`,
      `10 MB` `464.7 ms`, `50 MiB` `3,401 ms`). This is a **lower bound** because it excludes
      `_sanitize_invoke_payload`.
    - That pass, timed as `sanitize_text` over the `50 MiB` body (review round,
      `out/results.jsonl`, case `sanitize 50MiB`), takes `1,206 ms`.
- **Bound or guard:** missing (no byte cap, no large-document guard).
- **PYPOST-689 delta:** residual of `R-P1-001` (`PYPOST-753`) and `R-P2-001` (`PYPOST-755`), both
  Partially resolved (equivalent path without the fix).
- **Cross-audit note:** `PYPOST-1614` and `PYPOST-1634` cover masking; the resource here is
  main-thread time.
- **Remediation direction:**
  - Apply a byte cap equivalent to `max_response_bytes` to MCP client responses.
  - Sanitize once rather than twice.
  - Reuse ResponseView's `100 KB` guard: no pretty-print above it, and formatting on a worker.
- **Owner:** proposed Debt item (Step 7).

#### F-P1-004 — MCP server stop and tool-set restart block the main thread

- **Severity:** P1. Base P1: under `M-5` a bounded wait counts at its timeout. The two triggers
  block the main thread for:
  - a Stop of one server: `2.0 s` (`adaptive_thread_join`);
  - a restart after a tool-set change: `2.0 s` join + `10 s` port wait = `12 s`.

  The code supports reaching these timeouts (Evidence, last item). Reachability adjustment:
  none — default thread mode, a normal UI action, and an MCP client connected over the
  always-mounted transports.
- **Component / flow:** MCP / `F-7`.
- **Driving input dimension:** MCP server count (bound servers are restarted serially).
- **User-visible impact:** freeze on Save (tool-set change) and on Stop.
- **Evidence:**
  - Restart hop: `request_saved` → `mcp_controls.refresh_tools` (`main_window_signals.py:77`;
    `collections_changed` `:38`; deletes `:45`–`46`) → `refresh_collection` for every collection
    (`mcp_controls_presenter.py:211`–`216`) → `manager.update_tools` (`mcp_server_registry.py:707`).
    When `mcp_tools_signature` changes, `update_tools` (`qt/mcp_server.py:242`–`258`) calls
    `stop_server()`, then `_wait_until_port_bindable(10.0)` (`:260`–`275`), then `start_server`.
  - Stop hop: Stop button → `stop_mcp_server` (`mcp_server_controller.py:327`–`333`) →
    `registry.stop` (`mcp_server_registry.py:303`–`310`) → `ThreadServerRunner.stop`
    (`mcp_server_runner.py:86`–`87`) → `stop_server` (`qt/mcp_server.py:193`–`233`, join at
    `:217`–`222` with default `2.0 s`, `cancellation.py:253`).
  - **Mechanism reaching the timeouts (verified from code):**
    1. The app always mounts the legacy SSE transport next to streamable HTTP
       (`mcp_server_impl.py:390`–`398`). An SSE client holds an in-flight `GET` response for its
       whole session.
    2. On `should_exit`, uvicorn calls `connection.shutdown()`. For a response that is not
       complete, this only sets `keep_alive = False` (`uvicorn/protocols/http/h11_impl.py:340`–`345`).
    3. uvicorn then waits while connections exist (`uvicorn/server.py:313`–`319`) under
       `timeout_graceful_shutdown`, which is `None` because `qt/mcp_server.py:321` does not
       set it.
    4. `stop_server` does not set `force_exit`, so the join runs its full `2.0 s` and keeps the
       thread reference (`qt/mcp_server.py:217`–`224`).
    5. `is_running()` stays true (`:235`–`240`), so `_wait_until_port_bindable` sleeps until its
       `10 s` deadline (`:263`–`265`).
    6. The SSE library's own shutdown path does not fire here.
       - The SSE transport uses `sse_starlette` `3.5.0` (`mcp/server/sse.py:49`). Its
         `_shutdown_watcher` (`sse_starlette/sse.py:110`–`147`) ends open streams when it sees
         `AppStatus.should_exit` or the uvicorn server's `should_exit`.
       - It finds the server only through the `SIGTERM` handler (`_get_uvicorn_server`,
         `sse.py:100`–`104`).
       - uvicorn in a worker thread installs no signal handlers (`uvicorn/server.py:332`–`336`),
         and `pypost` also overrides `install_signal_handlers` (`qt/mcp_server.py:331`–`332`; a no-op on uvicorn `0.54.0`, where `capture_signals` is the real gate).
       - The `AppStatus.should_exit` monkey-patch hooks `Server.handle_exit` (`sse.py:216`–`227`).
         `stop_server` sets `should_exit` directly (`qt/mcp_server.py:202`), and `pypost` never
         sets `AppStatus.should_exit`.

    Without a connected client, the stop takes at least `0.1 s`: the `should_exit` poll plus a
    `0.1 s` sleep (`uvicorn/server.py:248`, `:293`).
- **Bound or guard:** join `2.0 s`, port wait `10 s` (bounded; `12 s` per restarted server).
- **PYPOST-689 delta:** New surface (multi-server registry).
- **Cross-audit note:** `PYPOST-1647` covers lock scope around stop and start; here the resource
  (GUI thread) and the triggers (Save, Stop) differ.
- **Remediation direction:**
  - Hot-swap tools without a restart (`register_tools` already updates the impl).
  - Stop and restart on a registry worker with a readiness signal.
  - Set `timeout_graceful_shutdown`, or `force_exit` after a short grace.
  - End SSE streams on stop: set `sse_starlette.AppStatus.should_exit`, which is process-global
    and must be reset before the next start, or signal the stream from `stop_server`.
- **Owner:** proposed Debt item (Step 7); measurement AC: Stop and restart with one connected SSE
  client under `100 ms` of GUI blocking.

#### F-P1-005 — Library dialog close joins Git workers on the main thread

- **Severity:** P1 (base P1: under `M-5`, the shared join deadline of `1,000 ms`
  (`library_presenter.py:54`) is the blocking time, and `1,000 ms` is `≥ 1 s`; reachability
  adjustment: none — default settings, closing or dismissing the Library dialog while a clone,
  pull, push, or status operation runs).
- **Component / flow:** Git library / `F-8`.
- **Driving input dimension:** active Git operations (one shared deadline).
- **User-visible impact:** freeze on dialog close.
- **Evidence:**
  - Hop: `LibraryManagerDialog.closeEvent` or `reject` (`library_dialogs.py:750`–`767`) →
    `presenter.teardown()` (`library_presenter.py:1085`–`1098`) → `cancel_all_operations`
    (`:1006`).
  - `cancel_all_operations` cancels each worker's token, then calls `adaptive_thread_join`
    against `cancel_started + resolved_ms / 1000` (`:1043`–`1062`), then `processEvents`
    (`:1066`–`1068`).
  - Context: by code analysis, the work being waited on usually ends within the `0.5 s`
    SIGTERM grace of `_terminate_process_tree`. Under `M-5`, the rating uses the `1 s` timeout.
- **Bound or guard:** `1,000 ms` shared deadline; the timed-out worker goes to
  `ZombieThreadRegistry`.
- **PYPOST-689 delta:** New surface (Git library).
- **Cross-audit note:** `PYPOST-1649` lists raw joins in other files. This path already uses
  `adaptive_thread_join`; the symbol (`cancel_all_operations`) and the resource (GUI-thread
  time) differ.
- **Remediation direction:** cancel without a join on close, hand running workers to the zombie
  registry immediately, and finish the teardown from `finished` signals.
- **Owner:** proposed Debt item (Step 7).

#### F-P1-006 — History Clear and Delete join the deferred load on the main thread

- **Severity:** P1 (base P1: under `M-5`, the `5,000 ms` join timeout (`DEFAULT_LIFECYCLE_TIMEOUT_MS`)
  is the blocking time; reachability adjustment: none — default settings, a Clear or Delete in
  the history panel while the deferred startup load runs).
- **Component / flow:** GUI history / `F-11`.
- **Driving input dimension:** history body bytes (the load being waited on).
- **User-visible impact:** freeze on Clear or Delete shortly after startup.
- **Evidence:**
  - Hop: `history_panel.py:269` (`clear`) or `:294` (`delete_entry`) → `HistoryManager.clear` or
    `delete_entry` (`history_manager.py:149`–`154`, `:132`–`137`) →
    `_ensure_loaded(DEFAULT_LIFECYCLE_TIMEOUT_MS)` (`:194`–`205`) → `_wait_for_pending_load`
    (`:180`–`185`), which runs `thread.join(timeout)`.
  - Context: the load being waited on measured `58.3 ms` at the `500 × 100 KB` cap (`MS-7`).
    Under `M-5`, the rating uses the `5 s` timeout.
- **Bound or guard:** `5,000 ms` join timeout; `500`-entry cap.
- **PYPOST-689 delta:** related to `R-P3-002` (`PYPOST-762`, Resolved). The deferred load that
  fixed the startup block adds this wait on a different trigger, so this is scored as a new
  finding, not a regression of that path.
- **Cross-audit note:**
  - `PYPOST-1649` covers the teardown join at `history_manager.py:383`–`386`.
  - `PYPOST-1646` covers load-callback fencing.
  - Here the symbol (`_wait_for_pending_load` via `clear` and `delete_entry`) and the trigger
    (a user action, not teardown) differ.
- **Remediation direction:** when the history is not loaded yet, have Clear and Delete call
  `_queue_or_apply_write` (`:207`–`215`) directly, with no join.

  `append` is not a model for this. It also calls
  `_ensure_loaded(DEFAULT_LIFECYCLE_TIMEOUT_MS)` (`:111`) and queues only after that timeout.
  It avoids a GUI freeze only because it runs on the request worker (`request_service.py:325`).
- **Owner:** proposed Debt item (Step 7).

#### F-P2-001 — Process-mode `start_enabled` spawns workers serially on the main thread

- **Severity:** P2 (base P1: under `M-5`, each `_wait_started` counts at its `15 s` timeout, so
  even one worker is `≥ 1 s`; the measured lower bound alone is `N × 0.37 s` = `3.7 s` at `10`
  servers. Reachability adjustment: −1, because the trigger needs the non-default
  `mcp_execution_mode = "process"` (`settings.py:141` defaults to `"thread"`)).
- **Component / flow:** MCP / `F-7`, `F-9` (after first paint), `F-10` (time to ready).
- **Driving input dimension:** MCP server count.
- **User-visible impact:** freeze right after startup; slower daemon ready.
- **Evidence:**
  - Hop: `maybe_complete_startup_restore` (`main_window.py:175`, `:182` →
    `main_window_lifecycle.py:40`–`50`) → `start_enabled` (`mcp_server_registry.py:258`–`262`,
    serial).
  - Each `start` holds `_reconfiguration_lock` (`:286`, `:303`) and spawns a `spawn`-context
    process (`mcp_process_supervisor.py:118`), then `_wait_started(timeout=15.0)` (`:312`,
    `:548`).
  - Per-worker cost: at least the `MS-10` import of `pypost.core.mcp_worker_process` (median
    `370.5 ms`) plus interpreter start and uvicorn bind; `M-5` value `15 s`.
- **Bound or guard:** `start_timeout` `15 s` per worker; no parallelism.
- **PYPOST-689 delta:** New surface (process mode).
- **Cross-audit note:** `PYPOST-1647` covers holding `_reconfiguration_lock` across stop and start;
  the resource here (GUI thread) differs. `PYPOST-1661` (process-mode metrics) limits how
  visible this is in production.
- **Remediation direction:**
  - Spawn workers in parallel off the GUI thread.
  - Report readiness by signal.
  - Do not hold the registry lock across `_wait_started`.
- **Owner:** proposed Debt item (Step 7); measurement AC: an offscreen startup test with `3`
  process-mode servers.

#### F-P2-002 — Post-request script has no timeout; cancel-to-stop unbounded

- **Severity:** P2 (base P1: cancel-to-stop is `unbounded` while the UI stays responsive (`M-10`);
  reachability adjustment: −1, because the trigger needs a non-default per-request `post_script`
  (`models.py:108` defaults to `""`)).
- **Component / flow:** Core request execution / `F-1`.
- **Driving input dimension:** script duration.
- **User-visible impact:** slow cancel. The UI acknowledges the cancel (delivery is fenced) while
  the worker keeps running.
- **Evidence:**
  - Hop: `RequestWorker.run` → `RequestService.execute` → `ScriptExecutor` `exec(script, {},
    local_scope)` (`script_executor.py:92`).
  - There is no timeout, and the stop flag is not checked during `exec`.
  - Tab teardown hands the thread to the zombie registry after a bounded wait
    (`tabs_presenter_lifecycle.py:236`–`245`, `PYPOST-1649`).
- **Bound or guard:** missing.
- **PYPOST-689 delta:** `P-005` (unticketed) — Not addressed.
- **Cross-audit note:** `PYPOST-1627` (`PYPOST-1614` `TD-1`) gates whether imported scripts run
  (trust); the resource here (worker time, cancel latency) differs.
- **Remediation direction:**
  - Run scripts with a deadline: subprocess with kill, or a trace hook that checks the stop flag.
  - Document worker occupancy.
- **Owner:** proposed Debt item (Step 7).

#### F-P2-003 — Copy as cURL converts YAML bodies on the main thread

- **Severity:** P2 (base P1: measured `1,008 ms` for a `1 MB` YAML body; reachability adjustment:
  −1, because the trigger needs non-default request fields `body_type = "yaml"` and
  `yaml_as_json = True` (`models.py:106`–`107`)).
- **Component / flow:** GUI / `F-1`.
- **Driving input dimension:** payload bytes.
- **User-visible impact:** freeze.
- **Evidence:**
  - Hop: `_handle_copy_curl_request` (`tabs_presenter.py:1068`) → `CurlGenerator.generate`
    (`:1072`) → `render_string` + `convert_yaml_body_to_object` (`curl_generator.py:82`–`90`).
  - `MS-7` measured `100 KB` `96.5 ms`, `256 KB` `251 ms`, and `1 MB` `1,008 ms` (peak `78.9 MB`).
- **Bound or guard:** missing.
- **PYPOST-689 delta:** New surface (YAML serialization).
- **Cross-audit note:** none.
- **Remediation direction:** use `CSafeLoader`, and generate on a worker or skip the conversion above
  a size threshold.
- **Owner:** proposed Debt item (Step 7).

#### F-P2-004 — Response search runs uncapped full-document scans on the main thread

- **Severity:** P2. Base P2: the estimate for a query with no match on a `50 MiB` body is
  `[370 ms, unknown]`. For a query whose only match is near the end it is `[540 ms, unknown]`.
  Both low ends are in the `100 ms – < 1 s` band (rule 3). The high
  end is unknown because Qt per-block overhead was not measured, and it may reach P1.
  Reachability adjustment: none — default settings, within the payload profile.
- **Component / flow:** GUI / `F-6`.
- **Driving input dimension:** payload bytes.
- **User-visible impact:** freeze while typing a query on large bodies.
- **Evidence:**
  - Debounced handler `_on_search_text_changed` (`response_view.py:248`–`259`):
    1. One `body_view.find` from the start (`:254`).
    2. `_update_match_count` (`:257` → `:219`–`235`), which calls `_count_matches` (`:174`–`195`).
       That method makes one `toPlainText` copy (`_is_large_document`, `:171`–`172`, `:184`) and
       runs `doc.find` until it gets a null cursor or reaches the `1,000` cap.
  - With no match, `total == 0` returns at `:225`–`227`: one copy and **2** full passes. When the
    only match is near the end, `_current_match_index` (`:197`–`217`, index cap `10,000`) adds a
    third pass, so there is one copy and **3** passes.
  - `_schedule_search_text_changed` (`:237`–`246`) also makes one `toPlainText` copy per
    keystroke, in a separate event before the debounce.
  - **Unit-cost source** (review-round `M-14` proxies, `results_r1.jsonl`; Python C-level
    operations as stand-ins for the Qt calls):
    - `toPlainText` conversion ≈ UTF-16 round trip: `30.9 ms` at `50 MiB`, `2.6 ms` at `10 MB`.
    - One case-insensitive no-match `find` pass (`QTextDocument.find` is case-insensitive unless
      `FindCaseSensitively` is set) ≈ `re.search(IGNORECASE)`: `169.8 ms` at `50 MiB`,
      `35.7 ms` at `10 MB`.
  - Estimates:

    | Query | Formula | `50 MiB` | `10 MB` |
    | --- | --- | ---: | ---: |
    | No match | copy + 2 passes | `30.9 + 2 × 169.8 ≈ 370 ms` | `2.6 + 2 × 35.7 ≈ 74 ms` |
    | Single match near the end | copy + 3 passes | ≈ `540 ms` | ≈ `110 ms` |

    Qt's per-block iteration adds to these figures, so they are a low end, not a ceiling.
- **Bound or guard:** `250 ms` debounce and match caps above `100 KB`; no byte cap.
- **PYPOST-689 delta:** not in `PYPOST-689`'s scope (search existed; it was cited only as the source
  of the threshold).
- **Cross-audit note:** `PYPOST-1636` covers the
  `test_response_search_flow_integration.py` failures (deleted C++ objects in the tests).
- **Remediation direction:** reuse one text snapshot per search, stop counting at the cap for every
  size, and move full scans to a worker for documents above the large threshold.
- **Owner:** proposed Debt item (Step 7); measurement AC: an offscreen `QTextDocument` search
  timing at `10 MB` and `50 MiB` that replaces the proxy figures.

#### F-P3-001 — Streaming flush debounce never flushes continuous streams; full copy per flush

- **Severity:** P3 (base P3: the per-flush low end is `38.5 ms` at the `50 MiB` cap, below
  `100 ms`. It grows with payload bytes and has no guard. The Qt `append_body` cost, and the
  single end-of-stream flush of a starved buffer, are unknown and carry a measurement AC.
  Reachability adjustment: none).
- **Component / flow:** GUI / `F-2`.
- **Driving input dimension:** payload bytes; stream messages per second.
- **User-visible impact:** display starvation during continuous streams; growing per-flush cost.
- **Evidence:**
  - `_on_chunk_received` restarts the single-shot `33 ms` timer on every chunk
    (`tabs_presenter_worker.py:182`–`194`). Under chunk gaps shorter than `33 ms` it never fires,
    so the display does not update until the stream pauses or ends.
  - Each flush runs `append_body`, then `toPlainText()` and `encode` of the whole document
    (`:204`–`206`). Unit costs at the `50 MiB` cap:
    - `encode`: `7.6 ms` (`MS-2` `size_label`);
    - `toPlainText` conversion: `30.9 ms`, using the UTF-16 round-trip proxy (review round,
      `results_r1.jsonl`);
    - `append_body` (Qt text layout): unknown.

    Range per flush: `[38.5 ms, unknown]`.
  - End-of-stream flush: a starved buffer (no gap of `33 ms` or more for the whole stream) is
    appended in one `append_body` call of up to `50 MiB`. Its Qt layout cost is unknown. The
    full-text `display_response` that follows on completion is rated in `F-P1-001` and
    `F-P0-001`.
  - At `100 msg/s` the debounce keeps main-thread occupancy low (one queued signal and a timer
    restart per chunk), so the occupancy criterion is not met.
- **Bound or guard:** the `50 MiB` cap bounds the document; there is no flush interval bound.
- **PYPOST-689 delta:** residual of `R-P2-006` (`PYPOST-760`), Partially resolved (not effective).
- **Cross-audit note:** `PYPOST-1636` covers the native crash seen in
  `test_tabs_presenter_response_display.py::test_error_discards_pending_chunk_flush` (test
  lifecycle). That crash is not evidence for this card.
- **Remediation direction:**
  - Throttle by starting the timer only if it is inactive (as `websocket_presenter.py:471`–`489`
    does).
  - Keep a running byte count instead of copying the whole document.
- **Owner:** proposed Debt item (Step 7); measurement AC: offscreen timing of one `append_body` of
  `10 MB` and `50 MiB` and of a continuous stream at `100 msg/s`.

#### F-P3-002 — Full-file, non-atomic rewrites for collections (main thread) and history

- **Severity:** P3 (base P3: main-thread `save_collection` is below `100 ms` at the `1,000`-request
  profile (median `42 ms`, max `84 ms`) but grows with collection size and has no guard. The
  history save is off the main thread, and its write amplification is a missing bound below the
  P2 thresholds. Reachability adjustment: none).
- **Component / flow:** Core storage / `F-11`.
- **Driving input dimension:** request count; history body bytes.
- **User-visible impact:** freeze on Save (small); disk churn; a truncated file if the process dies
  mid-write.
- **Evidence:**
  - `storage.py:107`–`113`: `open(file_path, "w")` + `model_dump_json(indent=2)`, called on the
    main thread from `request_manager.py:112`, `:134`, `:150`, `:195`, `:222`. Write
    amplification ≈ `1,116×` for a one-request edit (`MS-5`).
  - `history_manager.py:286`–`296`: `list(self._entries)` → `model_dump` of all entries →
    `json.dump(indent=2)` into `open(..., "w")`. `MS-7`: `3,401 ms` and `51.4 MB` per save at
    `500 × 100 KB`; ≈ `500×` amplification.
  - In contrast, environments and settings use temp file + `os.replace`.
- **Bound or guard:** history `500`-entry cap and save coalescing; nothing for collections.
- **PYPOST-689 delta:** `P-015` (unticketed) — Not addressed; the `save_collection` row is from the
  `PYPOST-689` I/O table (`Caller`, full rewrite).
- **Cross-audit note:** `PYPOST-1633` (`PYPOST-1614` `TD-8`) covers file permissions on these
  writers; the resource here differs (time, write volume).
- **Remediation direction:** atomic temp file + replace for both; compact JSON for history;
  incremental or append-only history; persist collections from a worker.
- **Owner:** proposed Debt item (Step 7).

#### F-P3-003 — Collection tree full rebuild on structural changes

- **Severity:** P3 (base P3: estimate `[6.8 ms, unknown]` at `5,100` items. The low end is
  below `100 ms`; it grows with request count and has no guard. Reachability adjustment: none).
- **Component / flow:** GUI / `F-11`, `F-12`.
- **Driving input dimension:** request count.
- **User-visible impact:** brief freeze; expansion state restored afterwards.
- **Evidence:**
  - `refresh_tree` (`collections_presenter.py:239`–`262`) falls back to `self._model.clear()` and
    a full rebuild whenever `try_incremental_tree_refresh` rejects the change, which happens when
    collection ids, row counts, or item ids differ (`collection_tree_incremental.py:61`–`80`).
  - Callers: import (`collection_import_actions.py:510`, `:698`), tree actions, creation, and
    library collection changes.
  - **Unit-cost source:** review-round proxy (`results_r1.jsonl`; Qt data objects without an
    application object, a disclosed deviation from `M-14`, 13.3): creating
    `QStandardItem`, calling `setData(UserRole)`, and calling `appendRow` into a
    `QStandardItemModel`, with no application object, view, or icons. `5,100` items take `6.8 ms`
    (`1.33 µs` per item); `1,001` items take `1.3 ms`. View relayout, icons, and
    expansion-state restore are not included, so the high end is unknown.
- **Bound or guard:** incremental path for unchanged structure only.
- **PYPOST-689 delta:** residual of `R-P2-004` (`PYPOST-758`), Partially resolved.
- **Cross-audit note:** none.
- **Remediation direction:** extend the incremental path to inserts and removals per collection.
- **Owner:** proposed Debt item (Step 7); measurement AC: offscreen rebuild timing at `5,000`
  requests.

#### F-P3-004 — Synchronous environment load on the main thread (encryption off)

- **Severity:** P3 (base P3: measured `0.35 ms` at `10` environments, `1.64 ms` at `100`, and
  `13.6 ms` at `1,000` (`50` variables each), all below `100 ms`. It grows with environment
  count and has no guard. Reachability adjustment: none. The architecture defines no
  environment-count profile).
- **Component / flow:** GUI / `F-9`, `F-11`.
- **Driving input dimension:** environment count.
- **User-visible impact:** small freeze at startup and after each collection change.
- **Evidence:**
  - `env_presenter.py:235`–`247` loads synchronously unless encryption is on.
  - `StorageManager.load_environments` (`storage.py:323`) measured in the review round
    (`results_r1.jsonl`, `env_load`): file sizes `37.9 KB`, `383 KB`, `3.88 MB`. The combo
    repopulation and variable emission (Qt) are not included.
  - Called from `MainWindow.__init__` (`main_window.py:160`) and on every `collections_changed`
    (`main_window_signals.py:37`), which also fires after imports.
- **Bound or guard:** async only when encryption is enabled (`EnvironmentStorageGateway`).
- **PYPOST-689 delta:** unticketed blocking-table item — Not addressed.
- **Cross-audit note:** `PYPOST-1647` covers EnvPresenter `_lifecycle_lock` scope; the resource
  here (GUI time) differs.
- **Remediation direction:** route all loads through the storage gateway, and do not reload
  environments on collection changes that do not affect them.
- **Owner:** proposed Debt item (Step 7).

#### F-P3-005 — Performance doc drift

- **Severity:** P3 (base P3: drift between a `doc/dev/` performance document and the code;
  reachability adjustment: none).
- **Component / flow:** Docs.
- **Driving input dimension:** n/a.
- **User-visible impact:** none directly; wrong guidance for maintainers.
- **Evidence:**
  - `performance_audit.md:19`–`20` (`4` QThread modules, `3` thread modules) and `:32`–`57` (thread
    model with `5` QThread workers, no process mode, executor, subprocess, or agent threads).
  - `performance_audit.md:69` and `:116` ("No max response size", "HTTP response body: None (P1)")
    contradict the `50 MiB` cap.
  - `performance_audit.md:105` ("`load_collections` at startup | Main | P1") contradicts the async
    load.
  - `collection_tree_performance.md:22`, `:28`, `:57` describe Save as a full rebuild.
    `collections_presenter.py:248` tries the incremental path first.
- **Bound or guard:** n/a.
- **PYPOST-689 delta:** residual of `R-P3-004` (`PYPOST-764`), Partially resolved (not effective).
- **Cross-audit note:** `PYPOST-1619` owns documentation alignment outside performance; both
  documents are performance documents, so the finding stays here.
- **Remediation direction:** Step 8 rewrites `performance_audit.md` from this report (thread model
  from section 3). Update `collection_tree_performance.md` for the `PYPOST-758` incremental path.
- **Owner:** Step 8 (`performance_audit.md`) + proposed Debt item (tree doc).

#### F-P3-006 — Nested `processEvents` spin-waits and flushes

- **Severity:** P3 (rule 5: reentrancy is rated by its demonstrated consequence; no crash or
  deadlock is shown, so P3 hygiene; reachability adjustment: none).
- **Component / flow:** GUI and agent / `F-11`, `F-12`, `F-13`.
- **Driving input dimension:** n/a.
- **User-visible impact:** none measured; risk of reentrant handlers during teardown waits.
- **Evidence:** the `14` sites in section 4 (all except `websocket_mcp_tools.py:255`, which is
  covered by `PYPOST-1621`):
  - `environment_storage_gateway.py:89`;
  - `collection_import_actions.py:167`, `:171`, `:293`;
  - `library_presenter.py:1068`;
  - `main_window.py:419`;
  - `fold_worker.py:64`, `response_mask_worker.py:73`;
  - `agent/lifecycle.py:168`, `:194`, `:242`; `agent/ui_actions.py:97`;
    `agent/ui_actions_mcp.py:160`; `agent/ui_wait.py:81`.

  That is `14` of the `15` calls; the fifteenth is `websocket_mcp_tools.py:255`.
- **Bound or guard:** deadlines on the loops (`timeout_ms`, the `5,000 ms` teardown budget); the
  flushes are single calls.
- **PYPOST-689 delta:** unticketed `wait_idle` + `processEvents` — Not addressed.
- **Cross-audit note:**
  - `PYPOST-1621` covers `websocket_mcp_tools.py:255`.
  - `PYPOST-1646` covers disposal.
  - `PYPOST-1649` covers joins.
  - The symbols here differ.
- **Remediation direction:** replace spin-waits with signal-driven completion (local `QEventLoop`
  with explicit exit and reentrancy guards); drop the flushes where a queued call suffices.
- **Owner:** proposed Debt item (Step 7).

#### F-P3-007 — Per-operation thread creation

- **Severity:** P3 (base P3: per-operation thread creation where reuse would avoid repeated cost,
  with no user-visible effect at reference sizes; reachability adjustment: none).
- **Component / flow:** GUI and agent / `F-1`, `F-4`, `F-5`, `F-8`.
- **Driving input dimension:** operations.
- **User-visible impact:** none at reference sizes.
- **Evidence:** one new thread is created per operation at each of these sites:
  - `RequestWorker` per send;
  - `FoldScanWorker` per large scan (`fold_controller.py:213`);
  - `McpClientOutboundWorker` per MCP call;
  - `LibraryOperationWorker` per Git operation (`library_presenter.py:960`);
  - `ResponseMaskWorker` and `PasteJsonFormatWorker` per use;
  - one `threading.Thread` per agent attach client (`attach_ipc.py:353`).
- **Bound or guard:** none (no pool).
- **PYPOST-689 delta:** New surface (most of these workers postdate `PYPOST-689`).
- **Cross-audit note:** `PYPOST-1646` covers disposal of these workers; the resource here (creation
  cost) differs.
- **Remediation direction:** reuse long-lived workers or a bounded `QThreadPool` for short tasks.
  Keep per-operation threads only where cancellation needs isolation.
- **Owner:** proposed Debt item (Step 7).

### 12.3 Covered by sibling keys (no severity)

Under literal `M-5`, each covered GUI-thread join counts at its timeout: `100 ms` for the
post-`finished` joins and `500 ms` for the fold teardown wait. Both values fall in the P2 band.
Rule 7 still applies: each is fully covered (file or symbol, resource, and trigger all match), so
it gets no severity here.

| Candidate | Covered by | Matching file or symbol | Resource | Trigger |
| --- | --- | --- | --- | --- |
| Process-mode `stop_all` serialization and start/stop under `_reconfiguration_lock` | `PYPOST-1647` (`PYPOST-1616` `TD-2`) | `mcp_server_registry.py` stop/start, `_reconfiguration_lock` | Registry lock | Stop all / reconfigure |
| Post-`finished` joins on the GUI thread (`100 ms` each) | `PYPOST-1649` (`PYPOST-1616` `TD-4`) | `collection_storage_gateway.py:59`, `environment_storage_gateway.py:275`, `collection_import_actions.py:236`/`:273` (and the `:670` join in the same symbol family), `tabs_presenter_lifecycle.py:242`, `encryption_migration_section.py:223` (`EncryptionMigrationWorker`) | GUI-thread join | Worker finish / teardown |
| Fold worker teardown `wait(500)` | `PYPOST-1649` | `fold_controller.py:288` | GUI-thread join | Editor teardown |
| Unsafe `QThread` disposal; history load callback fencing | `PYPOST-1646` (`PYPOST-1616` `TD-1`) | `QThread` subclasses; `history_manager.py` load callback | Thread lifetime | Teardown |
| `processEvents` pump in MCP WebSocket tools | `PYPOST-1621` (`PYPOST-1613` `TD-1`) | `websocket_mcp_tools.py:255` | Event loop in worker process | MCP tool call |

### 12.4 Failing-test triage (`AC-11`)

| File | Node IDs | Excerpt | Re-run | Candidate key |
| --- | --- | --- | --- | --- |
| `test_bundled_examples_packaging.py` | `::test_explicit_packages_cover_application_tree_and_examples` | `package set differs: {'pypost.ui.views','pypost.ui.workers','pypost.ui.models'}` | failed again | `PYPOST-1474` — open (To Do), confirmed in Jira 2026-12-07 |
| `test_makefile_install_seed_contract.py` | `::test_committed_seed_covers_independent_source_inventory` | seed inventory mismatch | failed again | `PYPOST-1474` — open (To Do), confirmed in Jira 2026-12-07 |
| `test_lockfile_verification.py` | `::test_repro_check_lock_dev_detects_no_drift` | `make check-lock-dev … exit code 2` | **not re-run**: it invokes `make check-lock-dev` (network and `*.check` writes), which `AC-10` excludes | `PYPOST-1567` — open (To Do), confirmed in Jira 2026-12-07 |
| `test_solid_audit_baseline.py` | `::TestSolidAuditBaseline::test_markdown_snapshot_matches_current_metrics` | `395` vs `399` | failed again | `PYPOST-1554` — open (To Do), confirmed in Jira 2026-12-07 |
| `test_pypost_1077_verification_artifacts.py` | `::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates` | `recorded LOC 1300 != discovered LOC 822` | failed again | `PYPOST-1554` — open (To Do), confirmed in Jira 2026-12-07 |
| `test_pypost_1287_failing_repro.py` | `::test_live_report_inventory_loc_matches_discovery` | LOC mismatch | failed again | `PYPOST-1554` — open (To Do), confirmed in Jira 2026-12-07 |
| `test_env_dialog.py` | file-level native crash after all `51` tests passed | exit `-11` | crashed again (exit `-7`) | `PYPOST-1636` — open (To Do), confirmed in Jira 2026-12-07 |
| `test_response_search_flow_integration.py` | `::TestResponseSearchFlowIntegration::test_enter_key_finds_next_match`, `::test_new_response_clears_search_via_display_response`, `::test_type_and_next_button_updates_match_counter`, `::test_typed_query_with_no_matches` | libshiboken `Internal C++ object … already deleted` | failed again | `PYPOST-1636` — open (To Do), confirmed in Jira 2026-12-07 |
| `test_tabs_presenter_response_display.py` | `::test_error_discards_pending_chunk_flush` | Bus error, exit `-7` | passed (flaky, `1/2`) | `PYPOST-1636` — open (To Do), confirmed in Jira 2026-12-07 |
| `test_hidden_fields_syntax_validation_repro.py` | `::test_model_setData_invalid_then_valid_updates_roles`, `::test_table_set_data_exposes_invalid_background_and_tooltip` | tooltip wording | failed again | `PYPOST-1566` — open (To Do), confirmed in Jira 2026-12-07 |
| `test_mcp_process_autorestart_repro.py` | `::test_initial_start_failure_does_not_trigger_auto_restart` | `Errno 98` (address in use) | failed again | `PYPOST-1553` (names this exact node ID) — open (To Do), confirmed in Jira 2026-12-07 |
| `test_mcp_process_reconfigure_repro.py` | `::test_process_reconfigure_reports_failed_restoration` | `verify_all_rebound` assert False; ERROR at teardown | passed (flaky, `1/2`) | `PYPOST-1552` (names `tests/test_mcp_process_reconfigure_repro.py`) — open (To Do), confirmed in Jira 2026-12-07 |

- **Re-runs:** one per failing node or file, via `td-log run test --task PYPOST-1618 -- make test
  PYTEST_ARGS="<node ids>"` (section 13.4).
- **Sibling-run differences:** `test_mcp_process_isolation_repro.py` and
  `test_mcp_process_stress_10x.py`, which failed in sibling runs, passed in this baseline.
- **New failing-test Debt candidates: none.** Every failure maps by node ID or file to an open key above (all `7` keys confirmed open (To Do) in Jira on 2026-12-07 by the orchestrator).
- **Side effect to report:** the `make test` native crash wrote a gitignored core dump
  `/home/src/core` (`120,696,832` bytes, `13:20`; overwritten by the re-run). It is not shown by
  `git status`. It was left in place because this step may edit only `ai-tasks/PYPOST-1618/`.
  The orchestrator may delete it.

**Performance and stress test modules (`13`, architecture inventory row 5):** `10` passed
(`test_collection_import_teardown_budget_repro`, `test_collection_tree_performance_doc`,
`test_environment_save_selective_reencrypt_benchmark`, `test_folding_stress_and_edge_cases`
(`4.11 s`), `test_makefile_parallel_budget`, `test_mcp_multiserver_stress_10x`,
`test_mcp_process_stress_10x`, `test_nested_cancellation_concurrency_stress`,
`test_session_slots_stress`, `test_storage_gateway_h3_stress`). `3` were skipped
(`test_agent_dialog_settle_teardown_stress`, `test_collection_import_teardown_latency`,
`test_ui_wait_stress`). The folding stress test passes with a `> 10 MB` input because its shape has
few brackets. `F-P1-001` scales with bracket and tag count, not bytes alone.

### 12.5 Positive controls (compliant practices)

- HTTP body cap `50 MiB` with truncation notice; measured stop at the cap, `2.0×` peak memory.
- SSE probe bounded to `5` events and `10 s`.
- WebSocket incoming cap `8 MiB`, retention `5,000` / `64 MiB`, display truncation `256 KiB`, a
  real `33 ms` throttle (`websocket_presenter.py:471`–`489`), and entry build `1.6 ms` at `8 MiB`.
- ResponseView pretty-print guard `100 KB`, mask worker from `50 KB` to `100 KB`, `set_indent_size`
  guard, and `JsonHighlighter` per-block cap `32,768` characters.
- Paste formatting on a worker above `100 KB`; background fold worker with generation coalescing
  above `500 KiB`.
- Startup collection load (`32.1 ms` at `5,000` requests) and history load (`58.3 ms` at the cap)
  off the main thread; GUI apply `0.31 ms`.
- MCP call concurrency `Semaphore(4)` per server, parallel `stop_all` in thread mode, tool results
  kept out of IPC, and IPC payload encoding `3.6 ms` at `10.35 MB`.
- Git: timeouts on every subprocess call, process-tree termination with `0.5 s` grace, isolated
  workers, `O(1)` discovery.
- Import parse on a worker with cancellable checkpoints.
- Atomic writes for environments and settings; `ZombieThreadRegistry` final shutdown bounded at
  `2.0 s`.

### 12.6 Acceptance criteria checklist

| AC | Where |
| --- | --- |
| `AC-1` report structure, verdict | 1, 2 |
| `AC-2` large payloads at every profile size | 5 |
| `AC-3` folding, scanners, search, doc conformance | 6 |
| `AC-4` main-thread inventory, `processEvents` review | 4 |
| `AC-5` MCP multi-server scaling, isolation | 7 |
| `AC-6` concurrency inventory, Git cancel and isolation | 3, 8 |
| `AC-7` startup, storage, import | 9, 10 |
| `AC-8` `PYPOST-689` delta | 11 |
| `AC-9` findings, ownership ledger | 12 |
| `AC-10` make-only, allowlist | 1, 13.4 |
| `AC-11` failing-test triage | 12.4 |
| `AC-12` no edits outside `ai-tasks/PYPOST-1618/` | 13.5 |

**Planned sub-steps not completed, with reasons:**

1. The `test_lockfile_verification.py` re-run was skipped: it needs `make check-lock-dev`, which
   `AC-10` excludes.
2. `MS-1` JSON at `10 MB` and `50 MiB`, and XML at `10 MB`, are not complete measurements. JSON
   `10 MB` hit the `180 s` process bound during warm-up (exit `124`). Its memory pass was stopped
   by hand after the bound was confirmed. JSON `50 MiB` and XML `10 MB` were not started, because
   quadratic scaling from the measured points predicts `> 180 s` (JSON `10 MB` ≈ `345 s`, XML
   `10 MB` ≈ `27 min`).
3. In-process GUI timings (`setPlainText`, `QTextDocument.find`, tree rebuild, fold visibility, and
   startup hops 1–9) were not measured: no `QApplication` may be created. These items carry
   measurement acceptance criteria. The review round added proxies, each labelled as a proxy:
   - Qt-free: a UTF-16 round trip for `toPlainText` and a case-insensitive regex for `find`;
   - for the tree rebuild, `QStandardItem` construction, which uses Qt data objects without an
     application object. This is a disclosed deviation from `M-14` (13.3).
4. The `PYPOST-689` template render cost (`0.7 ms`) was not re-measured. It was outside the
   `MS-1`–`MS-10` plan.
5. Section 5.2 cells marked NM were not measured, and each cell gives its reason and a linear
   extrapolation:
   - **Outside the size plan:** `read_streamed_body` at `100 KB` and `1 MB`; text-log detection
     at `100 KB` and `50 MiB`; XML detection at `100 KB` and `50 MiB`; `json.loads` + `dumps`
     at `100 KB`; size label at `100 KB` and `1 MB`.
   - **Excluded by the bounds:** YAML detection at `50 MiB`, because one run would exceed the
     `30 s` per-run stop and the computed peak exceeds `RLIMIT_DATA`.
   - **MCP-only steps at `64 MiB`:** JSON, YAML, text-log, and XML detection; pretty-print;
     `sanitize_text`; the MCP pipeline.

   The `n/a` cells cannot be reached: the HTTP cap is `50 MiB`, and pretty-printing runs only
   below `100 KB`.

---

## 13. Appendix

### 13.1 Inventory scanner (`M-1`/`M-2`)

Path: scratch `p1618/inv_scan.py`, run as `python3 -I inv_scan.py` from the scratch directory (re-run at the base commit; counts identical to Step 2).

```python
"""PYPOST-1618 Step 2 inventory scanner (read-only; parses files, never imports pypost).

Usage: python3 -I inv_scan.py <repo>/pypost [--detail KEY]
"""
import ast
import collections
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1]).resolve()
DETAIL = sys.argv[3] if len(sys.argv) > 3 and sys.argv[2] == "--detail" else None


def component(rel: str) -> str:
    stem = pathlib.PurePosixPath(rel).stem
    if rel.startswith("agent/"):
        return "Agent"
    if rel.startswith("ui/") or rel in ("main.py", "__main__.py"):
        return "GUI"
    if "daemon" in stem:
        return "Daemon"
    if "mcp" in stem:
        return "MCP"
    if "git" in stem or "library" in stem:
        return "Git/library"
    return "Core"


def dotted(node) -> str:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


CALL_RULES = {
    # concurrency primitives
    "threading.Thread": lambda d: d in ("threading.Thread", "Thread"),
    "ThreadPoolExecutor": lambda d: d.endswith("ThreadPoolExecutor"),
    "ProcessPoolExecutor": lambda d: d.endswith("ProcessPoolExecutor"),
    "QThreadPool": lambda d: d.endswith("QThreadPool") or d.endswith("QThreadPool.globalInstance"),
    "moveToThread": lambda d: d.endswith(".moveToThread"),
    "mp.get_context/Process": lambda d: d in ("multiprocessing.get_context", "multiprocessing.Process")
    or d.endswith("get_context") or d.endswith("ctx.Process") or d.endswith("context.Process"),
    "subprocess.*": lambda d: d.startswith("subprocess.") and d.split(".")[-1] in ("run", "Popen", "check_output", "check_call", "call"),
    "asyncio.run/new_event_loop": lambda d: d in ("asyncio.run", "asyncio.new_event_loop"),
    "run_in_executor/to_thread": lambda d: d.endswith("run_in_executor") or d.endswith("to_thread") or d.endswith("to_thread.run_sync"),
    "locks (Lock/RLock/Condition/Semaphore)": lambda d: d in ("threading.Lock", "threading.RLock", "threading.Condition", "threading.Semaphore", "threading.BoundedSemaphore", "Lock", "RLock", "QMutex"),
    "threading.Event": lambda d: d in ("threading.Event",),
    # main-thread risk indicators
    "processEvents": lambda d: d.endswith("processEvents"),
    "time.sleep": lambda d: d in ("time.sleep",),
    "QTimer.singleShot": lambda d: d.endswith("QTimer.singleShot"),
    "QTimer()": lambda d: d in ("QTimer", "QtCore.QTimer"),
    ".join()": lambda d: d.endswith(".join") and not d.startswith(("os.path", "shlex")),
    ".wait()": lambda d: d.endswith(".wait"),
    # serialization and I/O
    "json.load/loads": lambda d: d in ("json.load", "json.loads"),
    "json.dump/dumps": lambda d: d in ("json.dump", "json.dumps"),
    "yaml load": lambda d: d.startswith("yaml.") and "load" in d.split(".")[-1],
    "yaml dump": lambda d: d.startswith("yaml.") and "dump" in d.split(".")[-1],
    "model_validate*": lambda d: d.split(".")[-1] in ("model_validate", "model_validate_json"),
    "model_dump*": lambda d: d.split(".")[-1] in ("model_dump", "model_dump_json"),
    "open()": lambda d: d in ("open", "io.open"),
    "read_text/read_bytes": lambda d: d.split(".")[-1] in ("read_text", "read_bytes"),
    "write_text/write_bytes": lambda d: d.split(".")[-1] in ("write_text", "write_bytes"),
    "os.replace/rename": lambda d: d in ("os.replace", "os.rename"),
    "deque()": lambda d: d in ("deque", "collections.deque"),
    "Signal()": lambda d: d in ("Signal", "QtCore.Signal"),
}

LOCK_NAME_RE = re.compile(r"(?i)(lock|mutex|cond|semaphore)")
BOUND_RE = re.compile(r"(MAX|LIMIT|CAP|THRESHOLD|TIMEOUT|DEBOUNCE|INTERVAL|BUDGET|_BYTES|_CHARS|_LINES|MAXLEN)")

counts = collections.Counter()
mods = collections.defaultdict(set)
details = collections.defaultdict(list)
qthread_subclasses = []
thread_subclasses = []
qthread_ref_mods = set()
deque_maxlen = 0
bounds = []
loc_total = 0
nmods = 0
comp_mods = collections.Counter()
comp_loc = collections.Counter()

for path in sorted(ROOT.rglob("*.py")):
    rel = path.relative_to(ROOT).as_posix()
    text = path.read_text(encoding="utf-8")
    loc = len(text.splitlines())
    loc_total += loc
    nmods += 1
    comp = component(rel)
    comp_mods[comp] += 1
    comp_loc[comp] += loc
    tree = ast.parse(text, filename=rel)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Name, ast.Attribute)):
            name = node.id if isinstance(node, ast.Name) else node.attr
            if name == "QThread":
                qthread_ref_mods.add(rel)
        if isinstance(node, ast.ClassDef):
            bases = [dotted(b) for b in node.bases]
            if any(b.split(".")[-1] == "QThread" for b in bases):
                qthread_subclasses.append(f"{rel}:{node.lineno}:{node.name}")
            if any(b in ("threading.Thread", "Thread") for b in bases):
                thread_subclasses.append(f"{rel}:{node.lineno}:{node.name}")
        if isinstance(node, (ast.With, ast.AsyncWith)):
            for item in node.items:
                ce = item.context_expr
                d = dotted(ce.func) if isinstance(ce, ast.Call) else dotted(ce)
                last = d.split(".")[-1] if d else ""
                if (isinstance(ce, ast.Call) and last == "QMutexLocker") or (
                    not isinstance(ce, ast.Call) and LOCK_NAME_RE.search(last)
                ):
                    kind = "async with" if isinstance(node, ast.AsyncWith) else "with"
                    counts["lock acquisition"] += 1
                    mods["lock acquisition"].add(rel)
                    details["lock acquisition"].append(f"{rel}:{node.lineno}:{kind} {d}")
        if isinstance(node, ast.Call):
            d = dotted(node.func)
            if d.endswith(".acquire") or d.split(".")[-1] == "QMutexLocker":
                counts["lock acquisition"] += 1
                mods["lock acquisition"].add(rel)
                details["lock acquisition"].append(f"{rel}:{node.lineno}:call {d}")
            if not d:
                continue
            for key, rule in CALL_RULES.items():
                if rule(d):
                    counts[key] += 1
                    mods[key].add(rel)
                    details[key].append(f"{rel}:{node.lineno}:{d}")
                    if key == "deque()" and any(k.arg == "maxlen" for k in node.keywords):
                        deque_maxlen += 1
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            val = node.value
            if val is None:
                continue
            for t in targets:
                if isinstance(t, ast.Name) and t.id.isupper() and BOUND_RE.search(t.id):
                    if isinstance(val, ast.Constant) and isinstance(val.value, (int, float)) and not isinstance(val.value, bool):
                        bounds.append(f"{rel}:{node.lineno}:{t.id}={val.value}")
                    elif isinstance(val, ast.BinOp):
                        bounds.append(f"{rel}:{node.lineno}:{t.id}=<expr>")

print(f"modules={nmods} loc={loc_total}")
for c in sorted(comp_mods, key=lambda k: -comp_mods[k]):
    print(f"  component {c}: modules={comp_mods[c]} loc={comp_loc[c]}")
print(f"QThread-referencing modules={len(qthread_ref_mods)}")
print(f"QThread subclasses={len(qthread_subclasses)} in {len({s.split(':')[0] for s in qthread_subclasses})} modules")
print(f"threading.Thread subclasses={len(thread_subclasses)}")
for key in CALL_RULES:
    print(f"{key}: calls={counts[key]} modules={len(mods[key])}")
print(f"deque(maxlen=)={deque_maxlen}")
print(f"lock acquisition: sites={counts['lock acquisition']} modules={len(mods['lock acquisition'])}")
print(f"UPPER_CASE bound constants (numeric literal or expr)={len(bounds)} in {len({b.split(':')[0] for b in bounds})} modules")

if DETAIL == "qthread":
    print("\n".join(qthread_subclasses + ["--"] + thread_subclasses))
elif DETAIL == "bounds":
    print("\n".join(bounds))
elif DETAIL == "qthread_mods":
    print("\n".join(sorted(qthread_ref_mods)))
elif DETAIL:
    print("\n".join(details[DETAIL]))
```

Output (`out/inv_summary.txt`):

```text
modules=333 loc=70191
  component GUI: modules=144 loc=33733
  component Core: modules=132 loc=20638
  component MCP: modules=28 loc=7622
  component Git/library: modules=14 loc=4587
  component Agent: modules=11 loc=3015
  component Daemon: modules=4 loc=596
QThread-referencing modules=15
QThread subclasses=14 in 14 modules
threading.Thread subclasses=0
threading.Thread: calls=13 modules=8
ThreadPoolExecutor: calls=1 modules=1
ProcessPoolExecutor: calls=0 modules=0
QThreadPool: calls=0 modules=0
moveToThread: calls=0 modules=0
mp.get_context/Process: calls=3 modules=1
subprocess.*: calls=1 modules=1
asyncio.run/new_event_loop: calls=6 modules=4
run_in_executor/to_thread: calls=0 modules=0
locks (Lock/RLock/Condition/Semaphore): calls=30 modules=20
threading.Event: calls=13 modules=8
processEvents: calls=15 modules=11
time.sleep: calls=9 modules=7
QTimer.singleShot: calls=6 modules=5
QTimer(): calls=16 modules=14
.join(): calls=17 modules=6
.wait(): calls=25 modules=16
json.load/loads: calls=50 modules=36
json.dump/dumps: calls=49 modules=35
yaml load: calls=10 modules=9
yaml dump: calls=4 modules=4
model_validate*: calls=15 modules=9
model_dump*: calls=36 modules=16
open(): calls=20 modules=10
read_text/read_bytes: calls=20 modules=13
write_text/write_bytes: calls=10 modules=9
os.replace/rename: calls=6 modules=5
deque(): calls=2 modules=2
Signal(): calls=161 modules=45
deque(maxlen=)=0
lock acquisition: sites=168 modules=25
UPPER_CASE bound constants (numeric literal or expr)=45 in 29 modules
```

### 13.2 Measurement harness, generator, and case runner (`M-14`)

#### `ms/harness.py`: guards, limits, timing and memory passes

```python
"""PYPOST-1618 M-14 bounded measurement harness (scratch only; never in the repository).

Contract (20-architecture.md, M-14): audit hook installed before any pypost import;
writes allowed only under the p1618 scratch root; network, subprocess, fork/spawn and
multiprocessing start paths blocked; RLIMIT_DATA 3 GiB; 64 MiB max input; 1 warm-up +
5 timed repetitions (gc.collect between); memory measured in a separate pass with
tracemalloc (1 frame, reset_peak per case) plus ru_maxrss delta; a repetition over 30 s
stops the case. No Qt application object is ever created.
"""
from __future__ import annotations

import gc
import json
import os
import resource
import sys
import time
import tracemalloc

ROOT = "/tmp/claude-501/s/111847176385/scratchpad/p1618"
REPO = "/home/src"
MAX_INPUT_BYTES = 64 * 1024 * 1024
REP_STOP_S = 30.0
GUARD_HITS: list[str] = []
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_PATH_EVENTS = {
    "os.mkdir", "os.rmdir", "os.rename", "os.remove", "os.truncate", "os.chmod",
    "os.chown", "os.symlink", "os.link", "os.utime", "shutil.rmtree",
}
_BLOCKED_EVENTS = {
    "socket.connect", "socket.bind", "socket.getaddrinfo", "subprocess.Popen",
    "os.system", "os.fork", "os.forkpty", "os.posix_spawn", "os.exec", "os.spawn",
}
_BLOCKED_IMPORTS = {
    "multiprocessing.popen_spawn_posix", "multiprocessing.popen_fork",
    "multiprocessing.popen_forkserver", "multiprocessing.resource_tracker",
}


def _inside(path: object) -> bool:
    if isinstance(path, int):
        return True  # already-open descriptor; its open() was checked
    if isinstance(path, bytes):
        path = path.decode("utf-8", "replace")
    if not isinstance(path, str):
        path = os.fspath(path) if hasattr(path, "__fspath__") else str(path)
    real = os.path.realpath(os.path.abspath(path))
    return real == ROOT or real.startswith(ROOT + os.sep)


def _guard(event: str, msg: str) -> None:
    GUARD_HITS.append(f"{event}: {msg}")
    raise RuntimeError(f"M-14 guard blocked {event}: {msg}")


def _hook(event: str, args: tuple) -> None:
    if event == "open":
        path, mode, flags = (list(args) + [None, None, None])[:3]
        writing = False
        if isinstance(mode, str):
            writing = any(c in mode for c in "wax+")
        elif mode is None and isinstance(flags, int):
            writing = bool(flags & _WRITE_FLAGS)
        if writing and not _inside(path):
            _guard(event, repr(path))
    elif event in _PATH_EVENTS:
        for item in args[:2]:
            if isinstance(item, (str, bytes, os.PathLike)) and not _inside(item):
                _guard(event, repr(item))
    elif event in _BLOCKED_EVENTS:
        _guard(event, repr(args)[:120])
    elif event == "import" and args and args[0] in _BLOCKED_IMPORTS:
        _guard(event, args[0])


def install() -> None:
    """Install guards and limits; must run before any pypost import."""
    sys.addaudithook(_hook)
    limit = 3 * 1024 ** 3
    resource.setrlimit(resource.RLIMIT_DATA, (limit, limit))
    if REPO not in sys.path:
        sys.path.insert(0, REPO)
    assert os.environ.get("HOME", "").startswith(ROOT), "HOME must be the sandbox"
    assert os.environ.get("TMPDIR", "").startswith(ROOT), "TMPDIR must be the sandbox"


def env_record() -> dict:
    with open(os.path.join(ROOT, "out", "env.json"), encoding="utf-8") as fh:
        env = json.load(fh)
    env["python"] = sys.version.split()[0]
    try:
        import PySide6
        env["pyside6"] = PySide6.__version__
    except Exception as exc:  # pragma: no cover
        env["pyside6"] = f"unavailable: {type(exc).__name__}"
    try:
        import pydantic
        env["pydantic"] = pydantic.VERSION
    except Exception:
        env["pydantic"] = "unavailable"
    try:
        import yaml
        env["pyyaml_cloader"] = bool(getattr(yaml, "CSafeLoader", None))
    except Exception:
        env["pyyaml_cloader"] = None
    return env


def check_size(nbytes: int) -> None:
    if nbytes > MAX_INPUT_BYTES:
        raise ValueError(f"input {nbytes} exceeds 64 MiB harness ceiling")


def time_case(fn, *, reps: int = 5) -> dict:
    """1 warm-up + `reps` timed runs; stop after any run longer than REP_STOP_S."""
    samples: list[float] = []
    gc.collect()
    t0 = time.perf_counter_ns()
    fn()
    warm = (time.perf_counter_ns() - t0) / 1e6
    if warm / 1000.0 > REP_STOP_S or warm / 1000.0 * (reps + 1) > 150.0:
        return {"reps": 1, "median_ms": round(warm, 3), "min_ms": round(warm, 3),
                "max_ms": round(warm, 3), "stopped": f"warm-up {warm/1000:.1f}s; "
                "6 runs would exceed the 30 s/rep or 180 s process bound"}
    for _ in range(reps):
        gc.collect()
        t0 = time.perf_counter_ns()
        fn()
        dt = (time.perf_counter_ns() - t0) / 1e6
        samples.append(dt)
        if dt / 1000.0 > REP_STOP_S:
            break
    samples.sort()
    return {"reps": len(samples), "median_ms": round(samples[len(samples) // 2], 3),
            "min_ms": round(samples[0], 3), "max_ms": round(samples[-1], 3)}


def mem_case(fn) -> dict:
    gc.collect()
    rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    tracemalloc.start(1)
    tracemalloc.reset_peak()
    try:
        fn()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    rss1 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {"peak_tracemalloc_bytes": peak, "maxrss_delta_kb": rss1 - rss0}


def emit(case: str, target: str, size: str, result: dict, env: dict, out_name: str,
         **extra) -> None:
    rec = {"case": case, "target": target, "size": size, **result,
           "guard_hits": list(GUARD_HITS), "env": env, **extra}
    line = json.dumps(rec, sort_keys=True)
    with open(os.path.join(ROOT, "out", out_name), "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    print(json.dumps({k: v for k, v in rec.items() if k != "env"}, sort_keys=True))


def run(case: str, target: str, size: str, fn, out_name: str, mode: str, **extra) -> None:
    """mode 'time' -> timing pass; 'mem' -> memory pass (separate process)."""
    env = env_record()
    try:
        result = time_case(fn) if mode == "time" else mem_case(fn)
    except MemoryError as exc:
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result = {"error": f"MemoryError {exc}", "maxrss_kb_at_failure": rss}
    except RuntimeError as exc:
        if "M-14 guard" in str(exc):
            result = {"error": "not measurable without network or subprocess: " + str(exc)}
        else:
            result = {"error": f"RuntimeError: {exc}"}
    emit(case, target, size, {"mode": mode, **result}, env, out_name, **extra)
```

#### `ms/gen_inputs.py`: deterministic inputs, seed `1618`

```python
"""PYPOST-1618 deterministic synthetic input generator (seed 1618). Writes only under inputs/."""
from __future__ import annotations

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: E402

harness.install()

import json  # noqa: E402

from pypost.models.models import Collection, HistoryEntry, RequestData  # noqa: E402

IN = os.path.join(harness.ROOT, "inputs")
rng = random.Random(1618)
SIZES = {"100KB": 100 * 1024, "500KB": 500_000, "1MB": 1024 ** 2, "10MB": 10 * 1024 ** 2,
         "50MiB": 50 * 1024 ** 2}
SHAPES: dict[str, str] = {}


def word(n: int = 8) -> str:
    return "".join(rng.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(n))


def record(i: int) -> dict:
    return {"id": i, "name": word(10), "active": i % 2 == 0, "score": rng.random(),
            "tags": [word(5) for _ in range(3)],
            "address": {"street": word(12), "city": word(8), "zip": f"{i:05d}"}}


def json_doc(target: int) -> str:
    # One object per ~260 bytes when pretty-printed with indent=2.
    n = max(1, target // 300)
    while True:
        text = json.dumps({"items": [record(i) for i in range(n)]}, indent=2)
        if len(text) >= target:
            return text
        n = int(n * target / len(text)) + 10


def yaml_doc(target: int) -> str:
    lines, i = ["items:"], 0
    size = 6
    while size < target:
        r = record(i)
        block = (f"  - id: {r['id']}\n    name: {r['name']}\n    active: {str(r['active']).lower()}\n"
                 f"    score: {r['score']:.6f}\n    tags:\n" + "".join(f"      - {t}\n" for t in r["tags"])
                 + f"    address:\n      street: {r['address']['street']}\n"
                 f"      city: {r['address']['city']}\n      zip: '{r['address']['zip']}'\n")
        lines.append(block.rstrip("\n"))
        size += len(block)
        i += 1
    return "\n".join(lines) + "\n"


def xml_doc(target: int) -> str:
    parts, i, size = ["<items>"], 0, 8
    while size < target:
        r = record(i)
        s = (f"  <item id=\"{r['id']}\">\n    <name>{r['name']}</name>\n    <score>{r['score']:.6f}</score>\n"
             f"    <address>\n      <street>{r['address']['street']}</street>\n"
             f"      <city>{r['address']['city']}</city>\n    </address>\n  </item>")
        parts.append(s)
        size += len(s) + 1
        i += 1
    parts.append("</items>")
    return "\n".join(parts) + "\n"


def log_doc(target: int) -> str:
    out, size, i = [], 0, 0
    while size < target:
        s = f"2026-12-07T10:{i // 60 % 60:02d}:{i % 60:02d}Z INFO worker={word(6)} status: ok msg={word(20)}"
        out.append(s)
        size += len(s) + 1
        i += 1
    return "\n".join(out) + "\n"


def write(name: str, text: str) -> None:
    if os.path.exists(os.path.join(IN, name)):
        print(f"{name} exists"); return
    data = text.encode("utf-8")
    harness.check_size(len(data))
    with open(os.path.join(IN, name), "wb") as fh:
        fh.write(data)
    print(f"{name} {len(data)}")


def request(i: int, body_bytes: int = 600) -> RequestData:
    return RequestData(name=f"req-{i}-{word(6)}", method=rng.choice(["GET", "POST", "PUT"]),
                       url=f"https://api.example.test/v1/{word(8)}/{{{{id}}}}?q={word(5)}",
                       headers={"Accept": "application/json", "X-Trace": word(16),
                                "Authorization": "Bearer {{token}}"},
                       params={"page": str(i % 10), "size": "50"},
                       body=json.dumps({"k": word(body_bytes // 2)}))


def collection(name: str, n: int) -> Collection:
    return Collection(name=name, requests=[request(i) for i in range(n)])


def main() -> None:
    os.makedirs(IN, exist_ok=True)
    for label in ("100KB", "500KB", "1MB", "10MB", "50MiB"):
        if not os.path.exists(os.path.join(IN, f"json_{label}.json")):
            write(f"json_{label}.json", json_doc(SIZES[label]))
    for label in ("100KB", "500KB", "1MB", "10MB"):
        write(f"yaml_{label}.yaml", yaml_doc(SIZES[label]))
        write(f"xml_{label}.xml", xml_doc(SIZES[label]))
    write("yaml_256KB.yaml", yaml_doc(256 * 1024))
    for label in ("1MB", "10MB"):
        write(f"log_{label}.txt", log_doc(SIZES[label]))
    # Above-cap (64 MiB) HTTP input is synthesized in memory by ms2 (no file).
    # MS-5: 100 files x 50 requests, and one collection of 1,000 requests
    for d, spec in (("coll_100x50", [(f"col-{c}", 50) for c in range(100)]),
                    ("coll_1x1000", [("big", 1000)])):
        path = os.path.join(IN, d)
        os.makedirs(path, exist_ok=True)
        for name, n in spec:
            col = collection(name, n)
            with open(os.path.join(path, f"{col.id}.json"), "w", encoding="utf-8") as fh:
                fh.write(col.model_dump_json(indent=2))
        print(d, sum(os.path.getsize(os.path.join(path, f)) for f in os.listdir(path)))
    # MS-6: import files (JSON list of collection records), 2.5 MB and 10 MB
    for label, target in (("2_5MB", int(2.5 * 1024 ** 2)), ("10MB", 10 * 1024 ** 2)):
        cols, size, c = [], 2, 0
        while size < target:
            col = collection(f"imp-{c}", 50).model_dump(mode="json")
            cols.append(col)
            size += len(json.dumps(col, indent=2)) + 2
            c += 1
        write(f"import_{label}.json", json.dumps(cols, indent=2))
    # MS-7: history file at the 500-entry cap with 100 KB request bodies
    body = json.dumps({"blob": word(100 * 1024 - 16)})
    entries = [HistoryEntry(timestamp="2026-12-07T10:00:00.000000Z", method="POST",
                            url=f"https://api.example.test/{i}", headers={"A": "b"},
                            body=body, status_code=200, response_time_ms=12.5).model_dump()
               for i in range(500)]
    write("history_500x100KB.json", json.dumps(entries, indent=2))
    # MS-9: library trees, N content files plus an equal-size .git/objects subtree
    for n in (1000, 5000):
        root = os.path.join(IN, f"lib_{n}")
        for i in range(n):
            sub = os.path.join(root, "collections" if i % 2 else "docs", f"d{i % 50}")
            os.makedirs(sub, exist_ok=True)
            with open(os.path.join(sub, f"f{i}.json"), "w") as fh:
                fh.write("{}")
            gsub = os.path.join(root, ".git", "objects", f"{i % 256:02x}")
            os.makedirs(gsub, exist_ok=True)
            with open(os.path.join(gsub, f"o{i}"), "w") as fh:
                fh.write("x")
        with open(os.path.join(root, "pypost-library.json"), "w") as fh:
            fh.write("{}")
        print(f"lib_{n} files={2 * n + 1}")


if __name__ == "__main__":
    main()
```

#### `ms/cases.py`: `MS-1`–`MS-9` cases

```python
"""PYPOST-1618 M-14 measurement cases MS-1..MS-9. Usage: cases.py <case> <size> <time|mem>.

Each invocation measures one (case, size, mode) so every process stays inside the
`timeout -k 5 180` bound. Targets are the Qt-free functions named in the report.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: E402

harness.install()  # audit hook + RLIMIT_DATA before any pypost import

import json  # noqa: E402
import pickle  # noqa: E402
import shutil  # noqa: E402
from pathlib import Path  # noqa: E402

IN = Path(harness.ROOT) / "inputs"
SB = Path(harness.ROOT) / "sandbox"
OUT = "results.jsonl"
case, size, mode = sys.argv[1], sys.argv[2], sys.argv[3]


def text(name: str) -> str:
    p = IN / name
    harness.check_size(p.stat().st_size)
    return p.read_text(encoding="utf-8")


ENV = {"token": "s3cr3t-token-value-0001", "api_key": "AKIA-SYNTHETIC-KEY-42",
       "password": "hunter2-synthetic"}
HIDDEN = {"token", "api_key", "password"}


def run(target: str, fn, **extra) -> None:
    harness.run(case, target, size, fn, OUT, mode, **extra)


if case == "scan_jsoncompact":  # MS-1 compact JSON just below the 500 KiB sync threshold
    from pypost.ui.widgets.fold.fold_region import BodyFormat
    from pypost.ui.widgets.fold.structure_scanner import scan_text
    limit = {"100KB": 100 * 1024, "505KB": 505_000}[size]
    items = json.loads(text("json_1MB.json"))["items"]
    lo, hi = 1, len(items)
    while lo < hi:  # largest prefix whose compact form fits the limit
        mid = (lo + hi + 1) // 2
        if len(json.dumps({"items": items[:mid]})) <= limit:
            lo = mid
        else:
            hi = mid - 1
    body = json.dumps({"items": items[:lo]})
    regions = scan_text(body, BodyFormat.JSON)
    run("pypost.ui.widgets.fold.structure_scanner:scan_text (compact JSON, one line)",
        lambda: scan_text(body, BodyFormat.JSON), input_bytes=len(body.encode()),
        regions=len(regions), brackets=body.count("{") + body.count("["))

elif case == "size_label":  # MS-2 per-flush size label in tabs_presenter_worker.py:205-206
    n = {"1MB": 1024 ** 2, "10MB": 10 * 1024 ** 2, "50MiB": 50 * 1024 ** 2}[size]
    doc = "data: " + "z" * (n - 7) + "\n"
    run("len(str.encode('utf-8')) of the accumulated document (tabs_presenter_worker.py:206)",
        lambda: len(doc.encode("utf-8")), input_bytes=n)

elif case.startswith("scan_"):  # MS-1
    from pypost.ui.widgets.fold.fold_region import BodyFormat
    from pypost.ui.widgets.fold.structure_scanner import scan_text
    fmt = case.split("_", 1)[1]
    body = text(f"{fmt}_{size}.{fmt}")
    bf = {"json": BodyFormat.JSON, "yaml": BodyFormat.YAML, "xml": BodyFormat.XML}[fmt]
    regions = scan_text(body, bf)
    run("pypost.ui.widgets.fold.structure_scanner:scan_text", lambda: scan_text(body, bf),
        input_bytes=len(body.encode()), regions=len(regions))

elif case.startswith("detect_"):  # MS-2 format detection without a recognised Content-Type
    from pypost.ui.widgets.fold.format_detector import detect_body_format
    kind = case.split("_", 1)[1]
    ext = {"json": "json", "yaml": "yaml", "xml": "xml", "log": "txt"}[kind]
    body = text(f"{kind}_{size}.{ext}")
    detected = detect_body_format({"Content-Type": "text/plain"}, body).value
    run("pypost.ui.widgets.fold.format_detector:detect_body_format",
        lambda: detect_body_format({"Content-Type": "text/plain"}, body),
        input_bytes=len(body.encode()), detected=detected)

elif case == "pretty_json":  # MS-2 json.loads + json.dumps(indent=2) as in display paths
    body = text(f"json_{size}.json")
    run("json.loads+json.dumps(indent=2) (response_view.py:468-469, mcp_result_view.py:136-137)",
        lambda: json.dumps(json.loads(body), indent=2), input_bytes=len(body.encode()))

elif case == "mcp_result":  # MS-2 Qt-free steps of the MCP result display path
    from pypost.core.sensitive_text_sanitizer import sanitize_text
    from pypost.ui.widgets.fold.format_detector import detect_body_format
    import pypost.ui.presenters.tabs_presenter  # noqa: F401  (app import order avoids the cycle)
    from pypost.ui.widgets.mcp_client.mcp_result_view import _content_lines
    inner = text(f"json_{size}.json")
    wire = json.dumps({"content": [{"type": "text", "text": inner}], "isError": False})

    def steps() -> str:
        payload = json.loads(wire)                      # mcp_client_presenter.py:597
        lines = _content_lines(payload.get("content"))  # mcp_result_view.py:111
        joined = sanitize_text("\n".join(lines))        # mcp_result_view.py:122
        fmt = detect_body_format(None, joined)          # mcp_result_view.py:126
        if fmt.value == "json":
            joined = json.dumps(json.loads(joined), indent=2)  # :136-137
        return joined
    run("mcp_client_presenter.py:597 + mcp_result_view.py:111-137 (Qt-free steps)", steps,
        input_bytes=len(wire.encode()))

elif case == "read_body":  # MS-2 HTTP body reader + size accounting as in http_client.py
    from pypost.core.http_response_body_reader import read_streamed_body
    total = {"10MB": 10 * 1024 ** 2, "50MiB": 50 * 1024 ** 2, "64MiB": 64 * 1024 ** 2}[size]
    harness.check_size(total)
    chunk = (b'{"k": "' + b"a" * (64 * 1024 - 10) + b'"}\n')

    class FakeResponse:
        def iter_content(self, chunk_size=None):
            sent = 0
            while sent < total:
                n = min(len(chunk), total - sent)
                sent += n
                yield chunk[:n]

        def close(self):
            pass

    def read() -> int:
        content, truncated = read_streamed_body(FakeResponse(), max_response_bytes=52_428_800)
        a = len(content.encode("utf-8"))  # http_client.py:388
        b = len(content.encode("utf-8"))  # http_client.py:396
        return a + b
    run("pypost.core.http_response_body_reader:read_streamed_body + http_client.py:388,396",
        read, input_bytes=total)

elif case == "sanitize":  # MS-3
    from pypost.core.sensitive_text_sanitizer import sanitize_text
    body = text(f"json_{size}.json")
    run("pypost.core.sensitive_text_sanitizer:sanitize_text",
        lambda: sanitize_text(body, env_vars=ENV, hidden_keys=HIDDEN), input_bytes=len(body.encode()))

elif case == "ws_entry":  # MS-3 WebSocket entry construction on the GUI thread
    from pypost.core.websocket_stream import build_stream_entry
    n_bytes = {"8MiB": 8 * 1024 ** 2, "10KBx100": 10 * 1024}[size]
    count = 1 if size == "8MiB" else 100
    payload = ("x" * 64 + " ") * (n_bytes // 65)

    def build() -> None:
        for i in range(count):
            build_stream_entry(payload=payload, env_vars=ENV, hidden_keys=HIDDEN,
                               truncate_bytes=262_144, seq=i, direction="in",
                               payload_format="text")
    run("pypost.core.websocket_stream:build_stream_entry", build, input_bytes=n_bytes * count)

elif case == "mask_json":  # MS-3
    from pypost.ui.widgets.response_mask_controller import format_masked_json
    full = json.loads(text("json_100KB.json"))
    keep = {"50KB": 50 * 1024 - 512, "100KB": 100 * 1024 - 512}[size]
    items = []
    for it in full["items"]:
        items.append(it)
        if len(json.dumps({"items": items}, indent=2)) > keep:
            items.pop()
            break
    body = json.dumps({"items": items, "token": "abc"}, indent=2)
    run("pypost.ui.widgets.response_mask_controller:format_masked_json",
        lambda: format_masked_json(body, ["token", "name"], indent=2), input_bytes=len(body))

elif case == "ws_filter":  # MS-4 per-keystroke WebSocket stream filter lower bound
    from pypost.core.websocket_stream import MessageStream, StreamQuery, build_stream_entry
    per = {"1KB": 1024, "13KB": 67_108_864 // 5000}[size]
    stream = MessageStream()
    payload = ("y" * 63 + " ") * (per // 64)
    for i in range(5000):
        stream.append(build_stream_entry(payload=payload, seq=i, direction="in",
                                         payload_format="text"))
    q = StreamQuery(search_text="needle-not-present")
    run("websocket_stream.py:StreamQuery.matches over 5,000 entries (filterAcceptsRow body)",
        lambda: sum(1 for e in stream.snapshot() if q.matches(e)),
        input_bytes=stream.total_retained_bytes, entries=len(stream))

elif case == "load_collections":  # MS-5
    from pypost.core.storage import StorageManager
    src = IN / {"100x50": "coll_100x50", "1x1000": "coll_1x1000"}[size]
    sm = StorageManager(data_dir=SB / "sm_load", collections_dir=src,
                        initialize_collections=False, initialize_environments=False)
    run("pypost.core.storage:StorageManager.load_collections", sm.load_collections,
        input_bytes=sum(f.stat().st_size for f in src.iterdir()))

elif case == "save_collection":  # MS-5 one save rewrites the whole collection file
    from pypost.core.storage import StorageManager
    from pypost.models.models import Collection
    src = IN / {"1x1000": "coll_1x1000"}[size]
    col = Collection.model_validate_json(next(src.iterdir()).read_text())
    target = SB / "sm_save"
    sm = StorageManager(data_dir=target, collections_dir=target / "collections",
                        initialize_collections=True, initialize_environments=False)
    one_req = len(col.requests[0].model_dump_json(indent=2))

    def save() -> None:
        sm.save_collection(col)
    run("pypost.core.storage:StorageManager.save_collection", save,
        input_bytes=len(col.model_dump_json(indent=2)), one_request_bytes=one_req)

elif case == "apply_index":  # MS-5 main-thread apply after async load (5,000 requests)
    from pypost.core.request_manager import RequestManager
    from pypost.core.storage import StorageManager
    src = IN / "coll_100x50"
    sm = StorageManager(data_dir=SB / "sm_idx", collections_dir=src,
                        initialize_collections=False, initialize_environments=False)
    cols = sm.load_collections()
    rm = RequestManager(sm, defer_initial_load=True)
    run("pypost.core.request_manager:RequestManager.apply_loaded_collections",
        lambda: rm.apply_loaded_collections(cols), requests=sum(len(c.requests) for c in cols))

elif case.startswith("import_parse"):  # MS-6 worker-side parse
    from pypost.core.collection_import import load_collection_import_candidates
    path = IN / f"import_{size}.json"
    harness.check_size(path.stat().st_size)
    progress = case == "import_parse"  # GUI worker path passes on_progress (checkpoint parser)
    cb = (lambda d, t: None) if progress else None
    cols, errs = load_collection_import_candidates(path, on_progress=cb)
    run("pypost.core.collection_import:load_collection_import_candidates"
        + (" (on_progress checkpoint parser, GUI worker path)" if progress else " (no checkpoint)"),
        lambda: load_collection_import_candidates(path, on_progress=cb),
        input_bytes=path.stat().st_size, collections=len(cols),
        requests=sum(len(c.requests) for c in cols))

elif case == "import_apply":  # MS-6 GUI-thread plan + apply (minus tree rebuild)
    from pypost.core.collection_import import load_collection_import_candidates, plan_collection_import
    from pypost.core.collection_import_apply import apply_imported_collections
    from pypost.core.request_manager import RequestManager
    from pypost.core.storage import StorageManager
    path = IN / f"import_{size}.json"
    incoming, _ = load_collection_import_candidates(path)
    base = StorageManager(data_dir=SB / "imp_base", collections_dir=IN / "coll_100x50",
                          initialize_collections=False, initialize_environments=False)
    existing = base.load_collections()
    shutil.rmtree(SB / "imp_runs", ignore_errors=True)
    counter = iter(range(100))

    def apply() -> None:
        target = SB / "imp_runs" / str(next(counter))  # fresh dir per run, cleanup outside timing
        sm = StorageManager(data_dir=target, collections_dir=target / "collections",
                            initialize_collections=True, initialize_environments=False)
        rm = RequestManager(sm, defer_initial_load=True)
        rm.apply_loaded_collections(list(existing))
        result = plan_collection_import(rm.get_collections(), incoming, {})
        apply_imported_collections(rm, result.collections, result.persisted)
    run("collection_import_actions.py:685-692 plan_collection_import + apply_imported_collections",
        apply, input_bytes=path.stat().st_size, existing_requests=5000,
        incoming_requests=sum(len(c.requests) for c in incoming))

elif case == "history_save":  # MS-7 save thread body (history_manager.py:296-299)
    from pypost.models.models import HistoryEntry
    data = json.loads(text("history_500x100KB.json"))
    entries = [HistoryEntry(**d) for d in data]
    out = SB / "history_save.json"

    def save() -> None:
        snapshot = list(entries)
        dumped = [e.model_dump() for e in snapshot]
        with open(out, "w", encoding="utf-8") as f:
            json.dump(dumped, f, indent=2)
    run("history_manager.py:291-299 _save_async body", save, entries=len(entries),
        file_bytes=(IN / "history_500x100KB.json").stat().st_size)

elif case == "history_load":  # MS-7 load (history_manager.py:259-268)
    from pypost.core.history_manager import HistoryManager
    path = IN / "history_500x100KB.json"
    run("pypost.core.history_manager:HistoryManager._load (via constructor)",
        lambda: HistoryManager(history_path=path), file_bytes=path.stat().st_size)

elif case == "yaml_convert":  # MS-7 YAML body -> JSON object
    from pypost.core.yaml_json_converter import convert_yaml_body_to_object
    body = text(f"yaml_{size}.yaml")
    run("pypost.core.yaml_json_converter:convert_yaml_body_to_object",
        lambda: json.dumps(convert_yaml_body_to_object(body)), input_bytes=len(body.encode()))

elif case == "ipc_tools":  # MS-8 START/UPDATE_TOOLS payload encode + pickle (Pipe codec)
    from pypost.core.mcp_worker_ipc import encode_tools, make_message
    from pypost.models.models import RequestData
    n, body_bytes = {"100KB": (100, 1024), "1MB": (1000, 1024), "10MB": (1000, 10 * 1024)}[size]
    tools = [RequestData(name=f"t{i}", body="b" * body_bytes, expose_as_mcp=True) for i in range(n)]

    def enc() -> int:
        return len(pickle.dumps(make_message("UPDATE_TOOLS", tools=encode_tools(tools))))
    run("mcp_worker_ipc.py:encode_tools + pickle (multiprocessing Connection.send codec)", enc,
        tools=n, pickled_bytes=enc())

elif case == "lib_mtime":  # MS-9 library status tree walk
    from pypost.core.library_manager_service import LibraryManagerService
    root = IN / f"lib_{size}"
    run("pypost.core.library_manager_service:LibraryManagerService._last_modified",
        lambda: LibraryManagerService._last_modified(root),
        files=sum(1 for _ in root.rglob("*") if _.is_file()))

elif case == "config_save":  # unticketed re-check: debounced main-thread settings save
    from pypost.core.config_manager import ConfigManager
    from pypost.models.settings import AppSettings
    cm = ConfigManager(config_dir=SB / "config")
    st = AppSettings()
    st.open_tabs = [f"tab-{i}" for i in range(50)]
    st.expanded_collections = [f"col-{i}" for i in range(100)]
    cm.save_config_strict(st)
    run("pypost.core.config_manager:ConfigManager.save_config_strict (atomic + 2x fsync)",
        lambda: cm.save_config_strict(st),
        file_bytes=(SB / "config" / "settings.json").stat().st_size)

elif case == "history_filter":  # MS-4 history panel filter body (Qt-free part)
    from pypost.models.models import HistoryEntry
    data = json.loads(text("history_500x100KB.json"))
    entries = [HistoryEntry(**d) for d in data]
    run("history_panel.py:197-200 filter predicate over 500 entries",
        lambda: [e for e in entries if "zz" in e.url.lower()], entries=len(entries))

else:
    raise SystemExit(f"unknown case {case}")
```

#### `ms/import_probe.py`: `MS-10`

```python
"""PYPOST-1618 MS-10: import one entry module after the M-14 guards are installed.

Run as: python -I -B -X importtime import_probe.py <module>; stderr carries importtime lines.
"""
from __future__ import annotations

import importlib
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: E402

harness.install()
t0 = time.perf_counter_ns()
importlib.import_module(sys.argv[1])
print(f"module={sys.argv[1]} wall_ms={(time.perf_counter_ns() - t0) / 1e6:.1f} guard_hits={len(harness.GUARD_HITS)}")
```

#### `ms/run.sh`: sandboxed launcher

```bash
#!/bin/bash
# PYPOST-1618 M-14 launcher: sandboxed env, hard timeout, isolated interpreter without .pyc writes.
R=/tmp/claude-501/s/111847176385/scratchpad/p1618
H=$R/home
cd "$R/sandbox" || exit 1
exec env -i PATH=/usr/bin:/bin HOME=$H XDG_CONFIG_HOME=$H/.config XDG_DATA_HOME=$H/.local/share \
  XDG_CACHE_HOME=$H/.cache XDG_STATE_HOME=$H/.local/state TMPDIR=$R/tmp QT_QPA_PLATFORM=offscreen \
  timeout -k 5 180 /home/src/.venv/bin/python -I -B "$@"
```

#### `ms/drive.sh`: plan driver

```bash
#!/bin/bash
# Run every (case size) pair in time mode, then a separate mem-mode process.
R=/tmp/claude-501/s/111847176385/scratchpad/p1618
cd $R
while read -r c s modes; do
  [ -z "$c" ] && continue
  for m in ${modes:-time mem}; do
    out=$($R/ms/run.sh $R/ms/cases.py "$c" "$s" "$m" 2>&1); rc=$?
    echo "$c $s $m rc=$rc :: $(echo "$out" | tail -1 | cut -c1-400)"
  done
done < "$1"
```

#### `ms/ms10.sh`: `MS-10` driver

```bash
#!/bin/bash
# MS-10: -X importtime per entry module, 1 warm-up + 5 runs each, sandboxed via run.sh.
R=/tmp/claude-501/s/111847176385/scratchpad/p1618
mkdir -p $R/out/importtime
for m in pypost.main pypost.daemon pypost.ui.main_window pypost.core.mcp_worker_process; do
  for i in 0 1 2 3 4 5; do
    $R/ms/run.sh -X importtime $R/ms/import_probe.py $m > $R/out/importtime/$m.$i.out 2> $R/out/importtime/$m.$i.err
    echo "$m run=$i rc=$? $(cat $R/out/importtime/$m.$i.out)"
  done
done
```

#### `ms/summarize.py`: result table builder

```python
"""Merge time and mem records per (case, size) into one markdown table row each."""
import json
import sys
from collections import OrderedDict

rows: "OrderedDict[tuple, dict]" = OrderedDict()
for line in open(sys.argv[1], encoding="utf-8"):
    r = json.loads(line)
    key = (r["case"], r["size"])
    d = rows.setdefault(key, {"target": r["target"]})
    for k, v in r.items():
        if k in ("env", "case", "size", "mode", "target"):
            continue
        if r["mode"] == "mem" and k in ("guard_hits",):
            d["guard_hits_mem"] = v
            continue
        d[k] = v
print("| Case | Size | Input bytes | Median ms | Min-max ms | Reps | Peak tracemalloc | RSS delta KiB | Notes |")
print("| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | --- |")
for (case, size), d in rows.items():
    notes = []
    for k in ("regions", "detected", "collections", "requests", "entries", "files", "tools",
              "pickled_bytes", "one_request_bytes", "incoming_requests", "brackets", "stopped", "error"):
        if k in d:
            notes.append(f"{k}={d[k]}")
    if d.get("guard_hits") or d.get("guard_hits_mem"):
        notes.append("guard=loopback-bind-probe-blocked")
    ib = d.get("input_bytes", d.get("file_bytes", ""))
    mm = f"{d['min_ms']}-{d['max_ms']}" if "min_ms" in d else ""
    pk = d.get("peak_tracemalloc_bytes", "")
    print(f"| `{case}` | {size} | {ib} | {d.get('median_ms', '')} | {mm} | {d.get('reps', '')} | {pk} | "
          f"{d.get('maxrss_delta_kb', '')} | {'; '.join(notes)} |")
```

#### Plans (case, size, modes; default modes `time mem`)

- `plan_a.txt`: mcp_result 100KB time; ws_entry 8MiB time; ws_filter 1KB time; load_collections 1x1000 time; save_collection 1x1000 time; apply_index 100x50 time; import_parse 2_5MB time; import_apply 2_5MB time; history_load 100KB time; yaml_convert 1MB time; ipc_tools 100KB time; lib_mtime 1000 time; history_filter 500 time; read_body 10MB time; mask_json 50KB time; sanitize 100KB time; detect_json 100KB time
- `plan_b.txt`: mcp_result 100KB; mcp_result 1MB; mcp_result 10MB; scan_json 100KB; scan_json 500KB; scan_json 1MB; scan_json 10MB; scan_json 50MiB time; scan_yaml 100KB; scan_yaml 500KB; scan_yaml 1MB; scan_yaml 10MB time; scan_xml 100KB; scan_xml 500KB; scan_xml 1MB; scan_xml 10MB; detect_json 1MB; detect_json 10MB; detect_json 50MiB time; detect_xml 1MB; detect_xml 10MB; detect_yaml 100KB; detect_yaml 1MB; detect_yaml 10MB time; detect_log 1MB; detect_log 10MB time; pretty_json 1MB; pretty_json 10MB; pretty_json 50MiB time; read_body 50MiB; read_body 64MiB; sanitize 1MB; sanitize 10MB; ws_entry 8MiB mem; ws_entry 10KBx100; mask_json 100KB; ws_filter 13KB; load_collections 100x50; load_collections 1x1000 mem; save_collection 1x1000 mem; apply_index 100x50 mem; import_parse 10MB; import_parse_noprogress 10MB time; import_apply 2_5MB; import_apply 10MB time; history_save 500; history_load 500; yaml_convert 100KB; yaml_convert 256KB; yaml_convert 1MB mem; ipc_tools 1MB; ipc_tools 10MB; lib_mtime 1000 mem; lib_mtime 5000
- `plan_c.txt`: scan_yaml 100KB; scan_yaml 500KB; scan_yaml 1MB; scan_yaml 10MB time; scan_xml 100KB; scan_xml 500KB; scan_xml 1MB; detect_json 1MB; detect_json 10MB; detect_json 50MiB time; detect_xml 1MB; detect_xml 10MB; detect_yaml 100KB; detect_yaml 1MB; detect_yaml 10MB time; detect_log 1MB; detect_log 10MB time; pretty_json 1MB; pretty_json 10MB; pretty_json 50MiB time; read_body 50MiB; read_body 64MiB; sanitize 1MB; sanitize 10MB; ws_entry 8MiB mem; ws_entry 10KBx100; mask_json 100KB; ws_filter 13KB; load_collections 100x50; load_collections 1x1000 mem; save_collection 1x1000 mem; apply_index 100x50 mem; import_parse 10MB; import_parse_noprogress 10MB time; import_apply 2_5MB; import_apply 10MB time; history_save 500; history_load 500; yaml_convert 100KB; yaml_convert 256KB; yaml_convert 1MB mem; ipc_tools 1MB; ipc_tools 10MB; lib_mtime 1000 mem; lib_mtime 5000
- `plan_d.txt`: scan_jsoncompact 100KB; scan_jsoncompact 505KB; size_label 10MB time; size_label 50MiB time; mcp_result 100KB mem; mcp_result 1MB; mcp_result 10MB; mcp_result 50MiB time; config_save default

`plan_b.txt` was stopped after `scan_json 1MB` (quadratic scan confirmed, section 12.6 item 2); its remaining cases were run as `plan_c.txt` without `scan_xml 10MB`.

### 13.3 Every case output

Environment record (`out/env.json`, plus interpreter details captured per record): commit `35db87351c950114a3a931cfa5dffe26af7af6ed`, `Linux 6.8.0-117-generic aarch64`, `6` CPUs, `6,051,764` kB RAM, loadavg `0.03 0.68 0.90`, Python `3.13.5`, PySide6 `6.11.1`, pydantic `2.14.0`, PyYAML C loader available `True`.

Merged table of `out/results.jsonl` (`118` records: `115` from the main session and `3` from the review round; time and memory passes merged per case and size; where a case ran twice, the later record is shown: `import_apply 2_5MB` first ran with directory cleanup inside the timed region (`621 ms`), then with cleanup outside it (`482 ms`, shown)). `guard=loopback-bind-probe-blocked` marks the `urllib3` import-time IPv6 probe (section 2.4).

| Case | Size | Input bytes | Median ms | Min-max ms | Reps | Peak tracemalloc | RSS delta KiB | Notes |
| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | --- |
| `scan_json` | 100KB | 103154 | 39.982 | 39.679-40.571 | 5 | 360371 | 768 | regions=1025 |
| `ws_entry` | 8MiB | 8388608 | 1.585 | 1.583-2.497 | 5 | 8388676 | 8192 |  |
| `ws_filter` | 1KB | 5120000 | 2.019 | 2.013-2.024 | 5 |  |  | entries=5000 |
| `load_collections` | 1x1000 | 964419 | 3.531 | 3.45-3.58 | 5 | 4174543 | 8008 | guard=loopback-bind-probe-blocked |
| `save_collection` | 1x1000 | 964419 | 42.025 | 2.286-84.35 | 5 | 2006875 | 1024 | one_request_bytes=864; guard=loopback-bind-probe-blocked |
| `apply_index` | 100x50 |  | 0.314 | 0.307-0.351 | 5 | 384780 | 128 | requests=5000; guard=loopback-bind-probe-blocked |
| `import_parse` | 2_5MB | 2793597 | 115.821 | 114.034-119.135 | 5 |  |  | collections=55; requests=2750 |
| `import_apply` | 2_5MB | 2793597 | 482.327 | 272.265-1142.24 | 5 | 5938572 | 9216 | incoming_requests=2750; guard=loopback-bind-probe-blocked |
| `history_load` | 100KB | 51367392 | 57.731 | 57.352-60.388 | 5 |  |  |  |
| `yaml_convert` | 1MB | 1048753 | 1008.095 | 1005.465-1010.532 | 5 | 78889092 | 179352 |  |
| `ipc_tools` | 100KB |  | 0.178 | 0.177-0.191 | 5 |  |  | tools=100; pickled_bytes=113639 |
| `lib_mtime` | 1000 |  | 100.151 | 98.541-100.693 | 5 | 164499 | 128 | files=2001 |
| `history_filter` | 500 |  | 0.016 | 0.016-0.017 | 5 |  |  | entries=500 |
| `read_body` | 10MB | 10485760 | 3.125 | 2.397-3.207 | 5 |  |  |  |
| `mask_json` | 50KB | 50489 | 2.518 | 2.511-2.524 | 5 |  |  |  |
| `sanitize` | 100KB | 103154 | 1.535 | 1.511-1.554 | 5 |  |  |  |
| `detect_json` | 100KB | 103154 | 0.225 | 0.223-0.236 | 5 |  |  | detected=json |
| `scan_json` | 500KB | 505041 | 796.836 | 790.68-807.666 | 5 | 1685030 | 5032 | regions=5000 |
| `scan_json` | 1MB | 1060516 | 3429.374 | 3423.017-3468.296 | 5 | 3514718 | 8932 | regions=10487 |
| `scan_yaml` | 100KB | 102564 | 93.405 | 92.577-94.821 | 5 | 6306583 | 12696 | regions=1523 |
| `scan_yaml` | 500KB | 500117 | 454.854 | 447.28-457.891 | 5 | 30646773 | 49044 | regions=7391 |
| `scan_yaml` | 1MB | 1048753 | 982.186 | 981.183-987.855 | 5 | 64211745 | 97036 | regions=15479 |
| `scan_yaml` | 10MB | 10485882 | 11570.01 | 11391.875-11627.004 | 5 | 639235120 | 821096 | regions=153992; memory pass: review round |
| `scan_xml` | 100KB | 102567 | 164.105 | 163.683-171.804 | 5 | 1263168 | 3440 | regions=1161 |
| `scan_xml` | 500KB | 500155 | 3695.245 | 3687.91-3701.954 | 5 | 5983616 | 16764 | regions=5633 |
| `scan_xml` | 1MB | 1048751 | 16067.279 | 16051.819-16101.253 | 5 | 13520319 | 30316 | regions=11797 |
| `detect_json` | 1MB | 1060516 | 2.624 | 2.589-3.068 | 5 | 3285284 | 7936 | detected=json |
| `detect_json` | 10MB | 10640895 | 36.574 | 36.303-39.754 | 5 | 32917353 | 55048 | detected=json |
| `detect_json` | 50MiB | 53400653 | 233.291 | 230.21-236.648 | 5 |  |  | detected=json |
| `detect_xml` | 1MB | 1048751 | 13.798 | 13.609-14.342 | 5 | 14569308 | 27960 | detected=xml |
| `detect_xml` | 10MB | 10485825 | 171.54 | 170.71-175.25 | 5 | 140838790 | 257880 | detected=xml |
| `detect_yaml` | 100KB | 102564 | 97.987 | 97.204-98.578 | 5 | 7888588 | 15832 | detected=yaml |
| `detect_yaml` | 1MB | 1048753 | 1042.326 | 1040.133-1043.963 | 5 | 78878407 | 103544 | detected=yaml |
| `detect_yaml` | 10MB | 10485882 | 11773.433 | 11703.014-12021.929 | 5 | 766968291 | 1145964 | detected=yaml; memory pass: review round |
| `detect_log` | 1MB | 1048648 | 377.603 | 374.132-378.179 | 5 | 20958678 | 29948 | detected=yaml |
| `mcp_result` | 100KB | 119588 | 4.021 | 4.01-4.051 | 5 | 757006 | 1152 | guard=loopback-bind-probe-blocked |
| `detect_log` | 10MB | 10485796 | 3895.497 | 3865.221-3935.228 | 5 |  |  | detected=yaml |
| `pretty_json` | 1MB | 1060516 | 5.772 | 5.738-5.914 | 5 | 4377069 | 9344 |  |
| `pretty_json` | 10MB | 10640895 | 68.219 | 67.929-68.768 | 5 | 45598747 | 96768 |  |
| `pretty_json` | 50MiB | 53400653 | 396.87 | 391.074-397.735 | 5 |  |  |  |
| `read_body` | 50MiB | 52428800 | 31.887 | 30.666-32.672 | 5 | 104897793 | 110312 |  |
| `read_body` | 64MiB | 67108864 | 30.494 | 30.449-31.851 | 5 | 104897793 | 110316 |  |
| `sanitize` | 1MB | 1060516 | 16.025 | 15.958-16.157 | 5 | 5971150 | 14080 |  |
| `sanitize` | 10MB | 10640895 | 181.411 | 179.66-182.71 | 5 | 59266873 | 127232 |  |
| `sanitize` | 50MiB | 53400653 | 1206.233 | 1194.916-1212.245 | 5 |  |  | review round |
| `ws_entry` | 10KBx100 | 1024000 | 0.431 | 0.424-0.447 | 5 | 14825 | 0 |  |
| `mask_json` | 100KB | 101657 | 5.704 | 5.492-6.305 | 5 | 1257532 | 3544 |  |
| `ws_filter` | 13KB | 66880000 | 19.086 | 19.067-19.664 | 5 | 53932 | 128 | entries=5000 |
| `load_collections` | 100x50 | 4836659 | 32.086 | 32.031-33.788 | 5 | 13885639 | 26056 | guard=loopback-bind-probe-blocked |
| `import_parse` | 10MB | 11022212 | 474.201 | 473.161-477.192 | 5 | 50317839 | 99968 | collections=217; requests=10850 |
| `import_parse_noprogress` | 10MB | 11022212 | 47.976 | 47.298-49.266 | 5 |  |  | collections=217; requests=10850 |
| `import_apply` | 10MB | 11022212 | 3805.361 | 2785.4-5054.717 | 5 |  |  | incoming_requests=10850; guard=loopback-bind-probe-blocked |
| `history_save` | 500 | 51367392 | 3401.283 | 2991.175-3787.875 | 5 | 468991 | 0 | entries=500 |
| `history_load` | 500 | 51367392 | 58.328 | 57.015-58.657 | 5 | 103065575 | 100676 |  |
| `yaml_convert` | 100KB | 102564 | 96.491 | 96.438-97.803 | 5 | 7899273 | 18024 |  |
| `yaml_convert` | 256KB | 262226 | 251.355 | 250.435-253.756 | 5 | 19710836 | 44800 |  |
| `ipc_tools` | 1MB |  | 2.094 | 2.074-2.126 | 5 | 2810787 | 3584 | tools=1000; pickled_bytes=1135283 |
| `ipc_tools` | 10MB |  | 3.641 | 3.554-3.671 | 5 | 13109703 | 15344 | tools=1000; pickled_bytes=10352408 |
| `lib_mtime` | 5000 |  | 170.001 | 167.868-229.442 | 5 | 2198444 | 2048 | files=10001 |
| `scan_jsoncompact` | 100KB | 102280 | 48.566 | 48.361-48.582 | 5 | 495093 | 1024 | regions=0; brackets=1595 |
| `scan_jsoncompact` | 505KB | 504988 | 1016.405 | 1010.445-1029.503 | 5 | 2455002 | 6528 | regions=0; brackets=7838 |
| `size_label` | 10MB | 10485760 | 0.229 | 0.218-0.251 | 5 |  |  |  |
| `size_label` | 50MiB | 52428800 | 7.574 | 7.31-7.859 | 5 |  |  |  |
| `mcp_result` | 1MB | 1228342 | 41.158 | 39.952-41.434 | 5 | 7709449 | 15852 | guard=loopback-bind-probe-blocked |
| `mcp_result` | 10MB | 12318657 | 464.681 | 459.64-467.526 | 5 | 76705660 | 140132 | guard=loopback-bind-probe-blocked |
| `mcp_result` | 50MiB | 61789295 | 3401.385 | 3366.576-3517.634 | 5 |  |  | guard=loopback-bind-probe-blocked |
| `config_save` | default | 4645 | 2.875 | 0.879-27.111 | 5 | 104538 | 128 | guard=loopback-bind-probe-blocked |

Non-zero exits (all other runs exited `0`):

```text
mcp_result 100KB time rc=1 :: ImportError: cannot import name 'McpClientTab' from partially initialized module 'pypost.ui.widgets.mcp_client' (most likely due to a circular import) (/home/src/pypost/ui/widgets/mcp_client
mcp_result 100KB mem rc=1 :: ImportError: cannot import name 'McpClientTab' from partially initialized module 'pypost.ui.widgets.mcp_client' (most likely due to a circular import) (/home/src/pypost/ui/widgets/mcp_client/
mcp_result 1MB time rc=1 :: ImportError: cannot import name 'McpClientTab' from partially initialized module 'pypost.ui.widgets.mcp_client' (most likely due to a circular import) (/home/src/pypost/ui/widgets/mcp_client/_
mcp_result 1MB mem rc=1 :: ImportError: cannot import name 'McpClientTab' from partially initialized module 'pypost.ui.widgets.mcp_client' (most likely due to a circular import) (/home/src/pypost/ui/widgets/mcp_client/__
mcp_result 10MB time rc=1 :: ImportError: cannot import name 'McpClientTab' from partially initialized module 'pypost.ui.widgets.mcp_client' (most likely due to a circular import) (/home/src/pypost/ui/widgets/mcp_client/
mcp_result 10MB mem rc=1 :: ImportError: cannot import name 'McpClientTab' from partially initialized module 'pypost.ui.widgets.mcp_client' (most likely due to a circular import) (/home/src/pypost/ui/widgets/mcp_client/_
scan_json 10MB time rc=124 ::
scan_json 10MB mem (plan_b): stopped by hand after the bound was confirmed (no record)
```

The six `mcp_result` failures were a circular import in the harness's import order. They were fixed by importing `pypost.ui.presenters.tabs_presenter` first, as the application does, and re-run in `plan_d.txt` (and one standalone `mcp_result 100KB time`).

`MS-10` (`out/ms10.log`; run `0` is the warm-up):

```text
pypost.main run=0 rc=0 module=pypost.main wall_ms=781.8 guard_hits=1
pypost.main run=1 rc=0 module=pypost.main wall_ms=736.1 guard_hits=1
pypost.main run=2 rc=0 module=pypost.main wall_ms=723.9 guard_hits=1
pypost.main run=3 rc=0 module=pypost.main wall_ms=729.5 guard_hits=1
pypost.main run=4 rc=0 module=pypost.main wall_ms=727.3 guard_hits=1
pypost.main run=5 rc=0 module=pypost.main wall_ms=733.4 guard_hits=1
pypost.daemon run=0 rc=0 module=pypost.daemon wall_ms=594.9 guard_hits=1
pypost.daemon run=1 rc=0 module=pypost.daemon wall_ms=599.4 guard_hits=1
pypost.daemon run=2 rc=0 module=pypost.daemon wall_ms=598.8 guard_hits=1
pypost.daemon run=3 rc=0 module=pypost.daemon wall_ms=605.0 guard_hits=1
pypost.daemon run=4 rc=0 module=pypost.daemon wall_ms=598.9 guard_hits=1
pypost.daemon run=5 rc=0 module=pypost.daemon wall_ms=595.0 guard_hits=1
pypost.ui.main_window run=0 rc=0 module=pypost.ui.main_window wall_ms=739.9 guard_hits=1
pypost.ui.main_window run=1 rc=0 module=pypost.ui.main_window wall_ms=739.7 guard_hits=1
pypost.ui.main_window run=2 rc=0 module=pypost.ui.main_window wall_ms=737.4 guard_hits=1
pypost.ui.main_window run=3 rc=0 module=pypost.ui.main_window wall_ms=746.1 guard_hits=1
pypost.ui.main_window run=4 rc=0 module=pypost.ui.main_window wall_ms=734.5 guard_hits=1
pypost.ui.main_window run=5 rc=0 module=pypost.ui.main_window wall_ms=737.1 guard_hits=1
pypost.core.mcp_worker_process run=0 rc=0 module=pypost.core.mcp_worker_process wall_ms=536.6 guard_hits=1
pypost.core.mcp_worker_process run=1 rc=0 module=pypost.core.mcp_worker_process wall_ms=373.3 guard_hits=1
pypost.core.mcp_worker_process run=2 rc=0 module=pypost.core.mcp_worker_process wall_ms=365.7 guard_hits=1
pypost.core.mcp_worker_process run=3 rc=0 module=pypost.core.mcp_worker_process wall_ms=365.8 guard_hits=1
pypost.core.mcp_worker_process run=4 rc=0 module=pypost.core.mcp_worker_process wall_ms=370.5 guard_hits=1
pypost.core.mcp_worker_process run=5 rc=0 module=pypost.core.mcp_worker_process wall_ms=371.3 guard_hits=1
```

**Harness label note:** the `mcp_result` case in `cases.py` (13.2) labels its `json.loads` step
`mcp_client_presenter.py:597`. That label is wrong. `:597` is the `json.loads` in `_parse_tools`,
which handles the tools list. The invoke-result `json.loads` is `_parse_invoke_payload` at
`:518`. The source in 13.2 is kept verbatim, as it ran. The measured operation, `json.loads` of
the wire body, is the same either way. `F-P1-003` cites the correct hop and treats the figure as
a lower bound, because `_sanitize_invoke_payload` is not in the case.

#### Review round (2026-12-07): unit-cost proxies (`ms/cases_r1.py`)

- **Harness:** the same `M-14` harness (`ms/run.sh`) and the same contract:
  - `env -i`;
  - audit hooks installed before any `pypost` import;
  - `RLIMIT_DATA 3 GiB`;
  - `timeout -k 5 180`;
  - `1` warm-up plus `5` runs;
  - no Qt application object (`qitem_build` asserts `QCoreApplication.instance() is None`).
- **Inputs:** the `50 MiB` and `10 MB` bodies from `gen_inputs.py`.
- **Proxies:** each one is a stand-in for a Qt call that cannot be timed without an application
  object, and is labelled as such where cited.
  - `utf16_copy`, `ci_search`, and `env_load` are Qt-free.
  - **Disclosed deviation from `M-14`** (`20-architecture.md`, "Runtime measurement is allowed
    only for Qt-free logic"): `qitem_build` creates PySide6 `QStandardItem` and
    `QStandardItemModel` objects. These are Qt data objects without an application object, view,
    or event loop. The case asserts `QCoreApplication.instance() is None`, and the bounds held.
  - `F-P3-003` does not depend on this case. Its rating rests on the low end being below
    `100 ms`, with the high end unknown. Without the proxy, the card would read
    `[unknown, unknown]`, rated P3 by the growth criterion, with the same measurement AC.

Plan (`ms/plan_r1.txt`):

```text
utf16_copy 50MiB time
utf16_copy 10MB time
ci_search 50MiB time
ci_search 10MB time
qitem_build 5100 time
qitem_build 1001 time
env_load 10 time
env_load 100 time
env_load 1000 time
```

Results (`out/results_r1.jsonl`, median of 5):

| Case | Size | Input bytes | Median ms | Min-max ms | Reps | Notes |
| --- | --- | ---: | ---: | --- | ---: | --- |
| `utf16_copy` | 50MiB | 53400653 | 30.949 | 30.885-32.072 | 5 |  |
| `utf16_copy` | 10MB | 10640895 | 2.608 | 2.603-5.031 | 5 |  |
| `ci_search` | 50MiB | 53400653 | 169.764 | 168.78-172.925 | 5 |  |
| `ci_search` | 10MB | 10640895 | 35.702 | 35.631-35.851 | 5 |  |
| `qitem_build` | 5100 |  | 6.821 | 6.8-6.898 | 5 | items=5100; qapp_created=False |
| `qitem_build` | 1001 |  | 1.304 | 1.294-1.338 | 5 | items=1001; qapp_created=False |
| `env_load` | 10 |  | 0.345 | 0.329-0.388 | 5 | environments=10; file_bytes=37862; guard=loopback-bind-probe-blocked |
| `env_load` | 100 |  | 1.64 | 1.62-1.707 | 5 | environments=100; file_bytes=383192; guard=loopback-bind-probe-blocked |
| `env_load` | 1000 |  | 13.58 | 13.398-13.76 | 5 | environments=1000; file_bytes=3882392; guard=loopback-bind-probe-blocked |

Source (`ms/cases_r1.py`, verbatim). The listing's comment `# F-P3-005: synchronous
load_environments` uses the finding ID from before renumbering; that finding is now `F-P3-004`.

```python
"""PYPOST-1618 review round 1: unit-cost proxies for estimates (M-14 contract).

Usage: cases_r1.py <case> <size> time. No QApplication / QGuiApplication is created;
`qitem_build` only constructs QStandardItem/QStandardItemModel data objects.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: E402

harness.install()  # audit hook + RLIMIT_DATA before any pypost or Qt import

import re  # noqa: E402
from pathlib import Path  # noqa: E402

IN = Path(harness.ROOT) / "inputs"
SB = Path(harness.ROOT) / "sandbox"
OUT = "results_r1.jsonl"
case, size, mode = sys.argv[1], sys.argv[2], sys.argv[3]


def run(target: str, fn, **extra) -> None:
    harness.run(case, target, size, fn, OUT, mode, **extra)


def text(name: str) -> str:
    p = IN / name
    harness.check_size(p.stat().st_size)
    return p.read_text(encoding="utf-8")


if case == "utf16_copy":  # proxy for QString -> str at toPlainText(): UTF-16 round trip
    body = text("json_50MiB.json") if size == "50MiB" else text(f"json_{size}.json")
    run("proxy: str.encode('utf-16-le').decode('utf-16-le') (toPlainText conversion)",
        lambda: len(body.encode("utf-16-le").decode("utf-16-le")), input_bytes=len(body))

elif case == "ci_search":  # proxy for one case-insensitive no-match find pass (C regex engine)
    body = text("json_50MiB.json") if size == "50MiB" else text(f"json_{size}.json")
    pat = re.compile(re.escape("needle-not-present"), re.IGNORECASE)
    run("proxy: re.search(IGNORECASE) no-match pass (one QTextDocument.find pass)",
        lambda: pat.search(body), input_bytes=len(body))

elif case == "qitem_build":  # proxy for refresh_tree full rebuild item creation
    from PySide6.QtCore import QCoreApplication, Qt
    from PySide6.QtGui import QStandardItem, QStandardItemModel
    assert QCoreApplication.instance() is None
    n_cols, per = {"5100": (100, 50), "1001": (1, 1000)}[size]

    def build() -> int:
        model = QStandardItemModel()
        for c in range(n_cols):
            col = QStandardItem(f"col-{c}")
            col.setData(f"cid-{c}", Qt.ItemDataRole.UserRole)
            for r in range(per):
                item = QStandardItem(f"GET req-{r}")
                item.setData(f"rid-{c}-{r}", Qt.ItemDataRole.UserRole)
                col.appendRow(item)
            model.appendRow(col)
        rows = model.rowCount()
        model.clear()
        return rows
    run("proxy: QStandardItem create + setData + appendRow (no view, no icons)", build,
        items=n_cols * (per + 1), qapp_created=QCoreApplication.instance() is not None)

elif case == "env_load":  # F-P3-005: synchronous load_environments (encryption off)
    from pypost.core.storage import StorageManager
    from pypost.models.models import Environment
    n = int(size)
    root = SB / f"env_{n}"
    sm = StorageManager(data_dir=root, collections_dir=root / "collections",
                        initialize_collections=True, initialize_environments=True)
    envs = [Environment(name=f"env-{i}",
                        variables={f"VAR_{j}": f"value-{i}-{j}-" + "x" * 40 for j in range(50)},
                        hidden_keys={"VAR_0", "VAR_1"}) for i in range(n)]
    sm.save_environments(envs)
    loaded = sm.load_environments()
    run("pypost.core.storage:StorageManager.load_environments (50 vars each)",
        sm.load_environments, environments=len(loaded),
        file_bytes=sm.environments_file.stat().st_size)

else:
    raise SystemExit(f"unknown case {case}")
```

### 13.4 Exact commands

```bash
# Phase 0 (repository, make-only, after the venv stamp pre-check)
td-log run test --task PYPOST-1618 -- make test
td-log run test --task PYPOST-1618 -- make lint
td-log run test --task PYPOST-1618 -- make typecheck
td-log run test --task PYPOST-1618 -- make verify-ai-tasks
td-log run test --task PYPOST-1618 -- make check-baseline-metrics
td-log run test --task PYPOST-1618 -- make check-mcp-fixtures
td-log run test --task PYPOST-1618 -- make check-ci-duration-evidence
# Failing-test re-runs, one per node or file (scratch flake_runs.sh)
td-log run test --task PYPOST-1618 -- make test PYTEST_ARGS="<node ids>"
# Inventory (scratch directory)
python3 -I inv_scan.py
# M-14 (scratch directory p1618/)
ms/run.sh $PWD/ms/gen_inputs.py
ms/drive.sh ms/plan_a.txt; ms/drive.sh ms/plan_b.txt; ms/drive.sh ms/plan_c.txt; ms/drive.sh ms/plan_d.txt
ms/ms10.sh
python3 ms/summarize.py out/results.jsonl > out/results_table.md
# Review round (2026-12-07, same scratch directory and harness)
# each line of ms/plan_r1.txt, logged to out/drive_r1.log in drive.sh's format:
ms/run.sh $PWD/ms/cases_r1.py <case> <size> time   # -> out/results_r1.jsonl
ms/run.sh $PWD/ms/cases.py sanitize 50MiB time
ms/run.sh $PWD/ms/cases.py detect_yaml 10MB mem
ms/run.sh $PWD/ms/cases.py scan_yaml 10MB mem
# Step 4 validation
td-log run test --task PYPOST-1618 -- make verify-ai-tasks
td-log run test --task PYPOST-1618 -- make lint
```

Read-only inspection used `grep`, `sed -n`, `find`, `wc`, `git log`, and `git show --stat`.

### 13.5 Integrity record (`AC-12`)

- Before the first harness process: `out/session_marker` touched and `git status --porcelain` saved;
  output was `?? ai-tasks/PYPOST-1618/` and `?? ai-tasks/sprint-2129/` only.
- After the last harness process: `git status --porcelain` was identical (`diff` empty).
  `find . -newer out/session_marker -type f` (excluding `.git/` and `ai-tasks/PYPOST-1618/`)
  returned nothing, so no `.pyc` file and no user data were written in the repository. No files
  were written under the sandbox `HOME` (its empty `XDG_*` directories were created before the
  run).
- Review round (2026-12-07): before the first process, `out/session_marker_r1` was touched and
  `git status --porcelain` was saved to `out/git_status_before_r1.txt`. After the last process:
  - `git status --porcelain` was identical (`diff` empty);
  - `find /home/src -newer out/session_marker_r1 -type f` (excluding `.git/` and
    `ai-tasks/PYPOST-1618/`) returned `0` files;
  - no files were written under the sandbox `HOME`.
- Pre-existing side effect from Phase 0 (not the harness): the gitignored core dump `/home/src/core`
  (section 12.4).
