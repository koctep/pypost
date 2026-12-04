# PYPOST-1562: Resolve env() expressions in reverse-proxy headers and fail closed

## Goals

Users configuring an MCP Reverse Proxy need to authenticate against upstream MCP servers using secrets stored in the operating system's process environment (for example, `Authorization: Bearer {{ env('VVT_TOKEN') }}`) without persisting those secrets into PyPost configuration files, PyPost environments, logs, or activity diagnostics.

Currently, while ordinary request templates support reading process environment variables via `env()`, reverse-proxy headers treat the entire `env(...)` expression as a literal variable name and fail to resolve it. This forces users either to copy secrets into persisted PyPost environments (increasing secret-exposure risk) or prevents them from using OS-managed secrets with MCP reverse proxies altogether.

## Programming Language

- **Python**

## User Stories

1. **Direct OS secret injection in proxy headers**
   As an MCP Reverse Proxy user, I want to reference a process environment variable directly in a proxy header (such as `Authorization: Bearer {{ env('VVT_TOKEN') }}`), so that the upstream request uses my OS secret without storing the secret in PyPost.

2. **Indirect OS secret reference via PyPost Environment**
   As an MCP Reverse Proxy user, I want a proxy header referencing a PyPost Environment variable to work even when that PyPost Environment variable itself resolves a process environment secret via `env()`, so that I can centralize secret references across environments without persisting raw secret values.

3. **Fail closed on missing or empty OS secrets**
   As a security-conscious user, I want any proxy request whose header references a missing or empty process environment variable to fail before any network request is dispatched, so that PyPost never sends an empty `Bearer` header or an unresolved template placeholder to an upstream server.

4. **Clear diagnostics without secret exposure**
   As a user troubleshooting a misconfigured proxy, I want error messages to clearly identify which variable is missing without exposing any secret values, and I want no OS token value to ever be persisted or logged in authorization headers, previews, or activity diagnostics.

5. **Consistent syntax and backward compatibility**
   As a user, I want quoted variable names, surrounding whitespace, and nested references to behave consistently with PyPost's standard allow-listed template expressions, while preserving strict rejection of missing plain variables and malformed expressions and keeping existing static and plain-variable headers working as before.

6. **Clear documentation**
   As a user or developer, I want the MCP proxy documentation to explain the supported `env()` header syntax and the fail-closed behavior for missing or empty values.

## Definition of Done

- A direct `env('...')` expression in an MCP reverse-proxy header resolves to the corresponding process environment variable value when that variable is set and non-empty.
- Indirect references (a proxy header referencing a PyPost Environment variable that in turn references `env(...)`) resolve properly.
- Only the existing allow-listed template evaluation rules are used (no arbitrary code execution or bypassing of variable checks); missing plain variables and malformed expressions remain strictly rejected.
- Missing or empty OS environment variables referenced in proxy headers cause resolution to fail before any upstream network dispatch; no empty `Bearer` token or unresolved template text is ever sent over the network.
- Failure reporting distinguishes missing variables clearly without exposing any secret values.
- No OS token value is persisted or logged anywhere, including authorization headers, header previews, logs, and activity diagnostics (verified with secret-canary checks).
- Quoted variable names, whitespace variations, nested references, and existing static and plain-variable proxy headers work without regression.
- Supported `env()` syntax and missing/empty-value behavior are documented in the MCP proxy documentation.
- Process-worker execution mode parity is out of scope for this task (tracked separately).

## Task Description

### Functional Requirements

1. **Support `env()` in Proxy Headers**: Proxy header resolution must evaluate `env(...)` expressions using the same allow-listed template expression rules used elsewhere in PyPost, supporting single- and double-quoted variable names, whitespace variations, and nested references.
2. **Support Indirect References**: When a proxy header references a PyPost Environment variable whose value contains an `env(...)` expression, the resolved header value must reflect the evaluated OS environment variable.
3. **Preserve Existing Header Behavior**: Static headers and plain PyPost Environment variable placeholders (`{{ VAR }}`) must continue to resolve as before, and missing plain variables or malformed expressions must continue to be strictly rejected.
4. **Fail Closed Before Dispatch**: If an OS environment variable referenced directly or indirectly by a proxy header is unset or empty, header resolution must abort before any upstream network connection or request is sent.
5. **Actionable, Safe Error Reporting**: Errors for missing or empty variables must distinguish the missing variable name without revealing any secret values.
6. **Documentation**: Update MCP proxy user/developer documentation to describe supported `env()` syntax in proxy headers and the fail-closed behavior when values are missing or empty.

### Non-Functional Requirements

- **Security (No Secret Persistence or Leakage)**: OS environment secret values must never be written to disk, stored in configuration, or emitted in plaintext in logs, authorization header previews, or activity diagnostics.
- **Safety (Allow-Listed Evaluation)**: Template evaluation must not introduce arbitrary expression evaluation or bypass existing variable validation.

### Main Business Entities

- **MCP Reverse Proxy**: A PyPost proxy server that forwards MCP protocol requests to a remote upstream MCP server using configured headers.
- **Proxy Header**: A key-value HTTP header attached to outgoing upstream requests, which may be static or contain template expressions.
- **PyPost Environment**: A named collection of user-configured variables active for a workspace or server.
- **Process Environment Variable**: An operating-system-level environment variable available to the running PyPost process, accessed without persisting its value.
- **Activity Diagnostics and Previews**: User-visible logs, request/header previews, and activity records used to inspect proxy behavior without exposing secrets.

### Constraints and Assumptions

- **In Scope**: Header resolution, fail-closed validation, secret redaction/non-persistence in headers/previews/activity diagnostics, and MCP proxy documentation.
- **Out of Scope**: Process-worker isolation mode parity is tracked in a separate ticket and is not part of this task.

## Q&A

- **Q: Should an OS environment variable that is set to an empty string (`""`) be accepted in a proxy header?**
  **A:** No. Both missing and empty OS environment variables referenced for proxy headers must fail closed before network dispatch so that empty credentials (such as `Bearer `) are never sent.

- **Q: Should arbitrary Python expressions be allowed inside proxy header templates?**
  **A:** No. Evaluation must use the existing allow-listed template parser and evaluator, preserving strict rejection of missing plain variables and malformed expressions.

- **Q: Is process-worker execution mode parity required in this task?**
  **A:** No. Process-worker parity is tracked separately.
