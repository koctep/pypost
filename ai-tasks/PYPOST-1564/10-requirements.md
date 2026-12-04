# PYPOST-1564: Classify and Log Sanitized Upstream Proxy Exceptions

## Goals

Enable operators and engineers to rapidly diagnose why upstream MCP proxy operations fail without compromising sensitive credentials or altering client-facing error propagation.

When an inbound MCP proxy session is accepted but forwarded operations (`list_tools`, `list_prompts`, `list_resources`, `call_tool`, `get_prompt`, `read_resource`) fail quickly with generic error messages, operators currently cannot tell whether the root cause is an upstream authentication/authorization rejection (e.g., 401/403), an upstream server error (5xx), a network or TLS handshake failure, a timeout, an unsupported capability, or a local variable resolution problem. Providing structured, sanitized failure classification eliminates blind guesswork during incidents while protecting secrets.

## User Stories

1. **As a Proxy Operator**, I want failed proxy operations to record a clear, structured classification (error category, operation, lifecycle stage, HTTP status when available, and bounded underlying causes) so that I can immediately identify why an upstream MCP server rejected or failed a request.
2. **As a Proxy Operator**, I want to distinguish upstream session initialization failures from unsupported upstream capabilities/methods and local configuration/variable resolution failures so that I route the issue to the right owner (upstream service, configuration, or client).
3. **As a Security Owner**, I want all logged and recorded failure diagnostics to exclude credentials, secret query parameters in URLs, request headers/bodies, and untrusted upstream error text so that troubleshooting logs never leak sensitive data.
4. **As an Application Client / Integrator**, I want existing error propagation and request cancellation behavior to remain unchanged so that callers and operational metrics continue to behave predictably.
5. **As a Maintainer**, I want a documented diagnosis workflow and automated regression coverage across failure modes and concurrent execution contexts so that future changes do not reintroduce opaque error logs or secret leaks.

## Definition of Done

- [ ] Failing reproduction scenarios are established first, covering direct and nested/grouped failures for upstream 401, 403, 5xx, timeout, network/TLS, and MCP protocol errors.
- [ ] Proxy failures are classified with safe, structured diagnostic metadata: error category/type, proxy operation name, lifecycle stage (initialization vs. operation execution), HTTP status code when available, and bounded nested causes.
- [ ] Request cancellation semantics and existing error propagation to callers are preserved.
- [ ] Diagnostics and logs never expose credentials, raw URLs containing query secrets, request headers or bodies, or untrusted upstream error strings, verified by canary tests.
- [ ] Upstream initialization failures, unsupported capabilities/methods, and local variable resolution failures are clearly distinguishable in diagnostics.
- [ ] Diagnostic metadata is bounded in size and nesting depth.
- [ ] Regression tests verify behavior across concurrent thread/process execution contexts and confirm existing operational metrics are preserved.
- [ ] Operator diagnosis flow is documented.

## Task Description

### Programming Language

- Python

### Problem Statement

The MCP reverse proxy accepts inbound sessions and forwards MCP operations to external upstream MCP servers. Currently, failures occurring during upstream session establishment or operation execution are surfaced as generic errors without recording the failure category, lifecycle stage, HTTP status, or underlying cause—especially when upstream transport or protocol layers wrap multiple or nested failures together. This makes production incidents (such as rapid 40–127 ms failures across `list_tools`, `list_prompts`, and `list_resources`) impossible to diagnose from logs alone.

### Functional Requirements

1. **Failure Classification**:
   - Classify upstream proxy failures into clear categories covering at least: authentication/authorization errors (401, 403), upstream server errors (5xx), timeouts, network/TLS errors, MCP protocol errors, unsupported capabilities/methods, and local variable resolution errors.
   - Capture structured diagnostic attributes for each failure:
     - Safe error category/type
     - Requested proxy operation (e.g., `list_tools`, `call_tool`, `list_prompts`, `get_prompt`, `list_resources`, `read_resource`)
     - Lifecycle stage (`initialize` vs. `call`)
     - HTTP status code, when available
     - Underlying/nested causes when failures are grouped or chained
2. **Stage and Origin Disambiguation**:
   - Distinguish failures that occur while establishing/initializing the upstream session from failures that occur while invoking an operation on an initialized session.
   - Distinguish unsupported upstream capabilities/methods from connectivity, authentication, or local configuration/variable resolution failures.
3. **Preservation of Existing Behavior**:
   - Preserve cancellation semantics so cancelled operations are not misclassified or swallowed as upstream failures.
   - Preserve existing error propagation to callers and existing operational metrics tracking.
4. **Diagnosis Documentation**:
   - Document the diagnosis workflow explaining how operators interpret the classified failure fields and isolate root causes.

### Non-Functional Requirements

1. **Security & Sanitization**:
   - Zero leakage of credentials, bearer tokens, API keys, raw URLs with query-string secrets, request headers, request bodies, or untrusted raw exception strings from upstream servers.
   - Canary tests must assert that planted secrets in headers, variables, URLs, or upstream error messages never appear in logs or diagnostic metadata.
2. **Bounded Diagnostics**:
   - Diagnostic metadata (e.g., nested cause chains, field counts, or string lengths) must be bounded to prevent log bloat or unbounded memory usage.
3. **Concurrency & Compatibility**:
   - Behavior must hold reliably under both thread-based and process-based execution contexts.

### Scope and System Boundaries

- **In Scope**:
  - Failure classification, structured diagnostic logging, sanitization, bounded cause extraction, and diagnosis documentation for the MCP reverse proxy's upstream dispatch lifecycle.
  - Automated failing reproduction tests, canary secret-leakage tests, and regression tests covering metrics and thread/process contexts.
- **Out of Scope**:
  - Propagating upstream HTTP status codes into the MCP activity log (tracked separately).
  - Changing upstream authentication mechanisms or retrying failed upstream requests.

### Main Business Entities

- **Proxy Operation Request**: An inbound MCP request forwarded by the proxy (characterized by operation name and optional tool metadata).
- **Lifecycle Stage**: The phase of upstream interaction where a failure occurs—either upstream session initialization or operation execution.
- **Failure Classification Record**: Structured, sanitized diagnostic summary containing safe error type/category, operation, stage, optional HTTP status, and bounded nested causes.
- **Sanitized Diagnostic Context**: Bounded, secret-free metadata safe for logging and operator inspection.

### Constraints and Assumptions

- Upstream MCP servers and transport layers may surface single failures or grouped/nested failures.
- Existing callers and monitoring rely on current exception propagation and operational metric names/counts.

## Q&A

- **Q**: Should activity log entries also be updated to propagate upstream HTTP status codes?
  **A**: No. Activity HTTP status propagation is explicitly out of scope and tracked separately.
- **Q**: Are raw upstream error messages safe to log for debugging?
  **A**: No. Untrusted exception strings, request headers/bodies, credentials, and raw URLs with query secrets must not be logged or exposed in diagnostics.
