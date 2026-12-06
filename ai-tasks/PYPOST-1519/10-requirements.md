# PYPOST-1519: Optimize Library Connection Lookup and Standardize Disconnected Library Error

## Goals

Eliminate unnecessary repeated reads of the library connection store when resolving an unknown or disconnected library, and ensure that concurrent library disconnection during a collection read produces a consistent, user-actionable domain error instead of an unhandled internal failure.

### Business Value

- **Reliability & Consistent Error Handling**: Users and automated workflows reading collections from a library that is disconnected mid-operation receive a clear, standardized domain error (`library_invalid` semantics) rather than an opaque internal crash that bypasses normal error reporting and metrics categorization.
- **Performance & Responsiveness**: Avoiding duplicate connection store traversals on missing library identifiers reduces redundant disk/store reads and deserialization overhead during collection import and refresh operations.

## User Stories

1. **As a PyPost user importing or refreshing a linked collection**, when the referenced library connection is missing or has been removed, I want the system to resolve the miss without redundant store lookups so that import and refresh operations remain responsive.
2. **As a PyPost user or caller reading a library collection**, when the target library is disconnected concurrently between listing its collections and reading the selected collection, I want to receive a clear, standardized domain error indicating the library is no longer connected so that the UI and callers can handle the condition gracefully.
3. **As a maintainer or operator**, I want concurrent library-disconnection failures during collection reads to surface through the same domain error contract used elsewhere in library management so that error handling and observability remain uniform.

## Definition of Done

1. Looking up a library connection by its stable identifier when the identifier is not present does not perform redundant repeated traversals of the underlying connection store.
2. Existing behavior for valid/found connections, fallback compatibility, and cooperative cancellation during connection lookup is preserved.
3. Reading a library collection when the library connection is absent or removed concurrently raises a standardized, descriptive domain error indicating that the selected library is no longer connected, rather than an internal assertion failure.
4. Automated tests verify both the single-traversal miss behavior and the standardized domain error on concurrent disconnection during collection read.
5. Repository quality gates pass without regressions.

## Task Description

### Programming Language

- **Python**

### Problem Statement

1. **Redundant Connection Lookup on Miss**: During library collection import workflows, resolving a library connection by stable identifier currently scans the available connections and, when no match is found, triggers a secondary lookup that re-scans the entire connection store. On a miss, this doubles the store read and deserialization cost.
2. **Unhandled Internal Failure on Concurrent Disconnection**: When reading a collection from a library, the system first validates that the collection is declared in the library manifest and then retrieves the library connection record to read the collection file. If the library connection is removed concurrently between those two steps, the operation fails with an internal assertion error instead of a standardized domain error indicating the library is no longer connected.

### Functional Requirements

1. **Single-Pass Miss Resolution**:
   - When resolving a library connection by stable identifier, a missing connection must be detected without scanning the connection store twice.
   - Cooperative cancellation checks must continue to be honored before, during, and after lookup operations.
   - Compatibility with test doubles or alternate library-management collaborators must be preserved.
2. **Standardized Domain Error on Missing Connection During Collection Read**:
   - If the library connection record cannot be found when reading a validated collection, the operation must fail with a standardized domain error indicating that the selected library is no longer connected (matching the established `library_invalid` error convention).
   - Cooperative cancellation checks and collection-declaration validation behavior must remain unchanged.

### Non-Functional Requirements

- **Performance**: Connection lookup misses must incur at most one traversal of the connection store under standard library management.
- **Reliability**: No bare internal assertions may be used as runtime guards for concurrent state changes (such as library disconnection).
- **Backward Compatibility**: All existing callers, cancellation semantics, and valid-path behaviors must remain intact.

### Constraints and Assumptions

- This task is scoped strictly to connection lookup miss optimization in library collection import and missing-connection error handling in library collection reading (sourced from `PYPOST-1452` technical debt).
- Formal collaborator typing (`Protocol`) and multi-threaded stress testing are tracked in separate sibling tickets (`PYPOST-1518` and `PYPOST-1520`) and are out of scope for this task.

### Main Entities (Business Domain)

- **Library Connection**: A registered, cloned, or predefined external library source identified by a stable identifier and local path.
- **Library Collection**: A collection declared in a library's manifest that can be listed, imported, linked, or read.
- **Cancellation Token**: A cooperative signal used to abort in-progress library operations promptly when requested.

## Q&A

- **Q**: Why not keep the internal assertion when reading a collection?
  - **A**: Assertions can be stripped under optimized Python execution (`-O`) and produce generic `AssertionError` failures instead of the standardized `library_invalid` domain error expected by callers, UI error handlers, and metrics.
- **Q**: Why optimize connection lookup on a miss?
  - **A**: Repeatedly scanning and deserializing the connection store on a miss adds unnecessary I/O and CPU overhead, especially when resolving multiple collections or handling disconnected libraries.
