# HTTP Path Segment Rejection (`.`, `..`, blank) — PYPOST-1346 / PYPOST-1332 / PYPOST-1534

## Overview

After URL templates are rendered (including `urlencode` / `to_int` and other expression
functions), `HTTPClient` rejects any request whose path contains:

- a segment that is exactly `.` or exactly `..` ([PYPOST-1346](https://pypost.atlassian.net/browse/PYPOST-1346)), or
- a **blank** segment ([PYPOST-1332](https://pypost.atlassian.net/browse/PYPOST-1332)). Two empty
  pieces do not count: the one before an absolute path’s leading `/`, and the one after a
  **deliberate trailing slash**
  ([PYPOST-1559](https://pypost.atlassian.net/browse/PYPOST-1559)).

An **empty path** (no path component after the authority, e.g. `http://example.test`) is
allowed: there are no segments to inspect
([PYPOST-1534](https://pypost.atlassian.net/browse/PYPOST-1534)).

A trailing slash is sent unchanged when it was really written, in the URL or in a variable value.
It is rejected when a blank variable left the last segment empty: `/projects/` is sent, but
`/projects/{{id}}` with a blank `id` is not, although both render to the same text. See
[Trailing slash decision](#trailing-slash-decision).

The failure is fail-closed: no `session.request` call is made, and callers (GUI, inbound MCP
tools, collection offline `_prepare` helpers) receive an `ExecutionError` with
`ErrorCategory.TEMPLATE`.

Without the dot guard, a value such as `..` survives `urllib.parse.quote(..., safe="")` as a
literal path segment. Downstream `requests` / urllib3 then apply RFC 3986 remove-dot-segments
normalisation, so a curated MCP URL like `/repos/../user` can become a different same-host
path while still using the collection method and token.

Without the blank guard, an empty path variable can render `/projects//…` or an unintended
`/projects/` that some hosts treat as a different endpoint (for example GitLab list-projects)
instead of failing locally.

This protection lives in the shared HTTP stack, so every collection that renders path
placeholders benefits—not only GitHub and GitLab.

## Architecture

```
TemplateService.render_string(url)
        │
        ▼
HTTPClient._prepare_request_kwargs
        │
        ├─ _has_deliberate_trailing_slash(...)  ← PYPOST-1559
        │
        ├─ _assert_no_dot_path_segments(url, trailing_slash_is_deliberate=...)
        │         │
        │         ├─ empty path → allow (no segments)
        │         └─ on reject: ERROR log + re-raise ExecutionError(TEMPLATE)
        │
        └─ build headers / params / body → session.request(**kwargs)
```

- **`_assert_no_dot_path_segments(url, *, trailing_slash_is_deliberate=False)`**
  (`pypost/core/http_client.py`): module-level helper.
  If `urlsplit(url).path` is empty (origin-only URL, no path component), returns immediately
  (PYPOST-1534). Otherwise splits the path on `/`. Skips only the synthetic empty at index
  `0` when the path starts with `/`, and the last empty segment when the trailing slash is
  deliberate. Raises for any other empty segment, and for non-empty segments that are exactly
  `.` or `..`.
- **`HTTPClient._has_deliberate_trailing_slash`**: decides whether the final `/` was written.
  See [Trailing slash decision](#trailing-slash-decision).
- **`HTTPClient._prepare_request_kwargs`**: calls the helper on the final rendered URL
  before headers, params, or body work. Catches `ExecutionError`, emits
  `blank_path_segment_rejected` or `dot_path_segment_rejected`, then re-raises.
- **`_urlencode`** (`pypost/core/function_registry.py`): unchanged. Dot characters remain
  unencoded per `quote` rules; rejection is post-assembly, not inside the template function.

```mermaid
flowchart LR
  A[Rendered URL] --> T[_has_deliberate_trailing_slash]
  T --> B{_assert_no_dot_path_segments}
  B -->|empty path| E[session.request]
  B -->|blank segment| C1[ExecutionError TEMPLATE]
  B -->|segment . or ..| C2[ExecutionError TEMPLATE]
  C1 --> D1[blank_path_segment_rejected ERROR]
  C2 --> D2[dot_path_segment_rejected ERROR]
  B -->|OK| E
```

### Trailing slash decision

The rendered text cannot show where a final `/` came from. When the path of a URL with a host
ends with `/`, `HTTPClient` therefore asks `TemplateService` to render the template a second
time, with a mark (`M` below) wherever an expression added nothing to the path. This second
result is the **trace** (`pypost/core/blank_trace.py`; see
[Trace render](template_service.md#trace-render-pypost-1559)).

| Template (`id` = `42`, `blank` empty) | Rendered path | Trace | Result |
| --- | --- | --- | --- |
| `{{host}}/users/{{id}}/` | `/users/42/` | `/users/42/` | Sent |
| `{{host}}/users{{blank}}/` | `/users/` | `/usersM/` | Sent |
| `{{host}}/users/{{blank}}` | `/users/` | `/users/M` | Rejected |

The slash is deliberate only if the trace without marks equals the URL **and** the path of the
trace ends with `/`. Anything that cannot be proven is *unknown*, and unknown means rejected.

A blank inside another variable is also found: `{{link}}` with `link` = `{{host}}/users/{{blank}}`
is rejected. `EnvironmentVariableResolver` returns such a value as a `TracedStr`, a string that
carries its trace. Code that passes resolved variables on must keep that type; see
[Value types of resolved variables](variable_propagation.md#value-types-of-resolved-variables).

Special cases:

- **Server root**: `{{host}}/` is sent; `{{host}}/{{blank}}` is rejected.
- **Value that starts with `?` or `#`** right after a slash, as in `{{host}}/users/{{q}}` with
  `q` = `#top`: rejected, because the value leaves the path segment empty. Type the `?` or `#`
  in the URL instead: `{{host}}/users/?q={{blank}}` is sent.
- **Unresolved variables** (a cycle, an invalid expression, an over-deep chain, or raw variables
  from a direct `HTTPClient` caller): a deliberate slash may be rejected as blank.
- **Statements**: a URL template with `{% … %}` whose path ends with `/` is rejected.
- **No host**, or a template service that is not a `TemplateService`: a trailing slash is
  rejected without a second render.

### Encode variables in path segments

The guard checks the rendered path, not what a value was meant to be. Use `urlencode` for every
variable that fills one path segment in a template you write. For `/p/{{id}}/members`:

| Value of `id` | Path sent with `{{id}}` | Path sent with `{{ urlencode(id) }}` |
| --- | --- | --- |
| `42#` | `/p/42` | `/p/42%23/members` |
| `42/#` | `/p/42/` | `/p/42%2F%23/members` |

Without `urlencode`, the `#` turns the rest of the path into a fragment, so another endpoint is
called. Some bundled requests still insert plain path variables
([PYPOST-1777](https://pypost.atlassian.net/browse/PYPOST-1777)). Do not encode a variable that
holds a whole address, such as `{{host}}`.

## API / Usage

### `_assert_no_dot_path_segments(url, *, trailing_slash_is_deliberate=False) -> None`

Private helper used by `HTTPClient`. Not part of the public package API; documented for
maintainers and offline tests that exercise `_prepare_request_kwargs`. Name retained from
PYPOST-1346; behaviour now also covers blank segments (PYPOST-1332) and explicitly allows
an empty path component (PYPOST-1534).

- **url**: Fully rendered request URL (scheme/host/path already substituted).
- **trailing_slash_is_deliberate**: `True` accepts an empty last segment. It never accepts `//`,
  `.` or `..`. The default rejects every trailing slash.
- **Returns**: `None` when the path is empty or every inspected path segment is allowed.
- **Raises**: `ExecutionError` with `category=ErrorCategory.TEMPLATE`,
  `message="Rejected request URL path segment."`, and `detail` either
  `Blank path segment is not allowed.` or naming the offending `.` / `..` segment.

### Call sites

| Surface | Behaviour on reject |
| --- | --- |
| `HTTPClient.send_request` / `_prepare_request_kwargs` | Raises; `session.request` never called |
| `RequestService.execute` | Catches as `ExecutionResult.execution_error`; may emit `request_execution_failed` and `track_request_error(TEMPLATE)` |
| Inbound MCP (`MCPServerImpl`) | Structured tool error: `error: true`, `error_category=template`, actionable `error_message` / detail |

### What is rejected vs allowed

| Input (rendered path segment) | Result |
| --- | --- |
| `.` | Rejected |
| `..` | Rejected |
| Empty segment before the end (`/a//b`, `/a//`) | Rejected |
| Last segment left empty by a blank variable (`/projects/{{blank}}`) | Rejected |
| Deliberate trailing slash (`/projects/`, `/projects/{{id}}/`, server root `/`) | Allowed (PYPOST-1559) |
| Empty path (no path component, e.g. `http://example.test`) | Allowed (PYPOST-1534; no segments) |
| Synthetic leading empty from absolute `/…` | Ignored (not a missing variable) |
| `ci.yml`, `foo.bar`, `.github` | Allowed (not whole-segment `.` / `..`) |
| `../x` after `urlencode` → `..%2Fx` | Allowed (segment is `..%2Fx`, not `..`) |
| `%2e` / `%2E` as a segment, also before a trailing slash | Allowed for now; see [PYPOST-1776](https://pypost.atlassian.net/browse/PYPOST-1776) |

## Configuration

No configuration knobs or environment variables. The guard always runs for every prepared
HTTP request URL (always-on fail-closed; not opt-in).

Logging URL safety reuses the existing template-error helper:

- Origin-only URL via `HTTPClient._template_error_log_url` (scheme, hostname, valid explicit
  port; no userinfo / path / query / fragment).
- Malformed URLs become `[invalid-url]`; length capped at 512 characters.

## Observability

| Signal | Details |
| --- | --- |
| ERROR log (dots) | `dot_path_segment_rejected method=<METHOD> url=<origin-only> execution_id=<id>` on logger `pypost.core.http_client` |
| ERROR log (blank) | `blank_path_segment_rejected method=<METHOD> url=<origin-only> execution_id=<id>` on the same logger |
| Trace render | No log event or metric of its own; traces hold variable values and must never be logged |
| Metrics | No new series; RequestService path reuses `track_request_error(TEMPLATE)` |
| CI allowlist | Both prefixes registered under `pypost.core.http_client` in `tests/expected_log_allowlist.yaml` |

See [Logging Event Naming](logging.md) and [Test Log Guardrails](test_log_guardrails.md).

## Testing

Offline coverage (no network, no credentials):

- `tests/test_http_client.py` — `TestHTTPClientDotPathSegmentRejection`,
  `TestHTTPClientBlankPathSegmentRejection` (core prepare / send paths, log assertions,
  empty-path allow control).
- `tests/test_pypost_1559_trailing_slash.py` — trailing slash decision through
  `HTTPClient.send_request`, including unproven cases and the unchanged log line.
- `tests/test_pypost_1559_delivery_paths.py` — the same rules through the real GUI signal,
  script update, environment snapshot and MCP server.
- `tests/test_blank_trace.py` — unit tests of the trace, `TracedStr` and the guard flag.
- `tests/test_github_mcp_collection.py` — representative owner / repo / workflow dot rejects;
  blank owner/repo rejects; `ci.yml` allow control.
- `tests/test_gitlab_mcp_collection.py` — representative project / file / branch / sha-style
  dot rejects; blank `gitlab_project` rejects; legitimate file-path allow control.

```bash
make test PYTEST_ARGS='tests/test_http_client.py::TestHTTPClientDotPathSegmentRejection \
  tests/test_http_client.py::TestHTTPClientBlankPathSegmentRejection \
  tests/test_github_mcp_collection.py -k "dot_path or blank_path or dotted_workflow" \
  tests/test_gitlab_mcp_collection.py -k "dot_path or blank_path or legitimate_file_path"'
```

## Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| MCP / send fails with "Rejected request URL path segment" and `.` / `..` detail | A path placeholder rendered to `.` or `..` | Pass a real segment value (owner, repo, file path, …) |
| MCP / send fails with "Blank path segment is not allowed" | A path variable is empty, undefined or blank through another variable, or the URL has a double slash | Set a non-empty default, pass the path argument, or remove the extra `/` |
| Same error, but the last path variable is not blank | Its value starts with `?` or `#` | Type the `?` or `#` in the URL, or use `urlencode` if it belongs to the segment |
| Same error for a trailing slash that you typed | A variable is unresolved, or the URL contains `{% … %}` | Look for a WARNING `environment_variable_*` or `template_render_fallback_to_original`, and correct the variable; replace the statement with a variable |
| Same error, and the log shows `url='[invalid-url]'` | The host is blank and the path ends with `/`, as in `{{blank}}/users/` | Set the variable that holds the host |
| Expected reject but request went out | Guard only sees **whole** segments after render | Confirm the URL path (not query) and encoding |
| `%2e%2e` segment not rejected | The guard compares literal `.` / `..` only; `requests` then decodes `%2e`, so `..` can reach the server | Use `urlencode` (sends `%252e%252e`); tracked as [PYPOST-1776](https://pypost.atlassian.net/browse/PYPOST-1776) |

## Related documentation

- [Request Execution](request_execution.md) — pipeline placement
- [GitHub MCP Example Collection](github_mcp_collection.md) — collection notes and offline proof
- [GitLab MCP Example Collection](gitlab_mcp_collection.md) — collection notes and offline proof
- [Template Expression Functions](template_expression_functions.md) — `urlencode` / `to_int`
- [Logging Event Naming](logging.md) — `dot_path_segment_rejected`, `blank_path_segment_rejected`
- [TemplateService](template_service.md) — trace render and its cache
- [Environment variable propagation](variable_propagation.md) — value types of resolved variables
- Task artifacts: `ai-tasks/PYPOST-1346/`, `ai-tasks/PYPOST-1332/`, `ai-tasks/PYPOST-1559/`
