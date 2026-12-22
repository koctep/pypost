# Roadmap: PYPOST-1559

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - `ai-tasks/PYPOST-1559/00-roadmap.md` — created from the roadmap template.
  - `ai-tasks/PYPOST-1559/10-requirements.md` — trailing-slash rules, retained safeguards, and
    expected outcome for each edge case.
- [x] **STEP 2: High-Level Architecture Design**
  - `ai-tasks/PYPOST-1559/20-architecture.md` — blank trace design, producers of variables,
    alternatives, failing-repro plan, and four development iterations.
  - Prototype outside the repository: all 24 behaviour rows hold; FR4 is achievable.
  - Settled: a non-blank value that starts with `?` or `#` in the last path position stays refused,
    as today (fail closed).
  - Review gaps closed: traced `?`/`#` values, whitespace-only scripts, unchanged log events.
- [x] **STEP 3: Failing Repro Test**
  - `tests/test_pypost_1559_trailing_slash.py` — core rules through `HTTPClient.send_request`.
    - Red, "refused instead of sent": `test_deliberate_trailing_slash_is_sent_unchanged`
      (rows 1, 3, 5, 6, 12, 17, 18, 19), `test_nested_deliberate_slash_is_sent` (2 cases).
    - Green controls: `test_address_without_trailing_slash_is_unchanged`,
      `test_blank_final_variable_is_refused`,
      `test_final_variable_blank_after_transformation_is_refused`,
      `test_double_slash_and_dot_segments_are_refused`, `test_nested_blank_is_refused`,
      `test_nested_blank_after_query_or_fragment_mark_is_refused`,
      `test_unproven_trailing_slash_is_refused` and its two service-double tests,
      `test_refusal_keeps_error_and_safe_log`.
  - `tests/test_pypost_1559_delivery_paths.py` — real Qt signal, MCP server, environment snapshot.
    - Red, nothing sent: `test_gui_signal_path_sends_value_with_trailing_slash`,
      `test_mcp_path_sends_typed_trailing_slash` (3 cases).
    - Red, `link` flattened in the environment: `test_script_update_does_not_hide_nested_blank`
      (2 cases).
    - Green controls: `test_gui_signal_path_refuses_nested_blank`,
      `test_mcp_path_refuses_nested_blank`,
      `test_mcp_override_with_query_or_fragment_mark_is_refused`,
      `test_gui_snapshot_to_mcp_path_refuses_nested_blank`.
  - `tests/test_http_client.py` — `test_prepare_rejects_mid_path_blank_segment` (renamed) no longer
    pins the refusal of a typed `/projects/`; green.
  - `20-architecture.md` corrected: the script test is red today, not a green control.
- [x] **STEP 4: Development**
  - [x] Iteration 1a: `pypost/core/blank_trace.py` — mark, `TracedStr`, output hook, decision; unit
    tests in `tests/test_blank_trace.py`. Iteration 1 is split to stay within 100 changed lines.
  - [x] Iteration 1b: `TemplateService.trace_value` and `has_deliberate_trailing_slash`, with a
    second compiled-template cache; unit tests in the same file. The methods live in
    `BlankTraceMixin` (`blank_trace.py`), so `template_service.py` keeps its 10% line reserve.
  - [x] Iteration 2: `EnvironmentVariableResolver` keeps `TracedStr` values and creates them for
    templated variables; a service without `trace_value` gives an unknown trace.
  - [x] Iteration 3: `EnvPresenter.env_variables_changed` is `Signal(object)`; `ScriptExecutor`
    leaves traced values out of both results. The `TabsPresenter` slot is typed `Any` to match.
  - [x] Iteration 4: `HTTPClient` passes the trailing-slash decision to the path segment guard; all
    Step 3 tests are green unmodified. Guard unit tests in `tests/test_blank_trace.py`.
- [x] **STEP 5: Code Cleanup**
  - `ai-tasks/PYPOST-1559/40-code-cleanup.md` — review of the task diff and command results. The
    code was already clean; no production or test file changed.
  - `20-architecture.md` aligned with the code: four accepted Step 4 deviations recorded.
  - Lint, typecheck, complexity, baseline metrics and artifact checks pass; the seven targeted test
    files pass. The full suite was not rerun, because no code changed.
- [x] **STEP 6: Observability**
  - `ai-tasks/PYPOST-1559/50-observability.md` — captured signals for sent and refused requests.
  - No log event, metric or code added: existing signals suffice, and DoD 7 fixes those of refusals.
  - Swallowed trace errors reviewed: not reachable with fully resolved variables, so no DEBUG event.
    Revisit if a random, time-based or stateful template function is added.
  - Residual risk, run and documented: with an unresolved variable, a deliberate slash may be refused
    as blank (fail closed).
  - Review gaps closed: separate GUI and service/MCP counter values (PYPOST-1665), limited claim.
- [x] **STEP 7: Technical Debt Analysis**
  - `ai-tasks/PYPOST-1559/60-tech-debt.md` — eight candidates judged; no BLOCKER.
  - Four follow-ups proposed, Jira pending: script updates overwrite templates (High), `%2e%2e`
    bypasses the path guard (High), unencoded path arguments in bundled collections (Medium),
    extraction of the path guard from `http_client.py` (Medium).
  - Already tracked: PYPOST-1665 (double count) and PYPOST-1669 (`execution_id`).
  - For Step 8: document in `variable_propagation.md` that hops of resolved variables keep types.
  - 12 pre-existing test failures reproduced at base `6fb2cbb3` with the same errors; all are filed.
- [x] **STEP 8: Dev Docs**
  - `doc/dev/http_path_segment_rejection.md` — trailing slash decision, special cases, `urlencode`
    advice, troubleshooting; encoded dots point to PYPOST-1776.
  - `doc/dev/variable_propagation.md` — value types of resolved variables: rule, reason, guards.
  - `doc/dev/template_service.md` — trace render and its cache.
  - `doc/dev/request_execution.md` — path check summary; script variable updates (`_without_traced`).
  - `doc/dev/presenter_architecture.md`, `doc/dev/static_type_checking.md` — signal type corrected.
  - GitLab and GitHub collection pages and `doc/user`: checked, still correct, not changed.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1559/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1559/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1559/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1559/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1559/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
