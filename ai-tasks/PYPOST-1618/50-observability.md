# PYPOST-1618: Observability Implementation

**Task type:** audit only. This task is the performance and scalability audit. No files under
`pypost/`, `tests/`, `scripts/`, `doc/`, build files, or `.github/` were edited (`AC-12`,
[10-requirements.md](10-requirements.md)). The structure follows the accepted audit-only
precedent [PYPOST-1617/50-observability.md](../PYPOST-1617/50-observability.md).

## Logging Implementation

### Added Logs

None (`N/A`). `AC-12` forbids edits outside `ai-tasks/PYPOST-1618/`, so no runtime logging was
added or changed. The step skill (`td-50-observability`) asks for "necessary logging added for key
operations". This task adds no operations and changes no execution path, so there is nothing new
to instrument. The deliverable is [30-audit-report.md](30-audit-report.md).

This file records three things for Step 7 (`60-tech-debt.md`):

- the existing signals that already make the measured bottlenecks visible (verified controls);
- for each of the `18` findings, the signal that exists today and the signal its remediation
  should add, so each follow-up ticket has a measurable acceptance criterion;
- where a suggested signal is already owned by a `PYPOST-1617` follow-up
  (`PYPOST-1658`–`PYPOST-1669`, [PYPOST-1617/60-tech-debt.md](../PYPOST-1617/60-tech-debt.md)),
  the owning key, so the signal is referenced rather than proposed a second time.

### Log Structure

`N/A`: no new runtime logging. The existing conventions are in
[doc/dev/logging.md](../../doc/dev/logging.md): `snake_case_event key=value` messages with
`%`-style formatting. Two facts limit timing analysis from logs today:

- The GUI format has a timestamp (`%(asctime)s %(name)s %(levelname)s %(message)s`,
  `main.py:36-39`), so the gap between two GUI events can be computed from the log.
- The daemon uses `basicConfig(level=logging.INFO, stream=sys.stderr)` (`daemon.py:34`), which has
  no timestamp. Its time-to-ready cannot be read from the log. The shared logging setup that adds
  `%(asctime)s` is owned by `PYPOST-1660` (`PYPOST-1617` `TD-3`).

## Metrics Implementation

### Performance Metrics

`N/A`: no new production performance metrics (`AC-12`).

### Business Metrics

`N/A`: no new production business metrics (`AC-12`).

### System Health Metrics

`N/A`: no new production system health metrics (`AC-12`).

## Monitoring Integration

Production telemetry, dashboards, alerting rules, and log aggregation are **`N/A`** for this
audit-only task.

- [ ] Prometheus metrics (`N/A`: audit-only scope, `AC-12`)
- [ ] Grafana dashboards (`N/A`: audit-only scope, `AC-12`)
- [ ] Alerting rules (`N/A`: audit-only scope, `AC-12`)
- [ ] Log aggregation (`N/A`: audit-only scope, `AC-12`)

### Verified Positive Performance-Observability Controls

**Sources.** Finding facts, measurements, and delta states come from
[30-audit-report.md](30-audit-report.md). The accepted report inventories performance, not
signals. The one exception is the `R-P3-001` render histogram (§ 11.2). So every metric and log
name below was confirmed by a read-only `grep` over `pypost/` at base commit `35db8735` during
Step 6. Paths are relative to `pypost/`.

1. **Duration histograms with bounded labels.**
   - `template_expression_render_duration_seconds{render_path}` (`core/metrics_registry.py:348-353`)
     is observed in the `finally` block of `render_with_jinja`
     (`core/template_service_render.py:65-88`, called at `core/template_service.py:105`). This
     is the `R-P3-001` (`PYPOST-761`) histogram (§ 11.2).
   - `mcp_tool_call_duration_seconds{method,status}` (`core/metrics_registry.py:389-394`) times
     inbound MCP tool calls in thread mode.
   - `lifecycle_teardown_duration_seconds{owner,outcome}` (`core/metrics_registry.py:128-133`)
     times bounded teardowns. `owner` is normalized against an `8`-value set
     (`_LIFECYCLE_OWNERS`, `core/metrics_registry.py:30-41`, normalized at `:654`).
   - Other bounded duration histograms follow the same pattern:
     `websocket_probe_duration_seconds` (`:807`), `mcp_library_discovery_duration_seconds` (`:402`),
     and `mcp_library_save_duration_seconds` (`:426`).
2. **Cap and guard visibility.**
   - `response_body_truncated_total{method}` is incremented when the `50 MiB` HTTP cap applies
     (`core/http_client.py:372`). This makes the `R-P1-001` cap visible (§ 5.1).
   - `display_response_skip_pretty_print body_chars=%d threshold=%d` (`INFO`,
     `ui/widgets/response_view.py:406`) records the `100 KB` pretty-print guard of `R-P2-001`.
   - `refresh_tree_incremental` / `refresh_tree_completed collection_count=%d request_count=%d`
     (`INFO`, `ui/presenters/collection_tree_incremental.py:13-23`) tells the `R-P2-004`
     incremental path apart from the full rebuild.
3. **Timing logs that already exist.**
   - The fold worker logs its duration on every exit:
     `fold_scan_worker_completed` / `_cancelled` / `_failed` / `_error ... duration=%.4fs`
     (`ui/widgets/fold/fold_worker.py:71,86,93,104,112,119`). This covers only the worker path of
     `F-P1-001`.
   - History save: `history_manager_saved count=%d elapsed_ms=%.1f` (`DEBUG`,
     `core/history_manager.py:297`) and `history_manager_save_failed elapsed_ms=%.1f` (`ERROR`,
     `:306`).
     These cover the `F-P3-002` history path.
   - Spin-wait duration: `environment_storage_gateway_wait_idle_started` / `_timeout` /
     `_completed elapsed_ms=%d` (`core/qt/environment_storage_gateway.py:80,83,92`) and
     `collection_import_wait_idle_started` / `_timeout` / `_completed elapsed_ms=%d`
     (`ui/presenters/collection_import_actions.py:158,161,172`).
     These cover the `F-P3-006` loops.
   - Join timing: `adaptive_thread_join` logs `elapsed=` at `DEBUG` on success, `INFO` while
     waiting, and `WARNING` on deadline (`core/cancellation.py:300,310,323`). The zombie registry
     logs `elapsed=` (`core/zombie_thread_registry.py:169,182`). All of these are legacy shapes,
     and their rename is `PYPOST-1668`.
4. **Size and count context on the hot paths.**
   - `response_view_displayed status=%s size=%d format=%s` (`INFO`,
     `ui/widgets/response_view.py:393`).
   - `synchronous_fold_scan_dispatched size_bytes=%d format=%s` and
     `background_fold_scan_dispatched generation=%d size_bytes=%d format=%s` (`DEBUG`,
     `ui/widgets/fold/fold_controller.py:198,207`). These show which side of the `512,000`-character
     threshold a scan took.
   - `detect_body_format detected=%s source=header content_type=%s` and
     `detect_body_format detected=%s source=heuristic|fallback length=%d` (`DEBUG`,
     `ui/widgets/fold/format_detector.py:30-94`; header path `:31,41,50`, heuristic and fallback
     paths `:65,76,88,94`).
   - `collection_import_completed ... request_count=%d error_count=%d` (`INFO`,
     `ui/presenters/collection_import_actions.py:702`).
   - `load_environments_completed count=%d` (`INFO`, `core/storage.py:336`).
   - `mcp_tools_changed tool_count=%d restarting=true` (`INFO`, `core/qt/mcp_server.py:252`).
5. **State, outcome, and readiness signals.**
   - `mcp_server_instances{state}` over `stopped`/`starting`/`running`/`failed` and `mcp_server_up`
     (`core/metrics_registry.py:377-387,580-584`).
   - `gui_library_operations_total{operation,outcome}` with bounded sets
     (`core/metrics_registry.py:56-78,208-213`). These include `collection_import_file` and the
     `cancelled` outcome (`ui/presenters/library_presenter.py:911`).
   - `history_io_failures_total{operation}` and `request_errors_total{category}`
     (`core/metrics_registry.py:158-163,299-304`). `category` is the `8`-value `ErrorCategory` enum
     (`models/errors.py:8-16`).
   - Readiness: `main_window_ui_ready` (`ui/main_window_lifecycle.py:50`, logged after
     `start_enabled`) and `daemon_ready enabled_servers=%d` (`core/qt/daemon_runtime.py:179`,
     also cited in § 9.2).

**Not counted as controls (gaps that apply to every finding):**

- **No main-thread stall signal.** A `grep` for `event_loop_lag`, `main_thread_stall`, `ui_stall`,
  `ui_freeze`, and `slow_operation` returns `0` matches. None of the main-thread durations in
  § 4 (rows 1–14) is measured in production.
- **Process-mode MCP metrics read zero.** Workers record into `NullMetrics`. This is
  `PYPOST-1661`, which the report cites as limiting the visibility of `F-P2-001` (§ 2.1,
  `F-P2-001` card).
- **The daemon log has no timestamp** (`PYPOST-1660`, above).

### Conventions for the Suggested Signals

These conventions keep the per-finding rows short. All names are indicative; Step 7 tickets
fix the final names.

- **One shared duration histogram:** `gui_operation_duration_seconds{operation,thread,size_class}`.
  - `operation` is a fixed set, normalized to `other` the way `_normalize_*` already does:
    `format_detect`, `fold_scan`, `import_apply`, `mcp_result_display`, `mcp_server_stop`,
    `mcp_tools_restart`, `history_load_wait`, `copy_curl`, `response_search`, `chunk_flush`,
    `collection_save`, `history_save`, `tree_rebuild`, `env_load`.
  - `thread` is `main` or `worker`. After a fix moves work off the main thread, the
    `thread="main"` series is how the move is verified.
  - `size_class` is `lt_100k`, `lt_1m`, `lt_10m`, `ge_10m`, or `none`. These follow the § 2.2
    payload profiles. `none` is for count-driven operations.
  - At most `15 × 2 × 5 = 150` label combinations (each a histogram series of bucket, sum and
    count samples). There are no identity-bearing labels.
- **One budget log:** `gui_main_thread_budget_exceeded operation=%s elapsed_ms=%d size_bytes=%d`
  fires when a main-thread operation takes `100 ms` or more, the lower `M-5` band (§ 2.4). Every
  operation in the set above is started by a user action, so the volume is bounded by user
  actions, not remote input. The level follows the § 4.7 policy that `PYPOST-1659` records.
- **`elapsed_ms=` on existing events.** Add the field to the existing literal event, matching the
  `52` existing `elapsed_ms` occurrences in `15` files. Do not add a parallel event.
- **Backend parity and docs.** Each new instrument goes into `MetricsTrackerProtocol`,
  `NullMetrics`, `MetricsRegistry`, and `OtelMetricsTracker`, and is documented in
  `doc/prometheus_monitoring.md`. This is the same parity rule that `PYPOST-1662` states. The
  drift check that keeps the doc honest is `PYPOST-1667`. Record outside registry locks
  (`PYPOST-1647`).
- **No payload content.** Log sizes as integers and identifiers through the existing safe
  helpers. Never log bodies, queries, or tool results.
- **No tracing.** Correlation across components is `PYPOST-1663` (execution identifier). A
  tracing design is out of scope there and here.

## Validation Results

- [x] Confirmed the audit-only posture (`AC-12`). The only Step 6 edits are
  `ai-tasks/PYPOST-1618/50-observability.md` and the STEP 6 entry in
  [00-roadmap.md](00-roadmap.md), plus the orchestrator's citation corrections in
  [30-audit-report.md](30-audit-report.md) (see Notes). `ai-tasks/sprint-2129/` was not touched
- [x] Indexed all `18` findings (`1` P0, `6` P1, `4` P2, `7` P3) and the `PYPOST-689` delta
  (`6` Resolved, `6` Partially resolved, `0` Regressed, `0` Not addressed; unticketed `6` Not
  addressed, `1` Regressed) exactly as § 1, § 11.2, and § 12.1 record them
- [x] Confirmed every metric and log name cited here with a read-only `grep` over `pypost/`
- [x] Checked each suggested signal against the scopes of `PYPOST-1658`–`PYPOST-1669` and replaced
  owned signals with the key
- [x] Ran the quality gates after the Step 6 edits, wrapped with
  `td-log run test --task PYPOST-1618`:
  - `make lint`: exit `0`
  - `make verify-ai-tasks`: exit `0`
- [ ] Logs are correctly formatted (`N/A`: no new logs)
- [ ] Metrics are collected correctly (`N/A`: no new metrics)
- [ ] Logging works in error scenarios (`N/A`: no new logging)
- [ ] Large data structures are not logged (`N/A`: no new logging; the conventions above forbid
  payload content in suggested signals)
- [ ] Production logging or metrics instrumentation added (`N/A`: audit-only scope, `AC-12`)

## Performance Findings: Signals Today and Signals to Add

The table has one row for each of the `18` findings, in § 12.1 order with § 12.1 severities.
The finding cards in § 12.2 hold the authoritative evidence. "Acceptance hook" gives the
production-visible check for the follow-up ticket. Where the card already defines a measurement
AC, the hook repeats it. Step 6 adds no findings and changes no severity.

| ID | Sev | Signal today (verified) | Signal the remediation should add | Acceptance hook |
| --- | --- | --- | --- | --- |
| `F-P0-001` | P0 | `detect_body_format detected=%s source=%s` at `DEBUG` (`format_detector.py:30-94`): result, and length on the heuristic and fallback paths (`content_type` on the header path), no duration. No metric | `elapsed_ms=` and `bytes_inspected=` on `detect_body_format`; `gui_operation_duration_seconds{operation="format_detect",thread,size_class}`; budget log on breach. Not owned by any `PYPOST-1617` key | Card AC: peak memory below `2×` input and main-thread time below `100 ms` at `50 MiB`. In production, no `thread="main"` observation of `format_detect` in or above the `0.1 s` bucket at `ge_10m` |
| `F-P1-001` | P1 | Worker path: `fold_scan_worker_* duration=` (`fold_worker.py:71-119`). Sync path: `synchronous_fold_scan_dispatched size_bytes=` and `fold_scan_completed regions=` (`fold_controller.py:198,255`), with **no duration** below `512,000` characters | `elapsed_ms=` on `fold_scan_completed` (sync), mirroring the worker's `duration=`; `operation="fold_scan"` with `thread=main\|worker`, which also turns the worker's log-only duration into a metric | Card AC: XML and compact JSON at `500 KB` under `100 ms` on the main thread. `fold_scan` `thread="main"` stays below `0.1 s` at `lt_1m` |
| `F-P1-002` | P1 | `collection_import_completed ... request_count=%d error_count=%d` (`collection_import_actions.py:702`); `gui_library_operations_total{operation="collection_import_file",outcome}` (`:718`). No duration | `elapsed_ms=` on `collection_import_completed`, split into `plan_ms`, `apply_ms`, and `refresh_ms`; `operation="import_apply"`. After the move to a storage worker, `thread="worker"` carries the cost | `import_apply` `thread="main"` stays below `0.1 s` for the `10 MB` profile (measured today: `3,805 ms`, § 10.3) |
| `F-P1-003` | P1 | `mcp_client_call_tool_succeeded connection_id=%s kind=%s` (`mcp_client_presenter.py:457`); `mcp_client_call_tool_total{result}` (`:533`). No size, no display duration, no cap signal; `elapsed_s` is computed (`:445`) but not logged | `payload_bytes=` and `display_elapsed_ms=` on `mcp_client_call_tool_succeeded`; `operation="mcp_result_display"`; a cap counter that mirrors `response_body_truncated_total` (for example `mcp_client_result_truncated_total`, no labels). The call identifier is `PYPOST-1663` | The cap counter increments for an above-cap result. `mcp_result_display` `thread="main"` stays below `0.1 s` at `ge_10m` |
| `F-P1-004` | P1 | `mcp_tools_changed tool_count=%d restarting=true` (`qt/mcp_server.py:252`); `MCP server stopped` (`:231`, legacy shape, no `joined` or duration); `mcp_port_still_busy` `WARNING` (`:277`) on the `10 s` deadline; join-deadline `WARNING` (`cancellation.py:323`; its legacy shape is `PYPOST-1668`); `mcp_server_instances{state}` (state only) | `joined=` and `elapsed_ms=` on the stop event, added in the same change as its literal rename (rename owned by `PYPOST-1659`: `qt/mcp_server.py` is in its `20`-site escalation set); `mcp_tools_restart_completed elapsed_ms= port_wait_ms=`; `operation="mcp_server_stop"` and `"mcp_tools_restart"`. Process-mode worker exit and restart reasons are `PYPOST-1662`, not this finding | Card AC: Stop and restart with one connected SSE client under `100 ms` of GUI blocking. Zero `mcp_port_still_busy` and zero join-deadline `WARNING` for `mcp-server-<port>` in that test |
| `F-P1-005` | P1 | `library_presenter_teardown_started timeout_ms=%d active_ops=%d` (`library_presenter.py:1088`); `library_presenter_operation_cancelling` (`:1036`); `library_presenter_operation_cancel_timeout library_id= operation= timeout_ms=` `WARNING` (`:1057`); `library_presenter_teardown_completed all_joined=%s` (`:1098`); `gui_library_operations_total{outcome="cancelled"}` (`:911`). `library_presenter` is **not** in `_LIFECYCLE_OWNERS`, so this teardown is not in `lifecycle_teardown_duration_seconds` | Add `library_presenter` to `_LIFECYCLE_OWNERS` and record teardown metrics. This reuses `lifecycle_teardown_duration_seconds{owner="library_presenter",outcome}` and needs no new instrument. Add `elapsed_ms=` on `library_presenter_teardown_completed`. Owned elsewhere: identifier, cause, and `elapsed_ms` on the `cancel`/`timeout` events in `library_presenter.py` → `PYPOST-1669`; Git operations by subcommand and outcome → `PYPOST-1662` | `lifecycle_teardown_duration_seconds{owner="library_presenter"}` stays below `0.1 s` when the dialog closes during a clone. `library_presenter_operation_cancel_timeout` does not fire on close |
| `F-P1-006` | P1 | `history_load_async_dispatched` (`history_manager.py:94`) and `history_load_async_completed count=%d` (`:176`), no duration; `history_write_deferred reason=load_timeout owner=history_manager` `WARNING` (`:139` delete, `:156` clear) only when the `5 s` join expires. A join that ends before the timeout leaves no trace | `elapsed_ms=` on `history_load_async_completed`; after the fix, `history_write_queued reason=load_pending operation=clear\|delete` at `DEBUG`; `operation="history_load_wait"` until the join is removed. Not owned by any `PYPOST-1617` key | No `history_load_wait` observation with `thread="main"`. No `history_write_deferred reason=load_timeout` for Clear or Delete |
| `F-P2-001` | P2 | `mcp_registry_start_requested ... execution_mode=%s` (`mcp_server_registry.py:266`); `mcp_worker_spawned instance_id= pid=` (`mcp_process_supervisor.py:279`); `mcp_worker_started instance_id= pid=` (`:683`); `mcp_server_instances{state}`; `main_window_ui_ready` (`main_window_lifecycle.py:50`); `daemon_ready` (`daemon_runtime.py:179`). `started_at` is set on `STARTED` (`:681`), but no start duration is logged | `startup_ms=` on `mcp_worker_started`; a parent-side start-duration histogram (for example `mcp_worker_start_duration_seconds{outcome}` with `started\|failed\|timeout`). It is measured in the parent, so it works without `PYPOST-1661`. Owned elsewhere: worker metrics in process mode → `PYPOST-1661`; failure and restart reasons → `PYPOST-1662` (add start timeout as one of its reasons, not as a separate counter); daemon log timestamps → `PYPOST-1660` | Card AC: offscreen startup test with `3` process-mode servers. In production, the GUI time from `app_startup` (`main.py:157`) to `main_window_ui_ready` no longer grows by about `N ×` the per-worker start duration |
| `F-P2-002` | P2 | No log in `script_executor.py` (`0` logger calls); `request_errors_total{category="script"}` only on failure (`request_service.py:423`); `script_error tab_id= error=` `WARNING` (`tabs_presenter_worker.py:173`). No duration and no timeout signal | `post_script_completed elapsed_ms= outcome=ok\|error\|timeout` at `DEBUG` (new; `script_executor.py` is outside the `PYPOST-1669` file list); a timeout counted through the existing bounded `request_errors_total{category}`. Owned elsewhere: `elapsed_ms` and cause on `script_error` and on the `request_cancelled` events (`tabs_presenter_worker.py:132,140`) → `PYPOST-1669`; request identifier → `PYPOST-1663` | A script that exceeds the deadline produces one timeout outcome. Cancel-to-stop is visible as `elapsed_ms` on the cancel event (`PYPOST-1669`) and stays within the deadline |
| `F-P2-003` | P2 | `copy_curl_success request_id=%s length=%d` (`tabs_presenter.py:1077`); `copy_curl_failed` `ERROR` (`:1079`); `gui_copy_curl_actions_total` (`request_editor.py:493`). No duration | `elapsed_ms=` and `body_type=` on `copy_curl_success`; `operation="copy_curl"` | `copy_curl` `thread="main"` stays below `0.1 s` for a `1 MB` YAML body (measured today: `1,008 ms`, § 10.2) |
| `F-P2-004` | P2 | `gui_response_search_actions_total{source,has_matches}` (`response_view.py:148,258`); `response_search_typed query_len=%d matches=%d` (`:259`) and `response_search_find` (`:151`) at `DEBUG`. No duration, no document size | `elapsed_ms=` and `doc_chars=` on `response_search_typed`; `operation="response_search"` with `size_class` | Card AC: offscreen `QTextDocument` search timing at `10 MB` and `50 MiB` that replaces the proxies. In production, `response_search` `thread="main"` stays below `0.1 s` at `ge_10m` |
| `F-P3-001` | P3 | **None.** `_on_chunk_received` and `_flush_chunk_buffer` (`tabs_presenter_worker.py:182-206`) have no log or metric, so a starved display cannot be seen | One summary per stream at completion (bounded to one per request): `response_stream_flush_summary flushes=%d max_gap_ms=%d max_flush_ms=%d`; `operation="chunk_flush"` | Card AC: offscreen timing of one `append_body` at `10 MB` and `50 MiB` and of a continuous stream at `100 msg/s`. `flushes > 0` while a continuous stream is still running |
| `F-P3-002` | P3 | History: `history_manager_saved count= elapsed_ms=` (`history_manager.py:297`), `history_manager_save_failed elapsed_ms=` (`:306`), `history_io_failures_total{operation="save"}` (`:305`). Collections: **no log or metric** in `save_collection` (`storage.py:107-113`) | `bytes=` on `history_manager_saved`; `storage_collection_saved request_count= bytes= elapsed_ms=` at `DEBUG`; `operation="collection_save"` (`thread=main`, `worker` after the fix) and `"history_save"` (`thread=worker`) | Write amplification is visible as `bytes` per save, against `1,116×` and `500×` measured today (§ 10.1). `collection_save` `thread="main"` has no observations after the move to a worker |
| `F-P3-003` | P3 | `refresh_tree_incremental` / `refresh_tree_completed collection_count= request_count=` (`collection_tree_incremental.py:13-23`) already separates full rebuilds from incremental updates. No duration; the first token is dynamic (`%s`) | `elapsed_ms=` on both events; `operation="tree_rebuild"`. Literal event naming falls under the module-by-module migration of `PYPOST-1668` | Card AC: offscreen rebuild timing at `5,000` requests. In production, fewer `refresh_tree_completed` events relative to `refresh_tree_incremental` after inserts and removals become incremental |
| `F-P3-004` | P3 | `load_environments_completed count=%d file=%s` (`storage.py:336`); `environment_storage_async_load_dispatched` (`env_presenter.py:242`, encryption on only). No duration, no trigger | `elapsed_ms=` and `trigger=startup\|collections_changed` on the load event; `operation="env_load"` | No `env_load` on `collections_changed` that does not affect environments. `env_load` `thread="main"` has no observations once all loads go through the gateway |
| `F-P3-005` | P3 | `N/A` (documentation drift, no runtime path) | None. Any instrument that the rows above add must be documented and covered by the drift check of `PYPOST-1667` | The `PYPOST-1667` drift check passes with the new instruments |
| `F-P3-006` | P3 | `*_wait_idle_started` / `_timeout` / `_completed elapsed_ms=` for the environment gateway and import loops (`environment_storage_gateway.py:80,83,92`; `collection_import_actions.py:158,161,172`); `lifecycle_teardown_duration_seconds{owner="environment_storage_gateway"}`. No reentrancy signal | Keep the existing `elapsed_ms` events when the loops become signal-driven. Add one bounded value (for example `reentrant_pump_blocked`) to `lifecycle_events_total{event}` for reentrancy-guard hits. The agent sidecar sites are test tooling and need no signal | `lifecycle_events_total{event="reentrant_pump_blocked"}` is countable. The `wait_idle` `elapsed_ms` values do not regress |
| `F-P3-007` | P3 | `lifecycle_teardown_active_workers{owner}` (`metrics_registry.py:134-139`); zombie registry `elapsed=` logs (`zombie_thread_registry.py:169,182`, legacy shapes, `PYPOST-1668`). No count of threads created | Optional at P3: if a bounded pool is adopted, one unlabelled gauge of active pool threads. Otherwise no new signal | No production hook required. The pool gauge, if added, stays within the pool bound |

**Counts.** The table has `18` rows:

- `16` rows suggest new or extended signals.
- `F-P3-005` reuses `PYPOST-1667` only.
- `F-P3-007` is optional.

`6` rows defer part of their signal to a `PYPOST-1617` key: `F-P1-003`, `F-P1-004`, `F-P1-005`,
`F-P2-001`, `F-P2-002`, and `F-P3-003`. `F-P3-005` reuses `PYPOST-1667` in full.

## Coordination with `PYPOST-1617` Follow-ups

Each key's scope was read from [PYPOST-1617/60-tech-debt.md](../PYPOST-1617/60-tech-debt.md),
§ "New Consolidated Follow-up Debt Items". Signals in these scopes are referenced above, not
proposed again.

| Key | `PYPOST-1617` item | Owned signal used here | Referenced by |
| --- | --- | --- | --- |
| `PYPOST-1659` | `TD-2` | `ERROR`/`WARNING` policy (§ 4.7); literal names for the `20` escalation-set shapes, including the `4` in `core/qt/mcp_server.py` | `F-P1-004`; level of the budget log |
| `PYPOST-1660` | `TD-3` | Shared logging setup with `%(asctime)s` for the daemon | `F-P2-001`; Log Structure |
| `PYPOST-1661` | `TD-4` | Process-mode worker metrics reach the parent registry | `F-P2-001`; process-mode gap |
| `PYPOST-1662` | `TD-5` | Per-reason worker exit and restart counters; Git operations by subcommand and outcome; four-backend parity | `F-P1-004`, `F-P1-005`, `F-P2-001`; Conventions |
| `PYPOST-1663` | `TD-6` | Execution identifier across components | `F-P1-003`, `F-P2-002`; Conventions |
| `PYPOST-1667` | `TD-10` | `doc/prometheus_monitoring.md` inventory and drift check | `F-P3-005`; every new instrument |
| `PYPOST-1668` | `TD-11` | Legacy shapes, including join and zombie diagnostics (`cancellation.py:310,323`, `zombie_thread_registry.py`) | `F-P1-004`, `F-P3-003`, `F-P3-007` |
| `PYPOST-1669` | `TD-12` | Identifier, cause, and `elapsed_ms` on every failure, cancel, and timeout event in the HTTP-chain files (including `tabs_presenter_worker.py`) and Git-chain files (including `library_presenter.py`) | `F-P1-005`, `F-P2-002` |

The other four keys were checked and are not used, because none of them covers a performance
signal:

- `PYPOST-1658` (`TD-1`): URL secrets.
- `PYPOST-1664` (`TD-7`): inbound MCP log volume. No suggested log above is driven by remote
  input. If a later design adds one, it uses that key's limiter.
- `PYPOST-1665` (`TD-8`): accuracy of existing counters.
- `PYPOST-1666` (`TD-9`): redaction.

## `PYPOST-689` Delta (Observability View)

The table lists the delta rows that have an observability aspect, with states as § 11.2 scores
them. Totals for the `12` follow-ups: Resolved `6`, Partially resolved `6`, Regressed `0`, Not
addressed `0`. Unticketed (`7`): Not addressed `6`, Regressed `1`.

| Item | Delta state (§ 11.2) | Signal today (verified) | Observability residual |
| --- | --- | --- | --- |
| `R-P3-001` (`PYPOST-761`) | Partially resolved | `template_expression_render_duration_seconds{render_path}` in `render_with_jinja` (`template_service_render.py:65-88`) | The strict-conversion diagnostic render (`template_service.py:217`) compiles and renders with no metric. § 11.2 records "None: the residual meets no rubric criterion … Noted for the observability owner". No `PYPOST-1617` key covers it (`grep` for `template_service.py:217` and `PYPOST-761` in `PYPOST-1617/60-tech-debt.md` finds nothing). Step 7 decides whether to ticket it. It is not a finding |
| `R-P1-001` (`PYPOST-753`) | Partially resolved | `response_body_truncated_total{method}` (`http_client.py:372`) | The MCP client path has no cap and no cap signal → `F-P1-003` row |
| `R-P2-001` (`PYPOST-755`) | Partially resolved | `display_response_skip_pretty_print` (`response_view.py:406`) | `mcp_result_view.py` has no guard and no guard log → `F-P1-003` row |
| `R-P2-004` (`PYPOST-758`) | Partially resolved | `refresh_tree_incremental` vs `refresh_tree_completed` (`collection_tree_incremental.py:13-23`) | No duration → `F-P3-003` row |
| `R-P2-006` (`PYPOST-760`) | Partially resolved (not effective) | None | No flush signal → `F-P3-001` row |
| `R-P3-002` (`PYPOST-762`) | Resolved | `history_load_async_dispatched` / `history_load_async_completed count=` (`history_manager.py:94,176`) | No load duration; the related join → `F-P1-006` row |
| `P-005` (unticketed) | Not addressed | `request_errors_total{category="script"}` on failure only | → `F-P2-002` row |
| `P-015` (unticketed) | Not addressed | `history_manager_saved count= elapsed_ms=` (`history_manager.py:297`) | No byte count → `F-P3-002` row |
| `load_environments` sync (unticketed) | Not addressed | `load_environments_completed count=` (`storage.py:336`) | → `F-P3-004` row |
| `wait_idle` + `processEvents` (unticketed) | Not addressed | `environment_storage_gateway_wait_idle_* elapsed_ms=` (`environment_storage_gateway.py:80,83,92`) | → `F-P3-006` row |

The delta rows not listed have no observability aspect: `R-P1-002`, `R-P2-002`, `R-P2-003`,
`R-P2-005`, `R-P3-003`, `R-P3-004`, `P-004`, config load and save (Regressed, fsync, `2.9 ms`
median), and the `StyleManager` scan.

## Explicit Exclusions

- **No production change.** No logging, metrics, dashboards, alert rules, tests, scripts, docs,
  build files, or workflows were added or changed (`AC-12`).
- **No new findings and no severity change.** The `18` findings and their severities are those of
  § 12.1. Suggested signals are inputs for Step 7, not findings.
- **Names are indicative.** Instrument and event names above are suggestions. Step 7 tickets fix
  the final names under the conventions above.
- **Sibling scopes are not re-ticketed.** Signals owned by `PYPOST-1659`–`PYPOST-1663` and
  `PYPOST-1667`–`PYPOST-1669` are referenced only. The `5` § 12.3 candidates covered by sibling
  keys (`PYPOST-1647`, `PYPOST-1649` ×2, `PYPOST-1646`, `PYPOST-1621`) get no signal row.
- **Measurement ACs stay with the cards.** Offscreen timing and memory tests (`F-P0-001`,
  `F-P1-001`, `F-P1-004`, `F-P2-001`, `F-P2-004`, `F-P3-001`, `F-P3-003`) are test acceptance
  criteria from § 12.2. The hooks above add a production-visible check next to them and do not
  replace them.
- **Out of scope:** the OpenTelemetry wire-or-retire decision (`PYPOST-1667`) and any tracing
  design (`PYPOST-1663` also excludes one).
- **Performance doc refresh.** The `performance_audit.md` rewrite is Step 8 of this task
  (`F-P3-005`). The operator metrics doc is `PYPOST-1667`.

## Audit Reproducibility

Repository commands ran only through `make`, wrapped with `td-log`, as
[AGENTS.md](../../AGENTS.md) requires. No raw `pytest`, `flake8`, `mypy`, or `pip` was used.

| Command | Purpose | Step 6 exit |
| --- | --- | ---: |
| `td-log run test --task PYPOST-1618 -- make lint` | `flake8` on `pypost/`, test-lint baseline, Markdown lint, relative-link check | `0` |
| `td-log run test --task PYPOST-1618 -- make verify-ai-tasks` | AI-task artifact integrity | `0` |

The signal inventory used only read-only `grep` and `sed -n` over `pypost/` (for example
`grep -nE "(Histogram|Counter|Gauge)\(" pypost/core/metrics_registry.py`,
`grep -rn "elapsed_ms" pypost --include=*.py`, and `grep -n "logger\." <module>` for each module a
finding cites). No file was written outside `ai-tasks/PYPOST-1618/`.

Step 6 did not re-run `make test` or `make typecheck`. Their Phase 0 results on the same unmodified
tree stand (§ 1): `make test` exit `2` (`12` pre-existing failing files, each mapped to an open
key in § 12.4) and `make typecheck` exit `0`.

## Completion Criteria

| Criterion | Status | Evidence |
| --- | --- | --- |
| Necessary logging added for key operations | `N/A` | No runtime code changed (`AC-12`). Existing signals are in § "Verified Positive Performance-Observability Controls" |
| Metrics added for critical indicators (if applicable) | `N/A` | No runtime code changed. The suggested metrics are in the findings table, for Step 7 |
| File `50-observability.md` created and filled | Met | This file. Every template section is filled or marked `N/A` with a reason |
| Positive controls verified against code, with `file:line` | Met | Each cited name was confirmed by `grep` at `35db8735` |
| Findings index matches the report (`18`: `1` P0 / `6` P1 / `4` P2 / `7` P3) | Met | § "Performance Findings: Signals Today and Signals to Add", against § 1 and § 12.1 |
| `PYPOST-1617` follow-ups referenced, not re-proposed | Met | § "Coordination with `PYPOST-1617` Follow-ups" (`8` keys used, `4` checked and not applicable) |
| `PYPOST-689` delta matches § 11.2 (`6` / `6` / `0` / `0`; unticketed `6` / `1`) | Met | § "`PYPOST-689` Delta (Observability View)" |
| Quality gates run through `make` with `td-log` | Met | `make lint` `0`, `make verify-ai-tasks` `0` |
| Observability is ready for production | Met (unchanged) | No runtime code changed, so production observability is as before. The gaps are recorded per finding for Step 7 |
| `AC-12` holds | Met | Only `ai-tasks/PYPOST-1618/` changed |
| STEP 6 marked `[x]` by the acceptance gate owner | Pending | STEP 6 stays `[/]` in [00-roadmap.md](00-roadmap.md) until the review gate accepts it (`td-review`) |

## Notes

- Three minor `file:line` drifts were found in the accepted report while re-reading the code. The
  orchestrator verified each against the code and corrected them in
  [30-audit-report.md](30-audit-report.md) during Step 6; no mechanism or rating changed.
  - § 12.2 `F-P1-004` cited `qt/mcp_server.py:193`–`215` for `stop_server` and `:208`–`215`
    for "the join runs its full `2.0 s` and keeps the thread reference". The
    `adaptive_thread_join` call is at `:217`–`222`, the reference is cleared only when the
    thread is dead at `:223`–`224`, and `stop_server` ends at `:233`. The card now cites
    `:193`–`233` (join at `:217`–`222`) and `:217`–`224`.
  - § 4 row 5 cited `:193`–`215` for `stop_server`; it now cites `:193`–`233`.
  - § 4 rows 1–2 and the `F-P0-001` / `F-P1-001` cards cited `stream_view.py:543` for
    `detect_body_format` and `:551` for `ensure_scanned`. The calls are at `:544` and `:552`,
    and the report now cites those lines. The § 5.1 range `stream_view.py:531`–`552` was
    already correct.
- The cross-cutting gap, no main-thread stall signal, is why one shared histogram is suggested
  rather than `14` separate instruments. Step 7 may fold it into the `F-P0-001` blocker ticket
  or create a single shared-instrument ticket that the other rows depend on.
