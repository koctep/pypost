# PYPOST-1565: Propagate Upstream HTTP Status into Proxy Activity Records

## Goals

Enable users and operators of the MCP Reverse Proxy to immediately see the upstream HTTP status code on failed proxy requests in the activity log and activity UI.

Currently, failed reverse-proxy discovery and tool/resource calls display an empty HTTP status even when the upstream server returned an explicit HTTP response (such as 401 Unauthorized, 403 Forbidden, 429 Too Many Requests, or 5xx server errors). Without the upstream HTTP status in activity records, users cannot distinguish authentication/authorization failures, rate-limiting, upstream outages, and local/network failures during troubleshooting.

## User Stories

- **As an MCP Proxy User / API Developer**, I want failed proxy requests in the activity UI to display the upstream HTTP status code (e.g., 401, 403, 429, 502) when the upstream server responded with an HTTP error, so that I can quickly diagnose whether to fix my credentials, back off requests, or investigate an upstream outage.
- **As an MCP Proxy User**, I want failed proxy requests caused by network or local issues (such as DNS resolution failure or local configuration validation) to show no HTTP status rather than a fabricated code, so that I know the request never received an upstream HTTP response.
- **As an MCP Proxy User**, I want consistent HTTP status reporting in the activity UI regardless of whether the proxy runs in thread execution mode or isolated process execution mode, so that troubleshooting behavior is predictable across configurations.
- **As a Security and Observability Maintainer**, I want upstream HTTP status propagation to reuse existing sanitized failure classification and never expose secrets or raw upstream response bodies in activity records, logs, or UI views, so that sensitive data remains protected.

## Definition of Done

1. A failing reproduction exists prior to the fix demonstrating that direct and grouped upstream HTTP failures (401, 403, 429, and 5xx) currently lose their HTTP status in proxy activity records.
2. Available upstream HTTP status codes from sanitized failure classification are propagated into proxy activity records and surfaced in both user-facing activity UI and log representations.
3. Activity records preserve an absent/unset HTTP status only when no upstream HTTP response was received (for example, DNS failure, connection failure, or local validation error).
4. Protocol-level errors (such as JSON-RPC errors without an HTTP response) never receive an invented or synthetic HTTP status code.
5. Deterministic status selection behavior is defined and enforced when a single grouped failure contains multiple different upstream HTTP statuses.
6. Proxy activity records and user-facing activity UI display the expected HTTP status consistently in both thread and process execution modes.
7. Telemetry, logs, and activity records contain no secret values or raw upstream response bodies.
8. Status semantics are documented in developer documentation, and automated regression tests cover direct, grouped, non-HTTP, and multi-mode scenarios.

## Task Description

### Programming Language

- **Python**

### Problem Statement

When a reverse-proxy MCP operation fails, the proxy records an activity entry for observability and user-facing inspection in the activity viewer. Although upstream failure classification already extracts the upstream HTTP status for structured error logging, that HTTP status is not carried into the proxy activity record, causing all failed proxy calls to appear with an unset HTTP status.

### Functional Requirements

1. **Upstream HTTP Status Propagation**:
   - When a proxy operation fails due to an upstream HTTP error (including direct failures and failures wrapped in exception groups), the extracted upstream HTTP status must be recorded on the resulting proxy activity entry.
   - The recorded HTTP status must be visible in both activity log entries and the user-facing activity UI.
2. **Absent Status Semantics**:
   - When a proxy operation fails without receiving an upstream HTTP response (e.g., DNS failure, network timeout before response, TLS handshake failure, or local header/variable validation failure), the HTTP status on the activity entry must remain unset.
   - Protocol-level errors (such as JSON-RPC errors) must not be assigned a synthetic or guessed HTTP status.
3. **Deterministic Multi-Status Handling**:
   - When a grouped failure contains multiple upstream failures with differing HTTP statuses, the proxy must select a single deterministic HTTP status according to a documented precedence/selection rule rather than producing order-dependent or nondeterministic results.
4. **Execution Mode Parity**:
   - Upstream HTTP status propagation to activity records and the activity UI must work identically in both thread execution mode and isolated process execution mode.
5. **Reuse of Existing Classification**:
   - Status extraction must leverage the existing upstream failure classification capability rather than introducing duplicate error classifiers.

### Non-Functional Requirements

- **Security and Privacy**: No credentials, secret header values, hidden environment variable values, or raw upstream response bodies may appear in activity entries, UI displays, or telemetry logs.
- **Consistency**: Structured logs, activity records, and activity UI must agree on the reported HTTP status (or absence thereof) for any given proxy failure.
- **Documentation**: HTTP status semantics (when a status is populated, when it remains unset, and how multiple statuses in a group are resolved) must be clearly documented.

### Scope and Boundaries

- **In Scope**:
  - Propagating upstream HTTP status codes from proxy failure handling into proxy activity records and UI/log representations.
  - Defining and documenting deterministic status selection for grouped failures with multiple HTTP statuses.
  - Verifying behavior in both thread and process execution modes.
  - Regression testing and developer documentation updates.
- **Out of Scope**:
  - Inventing HTTP statuses for non-HTTP transport or JSON-RPC protocol errors.
  - Duplicating upstream exception classification logic.
  - Exposing raw upstream response bodies or unredacted headers in activity records or telemetry.

### Main Business Entities

- **Proxy Operation**: An inbound MCP request (such as discovery or tool/resource invocation) forwarded by the reverse proxy to an upstream MCP server.
- **Upstream Failure Classification**: The sanitized categorization of a proxy failure, including an optional upstream HTTP status code when an HTTP response was received.
- **Proxy Activity Record**: A user-visible and loggable record of a proxy request's outcome, including operation details, status/outcome, and optional HTTP status code.
- **Activity UI**: The user-facing interface that displays recorded proxy activity entries and their HTTP status codes for troubleshooting.

## Q&A

- **Why is this needed from a business perspective?**
  Users and operators rely on the activity UI to diagnose failing MCP proxy connections. Showing no HTTP status on all failures makes authentication rejections (401/403), rate limits (429), and upstream outages (5xx) indistinguishable from local configuration or network errors.
- **Should JSON-RPC errors or local failures get a default HTTP status?**
  No. An unset HTTP status must be preserved whenever no upstream HTTP response was received, and no synthetic HTTP status should be invented for JSON-RPC errors.
