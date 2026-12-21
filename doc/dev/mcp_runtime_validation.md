# MCP Runtime Validation and Observability

## Overview

PyPost validates arguments for inbound MCP request tools at runtime. The published
tool schema remains strict for discovery, while the application boundary produces
safe, parameter-specific diagnostics for invalid calls.

This guide covers the implementation delivered by PYPOST-1100. General server
transport and lifecycle details remain in [MCP Integration](mcp_integration.md).

The proxy lifecycle refactor delivered by PYPOST-1102 routes tool, prompt, and
resource forwarding through one `_dispatch_proxy_operation` boundary. The public
methods retain their existing signatures and result shapes; the shared boundary
owns header resolution, upstream cleanup, timeout/network mapping, timing,
metrics, activity entries, and safe completion logs. It does not add connection
pooling, so per-request upstream initialization remains the PYPOST-1101 scope.

PYPOST-1105 adds process-based wire coverage for this proxy. The slow tests start
one upstream and one proxy Uvicorn process on loopback, then connect a real MCP
client to the proxy. Run the original cases, transport matrix, protocol probes,
authorization checks and load tests together.

```sh
make test-mcp-proxy-wire
```

The Streamable HTTP case checks a large payload, and the SSE case selects the
legacy `/sse/` upstream transport. Both tests use bounded startup and teardown;
the default `make test` suite intentionally excludes them.

<a id="reverse-proxy-audit-plan"></a>

## Reverse proxy audit results

The [PYPOST-1670 story map](../../ai-tasks/PYPOST-1676/30-development.md)
divides the audit into transport and CI coverage, protocol and session behavior,
authorization and fault recovery, and load and isolation. The
[combined JUnit report](../../ai-tasks/PYPOST-1765/mcp-proxy-wire.xml)
records 23 passes and three strict expected failures in 39.09 seconds.
The three failures cover resource reads, cancellation cleanup and interrupted
responses. JUnit represents them as skips. The tables below distinguish
observed failures from unsupported workflows and untested scenarios.
Earlier snapshots cover subsets of this run.

### Transport results

The [PYPOST-1762 JUnit report](../../ai-tasks/PYPOST-1762/mcp-proxy-wire.xml)
records ten passes in 12.64 seconds on Linux with Python 3.13.5. Both original
tests passed. The eight additional cases below use the production thread and
process runners. Each checks initialization, advertised tool support, tool
discovery and a successful call returning the exact synthetic payload over
100 KB. These results cover a single tool on loopback.

| Client ingress | Upstream | Thread | Process |
| --- | --- | --- | --- |
| Streamable HTTP | Streamable HTTP | PASS | PASS |
| Streamable HTTP | SSE | PASS | PASS |
| SSE | Streamable HTTP | PASS | PASS |
| SSE | SSE | PASS | PASS |

JUnit names list **upstream first**, followed by ingress and mode. For example,
`test_proxy_wire_matrix[sse-streamable_http-process]` corresponds to the
second row's process cell. For readiness timeouts, check loopback binding and
worker startup before investigating protocol errors.

### Protocol and session results

The [PYPOST-1763 probes](../../tests/test_mcp_proxy_protocol.py) compare a direct
SDK connection with a thread proxy using Streamable HTTP on both legs.
Each scenario uses one downstream session and a local provider with synthetic
records. No credentials or external services are required.

| Scenario | Proxy result | Direct comparison and evidence |
| --- | --- | --- |
| Initialization and discovery | PASS | Both advertise tools, prompts and resources. |
| Tool listing and calls | PASS | Schema, arguments, text, structured values and `isError` match. |
| Prompt list and get | PASS | Both return the greeting with the supplied name. |
| Resource list | PASS | Both list `audit://records/1`. |
| Resource read | FAIL | Direct returns `sample` as `text/plain`. The proxy raises a tuple conversion error. |
| Subscription error | PASS | Neither advertises subscriptions. Both return JSON-RPC `-32601`. |
| Session state | UNSUPPORTED | Direct call counts advance from 1 to 3. Proxied counts stay at 1. |
| Tool pagination | UNSUPPORTED | The proxy drops `nextCursor` and repeats page one for a supplied cursor. |
| Resource templates | UNSUPPORTED | Direct lists a template. The proxy returns `-32601`. |
| Log notification | UNSUPPORTED | Only the direct client receives the provider's INFO message. |
| Cancellation propagation | UNSUPPORTED | Both clients receive cancellation. Only direct work stops early. |
| Cleanup after cancellation | FAIL | The proxy closes one of two provider sessions within three seconds. |
| SSE, process-mode protocol parity and binary reads | NOT TESTED | Outside these six probes. |

During the operations scenario the provider opened and closed eight sessions
through the proxy and one directly. [PYPOST-1101](https://pypost.atlassian.net/browse/PYPOST-1101)
tracks session reuse. A passing characterization checks the observed limitations.

The [JUnit snapshot](../../ai-tasks/PYPOST-1763/mcp-proxy-wire.xml) records 14
passes and two strict expected failures, shown as `pytest.xfail` skips. To
reproduce the defects as failures, run the following command.

```sh
make test WORKERS=1 PYTEST_ARGS="tests/test_mcp_proxy_protocol.py -m slow --runxfail"
```

Compare `read-proxy` with `read-direct` for
[PYPOST-1766](https://pypost.atlassian.net/browse/PYPOST-1766). The proxy reports
`'tuple' object has no attribute 'content'`. Compare `cancel-proxy` with
`cancel-direct` for [PYPOST-1767](https://pypost.atlassian.net/browse/PYPOST-1767).
The provider finishes its two-second operation after cancellation. Check the
provider session counts after client exit. If a direct control fails, investigate
the fixture or SDK before attributing the result to the proxy.

### Authorization and fault recovery

The [PYPOST-1764 probes](../../tests/integration/test_mcp_proxy_authorization.py)
use a thread proxy and Streamable HTTP on both legs. The fixture supplies
synthetic values for `env('PYPOST_1764_TEST_TOKEN')` and the hidden variable
`PRIVATE`. No local credentials are needed. The
[JUnit snapshot](../../ai-tasks/PYPOST-1764/mcp-proxy-wire.xml) records six
passes and one strict expected failure for these seven cases.

| Scenario | Result | Observation |
| --- | --- | --- |
| Live rotation | PASS | The provider received the new bearer token and private header without restart. |
| Missing variable | PASS | Removing either value blocked upstream traffic. Restoring both allowed discovery. |
| HTTP 401, 403 and 503 | PASS | Logs identified each status. Discovery recovered on the same session. |
| Delayed response | PASS | A two-second delay triggered the one-second timeout. The next request succeeded. |
| Interrupted response | FAIL | A truncated JSON response left the client waiting at the six-second deadline. |
| TLS to plaintext listener | PASS | The proxy reported a network error before any HTTP request reached the provider. |
| Certificate validation and metric export | NOT TESTED | The fixture uses no certificates and observes metric calls before export. |

No synthetic credential appeared in captured logs, activity records, metric
arguments or observed client errors. The provider deliberately echoed the
authorization header in a successful tool result. The client received it.
Only forward credentials to a provider trusted to handle them and control
what its tools return.

To reproduce [PYPOST-1768](https://pypost.atlassian.net/browse/PYPOST-1768)
with expected-failure handling disabled, run the disconnect case.

```sh
make test WORKERS=1 PYTEST_ARGS="tests/integration/test_mcp_proxy_authorization.py -m slow -k disconnect --runxfail"
```

Look for `RemoteProtocolError` when the provider closes the connection during
initialization. The test stops waiting after six seconds and confirms that
the same client can list tools again before reporting `InterruptedResponseTimeout`.

### Load, isolation and restart

The [PYPOST-1765 workload](../../tests/integration/test_mcp_proxy_load.py)
uses Streamable HTTP on loopback with synthetic credentials. The
[raw measurements](../../ai-tasks/PYPOST-1765/mcp-proxy-load.json) came
from Linux 6.8 on aarch64 with six visible CPUs, Python 3.13.5 and MCP 1.30.0.

| Route | Calls | Peak active handlers | p50 ms | p95 ms | Calls/s | Provider handshakes during calls |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct | 100 | 13 | 250.2 | 268.7 | 367.5 | 0 |
| Thread proxy | 100 | 4 | 1954.8 | 2238.4 | 44.4 | 100 |

Each route initialized one client session and discovered the tool before
timing. Setup opened one provider session per route. The driver released
100 waiting tasks together. Each handler waited 20 ms and returned the
synthetic identity and request marker. Latency spans call dispatch through
result validation. The table uses the median and nearest-rank p95.
Throughput divides completed calls by elapsed time from release to completion.

Peak counts measure overlapping handlers at the provider. Scheduling and
connection setup can spread arrivals across the burst. A single burst
per route cannot establish a capacity ceiling or isolate handshake costs.
Repeat `make test-mcp-proxy-wire` on an idle host before comparing timings.
The test imposes no performance threshold.

| Scenario | Result | Evidence |
| --- | --- | --- |
| Matched bursts | PASS | Every call returned its expected identity and marker. |
| Provider cleanup | PASS | The direct session and all 101 proxied sessions closed. |
| Thread and process isolation | PASS | Two proxies per mode returned only their own identities and results. |
| Shutdown and restart | PASS | Listeners stopped and both ports accepted fresh workers with new credentials. |
| Sustained load, SSE and process throughput | NOT TESTED | The timing sample covers one HTTP thread proxy. |

For an isolation failure, compare the returned identity with the expected
port and restart generation. For a restart failure, check the old runner's
state and verify that another process did not claim the released port.

### Opt-in CI job

To run on demand, use a GitHub Actions workflow with `workflow_dispatch` and
an Ubuntu job with `timeout-minutes: 15`. Reuse the checkout, Qt/EGL runtime
and Python setup steps from the
[`agent-e2e` job](../../.github/workflows/test.yml), selecting Python 3.13.
Append these job steps. Transport and load cases have a 120-second limit.
Protocol and authorization cases have a 60-second limit.

```yaml
- run: make install
- run: make test-mcp-proxy-wire
- name: Retain wire results
  if: always()
  uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02
  with:
    name: mcp-proxy-wire
    path: |
      artifacts/mcp-proxy-wire.xml
      artifacts/mcp-proxy-load.json
    retention-days: 14
    if-no-files-found: error
```

## Architecture

The call flow has one application-owned validation boundary:

1. `MCPServerImpl` looks up the request or WebSocket-backed tool.
2. It resolves complete parameter declarations and the agent-visible declarations.
3. It checks required names and supplied values before dispatch.
4. HTTP request execution checks effective values again after defaults are applied.
5. The MCP SDK converts the safe application exception to an `isError` result.

`Server.call_tool(validate_input=False)` is intentional. It lets the application
adapter replace generic SDK schema errors, which can expose raw values or omit the
affected parameter name. `list_tools` still publishes the strict JSON Schema.

The main components are:

- `pypost/core/mcp_tool_contract.py` owns the runtime predicates and safe exception.
- `pypost/core/mcp_server_impl.py` owns resolution, validation, and dispatch.
- `pypost/core/websocket_mcp_tools.py` supplies WebSocket parameter declarations.
- `pypost/core/mcp_observability.py` records safe validation outcomes.
- `metrics_registry.py` and `metrics_otel.py` expose the monitoring surfaces.

## Validation Contract

Runtime values are accepted exactly when they match their declared type. Values are
never coerced, and `None` remains the existing default-application signal.

The supported declarations are:

| Declared type | Accepted runtime values |
| --- | --- |
| `string` | `str`, excluding `bool` because `bool` is not a string |
| `integer` | `int`, excluding `bool` |
| `number` | `int` or `float`, excluding `bool` |
| `boolean` | `bool` |
| `object` | `dict` |
| `array` | `list` |
| `integer_or_string` | `int` or a signed decimal string such as `-7` or `+007` |

For `integer_or_string`, decimal, exponent, and arbitrary strings are rejected.
Accepted values are passed onward unchanged. For example, `+007` remains the
string `+007`; it is not converted to the integer `7`.

Missing required names retain the existing application-level required-argument
behavior. Hidden environment-backed parameters are excluded from the visible
required set, but declared values are still checked against the complete set.

Legacy persisted defaults continue through the model's compatibility validation.
When an optional default is applied at execution time, the effective non-null value
is checked by the strict runtime predicate. An invalid legacy default therefore
fails safely instead of being silently coerced.

## Transport Behavior

Streamable HTTP and legacy SSE both reach the same registered `call_tool` handler.
An invalid call returns an MCP `CallToolResult` with `isError: true`. Its text names
the parameter and expected type without including the rejected raw value.

WebSocket-backed tools use the same preflight validation before
`execute_websocket_probe`. An invalid value never starts the probe. The optional
`stop_when` probe parameter is declared as a string and follows the same runtime
validation rules.

Upstream HTTP response status codes are not treated as argument-validation errors.
The existing structured response result continues to report those upstream results;
only application validation failures use the `validation_error` outcome.

## Safe Observability

Validation failures produce low-cardinality operational signals:

- The `mcp_argument_validation_failed` log records stage, transport, tool, parameter,
  and declared type. It never records supplied values, defaults, or payloads.
- The activity entry uses `outcome=validation_error` and records safe context only.
- Response and duration metrics use the `validation_error` outcome.
- `mcp_argument_validation_failures_total` is labeled by `stage`, `transport`, and
  `declared_type`.

The failure stages are `preflight` and `execution_boundary`. Prometheus, OpenTelemetry,
the null tracker, and Qt metric delegation expose the same counter contract.
The activity log remains bounded by its existing implementation.

Default application logs only the method, parameter, `default_applied=true`, and
declared type. Do not add raw values or large structures to validation logs.

## API and Usage

Declare a parameter on an exposed request or WebSocket tool with `McpToolParam`:

```python
McpToolParam(
    type="integer_or_string",
    description="The upstream identifier",
    required=True,
)
```

When adding a type, update the authoritative contract whitelist, runtime predicate,
published schema mapping, and contract tests together. Keep accepted values unchanged
through the request template and probe layers.

Run the focused validation tests through the repository Make target:

```sh
make test PYTEST_ARGS="tests/test_mcp_tool_contract.py \
tests/test_mcp_server_impl.py tests/test_mcp_server_integration.py \
tests/test_websocket_mcp_probe_repro.py tests/test_mcp_validation_observability.py"
```

## Configuration

PYPOST-1100 adds no settings or environment variables. Existing MCP bind and trust
choices remain documented in [MCP Trust Model](mcp_trust_model.md). Keep inbound MCP
on loopback unless an authenticated network boundary is provided.

## Troubleshooting

### The client shows generic SDK validation text

Confirm the registered handler uses `validate_input=False` and that the application
validator is reached. The published schema should remain strict; disabling the SDK
pre-handler check is limited to the registered application handler.

### The raw invalid value appears in a diagnostic

Treat this as a security defect. Check the `McpArgumentValidationError` message and
the validation logger first. Log parameter names and declared types only; never log
the argument mapping, default representation, or an exception containing the value.

### A WebSocket probe starts for a bad argument

Check that the tool uses `resolve_websocket_mcp_call_specs` before dispatch and that
`stop_when` is present in the complete runtime specification map. The probe must be
called only after required-name and value validation succeeds.

### An accepted value changes type or formatting

Inspect the request-template or probe boundary for implicit conversion. Runtime
validation is non-coercing; signed identifier strings such as `+007` must remain
strings all the way to the consumer.

### Validation metrics are missing

Check the tracker injection path and the metric surface being scraped. The counter
name is `mcp_argument_validation_failures_total`; use only its bounded stage,
transport, and declared-type labels.

## Related Artifacts

- [Requirements](../../ai-tasks/PYPOST-1100/10-requirements.md)
- [Architecture](../../ai-tasks/PYPOST-1100/20-architecture.md)
- [Cleanup report](../../ai-tasks/PYPOST-1100/40-code-cleanup.md)
- [Observability report](../../ai-tasks/PYPOST-1100/50-observability.md)
- [Technical debt](../../ai-tasks/PYPOST-1100/60-tech-debt.md)
