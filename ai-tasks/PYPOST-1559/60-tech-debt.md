# PYPOST-1559: Technical Debt Analysis

**Verdict**: no BLOCKER. Four follow-ups are proposed; three concern behaviour that existed before
this task.

Evidence marked *probe* comes from one temporary test file, run with `make test` at base commit
`6fb2cbb3` in a throwaway worktree and again with this task's production files copied over it. HTTP
probes used a local server that recorded the request path. The worktree and the probe are removed.

## Candidate Verdicts

| # | Candidate | Origin | Verdict | Action |
| --- | --- | --- | --- | --- |
| 1 | `http_client.py` at its line cap; `_prepare_request_kwargs` CC 17 | Cap: this task (404 → 418). CC: pre-existing | NON-BLOCKER, Medium | [FU-4](#fu-4-extract-the-url-path-guard-from-http_clientpy) |
| 2 | A future hop may drop the trace of a `TracedStr` | This task | NON-BLOCKER, Low | Accepted; Step 8 documents the rule |
| 3 | `%2e%2e` passes the dot-segment guard | Pre-existing | NON-BLOCKER, High | [FU-2](#fu-2-refuse-percent-encoded-dot-segments) |
| 4 | Raw over-deep variable chain sends literal `{{v33}}` | Pre-existing | NON-BLOCKER, Low | None |
| 5 | `request_execution_failed`, `retry_exhausted` lack `execution_id` | Pre-existing | NON-BLOCKER | Covered by [PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669) |
| 6 | `requests_sent_total` counts refused requests, twice in the GUI | Pre-existing | NON-BLOCKER | Double count: [PYPOST-1665](https://pypost.atlassian.net/browse/PYPOST-1665) |
| 7 | `42/#` in a middle segment is sent as `/p/42/` | This task widens a pre-existing gap | NON-BLOCKER, Medium | [FU-3](#fu-3-encode-path-arguments-in-the-bundled-jira-and-google-drive-collections) |
| 8 | Post-request scripts overwrite variable templates | Pre-existing | NON-BLOCKER, High | [FU-1](#fu-1-save-only-the-variables-a-post-request-script-changed) |

## Shortcuts Taken

- **Script updates are filtered only for traced values.** `_without_traced`
  (`pypost/core/script_executor.py:13`) keeps the templates that the blank safeguard needs. Other
  templates are still overwritten, as before. FU-1 removes the cause and makes the filter redundant.
- **The trace depends on the value type (candidate 2).** The probe turned a traced value into a
  plain string with `str()` and with JSON. Both times the nested blank URL was then sent.
  - No runtime guard detects a lost trace: a flattened value looks like a typed one.
  - The guards are `test_pypost_1559_delivery_paths.py`, which crosses the real GUI signal, the
    environment snapshot and the in-process MCP server, and the comment at
    `pypost/ui/presenters/env_presenter.py:51`.
  - No current hop loses a trace. The registry and worker processes pass raw values, which
    `mcp_server_impl.py:262` resolves next to the request.
  - No ticket: the alternatives were weighed in `20-architecture.md`, and there is no defect to fix.
    Step 8 must state in `doc/dev/variable_propagation.md` that a new hop for *resolved* variables
    has to keep value types or pass raw values, and needs a delivery-path test.

## Code Quality Issues

- **`pypost/core/http_client.py` is at 418 of 418 lines** (`scripts/audit_baseline_metrics.py:96`).
  The task used the last 14. `make complexity-report` gives CC 17 for `_prepare_request_kwargs` and
  CC 20 for `send_request`. Neither is in `function-complexity-caps.toml`. The task added no branch
  to them. See FU-4.
- **Path arguments can change the path structure (candidate 7).** For the template
  `/p/{{ mcp.request.k }}/members` the probe recorded:

  | Argument | Base | Now |
  | --- | --- | --- |
  | `42#` | `/p/42` | `/p/42` |
  | `42/#` | Refused | `/p/42/` |
  | `42?` | `/p/42?/members` | `/p/42?/members` |
  | `42/?` | Refused | `/p/42/?/members` |

  The dropped `/members` is not new: `42#` already did it. The new outcome follows from FR3 and
  FR5: no blank variable follows the slash, and the fragment or query is ignored. The effective
  remedy is `urlencode` in the request template. The bundled Jira and Google Drive collections do
  not use it there. See FU-3.
- **Over-deep chains (candidate 4).** A direct `HTTPClient` caller that passes a raw chain of 33 or
  more links sends `/x/%7B%7Bv33%7D%7D`, also at base. A WARNING,
  `environment_variable_max_depth_exceeded`, is logged. A chain of 40 links resolved first, as the
  GUI and MCP paths do, was sent correctly. No application path passes raw variables to
  `HTTPClient`, so no ticket is proposed.
- **Refused requests are counted as sent (candidate 6).** `http_client.py:268` counts before the
  path check. PYPOST-1665 makes the transport layer the only owner of this counter. Whether refusals
  count is best decided there, so no separate ticket is proposed.

## Missing Tests

- All task test modules have explicit timeout markers; there is no timeout blocker.
- The delivery-path tests do not start an isolated MCP worker process. The risk is low, because that
  path carries raw values.
- No test pins the outcome of `42/#` and `42/?` in a middle segment. FU-3 covers it.
- No test pins `%2e` segments, neither allowed nor refused. FU-2 covers it.

## Performance Concerns

None material. A URL is rendered a second time only if its path ends with `/`. The resolver renders
each templated variable twice: about 1.8 ms instead of 1.4–1.6 ms for 100 variables, as measured in
`20-architecture.md`. Compiled trace templates are cached (256 entries).

## Follow-up Tasks

| Item | Priority | Origin | Verdict | Jira |
| --- | --- | --- | --- | --- |
| FU-1 | High | Pre-existing | NON-BLOCKER | [PYPOST-1775](https://pypost.atlassian.net/browse/PYPOST-1775) |
| FU-2 | High | Pre-existing | NON-BLOCKER | [PYPOST-1776](https://pypost.atlassian.net/browse/PYPOST-1776) |
| FU-3 | Medium | Pre-existing, widened here | NON-BLOCKER | [PYPOST-1777](https://pypost.atlassian.net/browse/PYPOST-1777) |
| FU-4 | Medium | Line count from this task; complexity pre-existing | NON-BLOCKER | [PYPOST-1778](https://pypost.atlassian.net/browse/PYPOST-1778) |

### FU-1: Save only the variables a post-request script changed

- **Summary**: Post-request scripts overwrite unrelated variable templates with resolved values
- **Priority**: High. Saved user data is lost silently, and later requests can use a stale token.
- **Jira**: [PYPOST-1775](https://pypost.atlassian.net/browse/PYPOST-1775)

**Description**:

`ScriptExecutor.execute` returns every variable in resolved form when a script sets one variable
(`pypost/core/script_executor.py:110`) or contains only whitespace (`:84`). The environment merges
and saves them all (`selected.variables.update`,
`pypost/ui/presenters/env_presenter_lifecycle.py:201`). Probe, at base and now: with `tok` = `one`
and `auth` = `Bearer {{tok}}`, the script `pypost.env.set('tok', 'two')` leaves `auth` =
`Bearer one`. The template is gone and the token is stale. `api` = `{{host}}/v1` becomes a fixed
address, so changing `host` no longer has an effect. If `tok` is hidden, its value is now also
stored in `auth`, which is not. `doc/user/scripts.md` recommends scripts that save a token.

**Acceptance criteria**:

- A script update contains only the variables that the script set; other templates stay unchanged.
- An empty or whitespace-only script changes and saves nothing.
  `test_empty_script_returns_original_vars` and `test_whitespace_only_script_is_treated_as_empty`
  pin the current return value and may have to change.
- `pypost.env.get` still returns resolved values, including those set earlier in the same script.
- `_without_traced` is removed if redundant, and `test_script_update_does_not_hide_nested_blank`
  stays green.
- A GUI-path test covers the `tok` and `auth` example.

### FU-2: Refuse percent-encoded dot segments

- **Summary**: Percent-encoded dot segments (`%2e%2e`) bypass the request path guard
- **Priority**: High. An existing security control can be bypassed by agent input that is sent with
  the operator's credentials.
- **Jira**: [PYPOST-1776](https://pypost.atlassian.net/browse/PYPOST-1776)

**Description**:

`_assert_no_dot_path_segments` compares whole segments with `.` and `..` only
(`pypost/core/http_client.py:75`). The HTTP stack then decodes `%2e`. Probe, at base and now: the
MCP argument `%2e%2e/myself` in `/rest/api/3/issue/{{ mcp.request.k }}` puts
`/rest/api/3/issue/../myself` on the wire, the form that the guard refuses for `../myself`.
`%2E%2E` and `.%2e` behave the same. Since PYPOST-1559 the form with a final slash, `%2e%2e/`,
passes too. A server that normalises the path then serves another endpoint; no real server was
tested. Templates that use `urlencode` are safe (`%252e%252e`). PYPOST-1346 left this out of scope
as Low, because `%2e` appears only if the caller supplies it. For MCP tools the caller is an agent,
and nine bundled Jira requests insert `issue_key` without `urlencode`.

**Acceptance criteria**:

- Segments equal to `.` or `..` after decoding `%2e` in any letter case, also mixed as in `.%2e`,
  with or without a final slash, are refused before anything is sent, with the current error and
  `dot_path_segment_rejected`.
- `%252e%252e`, `..%2Fx`, `.github`, `foo.bar` and `ci.yml` are still sent.
- The rule holds for typed URLs, environment variables and MCP arguments.
- `doc/dev/http_path_segment_rejection.md` no longer lists `%2e` as allowed.

### FU-3: Encode path arguments in the bundled Jira and Google Drive collections

- **Summary**: Bundled Jira and Google Drive requests insert path arguments without encoding
- **Priority**: Medium. A wrong or hostile argument can reach another endpoint with the same method.
- **Jira**: [PYPOST-1777](https://pypost.atlassian.net/browse/PYPOST-1777)

**Description**:

Nine requests in `examples/collections/jira_mcp.json` (for example `:86`, `:209`, `:620`) insert
`{{ mcp.request.issue_key }}` into the path. Four in `examples/collections/google_drive.json`
(`:134`, `:162`, `:269`, `:297`) insert `{{ file_id }}`. The bundled GitHub and GitLab collections
have no such plain path variable. In the probe, `42#` in a middle segment dropped the rest of the
path, at base and now. `42/#` was refused at base and is sent as `/p/42/` since PYPOST-1559. By the
same rule, `ABC-1#` for `PUT …/issue/{{ mcp.request.issue_key }}/assignee` would address
`PUT …/issue/ABC-1`.

**Acceptance criteria**:

- Every variable that fills a path segment in both collections uses `urlencode` or `to_int`.
- Offline tests show that `ABC-1#`, `ABC-1/#`, `ABC-1?x` and `ABC-1/x` stay inside one segment.
- Ordinary issue keys and file ids give the same URLs as before.
- An offline check fails if a bundled MCP request inserts a plain variable into a path segment. The
  base address variable is exempt.

### FU-4: Extract the URL path guard from `http_client.py`

- **Summary**: Extract the URL path guard from `http_client.py` and reduce `_prepare_request_kwargs`
- **Priority**: Medium. It blocks any growth of the file; FU-2 is best done after it or with it.
- **Jira**: [PYPOST-1778](https://pypost.atlassian.net/browse/PYPOST-1778)

**Description**:

`pypost/core/http_client.py` has 418 lines and its cap is 418
(`scripts/audit_baseline_metrics.py:96`). Any net added line fails the size gate. The guard
(`:49`), its rejection log (`:160`) and the trailing-slash decision (`:230`) form one
responsibility and can move to their own module. `_prepare_request_kwargs` (`:147`) has CC 17,
above the limit of 14 for new registry entries, and is not registered in
`function-complexity-caps.toml`.

**Acceptance criteria**:

- The guard, its log event and the trailing-slash decision live in a separate module under
  `pypost/core/`, with unchanged behaviour, error text and log lines, including the logger name.
- `http_client.py` has at least 10% headroom, and its cap is not raised.
- `_prepare_request_kwargs` has CC of at most 14 and is registered in the caps file.
- Existing path guard tests pass with changes only to imports and to the direct call of
  `_has_deliberate_trailing_slash` in `tests/test_blank_trace.py:112`.

## Pre-existing Test Failures

Step 4 ran the full suite twice. In this step the eight files below were
run with `make test PYTEST_ARGS="<files>"` on the working tree and at base `6fb2cbb3`. The same 12
tests failed in both, with the same assertion errors apart from paths, timings and set order.

| Jira | Verdict | Test node |
| --- | --- | --- |
| [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474) | NON-BLOCKER — pre-existing | `tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples` |
| [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474) | NON-BLOCKER — pre-existing | `tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory` |
| [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475) | NON-BLOCKER — pre-existing | `tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates` |
| [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475) | NON-BLOCKER — pre-existing | `tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery` |
| [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553) | NON-BLOCKER — pre-existing | `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart` |
| [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566) | NON-BLOCKER — pre-existing | `tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles` |
| [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566) | NON-BLOCKER — pre-existing | `tests/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip` |
| [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567) | NON-BLOCKER — pre-existing | `tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift` |
| [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) | NON-BLOCKER — pre-existing | `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_enter_key_finds_next_match` |
| [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) | NON-BLOCKER — pre-existing | `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_new_response_clears_search_via_display_response` |
| [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) | NON-BLOCKER — pre-existing | `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_type_and_next_button_updates_match_counter` |
| [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) | NON-BLOCKER — pre-existing | `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_typed_query_with_no_matches` |

Two flaky tests failed once each in Step 4. Neither was run at base for comparison; each passed on a
re-run of its file on the unchanged tree, so it failed in 1 of 3 Step 4 runs.

| Jira | Verdict | Test node | Observed |
| --- | --- | --- | --- |
| [PYPOST-1552](https://pypost.atlassian.net/browse/PYPOST-1552) | NON-BLOCKER — flaky, port collision | `tests/test_mcp_process_reconfigure_repro.py::test_process_reconfigure_reports_failed_restoration` | Failed in full run 2 (`verify_all_rebound` was false); passed in full run 1 and in the re-run |
| [PYPOST-1736](https://pypost.atlassian.net/browse/PYPOST-1736) | NON-BLOCKER — flaky under load | `tests/test_mcp_process_autorestart_repro.py::test_operator_stop_and_shutdown_cancel_pending_backoff_immediately` | Failed in full run 1 (`'running' == 'starting'`); passed in the re-run and in full run 2 |
