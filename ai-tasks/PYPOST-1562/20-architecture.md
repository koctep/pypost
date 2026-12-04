# PYPOST-1562: Resolve env() expressions in reverse-proxy headers and fail closed

## Research

Inspection of the MCP reverse-proxy header pipeline and PyPost's template evaluation stack identified the root causes and integration points:

1. **Header Resolution (`pypost/core/mcp_proxy_headers.py`)**:
   - `resolve_proxy_headers(headers, env_vars, template_service=None)` currently tokenizes each header value via `tokenize_template_expressions(header_value)` and checks `if var_name not in env_vars: raise McpUnresolvedVariableError(...)` for every placeholder.
   - For `Bearer {{ env('VVT_TOKEN') }}`, `var_name` is `"env('VVT_TOKEN')"`, which is not a key in `env_vars` (the PyPost Environment dict), so it immediately raises `McpUnresolvedVariableError`.
   - When `template_service is None`, the fallback uses `TEMPLATE_PLACEHOLDER_PATTERN.sub(...)` which only performs plain dictionary lookup in `env_vars` and cannot evaluate `env(...)` or indirect PyPost Environment variables containing `{{ env(...) }}`.
   - `tokenize_template_expressions` only returns closed `{{ ... }}` tokens, so unclosed `{{` tokens or malformed expressions are not caught before dispatch when `template_service` falls back to returning the original unrendered string.

2. **Allow-Listed Template Validation (`pypost/core/function_expression_resolver.py`, `pypost/core/template_expression_parser.py`)**:
   - `FunctionExpressionResolver._validate_function_args` currently accepts only `_SAFE_PATH_RE` identifiers/dotted paths or nested `_FUNCTION_SIGNATURE_RE` calls.
   - Quoted string literal arguments such as `{{ env('API_KEY') }}` or `{{ env("API_KEY") }}` are currently rejected with `ValidationResult.error("invalid_argument", "env")` (and explicitly asserted as invalid in `tests/test_function_expression_resolver.py::test_env_function_validation_invalid`).
   - Other catalog functions (`urlencode`, `md5`, `base64`, `to_int`, etc.) must continue to reject quoted string literal arguments (`test_invalid_nested_literal_arg`, `test_render_function_with_literal_argument_returns_original_content`).

3. **OS Environment Function & Template Rendering (`pypost/core/function_registry.py`, `pypost/core/template_service.py`, `pypost/core/environment_variable_resolver.py`)**:
   - `FunctionRegistry._env(name)` resolves `os.environ.get(key_name, "")` and already handles string arguments as well as Jinja `Undefined` objects (`_undefined_name`).
   - For general HTTP/hover templates, an unset OS environment variable returns `""` (documented in `doc/dev/template_expression_functions.md`).
   - `TemplateService.render_string` automatically invokes `EnvironmentVariableResolver.resolve` when `variables` contains `"{{"`. However, `EnvironmentVariableResolver` also swallows render errors and allows `env(...)` to return `""` when an OS variable is missing or empty. For proxy headers, this would fail open (sending `Bearer ` upstream).
   - `TemplateService.render_string` catches exceptions and falls back to returning `content` unless a strict mode propagates them (similar to `strict_conversion` / `IntegerConversionError`).

4. **Reverse-Proxy Dispatch & Secret Sanitization (`pypost/core/mcp_proxy_server_impl.py`, `pypost/core/mcp_activity_log.py`, `pypost/core/sensitive_text_sanitizer.py`)**:
   - `MCPProxyServerImpl._dispatch_proxy_operation` calls `self._resolve_headers()` *before* `self._connect_upstream(resolved_headers)`.
   - `McpUnresolvedVariableError` raised by `_resolve_headers()` aborts before any `sse_client` or `streamable_http_client` network call, logs `mcp_proxy_unresolved_variable` with only `proxy`, `variable`, and `header`, and records `McpActivityEntry` with `detail="Proxy variable could not be resolved"`.
   - `sanitize_proxy_headers` masks `Authorization` and `_SENSITIVE_HEADER_NAMES` unconditionally, and calls `sanitize_text(value, env_vars=env_vars, hidden_keys=hidden_keys)` for other header names. Because OS env secrets are not in `env_vars`/`hidden_keys`, non-standard header names (e.g. `X-Custom-Token: {{ env('VVT_TOKEN') }}`) need referenced OS secret values passed as additional redacted secrets if sanitized after resolution.

5. **Documentation (`doc/dev/mcp_proxy.md`)**:
   - Documents `{{ VAR }}` syntax and `McpUnresolvedVariableError` for missing PyPost environment variables, but does not yet document `env('...')` / `env("...")` / `env(VAR)` header syntax or fail-closed behavior for missing/empty OS environment variables.

---

## Implementation Plan

1. **Extend `FunctionExpressionResolver` for `env(...)` quoted string literals** (`pypost/core/function_expression_resolver.py`):
   - Allow a single non-empty single- or double-quoted string literal argument (e.g. `'VVT_TOKEN'` or `"VVT_TOKEN"`, with optional surrounding whitespace) specifically when `function_name == "env"`.
   - Continue rejecting empty/whitespace-only quoted literals (`env('')`, `env("  ")`), multi-argument calls (`env('A', 'B')`), and quoted literals for all other functions (`urlencode('db')`, `md5('x')`).
   - Update `tests/test_function_expression_resolver.py` to move `{{ env('API_KEY') }}` (and add `{{ env("API_KEY") }}`, `{{ env( 'API_KEY' ) }}`, `{{ md5(env('API_KEY')) }}`) to valid cases, while keeping `{{ env('') }}` and `{{ env() }}` invalid.

2. **Upgrade `resolve_proxy_headers` for `env(...)`, indirect references, and fail-closed validation** (`pypost/core/mcp_proxy_headers.py`):
   - Validate all `{{ ... }}` tokens in each header value using `lex_template_expressions` (rejecting unclosed `{{` tokens) and `FunctionExpressionResolver` (rejecting unknown functions, invalid arity, invalid arguments, and malformed syntax) by raising `McpUnresolvedVariableError`.
   - Walk validated expressions to distinguish:
     - **PyPost variable roots** (from `_SAFE_PATH_RE` nodes outside quoted string literals): verify each root exists in `env_vars`; if missing, raise `McpUnresolvedVariableError(root, header_name)`.
     - **Direct `env(...)` calls** (quoted literal or variable/nested expression): resolve the target OS variable name and verify `os.environ.get(os_var_name)` is present and non-empty (`bool(val)`). If missing or empty, raise `McpUnresolvedVariableError(os_var_name, header_name)`.
     - **Indirect PyPost variable references** (when `env_vars[root]` itself contains `"{{"`): recursively validate referenced `env_vars` entries (with cycle detection and depth bound) so that any transitive `env(...)` call that resolves to a missing or empty OS env var also raises `McpUnresolvedVariableError(os_var_name, header_name)`.
   - Ensure consistent behavior whether `template_service` is passed or `None` (using a default `TemplateService` instance when `template_service is None`).
   - Render via `TemplateService.render_string(..., render_path="mcp_proxy")` and ensure `self.headers` and `env_vars` are never mutated.

3. **Defense-in-depth secret redaction** (`pypost/core/mcp_proxy_headers.py`, `pypost/core/mcp_proxy_server_impl.py`):
   - Extend `sanitize_proxy_headers(..., extra_secrets: Iterable[str] | None = None)` (backward-compatible optional keyword argument) so any non-standard header values containing resolved OS secret values are also redacted to `***`.
   - In `MCPProxyServerImpl._connect_upstream`, ensure OS secret values referenced by proxy headers are included in sanitization without storing them in `env_vars`, `self.headers`, logs, or `McpActivityLog`.

4. **Documentation** (`doc/dev/mcp_proxy.md`):
   - Document `env('VAR')`, `env("VAR")`, `env(PYPOST_VAR)`, whitespace variations, nested expressions, indirect PyPost environment references, and fail-closed behavior for missing or empty OS environment variables.

5. **Verification**:
   - Run `make check` (`lint`, `test`, `verify-ai-tasks`) and `make typecheck` after implementation.

### Mandatory — Failing Repro (next Step 3)

- **Location**: `tests/test_pypost_1562_failing_repro.py` (with `@pytest.mark.timeout(...)` on all tests per `do-testing` skill).
- **Forcing failure without live external deps**:
  - Use `monkeypatch.setenv` / `monkeypatch.delenv` for OS environment variables.
  - For dispatch tests on `MCPProxyServerImpl`, mock/spy `_connect_upstream` (or `create_mcp_http_client` / `sse_client`) and assert it is **never called** when `McpUnresolvedVariableError` is raised; use an in-memory `McpActivityLog` and `caplog` to assert secret-canary non-exposure.
- **Desired behavior asserted (red before Step 4, green after Step 4)**:
  1. Direct `{{ env('VVT_TOKEN') }}` and `{{ env("VVT_TOKEN") }}` (with whitespace variations and nested calls like `{{ base64(env('VVT_TOKEN')) }}`) resolve to the OS env value when non-empty.
  2. Indirect reference (`Authorization: Bearer {{ VVT_AUTH }}` with `env_vars={"VVT_AUTH": "{{ env('VVT_TOKEN') }}"}`) resolves to the OS env value.
  3. Missing or empty (`""`) OS env var in direct or indirect `env(...)` raises `McpUnresolvedVariableError` with the missing variable name, and `MCPProxyServerImpl` aborts before any upstream network connection is attempted.
  4. Missing plain variables (`{{ MISSING }}`) and malformed/disallowed expressions (`{{ unknown_fn('x') }}`, `{{ env() }}`, `{{ env('') }}`, unclosed `{{ env('VVT_TOKEN')`) continue to fail closed.
  5. Secret-canary value in `os.environ` never appears in `McpUnresolvedVariableError`, `caplog`, `McpActivityLog` entries, or `sanitize_proxy_headers` output (including non-standard header names).
- **Sequencing**: Step 2 (this architecture) → Step 3 (write & review red tests in `tests/test_pypost_1562_failing_repro.py`) → Step 4 (implement fix until all tests pass).

---

## Architecture

### System Module Diagram

```mermaid
flowchart TD
    ProxyImpl["MCPProxyServerImpl\n(mcp_proxy_server_impl.py)"] -->|"_resolve_headers()"| ProxyHeaders["resolve_proxy_headers()\n(mcp_proxy_headers.py)"]
    ProxyImpl -->|"_connect_upstream() / _record_proxy_activity()"| Sanitizer["sanitize_proxy_headers()\n(mcp_proxy_headers.py)"]
    ProxyHeaders -->|"1. Lex & syntax check"| Parser["lex_template_expressions()\n(template_expression_parser.py)"]
    ProxyHeaders -->|"2. Allow-list validation"| Resolver["FunctionExpressionResolver\n(function_expression_resolver.py)"]
    ProxyHeaders -->|"3. Indirect env & OS env fail-closed check"| OsEnv["os.environ"]
    ProxyHeaders -->|"4. Render"| TplSvc["TemplateService\n(template_service.py)"]
    TplSvc -->|"env() lookup"| FuncReg["FunctionRegistry._env()\n(function_registry.py)"]
    FuncReg --> OsEnv
    Sanitizer --> TextSanitizer["sanitize_text()\n(sensitive_text_sanitizer.py)"]
```

### Module Responsibilities

| Module | Responsibility |
| --- | --- |
| `pypost/core/function_expression_resolver.py` | Validates `{{ ... }}` expressions against the allow-listed `FunctionRegistry`. Extended to permit a single non-empty quoted string literal argument specifically for `env(...)`, while preserving strict rejection of quoted literals for all other functions and all malformed/multi-arg forms. |
| `pypost/core/mcp_proxy_headers.py` | Entry point for proxy header resolution (`resolve_proxy_headers`) and redaction (`sanitize_proxy_headers`). Enforces fail-closed validation for unclosed/invalid expressions, missing PyPost variables, and missing or empty OS environment variables referenced directly or indirectly via `env(...)`. |
| `pypost/core/template_service.py` & `pypost/core/function_registry.py` | Compiles and renders validated Jinja2 expressions (`render_string` with `render_path="mcp_proxy"`) and resolves `env(...)` via `_env`. Normal non-proxy `env(...)` semantics (returning `""` when unset) remain unchanged. |
| `pypost/core/mcp_proxy_server_impl.py` | Calls `_resolve_headers()` before `_connect_upstream()`, aborts on `McpUnresolvedVariableError` without opening any network connection, and ensures no OS secret values leak into logs or `McpActivityLog`. |

### Module Interaction Scheme

1. `MCPProxyServerImpl._dispatch_proxy_operation` calls `self._resolve_headers()` before `_connect_upstream`.
2. `resolve_proxy_headers(headers, env_vars, template_service)` processes each header:
   - Static headers (no `{{`) pass through unchanged.
   - Tokens are lexed via `lex_template_expressions`; any unclosed token raises `McpUnresolvedVariableError`.
   - Closed expressions are validated via `FunctionExpressionResolver.validate_expressions`; any invalid expression raises `McpUnresolvedVariableError`.
   - Expression tree inspection extracts PyPost variable roots (verifying membership in `env_vars`) and `env(...)` targets (both direct quoted literals and dynamic expressions, plus transitive `env_vars` templates). Any missing or empty (`""`) OS environment variable raises `McpUnresolvedVariableError(os_var_name, header_name)`.
   - `TemplateService.render_string(header_value, dict(env_vars), render_path="mcp_proxy")` produces the final header value without mutating `headers` or `env_vars`.
3. On `McpUnresolvedVariableError`, `MCPProxyServerImpl` logs only proxy/variable/header names, records a sanitized failure entry in `McpActivityLog`, and re-raises before any network I/O.

### Architectural Patterns & Justification

- **Fail-Closed Pre-Flight Validation**: Validating syntax, PyPost variables, and OS environment variables *before* rendering and *before* `_connect_upstream` guarantees no empty `Bearer ` token or raw `{{ ... }}` placeholder can ever be transmitted upstream.
- **Allow-Listed AST/Grammar Validation**: Reusing `FunctionExpressionResolver` and `FunctionRegistry` ensures no arbitrary Python expressions are ever evaluated. Scoping quoted string literal support strictly to `env(...)` preserves backward-compatible rejection for `urlencode('...')`, `md5('...')`, etc.
- **Non-Mutating Evaluation**: Copying `env_vars` (`dict(env_vars)`) and never writing OS secrets back into `self.headers` or `env_vars` prevents accidental persistence or cross-request leakage.

### Main Interfaces

- `FunctionExpressionResolver._validate_function_args(self, function_name: str, args: str) -> ValidationResult | None` — permits non-empty single/double-quoted string literals when `function_name == "env"`.
- `resolve_proxy_headers(headers: Mapping[str, str], env_vars: Mapping[str, str], template_service: TemplateService | None = None) -> dict[str, str]` — raises `McpUnresolvedVariableError` on missing/empty PyPost or OS variables or invalid/unclosed template expressions.
- `sanitize_proxy_headers(headers: Mapping[str, str], *, env_vars: Mapping[str, str] | None = None, hidden_keys: Iterable[str] | None = None, extra_secrets: Iterable[str] | None = None) -> dict[str, str]` — redacts sensitive header names, `hidden_keys`, and `extra_secrets`.

---

## Q&A

- **Q: Why allow quoted string literals only for `env(...)` in `FunctionExpressionResolver` rather than all catalog functions?**
  **A:** Existing tests (`test_invalid_nested_literal_arg`, `test_render_function_with_literal_argument_returns_original_content`) explicitly enforce that functions like `urlencode('db')` are rejected as `invalid_argument`. Restricting quoted string literals to `env(...)` satisfies `env('VVT_TOKEN')` / `env("VVT_TOKEN")` while preserving all existing contracts.

- **Q: Why enforce fail-closed empty-value checks in `resolve_proxy_headers` instead of changing `FunctionRegistry._env` globally?**
  **A:** `FunctionRegistry._env` is documented and tested to return `""` for unset OS variables in ordinary HTTP/hover templates (`doc/dev/template_expression_functions.md`). Enforcing non-empty OS variable presence in `resolve_proxy_headers` gives MCP proxy headers strict fail-closed semantics without breaking existing request/hover behavior.
