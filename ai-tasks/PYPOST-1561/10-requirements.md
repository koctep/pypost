# PYPOST-1561: Preserve safe diagnostics for configuration persistence failures

## Goals

When users add or update MCP server or upstream proxy configurations, persistence failures currently surface only a generic failure outcome and a generic error message, hiding the underlying reason and the stage at which the operation failed. This makes troubleshooting slow and unreliable for operators and developers.

The business goal of this task is to:

- Provide clear, actionable, and stage-specific failure diagnostics when MCP configuration persistence fails, so users and support engineers can quickly understand what went wrong and how to resolve it.
- Strictly protect sensitive configuration data (such as credentials, tokens, headers, and full configuration payloads) from ever leaking into logs or user-facing error messages.
- Preserve existing transactional guarantees so that failed saves do not leave configuration state partially updated or corrupted, and clearly distinguish recovery failures from primary persistence failures.

## User Stories

- **As an Application User**, when adding or updating an MCP upstream proxy or library-backed server fails to save, I want to see a clear, safe, and actionable error message so that I know whether the issue is a primary save problem or a rollback/recovery problem and what steps I can take.
- **As a Developer / Support Engineer**, when a configuration persistence failure occurs, I want structured, sanitized diagnostics in the logs—including the failure type, failure category, failed operation stage, and safe nested cause details—so that I can diagnose the root cause without needing to reproduce the issue blindly.
- **As a Security-Conscious Operator**, I want assurance that configuration persistence diagnostics never record sensitive values (such as tokens, authorization headers, raw error text containing secrets, or settings payloads) in logs or UI messages.

## Task Description

### Problem Statement

On 2026-12-04, adding an upstream proxy failed and emitted only a generic persistence failure event and a generic user-facing message stating that MCP settings or the overlay could not be saved. The actual cause of the failure was lost because:

- Primary persistence errors are caught without recording the error type, failure category, or the specific stage of the save operation that failed.
- Recovery (rollback) errors are also suppressed without diagnostics.
- Both ordinary upstream proxy entries and library-backed entries share the same transactional persistence flow, so both are affected by this lack of visibility.

### Programming Language

- **Python**

### Functional Requirements

1. **Stage-Aware Failure Diagnostics**:
   - Diagnostics must distinguish between the distinct stages of configuration persistence:
     - Journal staging (preparing/recording the pending change)
     - Settings save and readback verification
     - Overlay verification
     - Recovery / rollback
   - The original failure category of the primary error must be preserved and reported accurately, even when recovery runs afterward.
2. **Structured, Sanitized Logging**:
   - Emit structured diagnostic fields capturing the sanitized failure type, failure category, and operation stage.
   - Include nested cause information (type/category) where safe to do so.
   - Never log configuration payloads, request/response headers, token values, or raw exception/error strings that could contain secrets.
3. **Actionable, Safe User-Facing Errors**:
   - Return an actionable, human-readable error message to the user interface that reflects the safe failure context without exposing sensitive data or internal secrets.
   - Clearly distinguish a recovery/rollback failure from a primary persistence failure so the user (and logs) know whether the configuration was cleanly reverted or left in a state requiring attention.
4. **Uniform Coverage Across Entry Types**:
   - Ensure diagnostic preservation and safe error reporting work consistently for both ordinary upstream proxy entries and library-backed entries.
5. **Transactional Guarantees**:
   - Preserve all existing transactional all-or-nothing persistence and rollback guarantees when any stage fails.
6. **Developer Troubleshooting Documentation**:
   - Update developer documentation to describe the persistence stages, failure categories, and how to interpret the sanitized diagnostics when troubleshooting configuration save failures.

### Non-Functional Requirements

- **Security & Privacy**: Zero secret leakage. Logs and UI error messages must not contain settings payloads, headers, tokens, or unsanitized raw error text.
- **Reliability**: Diagnostic collection and sanitization must never mask the primary failure or break rollback behavior.
- **Testability**:
  - Begin with failing reproduction tests injecting errors at each persistence stage (journal staging, settings save/readback, overlay verification, and recovery).
  - Include regression tests covering both ordinary proxy rows and library-backed rows, as well as secret-canary checks verifying that sensitive values never appear in logs.

### Scope

- **In Scope**:
  - Preserving and surfacing sanitized diagnostics (type, category, stage, safe nested causes) for MCP configuration persistence and recovery failures.
  - Distinguishing primary failures from recovery failures in both logs and UI-facing error messages.
  - Maintaining transactional guarantees across all persistence stages.
  - Automated failing-reproduction and regression tests (covering proxy and library-backed entries and secret canaries).
  - Developer troubleshooting documentation updates.
- **Out of Scope**:
  - Changing the underlying configuration storage format or introducing new persistence backends.
  - Redesigning the MCP configuration UI beyond surfacing the improved safe, actionable error message.
  - Unrelated refactoring outside the MCP configuration persistence flow.

### Main Business Entities

- **MCP Configuration Entry**: A configured upstream proxy or library-backed MCP server entry being added or updated.
- **Persistence Transaction**: The multi-stage operation (staging, saving/readback, overlay verification, and recovery if needed) that commits configuration changes atomically.
- **Diagnostic Record**: The sanitized summary of a persistence or recovery failure, consisting of operation stage, failure category, failure type, and safe nested cause metadata.

### Constraints and Assumptions

- Existing transactional rollback behavior must remain intact.
- Diagnostic sanitization must err on the side of safety: if a raw string could contain user-supplied secrets or configuration values, it must be excluded or redacted.

## Definition of Done

1. Failing reproduction tests exist first and demonstrate that injected errors at journal staging, settings save/readback, overlay verification, and recovery are distinguished by stage and preserve the original failure category.
2. Logs record structured, sanitized failure types, failure categories, operation stages, and safe nested causes, with no settings payloads, headers, raw secret-bearing error strings, or token values ever logged.
3. The user interface receives an actionable, safe error message that distinguishes primary persistence failures from rollback/recovery failures.
4. Transactional guarantees (clean rollback on failure) are preserved.
5. Regression tests cover both ordinary proxy entries and library-backed entries, and include secret-canary assertions verifying logs remain free of sensitive values.
6. Developer troubleshooting documentation is updated to cover the new diagnostics.

## Q&A

- No open questions; all requirements and acceptance criteria are defined in the task specification.
