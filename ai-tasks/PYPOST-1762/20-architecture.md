# PYPOST-1762 — Real proxy transport matrix

## Research

Both PYPOST-1105 wire tests passed in the baseline run. They launch a proxy
application directly and use Streamable HTTP clients. The application exposes
both `/mcp` and `/sse/`. The production runners in
`pypost/core/mcp_server_runner.py` share a start specification and stop interface.
`tests/test_mcp_process_proxy_repro.py` demonstrates supervisor ownership.
[Pytest output options](https://docs.pytest.org/en/stable/how-to/output.html)
support exporting individual results as JUnit XML.

## Implementation Plan

1. Preserve the two existing tests. Reuse the local upstream and deterministic
   tool payload. Ensure cleanup covers startup failures.
2. Parameterize slow tests by runner, ingress and upstream transport.
   Check initialization, discovery, successful call and exact payload over 100 KB.
3. Add a Make target for the original cases and matrix with JUnit XML.
   Document an opt-in CI run, artifact retention and observed outcomes per case.

**Failing repro** — N/A — no behavioral change. This task measures existing
runtime behavior through additional tests. Any confirmed product defect requires
a separate linked reproduction and follow-up.

## Architecture

```text
Make → pytest → SDK client → PyPost runner's proxy → local tool provider
            ↘ JUnit XML    HTTP or SSE             HTTP or SSE
```

- A reusable context manager owns a loopback proxy endpoint. Accept the runner
  mode and upstream configuration. Pass a proxy configuration in
  `ServerStartSpec` to `ThreadServerRunner` with its manager or
  `ProcessServerRunner` with its supervisor. Wait for readiness before yielding.
  Stop the runner and release the supervisor on every exit.
- A session helper selects the SDK transport by ingress and yields an initialized
  client. The upstream fixture serves both routes. Independent endpoint and session
  lifetimes allow later tests to vary requests, credentials and client counts.
- Bound startup, calls and teardown with timeouts. Close clients before workers
  and workers before upstream shutdown. Named test parameters identify a failing
  combination in CI without exposing payloads.

## Q&A

**Why retain both original tests?**

They exercise the application directly and help distinguish application failures
from runner lifecycle failures.
