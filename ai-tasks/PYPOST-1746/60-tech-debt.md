# PYPOST-1746 Technical Debt Analysis

## Shortcuts Taken

No temporary production hooks or new blockers were found in the MCP changes. The spawn test
installs a DEBUG file handler before calling the real worker entry point and removes it on exit.
This proves cross-process correlation while preserving the worker's default WARNING threshold.
Production visibility of lower-level worker events remains with
[PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660).

## Code Quality Issues

- The server uses 399 of 407 allowed lines. The implementation retained the supplier methods
  because the planned extra compaction was unnecessary. No cap or baseline changed.
- The new event resolves registered tool metadata before queueing. Execution still checks the
  registry after admission. A cancelled wait or unknown name may produce only a start event.
  The literal `-` hides unregistered names and matches the existing missing-value convention.
- Legacy activity payloads have no call ID. The decoder accepts missing or malformed fields,
  and the logger falls back to the ambient ID or `-`. A fallback cannot identify an old call
  uniquely. New payloads carry the call ID explicitly across the existing version 1 envelope.

## Missing Tests

The six focused MCP modules passed. The new module covers concurrent loopback HTTP calls,
validation at both stages, unbound helpers, cancellation, unknown names, activity round trips,
Qt imports and a real spawned worker. Its module-level `pytest.mark.timeout(60)` covers every
case. The barrier, readiness checks, notification waits and teardown all use bounded waits.

The end-to-end ID assertions exercise HTTP. WebSocket probes share the same call context,
thread pool and activity factory. The suite does not independently prove correlation against
a live WebSocket peer. The required four-component HTTP and spawned IPC paths are covered.

## Performance Concerns

Each invocation creates one ID and performs one extra registry lookup before waiting. The start
event uses lazy formatting. Activity storage remains bounded and adds one optional string per
entry. IDs stay out of metric labels to avoid a time series per call. No benchmark was required.

## Follow-up Tasks

No new MCP debt requires a separate issue. Step 8 covers the developer logging guide and the
four operation starts. There is no change to user controls.

### Packaging contract

**NON-BLOCKER — pre-existing** · [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)

```text
tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples
```

The baseline at `ec05d1ac` reproduced the package-set mismatch. The setuptools list omits
`pypost.ui.models`, `pypost.ui.views` and `pypost.ui.workers`. This task changes no packaging files.

### Double-response E2E

**NON-BLOCKER — pre-existing** · [PYPOST-1556](https://pypost.atlassian.net/browse/PYPOST-1556)

`tests/test_agent_e2e_double_response_body.py::test_agent_e2e_double_body_red_path_without_discard`

The first run reported a file-level failure before interruption. Both the baseline and the
three-worker rerun passed the file. The node above identifies the tracked settling issue.
The interrupted run did not retain a node-level traceback to confirm the same assertion.

### Full-suite results

**NON-BLOCKER — pre-existing**. The completed `make check WORKERS=3 WORKER_TIMEOUT=240`
run passed 517 files, skipped seven and failed eleven. Ten failing files also failed in a
separate worktree at `ec05d1ac` with the same symptoms. The reconfiguration test hit a busy
port once and passed at baseline and on both isolated reruns. The Qt process exited with
SIGBUS during the last listed display test on both revisions.

- [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)
  - `tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples`
  - `tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory`
- [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)
  - `tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles`
  - `tests/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip`
- [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567)
  - `tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift`
- [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553)
  - `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart`
- [PYPOST-1552](https://pypost.atlassian.net/browse/PYPOST-1552)
  - `tests/test_mcp_process_reconfigure_repro.py::test_process_reconfigure_reports_failed_restoration`
- [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475)
  - `tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates`
  - `tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery`
- [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
  - `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_enter_key_finds_next_match`
  - `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_new_response_clears_search_via_display_response`
  - `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_type_and_next_button_updates_match_counter`
  - `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_typed_query_with_no_matches`
  - `tests/test_tabs_presenter_response_display.py::test_error_discards_pending_chunk_flush`
- [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554)
  - `tests/test_solid_audit_baseline.py::TestSolidAuditBaseline::test_markdown_snapshot_matches_current_metrics`

The eight-worker run was interrupted after repeated timeouts. All four timed-out files
passed with three workers. The environment presenter, export teardown and double-response
files passed at baseline and on two reruns. The interrupted run retained no assertion details
for these transient failures. See [PYPOST-1305](https://pypost.atlassian.net/browse/PYPOST-1305)
for an existing environment presenter timing issue.
