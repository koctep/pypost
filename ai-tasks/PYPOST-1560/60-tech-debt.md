# PYPOST-1560: Technical Debt Analysis

## Shortcuts Taken

1. **Full `AppSettings` round-trip (`model_dump()` -> `model_validate()`) for candidate validation**:
   - In [pypost/ui/mcp_port_validation.py](file:///home/src/pypost/ui/mcp_port_validation.py#L61-L103) (`validate_app_settings_payload`, `validate_candidate_app_settings`) and [pypost/ui/mcp_server_controller.py](file:///home/src/pypost/ui/mcp_server_controller.py#L715-L733) (`_build_validated_candidate`), candidate `AppSettings` instances are dumped to dictionaries and re-parsed via `AppSettings.model_validate(payload)` to ensure Pydantic v2 executes `validate_mcp_server_ports` (since `model_copy(update=...)` and `model_validate(existing_model)` skip validators).
   - While safe and complete, this re-validates every unrelated field on `AppSettings` rather than invoking a shared, standalone port-uniqueness validator.

2. **Substring matching on Pydantic `ValidationError` messages**:
   - `validate_app_settings_payload` ([pypost/ui/mcp_port_validation.py](file:///home/src/pypost/ui/mcp_port_validation.py#L71)) detects port-uniqueness failures by checking `any("unique ports" in str(err.get("msg", "")) for err in exc.errors())`.
   - If the error message wording in `AppSettings.validate_mcp_server_ports` ([pypost/models/settings.py](file:///home/src/pypost/models/settings.py)) is ever reworded, `validate_app_settings_payload` will silently fall back to raising the raw multi-line `ValidationError` instead of the user-facing `ValueError`.

3. **Duplicated conflict-lookup loop in `_McpServerEditor`**:
   - `_McpServerEditor._conflicting_server_for_port` ([pypost/ui/dialogs/mcp_servers_dialog.py](file:///home/src/pypost/ui/dialogs/mcp_servers_dialog.py#L1336-L1340)) repeats the `existing.id != self._id and existing.port == port` loop already implemented in `find_duplicate_port_conflict` ([pypost/ui/mcp_port_validation.py](file:///home/src/pypost/ui/mcp_port_validation.py#L26-L44)).

4. **Double candidate validation on running-row reconfiguration**:
   - In `McpServerSettingsController._upsert_persisted_configuration` ([pypost/ui/mcp_server_controller.py](file:///home/src/pypost/ui/mcp_server_controller.py#L735-L750)), `_build_validated_candidate` runs before `self.registry.reconfigure(...)`, and runs a second time in `_replace_mcp_server_configuration` ([pypost/ui/mcp_server_controller.py](file:///home/src/pypost/ui/mcp_server_controller.py#L769-L777)) when reconfiguration finishes.

## Code Quality Issues

1. **Implicit string contract between `AppSettings` and `mcp_port_validation.py`**:
   - Relying on `"unique ports"` in `exc.errors()` couples UI validation error formatting to the exact wording of the model validator message.

2. **First-match `target_id` inference**:
   - `infer_changed_server_id` ([pypost/ui/mcp_port_validation.py](file:///home/src/pypost/ui/mcp_port_validation.py#L47-L58)) returns the first added or modified row in `candidate.mcp_servers`. If a future caller modifies multiple rows in a single `LibraryMcpSaveTransaction`, only the first changed ID is attributed in conflict messages and logs.

3. **Single error-banner slot in `_McpServerEditor`**:
   - `_on_port_changed` ([pypost/ui/dialogs/mcp_servers_dialog.py](file:///home/src/pypost/ui/dialogs/mcp_servers_dialog.py#L1351-L1359)) intentionally preserves any existing non-port error in `self._error` (such as a stale library collection message), meaning live port-conflict feedback is suppressed while another error is displayed until the user clicks Save.

## Missing Tests

All new test modules (`tests/test_mcp_unique_port_persistence_repro.py` and `tests/test_mcp_unique_port_validation.py`) include explicit `pytest.mark.timeout` markers (`30`s module-level and `60`s on GUI `qapp` tests); no timeout-marker blockers were found.

Remaining test gaps:
1. **`McpServerSettingsController.save_library_server()` duplicate-port rejection**: `tests/test_mcp_unique_port_validation.py` tests `upsert_mcp_server()` (including `library` rows) and `LibraryMcpSaveTransaction.commit()`, but does not directly invoke `controller.save_library_server(...)` with a colliding port to assert zero overlay/config writes on that entry point.
2. **Non-port `ValidationError` pass-through**: No dedicated unit test in `tests/test_mcp_unique_port_validation.py` verifies that `validate_app_settings_payload` re-raises unrelated `AppSettings` `ValidationError`s unchanged.
3. **Exhausted port range fallback in `suggest_available_port`**: The `mcp_port_suggestion_exhausted` warning branch ([pypost/ui/mcp_port_validation.py](file:///home/src/pypost/ui/mcp_port_validation.py#L118-L119)) when all ports in `[1024, 65535]` are occupied is not covered by `test_suggest_available_port_edge_cases`.

## Performance Concerns

- **Negligible in normal desktop usage**:
  - `AppSettings.model_dump()` + `AppSettings.model_validate()` on MCP server save/reconfigure re-validates the full `AppSettings` model in memory, which is sub-millisecond for typical configs but scales linearly with total `AppSettings` size.
  - `suggest_available_port` builds a `set` of existing ports and scans from `preferred_port` across `[1024, 65535]`; in normal usage this terminates in 1–2 `set` lookups, and worst-case (all 64,512 ports occupied) is bounded and only runs once when opening the Add dialog.

## Follow-up Tasks

1. **Replace `"unique ports"` substring coupling with a structured validator/error contract** (Priority: Low):
   - Expose a shared port-uniqueness error code or helper from `pypost/models/settings.py` so `validate_app_settings_payload` does not depend on message wording, and add a unit test for non-port `ValidationError` pass-through.
   - Jira: [PYPOST-1568](https://pypost.atlassian.net/browse/PYPOST-1568)
2. **Reuse `find_duplicate_port_conflict` in `_McpServerEditor`** (Priority: Low):
   - Replace `_McpServerEditor._conflicting_server_for_port` in `pypost/ui/dialogs/mcp_servers_dialog.py` with a call to a shared helper in `pypost/ui/mcp_port_validation.py`.
   - Jira: [PYPOST-1569](https://pypost.atlassian.net/browse/PYPOST-1569)
3. **Add targeted tests for `save_library_server()` duplicate-port rejection and `suggest_available_port` exhaustion** (Priority: Low):
   - Cover `McpServerSettingsController.save_library_server()` pre-persistence rejection (asserting zero overlay and `settings.json` writes) and the `mcp_port_suggestion_exhausted` warning branch in `tests/test_mcp_unique_port_validation.py`.
   - Jira: [PYPOST-1570](https://pypost.atlassian.net/browse/PYPOST-1570)
