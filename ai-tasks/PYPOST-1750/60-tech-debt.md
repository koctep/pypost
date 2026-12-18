# PYPOST-1750 — Technical debt analysis

No BLOCKER was found.

## Shortcuts Taken

None in production code. The constructors, input groups and `_add` / `_edit` match
`20-architecture.md`, and no cap, typing baseline, skip or xfail was added. Three changes go beyond
the design, all in tests:

- `tests/test_env_dialog.py` gained a fixture that disposes of its unparented dialogs. With this
  task's change the file crashed at exit in 8 of 8 isolated runs, against 0 of 8 at the base commit.
  The undisposed dialogs predate the task; the change exposed them. The file has passed since,
  including in full runs 2 and 3.
- `tests/test_mcp_dialog_wiring.py` also checks four server actions, added after the Step 4 review.
- `tests/test_mcp_controls_presenter.py` compares what the providers return instead of only checking
  that they are callable, for the same reason.

## Code Quality Issues

- The generated `repr` of an input group can include environments with secrets. No log call formats
  a group today, and none should.
- `_add` and `_edit` repeat the `McpEditorWorkspace` construction. The design accepts this because a
  shared helper would break the frozen function list of the dialog module.
- `McpEditorLibrary.service` is `Any`, and `library_service` of `McpServersDialog` has no
  annotation. Neither was typed before.
- `pypost/ui/dialogs/mcp_servers_dialog.py` is still 1,606 lines, down from 1,615.
- `tests/test_mcp_builtin_paired_env.py` has an unused `Path` import, and
  `tests/test_mcp_library_collection_pypost_1280_repro.py` has three lines over 100 characters. Both
  predate this task.

The change adds no hardcoded production value. The limit of seven inputs in
`tests/test_mcp_dialog_dependencies.py` comes from the design.

## Missing Tests

Every new or changed test module has an explicit timeout marker. The new wiring tests open no modal
loop and need no waits.

No test names the server list's edit, remove, overlay save and failed save messages, or the editor's
accepted save, rejected save, wizard and built-in copy messages. This gap predates the task.

## Performance Concerns

None found. Opening a dialog creates three small frozen objects and reads collections, environments
and configurations as often as before.

## Follow-up Tasks

### Test runs

| Run of `make test` | Files | Passed | Failed | Skipped |
| --- | --- | --- | --- | --- |
| Base commit `2db285ba` | 537 | 521 | 9 | 7 |
| 1, before the `tests/test_env_dialog.py` fixture | 539 | 521 | 11 | 7 |
| 2, after the fixture | 539 | 519 | 13 | 7 |
| 3, final code, tests and documentation | 539 | 522 | 10 | 7 |

Nine files failed in all four runs. Run 1 also had the `tests/test_env_dialog.py` crash and one
load-sensitive failure. Run 2 had four load-sensitive failures, and run 3 had one port
collision. After run 3 only the wording of three Markdown files and the roadmap changed.

Join each file and test below with `::` for the node ID. Run a file with
`make test PYTEST_ARGS=<file>`.

### NON-BLOCKER — pre-existing

These tests also fail at the base commit, as in the
[previous task](../PYPOST-1749/60-tech-debt.md).

- [PYPOST-1474][1474] `tests/test_bundled_examples_packaging.py`
  - `test_explicit_packages_cover_application_tree_and_examples`
- [PYPOST-1474][1474] `tests/test_makefile_install_seed_contract.py`
  - `test_committed_seed_covers_independent_source_inventory`
- [PYPOST-1566][1566] `tests/test_hidden_fields_syntax_validation_repro.py`
  - `test_model_setData_invalid_then_valid_updates_roles`
  - `test_table_set_data_exposes_invalid_background_and_tooltip`
- [PYPOST-1567][1567] `tests/test_lockfile_verification.py`
  - `test_repro_check_lock_dev_detects_no_drift`
- [PYPOST-1553][1553] `tests/test_mcp_process_autorestart_repro.py`
  - `test_initial_start_failure_does_not_trigger_auto_restart`
- [PYPOST-1475][1475] `tests/test_pypost_1077_verification_artifacts.py`
  - `test_dialog_audit_report_has_full_discovery_and_coherent_aggregates`
- [PYPOST-1475][1475] `tests/test_pypost_1287_failing_repro.py`
  - `test_live_report_inventory_loc_matches_discovery`
- [PYPOST-1636][1636] `tests/test_response_search_flow_integration.py`
  - `TestResponseSearchFlowIntegration::test_enter_key_finds_next_match`
  - `TestResponseSearchFlowIntegration::test_new_response_clears_search_via_display_response`
  - `TestResponseSearchFlowIntegration::test_type_and_next_button_updates_match_counter`
  - `TestResponseSearchFlowIntegration::test_typed_query_with_no_matches`
- [PYPOST-1636][1636] `tests/test_tabs_presenter_response_display.py`, a native crash: bus error at
  the base commit and in runs 1 and 3, abort in run 2
  - `test_error_discards_pending_chunk_flush`

### NON-BLOCKER — intermittent

These tests were not seen failing at the base commit: all six files passed in its one full run.
Each file failed in one full run with this change, then passed in the other two and when rerun
outside the full suite. None of these files was changed by this task. Five failures are exceeded
time limits whose root cause was not investigated. The sixth is a port collision.

- [PYPOST-1755][1755]: three tests that exceeded a time limit
  - `tests/test_collection_import_decode_cancellation.py` (run 1: 1005.888 ms, limit 1000 ms).
    The limit is not tight: PYPOST-1267 recorded about 2 ms.
    - `test_cancellation_during_real_file_loading[yaml]`
  - `tests/test_makefile_shared_readiness.py` (run 2: 5 s subprocess limit).
    [PYPOST-1753][1753] covers another test and cause in this file.
    - `test_parallel_workspace_materialization_under_load_budget`
  - `tests/test_presenter_teardown_contract_repro.py` (run 2: 101 ms, deadline 100 ms)
    - `test_history_manager_teardown_persists_accepted_append_to_real_file`
- [PYPOST-1555][1555]: files killed at the 120 s worker limit in run 2, with the test then running
  - `tests/test_makefile_target_filtering.py`
    - `TestTargetFiltering::test_pytest_args_narrows_test_run`
  - `tests/test_makefile_target_install_test.py`
    - `TestTargetInstallTest::test_test_succeeds_after_install`
- [PYPOST-1639][1639]: a port collision in run 3, `address already in use`
  - `tests/test_mcp_process_isolation_repro.py`
    - `test_process_mode_variable_isolation_under_concurrent_load`
  - The test releases ten reserved ports before it starts ten servers in turn. Server 8 found its
    port taken about six seconds later. The file passed in 3 of 3 reruns.

### NON-BLOCKER — other debt

- [PYPOST-1754][1754]: a rejected custom header name is logged in full.
  - `validate_header_key` in `pypost/ui/widgets/mcp_server_headers_table.py` quotes the typed name,
    so a whole `Authorization: Bearer ...` line in the name column puts the token in the message.
  - It reaches the rejected-save WARNING in the dialog module and a DEBUG record on every table
    validation. A comment there wrongly says the messages never contain secret values.
  - Text without spaces inside an undefined `{{ ... }}` in the value column also reaches a DEBUG
    record.
  - Not a blocker: both calls are the same at the base commit. Found by reading the code, not
    reproduced at run time.
- [PYPOST-1502][1502]: three tests still only close an unparented `EnvironmentDialog`, at
  `tests/test_env_persistence_e2e.py:114` and `:144`, and
  `tests/test_workspace_environment_import_repro.py:354`. Not a blocker: neither file failed.
  `tests/test_env_dialog.py` is already fixed and shows the crash this issue describes. Earlier debt
  files track that crash under [PYPOST-1636][1636].
- [PYPOST-1626][1626], [PYPOST-1733][1733], [PYPOST-1734][1734] and [PYPOST-1309][1309]: split the
  dialog module, lower its complex methods and refresh its audit. Not a blocker: the size predates
  this task, which reduced it.
- No issue yet: the log messages without a test. Not a blocker, because this task changed none of
  them. Recommendation: do not file; add assertions when a task next changes these messages.
- No issue yet: the unused import and three long lines. Not a blocker, because the test lint
  baseline accepts them. Recommendation: do not file; fix them when the files are next edited.
- No issue yet: the untyped library service. Not a blocker, because it was untyped before.
  Recommendation: do not file; type it during the PYPOST-1626 split.

[1474]: https://pypost.atlassian.net/browse/PYPOST-1474
[1566]: https://pypost.atlassian.net/browse/PYPOST-1566
[1567]: https://pypost.atlassian.net/browse/PYPOST-1567
[1553]: https://pypost.atlassian.net/browse/PYPOST-1553
[1475]: https://pypost.atlassian.net/browse/PYPOST-1475
[1636]: https://pypost.atlassian.net/browse/PYPOST-1636
[1555]: https://pypost.atlassian.net/browse/PYPOST-1555
[1639]: https://pypost.atlassian.net/browse/PYPOST-1639
[1753]: https://pypost.atlassian.net/browse/PYPOST-1753
[1754]: https://pypost.atlassian.net/browse/PYPOST-1754
[1755]: https://pypost.atlassian.net/browse/PYPOST-1755
[1502]: https://pypost.atlassian.net/browse/PYPOST-1502
[1626]: https://pypost.atlassian.net/browse/PYPOST-1626
[1733]: https://pypost.atlassian.net/browse/PYPOST-1733
[1734]: https://pypost.atlassian.net/browse/PYPOST-1734
[1309]: https://pypost.atlassian.net/browse/PYPOST-1309
