# PYPOST-1559: Observability Implementation

**Decision**: no new log event or metric, and no code change. Existing signals show both outcomes.
The only silent code path is not reachable with the functions PyPost ships while variables are fully
resolved. An unresolved variable can reach it. The trailing slash is then refused, not accepted.

## Logging Implementation

### Added Logs

None at any level.

### Existing signals

Checked by a real capture, not only by reading: a temporary probe outside the repository ran the
service layer, the MCP server and the GUI presenters with the application's Prometheus registry.
Only the HTTP session was a double. The service layer was captured at DEBUG, the MCP and GUI paths
at INFO.

| Signal | Source | Sent `/users/` | Refused |
| --- | --- | --- | --- |
| `request_send_initiated` INFO (GUI) | `tabs_presenter.py:845` | Yes | Yes |
| `blank_path_segment_rejected` or `dot_path_segment_rejected` ERROR | `http_client.py:168` | No | Yes |
| `retry_exhausted` WARNING | `request_service.py:348` | No | Yes |
| `request_execution_failed` ERROR | `request_service.py:400` | No | Yes |
| `request_complete` DEBUG | `http_client.py:402` | Yes | No |
| `request_finished` INFO (GUI) | `tabs_presenter_worker.py:112` | Real status | `status_code=0` |
| `request_errors_total{category="template"}` | `request_service.py:408` | No | +1 |
| `request_retry_exhaustions_total` | `request_service.py:359` | No | +1 |
| `mcp_responses_sent_total` (MCP) | `mcp_observability.py:54` | `success` | `error` |

The request and response counters differ by path. Values are for one attempt, without retries:

| Counter | Path | Sent `/users/` | Refused |
| --- | --- | --- | --- |
| `requests_sent_total` | Service, MCP | +1 | +1 |
| `requests_sent_total` | GUI | +2 | +2 |
| `responses_received_total` | Service, MCP | +1, real status | No |
| `responses_received_total` | GUI | +2, real status | +1, `status_code="0"` |

The service layer counts at `http_client.py:268` and `http_client.py:400`. The GUI counts again at
`tabs_presenter.py:852` and `tabs_presenter_worker.py:120`. This double count is a known defect that
existed before this task: [PYPOST-1665](https://pypost.atlassian.net/browse/PYPOST-1665), finding
`F-P1-009` in `doc/dev/observability_audit.md`.

The rejection event, `request_send_initiated`, `request_finished` and `request_complete` carry the
execution id. In the GUI capture the same id appeared in all events that have the field.

### Events by kind of refusal

| Kind | Rejection event | Extra evidence |
| --- | --- | --- |
| Empty, undefined or nested blank variable | `blank_path_segment_rejected` | URL template in `request_execution_failed` |
| Double slash | `blank_path_segment_rejected` | URL template |
| `.` or `..` segment | `dot_path_segment_rejected` | URL template |
| Statement (`{% if %}`), or value starting with `#` or `?` | `blank_path_segment_rejected` | URL template |
| Unknown function | `blank_path_segment_rejected` | `template_expression_validation_failed`, `template_render_fallback_to_original` |
| Variable cycle | `blank_path_segment_rejected` | `environment_variable_cycle_detected` WARNING |
| Blank host | `blank_path_segment_rejected` with `url='[invalid-url]'` | URL template |

### Candidate blind spot: swallowed trace errors

`BlankTraceMixin._render_trace` catches every exception and returns an unknown trace. The request
is then refused as a blank segment. A forced failure confirmed that nothing in the output tells it
apart from a real blank variable, so an operator could be misled if this happened.

It does not happen while variables are fully resolved, that is, no value still contains `{{`:

- The trace render uses the same template, variables and functions as the normal render, which has
  already succeeded. The hook only adds `str(value)`, which Jinja also performs.
- The probe tried 14,784 combinations of all eight template functions, variables of many types
  and malformed templates. The trace render never failed after a successful normal render. That
  probe did not cover unresolved values.
- It failed 128 times after a failed normal render (unclosed `{#`). That case already logs
  `template_render_fallback_to_original` with the exception type. None of those paths ends with
  `/`, so the client never asks for a trace.

#### Residual risk: unresolved variables

A value can still contain `{{` when the URL is rendered: after a variable cycle, an invalid
expression or a chain beyond the resolver limit, or when a direct `HTTPClient` caller passes raw
variables. Then:

- A deliberate trailing slash may be refused as blank, although no variable is blank.
- This fails closed: the slash is accepted only when the trace proves that it was written.
- Where PyPost gives up on a cycle, an invalid expression or a long chain, it logs a WARNING.

The operator's remedy is to correct or shorten the variable definitions. A direct caller must
resolve the variables first.

A DEBUG event with the exception type was considered and rejected:

- PyPost already logs a WARNING where it gives up on a variable.
- DoD 7 fixes the log events of refusals, and the accepted architecture states that the trace
  render emits none.
- It would miss differences that raise no exception, for example from a function that returns a
  different value on each call.

**Revisit** when a template function that is random, time-based or stateful is added. Such a
function needs a design change for the trace, not only a log line.

### Log Structure

- Structured logs: yes, existing `event key=value` lines
- Includes context: yes, method, origin or URL template, category, execution id where present
- Log levels: DEBUG, INFO, WARNING and ERROR, all existing

## Metrics Implementation (if applicable)

None added. A counter of refusals by reason would change the metric calls of refused requests, which
DoD 7 forbids. `request_errors_total{category="template"}` already counts them, together with other
template errors.

## Monitoring Integration

- [x] Prometheus metrics: existing counters, unchanged
- [ ] Grafana dashboards: not applicable, none in this task
- [ ] Alerting rules: not applicable, no new signal
- [ ] Log aggregation: not applicable, log format unchanged

## Validation Results

- [x] Logs are correctly formatted
- [x] Metrics are collected correctly
- [x] Logging works in error scenarios: every kind of refusal above was captured
- [x] Large data structures are not logged
- [x] Metrics are available for monitoring
- [x] Privacy (NFR2): the capture contains no trace marker and no value of the test secret, also when
  the forced exception text contained that secret
- [x] Unchanged refusals (DoD 7): `test_refusal_keeps_error_and_safe_log` pins error, events and
  metric calls

| Command | Result |
| --- | --- |
| `make test` with the temporary probe | Exit 0 |
| `make test` with the second probe (metrics by path, raw and over-deep variables) | Exit 0 |
| `make lint` | Exit 0; 396 accepted legacy test findings; Markdown and link checks OK |
| `make verify-ai-tasks` | Exit 0; artifacts baseline OK |

No code changed, so type, complexity, baseline and targeted test runs were not repeated.

## Notes

These limits existed before this task and stay unchanged because of DoD 7:

- `blank_path_segment_rejected` covers several causes. Read the URL template in the
  `request_execution_failed` line that follows it. Step 8 can add this hint to the developer docs.
- `request_execution_failed` and `retry_exhausted` have no `execution_id`. Under concurrent requests
  they can be matched to the rejection event only by order.
- `requests_sent_total` also counts refused requests, because it is increased before the check.
- In the GUI, `requests_sent_total` and `responses_received_total` are counted twice, and a refusal
  adds a response with `status_code="0"`. PYPOST-1665 tracks this. Until it is fixed, do not compare
  GUI and MCP values directly.
- A request sent through MCP has no `pypost.core.http_client` line at INFO; `request_complete` is
  DEBUG.
