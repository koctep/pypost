# MCP Server Port Uniqueness Validation (PYPOST-1560)

## Overview

All configured MCP server rows in `AppSettings.mcp_servers` must use globally unique ports in `[1024, 65535]`, regardless of bind host (`127.0.0.1`, `0.0.0.0`, `::1`, etc.). Previously, `McpServerSettingsController` constructed candidate `AppSettings` objects using Pydantic v2's `model_copy(update=...)`, which bypasses field and model validators. Duplicate-port configurations were only caught after `ConfigManagerSettingsStore` staged a backup journal, wrote invalid JSON to `settings.json`, and failed `load_config_strict()`, surfacing a generic `persistence_failure` error.

PYPOST-1560 moves port-uniqueness enforcement to a pre-persistence boundary and adds proactive port suggestion and conflict feedback in the server editor dialog:

- **Pre-persistence validation**: `AppSettings.model_validate(payload)` runs `AppSettings.validate_mcp_server_ports` in memory before any journal staging, `settings.json` write, overlay write, or registry mutation.
- **Transaction guard**: `LibraryMcpSaveTransaction.commit()` re-validates `AppSettings` candidates before calling `self.store.commit(...)`.
- **Editor UX**: `McpServersDialog` passes existing configurations to `_McpServerEditor`, which suggests an available port when adding a new server, preserves the server's own port when editing, and blocks saving on duplicate ports with a clear message.

## Architecture

```mermaid
flowchart TD
    UI["McpServersDialog & _McpServerEditor"] -->|"existing_configurations"| SUGGEST["suggest_available_port / _conflicting_server_for_port"]
    UI -->|"upsert_mcp_server / save_library_server"| CTRL["McpServerSettingsController"]
    CTRL -->|"_build_validated_candidate -> validate_app_settings_payload"| MODEL["AppSettings.model_validate"]
    CTRL -->|"commit(validated candidate)"| TX["LibraryMcpSaveTransaction.commit"]
    TX -->|"validate_candidate_app_settings (if AppSettings)"| MODEL
    TX -->|"store.commit"| CFG["ConfigManagerSettingsStore / ConfigManager"]
    CTRL -->|"reconfigure (running row) / upsert"| REG["MCPServerRegistry"]
    REG -->|"start / _reconfigure only"| BIND["server_bind.validate_host_and_port"]
```

### Key Components

| Component | Module | Responsibility |
| --- | --- | --- |
| Port validation & suggestion helpers | `pypost/ui/mcp_port_validation.py` | Payload/candidate validation, conflict lookup, error formatting, and available-port suggestion. |
| Controller & save transaction | `pypost/ui/mcp_server_controller.py` | Candidate construction (`_build_validated_candidate`), unified upsert flow (`_upsert_persisted_configuration`), and pre-commit guard in `LibraryMcpSaveTransaction.commit()`. |
| Server management dialog & editor | `pypost/ui/dialogs/mcp_servers_dialog.py` | Supplies `existing_configurations` from `McpServersDialog`, suggests free ports on add, and validates conflicts (excluding self) in `_McpServerEditor`. |
| Schema invariant | `pypost/models/settings.py` | `AppSettings.validate_mcp_server_ports` enforces global port uniqueness across `mcp_servers`. |

### Separation from Runtime OS Socket Probing

Configuration-time port uniqueness is strictly decoupled from runtime OS socket binding:

- **Configuration-time validation** (`pypost/ui/mcp_port_validation.py`, `AppSettings.validate_mcp_server_ports`, and `MCPServerRegistry._validate_available_port`) checks only configured `McpServerConfiguration` rows in memory across all bind hosts. It never opens sockets.
- **Runtime OS bind probing** (`pypost/core/server_bind.py:validate_host_and_port`) runs only when starting or reconfiguring a live server in `MCPServerRegistry`.

## API / Usage

### `pypost/ui/mcp_port_validation.py`

#### `validate_app_settings_payload(payload, *, rows, target_id=None)`

Validates a dictionary `AppSettings` payload via `AppSettings.model_validate(payload)`.

- **payload**: Dictionary representation of `AppSettings` (for example, `previous_settings.model_dump()` with updated `mcp_servers`).
- **rows**: `Sequence[McpServerConfiguration]` used to identify the conflicting row when `validate_mcp_server_ports` rejects a duplicate port.
- **target_id**: Optional ID of the server being added or updated, used to attribute the conflict to the other row.
- **Returns**: Validated `AppSettings` instance.
- **Raises**: `ValueError` with a user-facing message (`"MCP server port <port> is already used by <name> (<id>)"`) on port collision; re-raises Pydantic `ValidationError` for unrelated schema errors.

#### `validate_candidate_app_settings(candidate, *, target_id=None)`

Re-validates an existing `AppSettings` instance by dumping it via `candidate.model_dump()` and delegating to `validate_app_settings_payload`. This avoids Pydantic v2's `model_copy(update=...)` and `model_validate(existing_model)` validator bypasses.

#### `find_duplicate_port_conflict(servers, *, target_id=None)`

Scans `servers` and returns `(port, conflicting_server)` if a duplicate port exists, or `None`. When `target_id` is provided, checks the target row against all other rows first.

#### `infer_changed_server_id(previous, candidate)`

Compares `candidate.mcp_servers` against `previous.mcp_servers` (when `previous` is an `AppSettings` instance) and returns the ID of the first added or modified server row, or `None`.

#### `format_server_label(configuration)`

Formats a server label as `"<name> (<id>)"` when `configuration.name` is set and differs from `configuration.id`, or `configuration.id` otherwise.

#### `suggest_available_port(preferred_port, existing_configurations)`

Returns `preferred_port` if it is not used by any row in `existing_configurations` (clamped to `[MIN_MCP_PORT, MAX_MCP_PORT]`, i.e., `[1024, 65535]`). Otherwise, scans upward with wrap-around across `[1024, 65535]` and returns the first unused port.

### `LibraryMcpSaveTransaction` Validation Boundary

In `pypost/ui/mcp_server_controller.py`, `LibraryMcpSaveTransaction.commit()` checks `isinstance(self.candidate, AppSettings)` before invoking `self.store.commit(...)`:

- If `self.candidate` is an `AppSettings` instance, `validate_candidate_app_settings` runs first.
- On `ValueError`, the transaction records `track_mcp_library_save("validation_error", duration)`, logs `mcp_library_save_failed outcome=validation_error`, and re-raises `ValueError` without creating a backup journal or writing `settings.json` or overlays.
- Non-`AppSettings` candidates (such as `dict` stubs in isolated transaction unit tests) continue to pass through without breaking test doubles.

`McpServerSettingsController` also calls `_build_validated_candidate()` in:

- `_upsert_persisted_configuration()` (shared by `workspace`, `proxy`, and `bundled_library` rows, before both `self.registry.reconfigure()` for running rows and `LibraryMcpSaveTransaction.commit()` for stopped/new rows).
- `save_library_server()`.
- `_replace_mcp_server_configuration()`.

### `McpServersDialog` and `_McpServerEditor`

- `McpServersDialog._add()` and `McpServersDialog._edit()` pass `existing_configurations=list(self._configurations())` to `_McpServerEditor`.
- `existing_configurations` defaults to `None` on `_McpServerEditor.__init__` for backward compatibility with direct callers.
- When `configuration is None` (Add mode), `_McpServerEditor` initializes `self._port` using `suggest_available_port(default_port, self._existing_configurations)`.
- When `configuration is not None` (Edit mode), `_McpServerEditor` preserves `configuration.port`.
- `_conflicting_server_for_port(port)` ignores rows where `existing.id == self._id`, so editing an existing server without changing its port never triggers a false conflict.
- `_on_port_changed(port)` updates `self._error` live when a port conflict is present without overwriting unrelated error text (`self._last_port_error` guard), and `_accept_if_complete()` blocks acceptance on conflict.

## Configuration

Port bounds are defined in `pypost/ui/mcp_port_validation.py` and mirrored by `McpServerConfiguration` in `pypost/models/settings.py`:

- `MIN_MCP_PORT = 1024`
- `MAX_MCP_PORT = 65535`

No new settings keys or environment variables are introduced.

## Observability

| Signal | Type | Level / Metric | Details |
| --- | --- | --- | --- |
| `mcp_port_uniqueness_rejected` | Log | `WARNING` | Emitted by `validate_app_settings_payload` with `port`, `target_id`, and `conflicting_id` (or `reason=duplicate_port`). |
| `mcp_port_suggestion_exhausted` | Log | `WARNING` | Emitted by `suggest_available_port` with `preferred_port` if all ports in `[1024, 65535]` are occupied. |
| `mcp_library_save_failed outcome=validation_error` | Log | `WARNING` | Emitted by `LibraryMcpSaveTransaction.commit()` when pre-commit `AppSettings` validation raises `ValueError`. |
| `mcp_server_editor_port_suggested` | Log | `DEBUG` | Emitted by `_McpServerEditor._build_identity_fields` (called by `__init__`) with `preferred` and `suggested` when Add mode picks a fallback port. |
| `track_mcp_library_save("validation_error", duration)` | Metric | `MetricsTrackerProtocol` | Records pre-commit validation-failure count and duration in `LibraryMcpSaveTransaction.commit()`. |

## Troubleshooting

### Saving a server fails with `"MCP server port <port> is already used by ..."`

Another configured row in `AppSettings.mcp_servers` already owns that port (even if it uses a different bind host or is currently stopped). Choose an unused port in `[1024, 65535]` or update the conflicting server row first.

### Validation fails even though no process is listening on the port

Port uniqueness in `AppSettings.mcp_servers` applies to **all configured rows**, including stopped servers, so starting multiple servers later cannot collide on configuration.

### `AppSettings(...)` direct instantiation vs. controller error message

Direct `AppSettings(...)` instantiation raises Pydantic `ValidationError` containing `"MCP server configurations must use unique ports"`. Controller and transaction boundaries translate that error into `ValueError("MCP server port <port> is already used by <label>")` for user-facing display in `McpServersDialog`.

## Related Documentation

- [MCP Integration (Developer Guide)](mcp_integration.md)
- [Multiple MCP Servers](mcp_server_registry.md)
- [Concurrent Multi-Server Lifecycle Execution and Port Contention](mcp_concurrent_multiserver.md)
