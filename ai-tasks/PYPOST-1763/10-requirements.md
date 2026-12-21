# PYPOST-1763 — Proxy protocol and session audit

## Goals

Help client developers decide which workflows they can rely on when a proxy
sits between the client and a tool provider. A successful connection alone
cannot establish whether a second operation can reuse earlier state.

## User Stories

- As a client developer, I can compare advertised capabilities with observed results.
- As a maintainer, I can reproduce a failure and distinguish it from an expected limitation.

## Definition of Done

- Compare advertised capabilities with actual behavior over real local connections.
- Verify tool discovery, schemas, arguments, structured and textual results,
  `isError` and JSON-RPC errors. Check prompt listing and retrieval and resource
  listing and reading.
- Observe sequential calls within one client session, including provider session
  initialization, state continuity and cleanup.
- Characterize pagination cursors, resource templates, notifications and cancellation.
- Publish repeatable Make commands and evidence in developer documentation.
  Classify scenarios as PASS, FAIL, UNSUPPORTED or NOT TESTED and explain limitations.
  Link confirmed defects to minimal reproductions and Jira follow-ups.

## Task Description

Use Python to audit interactions between a client, the proxy and a provider.
Keep connections on loopback, use synthetic data, bound waits and release resources.
Protocol redesign and changes to production forwarding are outside this audit.

## Q&A

**Does a capability advertised by the provider guarantee proxy support?**

No. Record what the client can discover and use through the proxy separately.
