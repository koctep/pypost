# PYPOST-1722: Observability Implementation

## Decision

No observability change. PYPOST-1722 is a behaviour-preserving refactor of
`_McpServerEditor.__init__` into 17 helpers (NFR-1). Scope excludes new log events or metrics
(`10-requirements.md` § Out of scope) and NFR-5 says "no new log". No requirement asks for a new
signal, so this step changes no code.

## Logging Implementation

### Added Logs

None. The helpers contain only the moved calls. `logger.*` calls in
`pypost/ui/dialogs/mcp_servers_dialog.py`: 20 at `eb78876b` (`git show HEAD:...`) and 20 now; the
full sequence of call texts (whitespace normalized) is identical. No `print(`, no `exc_info`, no
`logger.exception` before or after. Logger name is unchanged: `getLogger(__name__)` (:59) =
`pypost.ui.dialogs.mcp_servers_dialog`. Sites before `__init__` (:288-:424) are unchanged;
sites after it move by +95 lines (`_begin_library_listing` onward byte-identical, old :846 to
the end = new :941 onward).

### Signals Inventory

New line (old line at `eb78876b`).

| Site | Level | Args / exc_info | Position (unchanged) | Pinned by |
| ---- | ----- | --------------- | -------------------- | --------- |
| `mcp_server_editor_port_suggested preferred=%d suggested=%d` `_build_identity_fields` :541 (:501) | DEBUG | `default_port`, `initial_port`; none | Add mode only, when suggested != default, before `setValue` | CH-2 `test_ch2_taken_default_port_is_suggested_with_debug` (exact text, level, logger); CH-2 / CH-5 absence |
| `"Failed to load builtin collection entries: %s"` `_build_builtin_collection_combo` :567 (:523) | WARNING | `exc`; none | `except Exception` around `list_entries`; combo left empty | CH-4 (exact text, level, logger; `BaseException` logs nothing); CH-15 absence |
| `mcp_library_discovery_started operation=libraries` `pypost/ui/mcp_library_source_picker.py:75` (unchanged file) | INFO | none | via `_apply_initial_state` :780 (old `__init__` :685) → `_begin_library_listing` :941 (:846) | CH-8, CH-10, CH-11 (`PICKER_LOGGER`, exact text, count); CH-9 absence |

No other test file asserts these texts (grep over `tests/*.py`); only the complexity fixture
`tests/fixtures/complexity/mcp_servers_dialog_editor_init.py.txt` contains them.

### funcName / lineno

`funcName` of the DEBUG / WARNING records changes (`__init__` → `_build_identity_fields` /
`_build_builtin_collection_combo`), and their `lineno` changes. Harmless: no formatter prints them
(`pyproject.toml:109` `log_format` uses `asctime`, `levelname`, `name`, `message`; same as
PYPOST-1720 / PYPOST-1721 checks).

### Log Structure

- Structured logs: DEBUG yes (`event key=value`); WARNING free text (unchanged, PYPOST-1668)
- Includes context: yes (ports; exception text)
- Log levels: DEBUG, WARNING, INFO (unchanged)

### Sensitive Data

Unchanged (NFR-5): ports, a library-listing marker, and the catalogue exception text only; no
header values, URLs, environment values, or variables. The broad `except Exception` stays as is
(PYPOST-1655).

## Metrics Implementation (if applicable)

None before or after: the module contains no metric call (`metric` grep: 0 hits at both revisions).

## Monitoring Integration

- [ ] Prometheus metrics (N/A)
- [ ] Grafana dashboards (N/A)
- [ ] Alerting rules (N/A)
- [ ] Log aggregation (N/A: event names and texts unchanged, queries still work)

## Validation Results

- [x] Logs are correctly formatted (exact texts asserted by CH-2, CH-4, CH-8, CH-10, CH-11)
- [x] Metrics are collected correctly (N/A, none)
- [x] Logging works in error scenarios (CH-4 raising catalogue, CH-11 raising worker)
- [x] Large data structures are not logged (ports, marker, exception text)
- [x] Metrics are available for monitoring (N/A)
- [x] `td-log run test --task PYPOST-1722 -- make test PYTEST_ARGS="
  tests/test_mcp_server_editor_construction_characterization.py
  tests/test_mcp_server_editor_init_complexity.py tests/test_mcp_unique_port_validation.py
  tests/test_mcp_servers_dialog.py tests/test_mcp_builtin_dialog.py
  tests/test_mcp_library_collection_pypost_1280_repro.py"`: 6 / 6 files passed
- [x] `make lint`, `make verify-ai-tasks`: OK

## Notes for Step 8

- `doc/` cites no line number of these logs (`grep mcp_servers_dialog.py:<n>` in `doc/`: none).
- Wording: `doc/dev/mcp_port_validation.md:116` says the DEBUG is "Emitted by
  `_McpServerEditor.__init__`"; now emitted by `_build_identity_fields` during construction
  (optional wording update).
- Stale line cites outside `doc/` (planning records, not edited):
  `ai-tasks/PYPOST-1672/50-observability.md:103-104` (`:501`, `:523`),
  `ai-tasks/PYPOST-1672/60-tech-debt.md:214` (`:501`, `:523`),
  `ai-tasks/PYPOST-1672/20-architecture.md:94` (`458–686`), `:598`,
  `ai-tasks/PYPOST-1672/10-requirements.md:94`, `ai-tasks/PYPOST-1648/decomposition-notes.md:27`,
  `ai-tasks/PYPOST-1616/30-audit-report.md:222` (`:458`, still the `__init__` line).
