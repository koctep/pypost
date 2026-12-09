# PYPOST-1672: Observability Implementation

## Verdict

**Jira-only / no product runtime change — no new logs or metrics in this task.**

PYPOST-1672 produced planning Markdown and 8 Jira Debt children (PYPOST-1717..PYPOST-1724 under
epic [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648), sprint 2133). No file under
`pypost/` changed (`40-code-cleanup.md` § Scope), so the template's runtime sections (syslog
levels, structured logs, Prometheus, Grafana, alerting) are `N/A` here.

This task's observability is:

1. **Process observability**: the td-log timeline, per-step worklogs, and JQL verification.
2. **Downstream expectations**: the log call sites in the six target functions that each
   child's refactor must keep, and the `DCF-7` gate output that makes the complexity work
   observable.

## Process Observability

| Signal | Source | What it records |
| ------ | ------ | --------------- |
| td-log timeline | `td-log <type> --task PYPOST-1672` (orchestrator) and `td-log run test --task PYPOST-1672 -- make <target>` (every gate in Steps 1, 2, 4, 5, 6) | Ordered step and gate events in `$TD_TIMELINE_DB`; durations are derived from the row sequence |
| Worklogs | One per subagent on PYPOST-1672 (`tokens_used`, `role`, `step`, `step_name`), plus estimation worklogs on each new child (Step 4) | Effort and token spend per step and role (execution, review, estimation) |
| JQL verification | AC-6 queries in `00-roadmap.md` § STEP 4 | `parent = PYPOST-1648 AND sprint = 2133` → 8; missing-sprint / missing-SP query → 0 |
| Per-issue checks | `jira_get_issue` after each create, link, and sprint call (`00-roadmap.md` § STEP 4) | Type, parent, priority, labels, summary, SP, sprint id, `issuelinks` (17 of 17) |
| Decomposition record | `ai-tasks/PYPOST-1648/decomposition-notes.md` | Provisional ID → Jira key, SP, ordering, links |

Every Jira key and query result above is in the roadmap, so the run can be audited from the
repository and Jira without the chat history.

## Downstream Observability Expectations

The children are behaviour-preserving refactors (NFR-1). They add no new log events or metrics
unless a child's own Step 6 finds a gap. They must keep every existing log call site:
**the same event name, format string, argument order, level, and position relative to the
surrounding state changes and callbacks** (`20-architecture.md` § Shared Refactoring Pattern).
A call site can move into an extracted helper. It cannot be merged with another site, dropped,
or reordered.

Inventory at HEAD `ef032ce3` (`logger = logging.getLogger(__name__)` in each module):

| Child | Function (span) | Log sites | Metric calls |
| ----- | --------------- | :-------: | :----------: |
| PYPOST-1718 `DCF-1` | `variable_resolver.py` `resolve` (43–309) | 3 | 0 |
| PYPOST-1723 / PYPOST-1724 `DCF-2a` / `DCF-2b` | `mcp_process_supervisor.py` `_monitor_loop` (743–1082) | 12 | 0 |
| PYPOST-1720 `DCF-3` | `mcp_worker_process.py` `worker_main` (149–357) | 7 + `basicConfig` | 0 |
| PYPOST-1722 `DCF-4` | `mcp_servers_dialog.py` `_McpServerEditor.__init__` (458–686) | 2 | 0 |
| PYPOST-1721 `DCF-5` | `mcp_server_registry.py` `reconcile_references` (720–888) | 3 | 0 |
| PYPOST-1719 `DCF-6` | `qt/websocket_transport.py` `_on_ssl_errors` (88–150) | 1 | 0 |

Total: 28 `logger.*` calls plus 1 `logging.basicConfig`, and 0 metric calls. None of the six
spans calls the metrics tracker; `mcp_server_registry.py` uses `self._metrics` only outside
`reconcile_references`. Sites marked *(test)* are already asserted by name in an existing test.
The rest are unpinned, and the child's characterization suite should pin them (`caplog` per
`do-testing`).

### PYPOST-1718 — `DCF-1` `resolve` (`pypost/core/variable_resolver.py`)

- `:261` DEBUG `variable_resolution_completed` (7 counts) *(test:
  `test_library_manifest_observability.py`)*
- `:275` WARNING `variable_resolution_missing_required` *(test: same file,
  `test_library_manifest_and_overlay_repro.py`)*
- `:282` WARNING `variable_resolution_validation_failed`
- These three are the "logging" helper cluster in `20-architecture.md` § DCF-1. They must still
  run before `VariableResolutionResult` is built and before the `strict_required` raise.

### PYPOST-1723 / PYPOST-1724 — `DCF-2a` / `DCF-2b` `_monitor_loop`

File `pypost/core/mcp_process_supervisor.py`. `DCF-2a` pins the sites; `DCF-2b` keeps them.

- `:766` INFO `mcp_worker_restart_counter_reset` *(test: `test_mcp_process_autorestart_repro.py`)*
- `:800`, `:833` ERROR `mcp_worker_unexpected_exit` (two sites, different branches)
- `:823`, `:1017` ERROR `mcp_worker_restart_exhausted` *(test: autorestart repro)*
- `:853`, `:989` INFO `mcp_worker_restart_scheduled` *(test: autorestart repro)*
- `:895` WARNING `mcp_worker_memory_warning` *(test: `test_mcp_process_resource_limits_repro.py`)*
- `:914` ERROR `mcp_worker_memory_exceeded` *(test: resource limits repro)*
- `:953` ERROR `mcp_worker_heartbeat_timeout` *(test: `test_mcp_ipc_heartbeat_watchdog_repro.py`)*
- `:1058` EXCEPTION `mcp_supervisor_restarting_callback_error`
- `:1069` EXCEPTION `mcp_supervisor_unexpected_exit_callback_error`
- The duplicate event names are different branches and stay separate sites unless the format
  strings are byte-identical. The two `logger.exception` sites keep the traceback and stay in
  the post-lock callback dispatch.

### PYPOST-1720 — `DCF-3` `worker_main` (`pypost/core/mcp_worker_process.py`)

- `:151` `logging.basicConfig(level=logging.WARNING)`: keep as the first statement.
  PYPOST-1660 replaces it, and whichever lands second rebases.
- `:186` WARNING `mcp_worker_ipc_version_rejected` *(test:
  `test_mcp_ipc_protocol_version_repro.py`)*
- `:247` DEBUG `mcp_worker_template_service_initialized` *(test:
  `test_pypost_1563_failing_repro.py`)*
- `:282` ERROR `mcp_worker_update_tools_failed` (sent with the `WORKER_ERROR` reply)
- `:301` DEBUG `mcp_worker_variables_updated` *(test: `test_pypost_1563_failing_repro.py`)*
- `:330`, `:339` WARNING `mcp_worker_debug_opcode_rejected` (`DEBUG_ABORT`, `DEBUG_HANG`)
- `:347` EXCEPTION `mcp_worker_fatal`: stays on the outermost handler
- The worker's other observable output is its IPC replies (`ACK`, `HEARTBEAT_PONG`, `EXITED`,
  `WORKER_ERROR`), which `DCF-3`'s characterization suite pins. PYPOST-1661 (metrics over IPC)
  adds one dispatch-table handler, not a log change.

### PYPOST-1722 — `DCF-4` `_McpServerEditor.__init__` (`pypost/ui/dialogs/mcp_servers_dialog.py`)

- `:501` DEBUG `mcp_server_editor_port_suggested`
- `:523` WARNING `"Failed to load builtin collection entries: %s"`: free-text, not an event
  name. Keep it byte-identical. Renaming it is out of scope (a separate issue if wanted).

### PYPOST-1721 — `DCF-5` `reconcile_references` (`pypost/core/mcp_server_registry.py`)

- `:764` DEBUG `mcp_registry_reconcile_standalone_bundled_server`
- `:801` DEBUG `mcp_registry_reconcile_standalone_library_server` *(test:
  `test_mcp_standalone_execution_repro.py`)*
- `:837` DEBUG `mcp_registry_ordinary_library_collection_unresolved` *(test:
  `test_mcp_library_lifecycle.py`)*
- One site per reference kind: each moves into its per-kind check helper and keeps its place in
  the evaluation order (the lookup call order is pinned).

### PYPOST-1719 — `DCF-6` `_on_ssl_errors` (`pypost/core/qt/websocket_transport.py`)

- `:145` WARNING `websocket_transport_ssl_errors_encountered` *(test:
  `test_websocket_tls_policy.py`)*. It is logged after classification and **before**
  `self._listener.on_tls_errors(...)`. It logs `count` and the message list only, not
  certificate objects (keep that bound).
- The broad catches at `:124`, `:131` are not log sites but move into helpers; record their new
  lines for PYPOST-1655 (`20-architecture.md` § DCF-6).

### PYPOST-1717 — `DCF-7` complexity gate (tooling)

`DCF-7` adds no runtime code. Its observability is its gate output (`20-architecture.md`
§ DCF-7):

- `make check-complexity`: exit 0 on pass. Exit 1 when a registered function's measured
  `(CC, ND)` exceeds its cap or the qualname no longer exists. Each failure line should name
  `<repo path>::<qualname>`, measured vs cap, so CI logs show which function regressed
  (recommended; not in the PYPOST-1717 AC).
- `make complexity-report MODULE=<path>`: one row per function (`qualname, LOC, CC, ND`),
  nested defs included. Every function child records this output in its roadmap as evidence for
  AC-1 and for its helper registrations.
- Audit mismatches (measured vs audit values) are recorded in `DCF-7`'s roadmap and commented
  on PYPOST-1648.

## Monitoring Integration

- [ ] Prometheus metrics: N/A (no runtime change; the children add no series)
- [ ] Grafana dashboards: N/A
- [ ] Alerting rules: N/A
- [ ] Log aggregation: N/A (existing event names stay unchanged, so aggregation queries keep
  working after the refactors)
- [x] td-log timeline and per-step worklogs on PYPOST-1672
- [x] Child traceability: `DCF-*` → PYPOST-1717..PYPOST-1724 (`decomposition-notes.md`)
- [x] Downstream preserve-lists defined per child (above)

## Validation Results

- [x] Logs are correctly formatted: N/A (no logs added)
- [x] Metrics are collected correctly: N/A (no metrics added)
- [x] Logging works in error scenarios: N/A (no logs added)
- [x] Large data structures are not logged: N/A here. Children keep the existing bounded
  arguments (counts, names, message lists).
- [x] Metrics are available for monitoring: N/A
- [x] Inventory re-derived by grepping the six spans at HEAD `ef032ce3` for `logger.`,
  `logging.`, `metric`, tracer / span, `print(`, `sys.stderr`, `warnings.warn`; test pins found
  by grepping `tests/` for each event name
- [x] `make lint`: exit 0 — flake8 `pypost/` clean, test lint OK (408 accepted legacy
  occurrences), Markdown lint OK (17 files), relative link check OK (19 files)
- [x] `make verify-ai-tasks`: exit 0 — baseline OK (562 completed tasks; 2 grandfathered
  legacy gaps)

## Notes

- Not pinned by any test today: 10 messages at 12 sites (`variable_resolution_validation_failed`,
  `mcp_worker_unexpected_exit` ×2, both `mcp_supervisor_*_callback_error`,
  `mcp_worker_update_tools_failed`, `mcp_worker_debug_opcode_rejected` ×2, `mcp_worker_fatal`,
  `mcp_server_editor_port_suggested`, the builtin-collection warning,
  `mcp_registry_reconcile_standalone_bundled_server`). Each child's characterization step
  (FR-10) covers them, so no extra issue is needed.
- STEP 6 stays `[/]` in `00-roadmap.md`; the orchestrator marks `[x]` after review passes.
