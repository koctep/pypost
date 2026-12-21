# PYPOST-1765 — Proxy workload and lifecycle design

## Research

PYPOST-1762 supplies contexts for real workers and client sessions.
PYPOST-1763 demonstrated fresh upstream sessions per operation. Count them
at the provider to distinguish setup cost from call latency.
[Python’s performance counter](https://docs.python.org/3/library/time.html#time.perf_counter)
measures elapsed time including waits.

## Implementation Plan

1. Add a slow integration module under `tests/integration/` to
   `make test-mcp-proxy-wire`. Run matched local direct and proxy workloads.
2. Check two concurrent workers with distinct identities and synthetic
   credentials. Stop and restart on the same ports. Check cleanup on exit.
3. Save machine-readable measurements and JUnit results. Publish the
   environment, limits and compatibility summary with links to earlier evidence.

**Failing repro** — N/A — no behavioral change. This task measures existing
behavior. Confirmed defects require separate reproductions and tickets.

## Architecture

```text
SDK client → direct or live_proxy → loopback tool provider
  timings                              session and active call counts
        └──────────────────────→ measurement report
```

- The provider returns a unique request marker and synthetic instance identity.
  Its session lifecycle counts opens and closes. Track peak active handlers
  during a fixed, short asynchronous delay to measure actual overlap.
- The driver uses `wire_session` with Streamable HTTP, discovers tools, then
  releases 100 calls together through one initialized session. Repeat with
  the same workload behind a thread proxy. Validate every result. Record
  call p50/p95, completed calls per elapsed second, provider peak and
  handshakes. Separate setup counts from timed calls.
- Lifecycle checks use `live_proxy` with distinct configurations. Verify
  routing, credential separation and fresh state after restart. Context
  managers and deadlines bound teardown even on failure. Check released
  ports and balanced provider sessions.

## Q&A

**Does scheduling 100 calls prove 100 active provider handlers?**

No. Report measured peak separately and describe any observed capacity limits.
