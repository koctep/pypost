# PYPOST-1764 — Proxy authorization and recovery audit

## Goals

Operators need to know whether the proxy applies current credentials, protects
them during failures and resumes service after an upstream outage.

## User Stories

- As an operator, I can verify credential rotation without restarting the proxy.
- As a maintainer, I can distinguish intentional data sharing with a trusted
  provider from accidental disclosure to a client or observer.

## Definition of Done

- Verify configured authorization, hidden variables, `env()` values and live
  changes. Check that missing required variables prevent upstream requests.
- Observe 401, 403, 5xx, timeout, disconnection and recovery. Exercise local
  network and TLS errors where reproducible.
- Trace synthetic secrets in logs, activity, metrics, client exceptions and
  provider responses. Explain the trust assumptions for each boundary.
- Publish Make commands, evidence and PASS, FAIL, UNSUPPORTED or NOT TESTED
  outcomes in developer documentation. Link confirmed defects to minimal
  reproductions and Jira follow-ups.

## Task Description

Use Python to audit a client, a proxy with changing credentials and a local
provider. Use synthetic data and loopback only. Bound waits and clean up all
resources. Leave production changes to separate work. PYPOST-1577 owns spawned
SSE header and local server environment coverage. PYPOST-1580 owns mocked
TaskGroup failures.

## Q&A

**Why check provider responses separately?**

A provider receives authorized values intentionally. A client may see content
returned by that provider, which makes the provider's trust level relevant.
