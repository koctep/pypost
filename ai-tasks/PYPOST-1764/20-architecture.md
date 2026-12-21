# PYPOST-1764 — Authorization and recovery probes

## Research

The thread runner supports live variable updates. Its manager exposes activity
entries and accepts a metrics tracker. [HTTPX exceptions](https://www.python-httpx.org/exceptions/)
distinguish connection, timeout, protocol and HTTP status failures. Use local
controls to identify which condition the provider generated before comparing
the client response.

## Implementation Plan

1. Reuse the PYPOST-1762 wire helpers with a controlled loopback provider.
2. Check configured headers before and after rotation, missing variables and
   the distinction between trusted response content and diagnostic disclosure.
3. Exercise 401, 403, 5xx, delayed and interrupted responses, recovery and local
   connection failures. Bound requests and worker shutdown. Include the module
   in `make test-mcp-proxy-wire` and retain JUnit evidence.

**Failing repro** — N/A — no behavioral change. These tests characterize the
existing proxy. Confirmed defects receive separate reproductions and tickets.

## Architecture

```text
SDK client → thread proxy → controlled Streamable HTTP provider
                 ↓                        ↓
      logs, activity, metrics     request and response observations
```

- Context managers own the SDK session, production runner and provider. Use
  only loopback endpoints and synthetic values. Close clients before servers.
- A provider wrapper records headers and selects a fault or a healthy MCP
  response. Restore healthy behavior for a follow-up call on the same proxy.
  Exercise TLS negotiation against a local non-TLS endpoint where reproducible.
- Use `ServerStartSpec` and `update_variables` for hidden values. Isolate
  `env()` changes with test-scoped environment overrides.
- Inject a recording metrics tracker into `MCPServerManager`. Inspect its
  calls, activity entries, captured logs and SDK errors for synthetic canaries.
  Record explicitly when the provider intentionally echoes a value.

## Q&A

**Why use thread mode?**

It permits direct observation of activity and metrics while retaining real
connections. Spawned SSE header resolution belongs to PYPOST-1577.
