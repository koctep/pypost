# PYPOST-1676 — Audit work breakdown

## Research

PYPOST-1105 provides two slow wire tests in `tests/test_mcp_proxy_live_integration.py`.
Extend these for the missing combinations. Coordinate spawned SSE header coverage
with PYPOST-1577 and leave in-process exception mocking to PYPOST-1580.
[Atlassian’s JQL fields guide](https://support.atlassian.com/jira-software-cloud/docs/jql-fields/)
supports selecting a sprint by ID, avoiding name ambiguity.

## Implementation Plan

1. Compare existing children with the four scopes below. Estimate each new Story
   independently and split any estimate above 8 points.
2. Create missing Stories in PYPOST with parent PYPOST-1670 and
   `customfield_10016`. Record each returned key and estimate before continuing.
   Omit assignee changes.
3. Add the new keys to active sprint 2137. Confirm its active state and run
   `project = PYPOST AND parent = PYPOST-1670 AND Sprint = 2137`.
   Compare the new keys and estimates against the recorded list, excluding
   PYPOST-1676. Recheck missing keys before retrying any write. Resolve all
   discrepancies before closure.

**Failing repro** — N/A — no behavioral change. This task organizes Jira work only.

## Architecture

Use one shared local wire fixture and four separately runnable groups. This keeps
setup consistent while allowing each group to publish its own evidence.

```text
PYPOST-1670
  ├─ Transport matrix and CI → local upstream, proxy lifecycle and test runner
  ├─ Protocol and state     → operation results and session observations
  ├─ Authorization and faults → recovery and disclosure evidence
  └─ Load and performance   → isolation checks and benchmark results
All groups → compatibility matrix and developer guide
```

- **Transport matrix and CI** exercises both ingress and upstream transports in
  thread and process modes. Supply real local endpoints, bounded startup and
  teardown, a Make target, opt-in CI instructions and machine-readable results.
- **Protocol and state** checks initialization, advertised capabilities, tools,
  prompts, resources, schemas, arguments, text, structured results, payloads over
  100 KB, isError and JSON-RPC errors. Record session creation and cleanup across
  calls, pagination, templates, notifications and cancellation.
- **Authorization and faults** checks configured headers, hidden and environment
  values, live updates, missing values, 401/403, 5xx, timeout, disconnect,
  recovery and reproducible network or TLS errors. Trace synthetic canaries in
  logs, activity, metrics, client errors and upstream responses against intended trust boundaries.
- **Load and performance** measures direct and proxied p50/p95, throughput and
  handshakes under a documented workload. Target 100 simultaneous calls within
  fixture capacity. Check independent instances, credential isolation, shutdown,
  restart and cleanup. Record environment and limits without arbitrary thresholds.

The last three groups consume the fixture's endpoints and lifecycle controls.
Each contributes evidence by scenario, transport and mode with PASS, FAIL,
UNSUPPORTED or NOT TESTED, documents limitations and links confirmed defects
to minimal reproductions and follow-up tickets. Use only synthetic local data.

## Q&A

**Who decides whether a protocol gap requires a design change?**

Maintainers assess the evidence separately. The audit makes no forwarding or
session architecture changes.
