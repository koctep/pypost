# PYPOST-1763 — Protocol audit design

## Research

`MCPProxyServerImpl` registers six operations. The list handlers extract
items, so test whether a client can discover a second page using the
[MCP cursor contract](https://modelcontextprotocol.io/specification/2025-11-25/server/utilities/pagination).
Each forwarded operation opens an upstream session.
[PYPOST-1101](https://pypost.atlassian.net/browse/PYPOST-1101) tracks session reuse.

## Implementation Plan

1. Serve synthetic tools, prompts and resources locally. Establish direct
   controls for success, errors, pagination and session-dependent results.
2. Repeat through the proxy. Compare initialization capabilities, schemas,
   arguments, text, structured data, tool errors and JSON-RPC responses.
   Inspect provider session lifetimes, templates, notifications and cancellation.
3. Include the slow module in `make test-mcp-proxy-wire`. Retain JUnit evidence
   and report support by scenario with limitations and linked defect repros.

**Failing repro** — N/A — no behavioral change. This characterization adds
tests and documentation only. Production fixes require separate decisions.

## Architecture

```text
SDK client ── direct control ────────────────┐
           └─ production thread proxy ──────┴─ loopback MCP provider
                                                 └─ observed session events
```

- A local provider fixture serves Streamable HTTP. Record initialization
  and teardown plus session-specific call counts to distinguish reuse from
  fresh connections. Keep observations isolated per test.
- Reuse PYPOST-1762's `live_proxy` and SDK client pattern. Use one client
  session per path for sequential calls. Capture initialization results and
  notifications. Bound cancellation probes with an explicit request-start
  signal and a deadline.
- Use context managers for cleanup on failure. Bound readiness, requests,
  teardown and test duration. Check direct behavior before interpreting
  missing proxied features. Mark any unobserved behavior NOT TESTED.

## Q&A

**Why use one transport and runner here?**

PYPOST-1762 covers transport combinations. Holding the route fixed isolates
operation semantics and limits conclusions to the observed path.
