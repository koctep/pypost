# Environment variable propagation

## Overview

pypost pushes environment variable snapshots into request-editor widgets through explicit
`set_variables(dict)` calls. Reactivity lives at the **presenter** layer via Qt signals;
individual text fields and tables store the latest dict and read it on demand (hover,
template preview).

This is intentional: variable-aware widgets do not subscribe to environment changes
directly.

## Data flow

```text
EnvPresenter.env_variables_changed(dict)
    → TabsPresenter.on_env_variables_changed(dict)
        → caches _current_variables
        → for each RequestTab: request_editor.set_variables(dict)
            → url_input / params_table / headers_table / body_edit.set_variables(dict)
                → self._variables = variables  (snapshot)
        → else duck-type tab.presenter.set_variables(dict)
            → WebSocketPresenter / McpClientPresenter fan-out to chrome
```

Wiring is established in `pypost/ui/main_window_signals.py`:

```python
window.env.env_variables_changed.connect(window.tabs.on_env_variables_changed)
```

New tabs created while an environment is active receive the cached map in
`TabsPresenter._create_request_tab` without waiting for another signal emission.

## Value types of resolved variables

The resolved map is typed `dict[str, str]`, but a value may be a `TracedStr`
(`pypost/core/blank_trace.py`): a `str` subclass that records where a nested blank variable left
a path position empty. `HTTPClient` needs it to
[reject blank path segments](http_path_segment_rejection.md#trailing-slash-decision).

**Rule:** every new hop (signal, queue, process boundary, copy) for *resolved* variables must
either keep the value types or carry the *raw* variables, which the receiver then resolves with
`resolve_environment_variables`.

- Do not pass resolved variables through `Signal(dict)`, `str(value)` or JSON. Each of them
  returns plain strings. Use `Signal(object)`, as `EnvPresenter.env_variables_changed` does.
- `dict(...)`, `copy` and `pickle` keep the type.
- Add a test for the new hop to `tests/test_pypost_1559_delivery_paths.py`. It must cross the real
  hop, not a hand-built map.

**Why:** a lost trace raises no error. The value then looks like an address that the user typed,
so `{{link}}` with `link` = `{{host}}/users/{{blank}}` is sent to `/users/` instead of being
rejected.

Existing guards:

| Guard | Protects |
| --- | --- |
| Comment at `EnvPresenter.env_variables_changed` | The signal type |
| `test_gui_signal_path_refuses_nested_blank` | `EnvPresenter` → `TabsPresenter` → `RequestWorker` |
| `test_gui_snapshot_to_mcp_path_refuses_nested_blank` | `EnvVariableSnapshot` → MCP server |
| `test_mcp_path_refuses_nested_blank` | Raw variables resolved in `MCPServerImpl` |
| `test_script_update_does_not_hide_nested_blank` | Script update back into the environment |

`RequestWorker.env_update` is a `Signal(dict)`. That is safe because `ScriptExecutor` removes traced
values first; see [Script variable updates](request_execution.md#script-variable-updates).

## Why push instead of per-widget signals?

| Approach | Used here? | Rationale |
| --- | --- | --- |
| Presenter signal at env boundary | Yes | One emission fans out to all open tabs |
| `set_variables` push into composites | Yes | Matches QWidget tree; no global bus |
| Per-field `variables_changed` signals | No | Would multiply connections per tab (URL, params, headers, body, tables) |
| Shared `Property` / observer object | Deferred | Tracked as [PYPOST-128](https://pypost.atlassian.net/browse/PYPOST-128) |

Widgets keep a **snapshot** because hover and template helpers only need the current map
when the user moves the mouse or renders text — not on every keystroke in the env table.

## Implementing a new variable-aware widget

1. Add `set_variables(self, variables: dict[str, str])` that assigns `self._variables`.
2. If the widget is nested under `RequestWidget`, add it to
   `_variable_snapshot_targets` and rely on `push_snapshot_to_widgets` (see
   `pypost/ui/widgets/request_editor.py` and `pypost/ui/widgets/mixins.py`).
3. Do **not** connect to `EnvPresenter.env_variables_changed` from the widget; stay under
   `TabsPresenter` so tab lifecycle and caching stay centralized.
4. For `{{name}}` hover tooltips, inherit `VariableHoverMixin` or use
   `VariableHoverHelper` with the stored dict. See `doc/dev/ui_mixins.md`.

Optional: implement `set_hidden_keys` when the widget should mask secret values in tooltips.

## Related entry points

| Location | Role |
| --- | --- |
| `EnvPresenter.env_variables_changed` | Signal when active env vars change |
| `TabsPresenter.on_env_variables_changed` | Fan-out to open tabs; update cache |
| `TabsPresenter.on_env_hidden_keys_changed` | Duck-typed `presenter.set_hidden_keys` for non-HTTP tabs |
| `TabsPresenter._create_request_tab` | Apply cached vars to new HTTP tabs |
| `TabsPresenter.add_blank_mcp_client_tab` | Pass cached env kwargs into `McpClientPresenter` |
| `RequestWidget._variable_snapshot_targets` | Registry of variable-aware child editors |
| `push_snapshot_to_widgets` | Fan-out helper for `set_variables` / `set_hidden_keys` |
| `RequestWidget.set_variables` | Push snapshot to registered children |
| `VariableHoverMixin.set_variables` | Store snapshot for hover resolution |

## Tests

- `tests/test_request_editor_variable_propagation.py` — composite fan-out to all targets
- `tests/test_tabs_presenter.py` — `test_on_env_variables_changed_updates_tabs`,
  `test_new_tab_applies_env_variables`
- `tests/test_mcp_client_presenter.py` — env snapshot + `execute_outbound` templating
- `tests/test_variable_hover.py` — hover behaviour with injected dicts
- `tests/test_env_presenter.py` — `env_variables_changed` emission
- `tests/test_pypost_1559_delivery_paths.py` — value types across the real delivery paths

## Composite fan-out (PYPOST-128)

`RequestWidget` keeps a single tuple of snapshot targets and uses
`push_snapshot_to_widgets` so new variable-aware fields require one registry entry instead
of duplicating loops in `set_variables` and `set_hidden_keys`.

## Future work

A shared global variable context or DI container remains optional if the UI tree grows
beyond request-editor composites. The registry + helper pattern is the current compromise.
