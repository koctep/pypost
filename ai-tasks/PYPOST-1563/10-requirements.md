# PYPOST-1563: Restore Template Expression Parity for Process-Mode MCP Proxy Workers

## Goals

Users running MCP reverse proxies in process-isolated execution mode must experience the exact same credential and header template resolution behavior as users running in thread-based execution mode. Today, process-mode proxy workers only perform plain variable substitution and fail to resolve nested template expressions or operating-system environment variable lookups (such as `env()`). This prevents users from authenticating against upstream MCP servers when their environment aliases or headers rely on nested expressions or OS-level secrets, breaking parity between execution modes and forcing users either to expose raw credentials or abandon process isolation.

The business goal is to restore full functional parity between process-mode and thread-mode MCP proxy execution while preserving process isolation, secret protection, and operational stability.

## Programming Language

- **Implementation language**: Python

## User Stories

1. **As an API/MCP operator using process-isolated proxy mode**, I want environment aliases that reference operating-system environment variables or nested template expressions in my upstream headers to resolve properly, so that I can authenticate against upstream MCP servers without switching to thread mode or hardcoding secrets.
2. **As a security-conscious user**, I want operating-system environment contents and resolved secret tokens to remain strictly within the worker process and never be transmitted over inter-process communication or persisted to disk, so that my credentials stay protected.
3. **As a user managing hidden environment variables**, I want hidden-variable masking to behave identically in process mode and thread mode, so that sensitive values are never leaked in logs or activity records.
4. **As an operator troubleshooting missing variables**, I want missing or unresolvable variables in proxy headers to fail safely with clear error handling rather than sending malformed credentials or crashing the worker, so that configuration issues are easy to diagnose.
5. **As a developer or maintainer**, I want execution-mode documentation and automated end-to-end proxy regression tests to reflect this parity, so that future changes do not regress template resolution in process mode.

## Functional Requirements

1. **Execution-Mode Parity for Header Resolution**:
   - Process-mode MCP proxy workers must support the same header resolution capabilities as thread-mode MCP proxies, including:
     - Static header values.
     - Plain environment variable substitutions.
     - Nested template expressions (e.g., an environment alias referencing another variable or expression).
     - Direct operating-system environment variable lookups (`env()`).
2. **Failing Reproduction First**:
   - Before any production fix is applied, an automated failing test must demonstrate that a process-mode reverse proxy configured with an environment alias referencing an OS environment variable fails to authenticate against a local test upstream (using synthetic test values, with no real credentials).
3. **Safe Failure on Missing Variables**:
   - When a required variable or OS environment variable referenced by a proxy header cannot be resolved, the proxy must fail safely without leaking partial or malformed secrets.
4. **Lifecycle & Dynamic Update Parity**:
   - Existing worker startup, reconfiguration, environment update, and restart behaviors must continue to work seamlessly with template resolution active.
5. **Documentation & Regression Coverage**:
   - Execution-mode documentation must be updated to accurately describe template resolution parity in process mode.
   - Automated process-based wire-level regression tests must verify authentication against a mock bearer-auth upstream and safe missing-variable failure without requiring any real external server or real tokens.
   - Existing proxy and process-mode regression suites must continue to pass.

## Non-Functional Requirements

1. **Process Isolation**:
   - Each process-mode worker must maintain its own isolated template evaluation context; no shared mutable state across workers or with the host UI process.
2. **Security & Secret Hygiene**:
   - Operating-system environment contents must not be serialized or transmitted over inter-process communication channels.
   - Resolved secret tokens must not be persisted to disk or configuration storage.
   - Hidden-variable masking must remain intact across all logging and activity reporting.
3. **Reliability**:
   - Introducing template evaluation in process-mode workers must not degrade startup, shutdown, or IPC update reliability.

## Constraints and Assumptions

- No real external upstream servers or real authentication credentials may be used in tests.
- Process-mode workers must remain isolated from GUI frameworks and host-process state.
- All repository verification and test execution must follow standard project `make` workflows.

## Main Business Entities

- **MCP Reverse Proxy**: A local intermediary server that forwards MCP protocol requests from clients to an external upstream MCP server with dynamically resolved headers.
- **Process-Mode Worker**: An isolated background worker process hosting an MCP server or proxy, communicating with the host application over IPC.
- **Environment Alias / Variable**: A named configuration entry (potentially hidden) whose value may be static or a template expression referencing other variables or OS environment variables.
- **Template Resolution Context**: The isolated evaluation capability within a worker that resolves static values, plain variables, nested expressions, and OS environment lookups.

## Definition of Done

- [ ] Automated failing reproduction test created and verified failing before implementation (process-mode proxy with OS-variable alias fails to authenticate against a local mock upstream).
- [ ] Process-mode MCP proxy workers resolve static headers, plain variables, nested template expressions, and direct `env()` lookups with full parity to thread mode.
- [ ] Process isolation, IPC update semantics, hidden-variable masking, and existing startup/reconfigure/restart behaviors are preserved; OS environment contents are not sent over IPC and resolved tokens are not persisted.
- [ ] Process-based wire regression tests cover mock bearer-auth upstream authentication and safe missing-variable failure without real external servers or tokens.
- [ ] Execution-mode documentation is updated.
- [ ] Existing proxy and process regression suites pass (`make check` / `make test` as applicable).

## Task Description

In the application, MCP reverse proxies can run either in-thread or in an isolated worker process. Currently, thread-mode proxies have full template evaluation support, allowing headers to use nested environment aliases and `env()` lookups. Process-mode workers lack this capability and fall back to simple plain-text variable replacement, causing nested expressions and OS environment lookups to remain unresolved when sent to upstream servers. This task restores full template resolution parity for process-mode proxy workers while keeping process boundaries and secret-handling guarantees intact.

## Q&A

- **Q**: Why is this needed from a business perspective?
  **A**: Users rely on process-isolated MCP proxies for stability and isolation while using environment aliases and `env()` lookups to keep upstream authentication tokens out of workspace files. Without template resolution parity, process-mode proxies cannot authenticate to upstream servers using those patterns.
- **Q**: Are real credentials or external servers needed to verify this?
  **A**: No. All reproduction and regression tests must use local mock upstreams and synthetic test tokens.
