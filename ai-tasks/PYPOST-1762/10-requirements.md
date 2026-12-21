# PYPOST-1762 — Reverse proxy transport coverage

## Goals

Give operators evidence for choosing compatible client and upstream transports.
The two existing PYPOST-1105 scenarios leave uncertainty about SSE clients
and how execution mode affects delivery of large responses.

## User Stories

- As an operator, I can see whether my transport combination preserves a complete result.
- As a maintainer, I can repeat the slow checks locally or in CI and identify a failing path.

## Definition of Done

- Run both existing tests and exercise all eight combinations of client transport
  (Streamable HTTP or SSE), upstream transport (Streamable HTTP or SSE) and
  proxy execution mode (thread or process).
- For each path, check successful initialization, discovery of the expected tool
  and a successful call returning the exact expected payload larger than 100 KB.
- Use real PyPost startup, connections and shutdown with a deterministic local
  upstream. Use only loopback and synthetic data. Bound waits and clean up even on failure.
- Provide a Make target, opt-in CI instructions or a CI job, and machine-readable results.
- Publish observed outcomes and supporting evidence per path in developer documentation.
  Use PASS, FAIL, UNSUPPORTED or NOT TESTED. Explain limitations and link confirmed
  defects to minimal reproductions and follow-up tickets.

## Task Description

The Python checks follow a client through the proxy to a tool provider and back.
Each result identifies both transports and the execution mode. Protocol redesign,
authorization checks and load measurements are outside this task.

## Q&A

**Can the fast suite establish compatibility?**

No. The existing slow wire checks are excluded from routine fast runs.
