# PYPOST-1762 — Wire test diagnostics

## Evidence

`make test-mcp-proxy-wire` writes `artifacts/mcp-proxy-wire.xml`. Matrix case
names identify the upstream transport, ingress transport and runner in that
order. For example, `test_proxy_wire_matrix[sse-streamable_http-thread]`
uses an SSE upstream and a Streamable HTTP client on a threaded proxy.
Use the failure traceback to distinguish readiness, initialization, tool
discovery, payload and shutdown failures.

## Validation

The [retained JUnit report](mcp-proxy-wire.xml) records ten cases, zero
failures, errors or skips, and 12.64 seconds total. Case times include setup
and teardown. PYPOST-1765 measures request latency separately. This test-only
change adds no application logging or metrics. The passing report omits the
synthetic tool payload.
