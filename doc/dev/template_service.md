# TemplateService — central variable substitution

## Overview

`TemplateService` (`pypost/core/template_service.py`) is the **single runtime entry point** for
`{{...}}` placeholder substitution in PyPost. It replaced the removed `TemplateEngine` module
(PYPOST-18). PYPOST-134 verified that no duplicate Jinja2 render paths exist outside this
service.

Use `TemplateService` for:

- Rendering request URL, headers, params, and body before HTTP/MCP execution
- Generating copy-as-cURL strings with resolved values
- Masking sensitive values in history via re-render
- Parsing templates into AST for MCP secrets policy
- Hover preview of **function expressions** (`render_path="hover"`)

## Architecture

```mermaid
flowchart LR
  main[main.py composition root]
  TS[TemplateService]
  FR[FunctionRegistry]
  FER[FunctionExpressionResolver]

  main --> TS
  TS --> FR
  TS --> FER
  TS --> env[jinja2.Environment]

  HC[HTTPClient] --> TS
  RS[RequestService] --> TS
  CG[CurlGenerator] --> TS
  SDP[SensitiveDataMaskingPolicy] --> TS
  MSP[McpSecretsPolicy] -->|parse| TS
  VHR[VariableHoverResolver] -->|expressions| TS
```

### Related modules

| Module | Role |
| --- | --- |
| `environment_variable_resolver.py` | Evaluates template expressions and built-ins in environment variable values (PYPOST-1119) |
| `function_registry.py` | Allow-listed callable names (`urlencode`, `md5`, `base64`, `to_int`, `env`) and strict metadata (PYPOST-1120) |
| `function_expression_resolver.py` | Validates `{{func(...)}}`, safe dotted paths, and provides structured failure provenance (PYPOST-1120) |
| `template_expression_types.py` | Shared `ValidationResult` and `ExpressionFailureProvenance` dataclasses (PYPOST-1120) |
| `template_expression_tokenizer.py` | Shared `{{...}}` token patterns |
| `blank_trace.py` | `BlankTraceMixin` (base class of `TemplateService`), `TracedStr`, and the blank trace (PYPOST-1559) |
| `template_service_render.py` | Private render stages, metrics, and logging helpers (PYPOST-700) |

See also [template_expression_functions.md](template_expression_functions.md) and
[template_failure_provenance.md](template_failure_provenance.md) for function expression policy,
strict conversion semantics, and failure provenance.

## Consumer matrix

| Consumer | File | Method | Notes |
| --- | --- | --- | --- |
| HTTP transport | `http_client.py` | `render_string` | URL, header/param keys and values, body |
| Request orchestration | `request_service.py` | `render_string` | MCP/history URL, headers, and body |
| MCP Client outbound | `mcp_client_presenter.py` | `render_string` | Draft URL and header names/values |
| Copy as cURL | `curl_generator.py` | `render_string` | Injected service from caller |
| History masking | `sensitive_data_masking_policy.py` | `render_string` | Masked and raw render paths |
| MCP secrets | `mcp_secrets_policy.py` | `parse` | AST variable discovery |
| Hover tooltips | `ui/widgets/mixins.py` | `render_string(..., render_path="hover")` | Function expressions only |

### Injection

The **autonomous-default pattern** is documented on the `TemplateService` class itself
(`pypost/core/template_service.py`) — read that docstring first for when consumers create
their own instance vs. receive an injected one.

`main.py` constructs one `TemplateService(metrics=metrics_manager)` and passes it through
`MainWindow` → `TabsPresenter` → `RequestService` / `HTTPClient` / MCP stack. Components
accept `template_service: TemplateService | None = None` and fall back to a local instance when
omitted (see [testability.md](testability.md)).

## Lifecycle and test seams (PYPOST-143)

PYPOST-18 originally used a module-level `template_service = TemplateService()` singleton.
That global was **removed** in PYPOST-45. The accepted pattern today:

| Context | Pattern | Notes |
| --- | --- | --- |
| Production | One instance in `main.py` | Shared Jinja2 `Environment`; metrics wired at root |
| Core unit tests | Constructor injection | Pass `TemplateService()` or `MagicMock()` |
| Isolated leaf tests | Optional fallback | `HTTPClient()` creates a local instance when omitted |
| Hover UI | Module `_hover_template_service` | Exception — see below |

### Production chain

```
main.py → MainWindow → MCPServerManager / TabsPresenter
         → RequestService → HTTPClient   (same id() throughout)
```

Enable `DEBUG` logging to confirm identical `id()` values on startup and per request.

### Testing without globals

```python
# Core — inject at constructor
client = HTTPClient(template_service=mock_ts)

# Hover — assign class property (restored in finally)
original = VariableHoverHelper._template_service
try:
    VariableHoverHelper._template_service = mock_ts
    ...
finally:
    VariableHoverHelper._template_service = original
```

See [testability.md](testability.md) for full patterns and test class references.

### Hover exception

`VariableHoverResolver` uses a module-level `TemplateService` because mixins lack a presenter-
owned handle. `VariableHoverHelper._template_service` is a class property (metaclass) so tests
patch one shared instance. This is **not** a second runtime singleton in the request pipeline —
only the hover preview path.

### Why no DI container

At current project size, explicit constructor injection from `main.py` is sufficient. A framework
DI container would add indirection without measurable benefit. Revisit if call-site count grows
significantly or a second `TemplateService` implementation appears ([PYPOST-378](../../ai-tasks/PYPOST-378/60-review.md) TD-1).

## Hover exception (not duplication)

`VariableHoverResolver` keeps **plain** `{{name}}` chain resolution in the UI layer:

- Cycle and depth limits for tooltip preview (PYPOST-123)
- Hidden-key masking (`HIDDEN_MASK`)
- No request-time side effects

Function-style placeholders (`{{urlencode(db)}}`, nested calls) delegate to
`TemplateService.render_string` so hover matches runtime behavior. This split is intentional
(PYPOST-129); it is not a missing centralization step.

## API

### `render_string(content, variables, render_path="runtime") -> str`

Validation-first render:

1. Tokenize `{{...}}` placeholders
2. Validate expressions via `FunctionExpressionResolver` (catalog functions, nested
   calls, and safe dotted variable paths such as `mcp.request.issue_key`)
3. Render with shared `jinja2.Environment`
4. On validation or render failure: log, emit metrics, return **original content**

Safe-path grammar and MCP substitution details:
[template_expression_functions.md](template_expression_functions.md) (PYPOST-1033).

### `render_string_strict_conversion(content, variables, render_path="http") -> str`

Strict rendering mode used by `HTTPClient` during outbound request preparation:

1. Invokes `render_string(..., strict_conversion=True)`.
2. When rendering fails, invokes `_contains_failed_to_int_call(content, exc, variables)`
   (with `_is_failed_to_int_expression` backward-compatibility alias).
3. **Decoupled from Regex Heuristics (PYPOST-1120):** `TemplateService` no longer maintains regex
   attributes (`_DIRECT_TO_INT_CALL_RE` and `_STARTED_TO_INT_CALL_RE` have been removed). Instead,
   it queries `FunctionExpressionResolver.inspect_failure_provenance(content)` for structured
   provenance records and dynamically evaluates completed placeholders containing strict functions.
4. If a strict conversion failure is identified (direct call, nested call such as
   `{{ md5(to_int(val)) }}`, or unclosed placeholder `{{to_int(...`), raises
   `IntegerConversionError` to halt outbound dispatch before `session.request`.
5. Emits structured log events `strict_conversion_failure_identified` (`DEBUG`) and
   `strict_conversion_failure_propagated` (`INFO`).
6. Preserves safe literal fallback for benign syntax or unrelated non-strict errors.

See [template_failure_provenance.md](template_failure_provenance.md) for full details.

### Trace render (PYPOST-1559)

`TemplateService` inherits two methods from `BlankTraceMixin` (`pypost/core/blank_trace.py`). Both
render a template again with a Jinja `finalize` hook that marks each expression whose output is
empty or starts with `?` or `#`:

- `has_deliberate_trailing_slash(content, variables, url) -> bool`: used by `HTTPClient`, only when
  the path of the rendered URL ends with `/`.
- `trace_value(content, variables, rendered) -> str`: used by `EnvironmentVariableResolver` for
  each templated variable. Returns `rendered`, or a `TracedStr` if the trace contains a mark.

The trace is *unknown* if the template contains `{%`, the rendered text contains `{{`, the trace
render raises, or the trace without marks differs from the rendered text. The trace render does
not resolve variables, and it emits no log event or metric. For how the result is used, see
[Trailing slash decision](http_path_segment_rejection.md#trailing-slash-decision).

### `parse(content) -> AST`

Parses template source for variable discovery (MCP secrets filtering). Uses the same
`Environment` instance as `render_string`.

### `validate_function_expressions(content) -> ValidationResult`

Exposes resolver validation without rendering. Used by tests and future authoring checks.

### `clear_cache() -> None`

Clears this instance's two compiled-template LRU caches (`_compile_template` and
`_compile_trace`). Added
in PYPOST-1286 as a test-isolation hook; there is no production caller. Not logged on purpose:
it has no inputs and no failure mode, and a log would add noise to every test teardown.

## Test isolation and the default catalog (PYPOST-1286)

PYPOST-1286 hardened shared state after
`test_strict_conversion_keeps_literal_fallback_for_unrelated_failed_token` flaked under
full-suite parallel load:

- **Immutable default catalog:** `_DEFAULT_CATALOG` in `pypost/core/function_registry.py` is a
  `types.MappingProxyType`. Item assignment raises `TypeError`, so no test or caller can change
  the catalog that every new `FunctionRegistry` copies. Add custom functions per instance with
  `FunctionRegistry.register(...)` (see
  [template_expression_functions.md](template_expression_functions.md)).
- **`FunctionRegistry.reset()`:** restores a registry instance to a fresh copy of the default
  catalog and the default strict set (`{"to_int"}`). It currently has no callers; deleting it
  or routing `__init__` through it is tracked as PYPOST-1300.
- **Test teardown:** `TestTemplateServiceRenderString` creates a new `TemplateService` in
  `setUp` and calls `clear_cache()` in `tearDown`. The compile cache is per instance, so this
  frees memory sooner but does not change isolation between tests. No autouse `conftest.py`
  reset fixture was added; it was not needed.

**Root cause not proven (PYPOST-1302):** no deterministic repro showed any of these changes
being the fix for the strict-conversion flake. The fix is defensive, and the evidence is
three passing full-suite parallel runs. If the test fails again, record the exception actually
raised (`IntegerConversionError` or another error) and continue on PYPOST-1302.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Placeholder not substituted at send time | Confirm caller uses `TemplateService.render_string`, not manual string replace |
| `{{ mcp.request.* }}` left literal | Path must match safe-path grammar; variables must nest `mcp.request`; see expression docs |
| Hover differs from sent request for plain vars | Expected when chain depth/cycle limits apply in hover only |
| Function hover matches send but send fails | Compare `render_path` metrics; validation runs on both paths |
| Multiple `Environment` instances | Each fallback `TemplateService()` owns its own env — prefer injection from `main.py` |
| `TypeError` on `_DEFAULT_CATALOG[...] = ...` | Read-only by design; use `register()` |
| Strict-conversion fallback test flaky | See PYPOST-1302; capture the actual exception |

## PYPOST-134 verdict

Audit date: 2026-06. **No migration required.** The PYPOST-15 debt item "move substitution to
`TemplateEngine`" is satisfied by `TemplateService` (PYPOST-18). Do not reintroduce
`template_engine.py` or ad-hoc `jinja2.Template` construction outside `TemplateService`.

## Single Jinja2 Environment (PYPOST-146)

Audit date: 2026-06. **Already satisfied.** Each `TemplateService` constructs one
`jinja2.Environment` in `__init__` and stores it on `self.env`. All render paths use that
instance or an overlay of it:

| Method | Jinja2 API | Env used |
| --- | --- | --- |
| `render_string` | `self.env.from_string(...).render(...)` | `self.env` |
| `parse` | `self.env.parse(...)` | `self.env` |
| Trace render | `self.env.overlay(finalize=...).from_string(...)` | Overlay that shares the globals of `self.env` |

Production grep: the only `jinja2.Environment()` in `pypost/` is `template_service.py`.
`FunctionRegistry.register_into_env` binds allow-listed callables on the same env.

### Performance impact

- **Versus old `TemplateEngine`:** avoids creating a new `Environment` or ad-hoc `Template` on
  every render call.
- **`from_string` compile cache:** per-instance LRU (`maxsize=256`) on identical template
  strings (PYPOST-628). DEBUG logs expose `cache_info()` hits/misses.
- **Measured cost (PYPOST-455):** render work is sub-millisecond; network I/O dominates request
  latency.

### Compile cache (PYPOST-628)

**Outcome: implemented.** Strategy A from PYPOST-455 — bounded LRU on compile keyed by
template string content.

| Audit item | Result |
| --- | --- |
| `lru_cache` on compile | Per `TemplateService` instance, `maxsize=256` |
| `_render_with_jinja` | Uses `_compile_template(content)` |
| Guard tests | `tests/test_template_service_caching_eval.py` |

The trace render has a second cache of the same size, `_compile_trace`, because the `finalize` hook
is compiled into the template.

**Benchmark reference (PYPOST-455, local 2026-06-11):**

| Scenario | µs/render |
| --- | ---: |
| Plain two-placeholder template | ~130 |
| Single function expression | ~152 |
| Nested `base64(md5(...))` | ~182 |
| Simulated HTTP request | ~708 |

**Revisit when:** hover lag with function templates; sustained high
`template_expression_render_attempts`; templates routinely with 20+ placeholders. Prefer
`functools.lru_cache` on compile with `maxsize=256` (PYPOST-455 Strategy A).

Full analysis: [template_expression_functions.md](template_expression_functions.md) (Caching
evaluation) and `ai-tasks/PYPOST-455/20-architecture.md`.

### Regression test

`TestTemplateServiceSingleEnvironment` in `tests/test_template_service.py` asserts
`render_string` and `parse` keep the same `self.env` object on one service instance.
