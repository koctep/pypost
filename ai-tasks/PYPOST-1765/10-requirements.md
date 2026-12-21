# PYPOST-1765 — Proxy load, isolation and worker lifecycle

## Goals

Give operators evidence for assessing proxy overhead and deciding whether
independent clients can safely share a host during concurrent use and restarts.

## User Stories

- As an operator, I can compare direct and proxied performance for the same workload.
- As a client, I receive my own results when another proxy handles different credentials.
- As a maintainer, I can reproduce the measurements and check worker cleanup.

## Definition of Done

- Target 100 simultaneous calls over real local connections. Report achieved
  concurrency, any fixture limits and whether each call returned the expected result.
- Run two independent proxies together and check for cross-instance state,
  credential or result leakage. Verify shutdown, restart, port reuse and resource cleanup.
- Compare direct and proxied p50 and p95 latency, throughput and handshake counts.
  Record the workload, environment, measured results and limitations.
- Provide reproducible Make commands and machine-readable evidence. Reconcile
  the epic's compatibility matrix using PASS, FAIL, UNSUPPORTED and NOT TESTED.
  Link confirmed defects to minimal reproductions and Jira follow-ups.

## Task Description

Use Python to measure clients calling a local provider directly and through
proxy workers. Bound the workload and waits. Use loopback and synthetic data
only. Production changes and protocol redesign are outside the audit.

## Q&A

**Does a slower result fail the test?**

No. The measurements establish a baseline without arbitrary performance thresholds.
