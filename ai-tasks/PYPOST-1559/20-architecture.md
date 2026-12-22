# PYPOST-1559: Send requests to valid URLs that end with a slash

**Implementation language**: Python

## Research

### Where the decision is made today

- `_assert_no_dot_path_segments` (`pypost/core/http_client.py:49`) sees only the rendered URL. Its
  one caller, `HTTPClient._prepare_request_kwargs`, also has the URL template and the variables.
- `/users/` typed by the user and `/users/{{blank}}` render to the same text. The final address
  cannot decide the outcome; the origin of the characters after the last `/` can.
- `TemplateService.render_string` returns the original text when validation or rendering fails. Only
  a failed `to_int` is propagated. A rendered URL may therefore still contain `{{`.

### Producers of the variables mapping

| Producer | What reaches `HTTPClient` | Nested blank visible? |
| --- | --- | --- |
| GUI: `EnvPresenter._on_env_changed` → `env_variables_changed` → `TabsPresenter` → `RequestWorker` | Resolved values | No |
| GUI: `EnvVariableSnapshot` → in-process MCP server | Resolved values, resolved again per call | No |
| MCP: registry, worker process and daemon suppliers | Raw values, resolved in `_build_execution_variables` | No |
| Library and collection variables | Raw values, then the MCP path above | No |
| MCP tool arguments | Nested mapping `mcp.request`, never resolved | Not applicable, flat |
| Post-request script: `ScriptExecutor` → `env_update` → `Environment.variables` | All variables, already resolved, saved over the templates | No |
| Direct `HTTPClient` callers and tests | Raw or flat; `render_string` resolves on demand | Only if raw |

All of them resolve nesting in one class, `EnvironmentVariableResolver`. That is the only place
where a nested blank can be observed for every producer.

The agent UI snapshot (`EnvPresenter.current_variables`) only reads variables and sends nothing.

### Experiments

A prototype outside the repository (Python 3.13, Jinja2 3.1.6, PySide6 6.11.1) confirmed:

- All 24 rows hold for raw variables, resolved variables, variables resolved twice, variables with
  an undefined instead of an empty `blank`, and variables that were copied or pickled.
- A traced value that starts with `?` or `#`, such as `#{{blank}}`, is refused for raw and resolved
  variables and for MCP overrides. Without the prefix rule of the output hook it would be sent.
- For refused requests, the log records and metric calls are identical to today's, also for raw
  variables and for a variable cycle.
- Jinja's `finalize` hook runs on each expression output, including undefined values. It does not
  run on literal text or comments.
- `Environment.overlay` shares the globals, so functions registered later are visible to it.
- **`Signal(dict)` rebuilds the dictionary and turns a `str` subclass into plain `str`.**
  `Signal(object)` keeps the values, for direct and queued connections.
- Pydantic validation also returns plain `str`. `ScriptContext.copy()` keeps the subclass.
- `requests` keeps a trailing slash and does not add one to a non-empty path. For an address with no
  path it sends `/`, as HTTP requires.
- Resolving 100 templated variables takes about 1.8 ms instead of 1.4–1.6 ms when the second
  compilation is cached.

Reference: [Jinja API](https://jinja.palletsprojects.com/en/stable/api/), `finalize` and
`Environment.overlay`.

## Implementation Plan

### Step 3: failing repro

Tests only; no production change. Each module sets `pytestmark = pytest.mark.timeout(...)`. HTTP is
a mocked `Session`, so no network is used. Refusal cases use `assertLogs` or an equivalent isolated
capture: they check the event name, and keep intended ERROR lines out of the global log budget in
`tests/expected_log_allowlist.yaml`.

**`tests/test_pypost_1559_trailing_slash.py`** (core, `HTTPClient.send_request`)

| Test | Rows | Today |
| --- | --- | --- |
| `test_deliberate_trailing_slash_is_sent_unchanged` | 1, 3, 5, 6, 12, 17, 18, 19 | **Red**: any final empty segment is refused |
| `test_address_without_trailing_slash_is_unchanged` | 2, 4, 11 | Green control |
| `test_blank_final_variable_is_refused` (empty and undefined) | 7, 8, 9, 10, 20, 21 | Green control |
| `test_double_slash_and_dot_segments_are_refused` | 13, 14, 15, 16, 22, 23 | Green control |
| `test_nested_blank_is_refused` (raw, resolved, resolved twice, two levels deep) | 24 | Green control |
| `test_nested_blank_after_query_or_fragment_mark_is_refused` (`{{host}}/users/{{q}}` with `q` = `#{{blank}}`, `?a={{blank}}`, and `{{q2}}` one level deeper; raw and resolved) | FR3, FR4 | Green control |
| `test_nested_deliberate_slash_is_sent` (`{{host}}/users{{blank}}/` in a variable, resolved) | 6, 12 | **Red**: same cause |
| `test_unproven_trailing_slash_is_refused` (failed render, cycle, `{% if %}`, blank host, `?` or `#` value, line-break value, template service double, resolver service without `trace_value`) | NFR1 | Green control |
| `test_refusal_keeps_error_and_safe_log` (message, detail, category; same log events and metric calls for raw and resolved variables; no path or value) | 7, 13, 24 | Green control |

**`tests/test_pypost_1559_delivery_paths.py`** (integration; do not hand-build the mapping)

| Test | Rows | Today |
| --- | --- | --- |
| `test_gui_signal_path_sends_value_with_trailing_slash` | 6 | **Red** |
| `test_gui_signal_path_refuses_nested_blank` | 24 | Green control |
| `test_mcp_path_sends_typed_trailing_slash` | 1, 5 | **Red** |
| `test_mcp_path_refuses_nested_blank`, also with an agent override that blanks a variable | 24 | Green control |
| `test_mcp_override_with_query_or_fragment_mark_is_refused` (permitted override of the last path variable with `#{{blank}}` or `?a={{blank}}`; override that blanks `anchor` in `q` = `#{{anchor}}`) | FR3, FR4 | Green control |
| `test_gui_snapshot_to_mcp_path_refuses_nested_blank` | 24 | Green control |
| `test_script_update_does_not_hide_nested_blank` (a script that sets a variable; a whitespace-only script) | 24 | **Red**: both scripts flatten `link` in the environment |

The GUI tests must select an environment in a real `EnvPresenter` and take the variables from a
connected `TabsPresenter`, so that the real signal is crossed. The script test must then run the
update through `RequestWorker.env_update`, check that `link` is still a template in the environment,
and send again.

The controls are green before the fix because everything is refused. They become meaningful with
the fix: allowing every trailing slash turns rows 7–10, 20, 21 and 24 red, and an output hook that
returns a trace without the prefix rule turns the `#{{blank}}` and `?a={{blank}}` cases red.
The script test is not a control: it is red until the script iteration keeps `link` a template.

**`tests/test_http_client.py:1082`** pins the defect. Remove only its `/api/v4/projects/` case, keep
the `//` case, and rename the test. The new core test covers the opposite outcome. These stay
unmodified and green: `tests/test_http_client.py:1094`,
`tests/test_github_mcp_collection.py:1396`, `tests/test_gitlab_mcp_collection.py:1129`,
`tests/test_script_executor.py:69-79`.

### Step 4: iterations (at most 100 changed lines each)

1. **Trace module and service** (~80): add `pypost/core/blank_trace.py` and the
   `TemplateService` methods, with unit tests.
2. **Resolver** (~40): keep `TracedStr` values and create them for templated variables.
3. **Carriers** (~20): `EnvPresenter.env_variables_changed` becomes `Signal(object)`; the script
   executor drops traced values from both of its results. The script test turns green.
4. **Guard** (~50): pass the trailing-slash decision to the guard. The other red tests turn green.

The guard goes last on purpose: until then every trailing slash is refused, so no intermediate state
is less safe than today. Run `make check` and `make typecheck` at the end.

Step 8 updates `doc/dev/http_path_segment_rejection.md`, `request_execution.md`,
`template_service.md` and `variable_propagation.md`.

## Architecture

### Chosen design: trace blanks during a second render

When a rendered path ends with `/`, render the same template once more with a hook that puts a
marker where an expression contributed nothing to the path. This second result is the **trace**.
If the path in the trace still ends with `/`, that slash is really the last thing written. If the
marker follows it, a blank variable left the position empty.

```text
template                      rendered URL       trace (M = marker)   outcome
{{host}}/users/{{id}}/        …/users/42/        …/users/42/          Sent
{{host}}/users{{blank}}/      …/users/           …/usersM/            Sent
{{host}}/users/{{blank}}      …/users/           …/users/M            Refused
{{link}}                      …/users/           …/users/M            Refused
```

For nested variables the resolver does the same for each templated value. When a trace contains a
marker, the value becomes a `TracedStr`: an ordinary string that also carries its trace. A later
render uses the trace of that value, so blanks survive any nesting depth.

### Modules

```mermaid
flowchart LR
  R[EnvironmentVariableResolver] -->|trace each templated value| T[TemplateService]
  T --> B[blank_trace]
  R -->|variables with TracedStr| P[GUI signal / MCP call]
  P --> H[HTTPClient]
  H -->|only if path ends with slash| T
  H --> G[path segment guard]
```

| Module | Responsibility |
| --- | --- |
| `pypost/core/blank_trace.py` (new) | Marker, `TracedStr`, output hook, decision on a trace, `BlankTraceMixin`. No logging |
| `pypost/core/template_service.py` | Inherits `BlankTraceMixin`; owns the cache of compiled trace templates |
| `pypost/core/environment_variable_resolver.py` | Attaches traces; keeps them when resolving again |
| `pypost/core/http_client.py` | Asks for the decision; applies the guard; logs as today |
| `pypost/core/script_executor.py` | Leaves traced values out of the variables update |
| `pypost/ui/presenters/env_presenter.py` | Emits variables through a signal that keeps value types |
| `pypost/ui/presenters/tabs_presenter.py` | Receives them in a slot typed `Any` |

### Interfaces

```python
# pypost/core/blank_trace.py
BLANK_MARK = "\ue000"  # private-use character

class TracedStr(str):
    """Resolved text that also carries its blank trace; survives copy and pickle."""

    _trace: str

    def __new__(cls, text: str, trace: str = BLANK_MARK) -> "TracedStr": ...  # default: unknown
    def __reduce__(self) -> tuple[type["TracedStr"], tuple[str, str]]: ...  # text and trace

def mark_blank_output(value: object) -> str: ...                # Jinja finalize hook
def is_deliberate_trailing_slash(url: str, trace: str) -> bool: ...

class BlankTraceMixin:  # inherited by TemplateService
    def trace_value(self, content: str, variables: dict[str, Any], rendered: str) -> str:
        """Return rendered, or TracedStr(rendered, trace) when the trace has a marker."""

    def has_deliberate_trailing_slash(
        self, content: str, variables: dict[str, Any], url: str
    ) -> bool: ...

# pypost/core/http_client.py
def _assert_no_dot_path_segments(
    url: str, *, trailing_slash_is_deliberate: bool = False
) -> None: ...
```

Rules:

- **Output hook**: let `text` be `str(value)` and `trace` be `value._trace` for a `TracedStr`,
  otherwise `text`. If `text` is empty or starts with `?` or `#`, the hook yields the marker
  followed by `trace`. Otherwise it yields `trace`. The test looks at the text, never at the trace,
  so traced and plain values follow one rule. A repeated marker is harmless.
- **Trace**: valid only if removing the markers gives exactly the rendered text. Otherwise, and
  when the trace render raises, the template contains `{%`, or the rendered text contains `{{`, the
  trace is the marker alone, which means *unknown*.
- **Decision**: the slash is deliberate only if the trace without markers equals the URL **and** the
  trace up to its first `?` or `#` ends with `/`. An unknown trace always fails the first check.
- **Client**: the decision is `False`, without a second render, if the path does not end with `/`,
  the URL has no host, or the template service is not a `TemplateService`. The variables are used
  as received and are not resolved again. If a value is still unresolved, a deliberate slash may be
  refused; it is accepted only when the trace proves it.
- **Guard**: accepts an empty segment only in the last position, only after an earlier segment
  piece, and only when the flag is `True`. Its loop order, error text and log events do not change.
  The default `False` keeps any other caller at today's behaviour.
- **Resolver**: its three `str(value)` conversions keep existing strings as they are, because
  `str()` would drop the trace. The trace attribute starts with an underscore, which the expression
  validator does not allow in a template path.
- **Resolver service**: a small resolver helper calls `trace_value` only when the service is a
  `TemplateService`. For any other service it returns `TracedStr(rendered)`: the rendered text with
  an unknown trace, so a final slash that depends on it is refused. The helper is called after the
  existing `try` block. An `AttributeError` therefore cannot be swallowed there and turned into the
  raw template value.

### Implementation deviations

Step 4 deviated from the first version of this design in four accepted points. The module table and
the interfaces above show the result; behaviour is as designed.

- **`BlankTraceMixin`**: the trace methods live in `blank_trace.py` and `TemplateService` inherits
  them, so `template_service.py` keeps its 10% line reserve.
- **`__reduce__` instead of `__getnewargs__`**: one method gives copy and pickle the class, the
  plain text and the trace.
- **`Any` slot**: `TabsPresenter.on_env_variables_changed` takes `Any`, to match `Signal(object)`.
  The payload is still `dict[str, str]`.
- **Regenerated metrics**: `ai-tasks/PYPOST-376/baseline-metrics.md` has the new line counts of the
  changed modules. The caps did not change.

### How the difficult rows are decided

| Row | Trace | Decision |
| --- | --- | --- |
| 6 `{{base}}` | `https://example.com/api/` | Ends with `/`: sent |
| 9 `{{base}}{{blank}}` | `https://example.com/api/M` | Ends with the marker: refused |
| 12 `{{host}}/users{{blank}}/` | `https://example.com/usersM/` | Ends with `/`: sent |
| 20 `{{host}}/users/{{blank}}?page=2` | `https://example.com/users/M?page=2` | Path ends with the marker: refused |
| 24 `{{link}}` | The trace carried by `link`: `https://example.com/users/M` | Refused |
| `{{host}}/users/{{q}}`, `q` = `#{{blank}}` | `q` carries `#M`, the hook yields `M#M`: `https://example.com/users/M#M` | Path ends with the marker: refused |

Rows 6 and 24 differ only in the value type: `base` is a plain string, `link` is a `TracedStr`.

The client computes the decision before it calls the guard. Rows 13, 16, 22 and 23 end with `/`, so
they do reach the decision, and it is `True` for them. The guard still refuses them, because it
meets an earlier blank or dot segment first. Rows 14 and 15 do not end with `/`, so no second render
is made.

### Special cases

| Case | Outcome | Why |
| --- | --- | --- |
| `{{ urlencode(blank) }}`, `{{ env('UNSET') }}` | Refused as blank | The hook sees the function result |
| `/`, `?` or `#` inside a placeholder | No effect on path detection | Jinja evaluates it; no template text is split |
| Render or validation failure of the URL | Refused if the path ends with `/` | The trace is unknown |
| Variable left unresolved: cycle, invalid expression, depth limit | A final `/` may be refused | It is sent only if the trace proves it |
| Failed `to_int` | Unchanged error | It is raised before the guard |
| `{% if %}` and other statements | Refused if the path ends with `/` | A skipped block leaves no trace; as today |
| `{# comment #}` after a slash | Sent | Not a variable |
| Value made only of line breaks or tabs | Refused | As today; the trace does not end with `/` |
| Value that contains the marker character | Refused if the path ends with `/` | The equality check fails |
| Blank host, `{{blank}}/users/` | Refused with today's error | The URL has no host |

**Settled decision.** A non-blank value that starts with `?` or `#` in the last path position, as in
`{{host}}/users/{{query}}`, stays refused, as today (fail closed, NFR1). Otherwise an agent could
pass `#` for a path argument and reach the broader endpoint (US4). The rule covers plain and traced
values. The user can type the `?` or `#` in the URL instead.

### Script updates

`ScriptExecutor.execute` returns *all* variables in resolved form in two cases:

1. The script sets any variable.
2. The script contains only whitespace. `RequestService` calls the executor for every non-empty
   `post_script`, and the early return hands back the whole mapping.

`RequestWorker` then sends the mapping to the environment, which saves it over the templates.
`link` would become a flat `https://example.com/users/`, and row 24 would be sent next time.

One private helper in `script_executor.py` filters both results. It leaves out values that are still
`TracedStr`, so the environment keeps their templates. If nothing is traced, it returns the same
mapping object. `tests/test_script_executor.py:69-79` (`assertIs(updated, variables)`) uses plain
values and therefore passes unmodified. Values set by the script are plain strings and are saved as
before. Filtering must happen there because the later `Signal(dict)` hops remove the type.

### Privacy, errors and cost

- The trace holds the same text as the value plus markers. It is never logged, stored or sent. The
  error, detail and category stay the same.
- The trace render uses neither `render_string` nor the resolver, and it emits no log event or
  metric. Because the decision does not resolve variables again, log events and metrics of refused
  requests stay the same, even when variables still contain `{{` (DoD 7).
- The second render of a URL happens only when its path ends with `/`.
- No function in the caps file is touched. `_prepare_request_kwargs` (CC 17) and `_resolve_var`
  (CC 13) gain no branch; new functions must stay within CC 14 and ND 3.

### Patterns

- **Fail closed**: only a positive proof allows the slash; every unknown is refused.
- **Provenance on the value**: the trace travels with the value, so call signatures and the
  `HTTPClientProtocol` do not change.

### Alternatives considered

| Alternative | Result |
| --- | --- |
| Allow every trailing slash | Smallest, but breaks rows 7–10, 20, 21, 24 |
| Inspect the end of the template text | Needs template parsing, cannot see values (row 9) or nesting (row 24) |
| Trace at the URL only | About 60 lines, but row 24 fails: the nested blank is already lost |
| Pass raw variables next to resolved ones | Sound, but changes the worker, service, client, protocol, signals and MCP path, and all test doubles |
| Pass only raw variables | Secret masking compares resolved values, so NFR2 is at risk; the resolver would also turn the `mcp` mapping into text |
| `dict` subclass or reserved key with the names of traced variables | Lost in the many `dict(...)` copies, or visible to users as a variable |
| Put the marker into the value itself | Survives every hop but leaks into headers, bodies, hover text and masking |
| Refuse every value that ends with `/` | Fail closed and small, but breaks row 6 |

### Risks

- **A future hop may drop the type** (`Signal(dict)`, `str()`, JSON). The nested blank would then
  look like a flat value and be sent. The delivery-path tests cross the real hops, and a comment at
  the signal explains the type.
- **A script can copy a value**: `pypost.env.set("x", pypost.env.get("link"))` stores a flat string.
  This is a value the script wrote, so it is treated as deliberate.
- **Old flattened values**: environments already flattened by earlier scripts hold plain addresses.
  They cannot be told apart from typed ones.
- **Template service doubles**: a double that is not a `TemplateService` gets a refusal for a
  trailing slash, which is today's behaviour. Its rendered values are otherwise unchanged.
- **Raw variables from a new direct caller**: a deliberate slash inside a raw templated variable is
  refused until the caller resolves the variables first. This is safe and matches today.

## Q&A

- **Q: Can FR4 be met at reasonable cost?**
  A: Yes, for every producer listed above, with about 190 changed production and unit-test lines.
- **Q: Why not parse the template?**
  A: Jinja already knows where each expression ends and what it produced. The `finalize` hook uses
  that knowledge and also covers functions and undefined values.
- **Q: Why a `str` subclass?**
  A: Other consumers keep working unchanged, and the information stays with the value through
  copies and pickling.
- **Q: Are WebSocket and MCP Client addresses affected?**
  A: No. They receive the same text as before and do not use the guard.
