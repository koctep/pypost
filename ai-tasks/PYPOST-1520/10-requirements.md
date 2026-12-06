# PYPOST-1520: Multi-threaded stress and race-condition tests for nested cancellation

## Goals

In desktop usage, users frequently trigger overlapping library operations: browsing or importing collections in the background while cancelling an import dialog, switching selections, or disconnecting/deleting a library connection. While cooperative cancellation forwarding for nested library lookups was introduced in PYPOST-1452, existing automated tests only exercise single-threaded, pre-cancelled, and small-scale scenarios.

Without multi-threaded stress and race-condition verification, concurrency bugs—such as deadlocks, unhandled exceptions, partial/corrupted state, or sluggish cancellation response under high connection counts—can go undetected until they surface as application hangs or crashes in production.

From a business, UX, and operational reliability perspective:
1. **Confidence Under Real Concurrency**: Verify that cooperative cancellation behaves deterministically when cancellation signals arrive mid-flight from a separate thread during active library reads, manifest inspections, and collection imports.
2. **Safe Concurrent Connection Lifecycle**: Ensure that deleting or disconnecting a library connection while another thread is actively listing, resolving, or reading from that connection does not cause crashes, hangs, or silent data corruption.
3. **Scalability Under Load**: Confirm that library lookup and cancellation responsiveness remain reliable and bounded even when many library connections and parallel import resolutions are active simultaneously.
4. **Regression Prevention**: Establish repeatable, deterministic automated integration tests that catch concurrency regressions in CI before changes reach end users.

## Programming Language

- **Implementation language**: Python

## User Stories

1. **Mid-Flight Import Cancellation**: As a workspace user who cancels a collection import or catalog scan while library manifests and collections are actively being read in the background, I want the background work to abort promptly and cleanly without freezing the UI or leaving dangling worker activity.
2. **Concurrent Connection Deletion**: As a workspace user who disconnects or deletes a library connection while a background import or catalog refresh is still in progress, I want the active operation to fail or cancel gracefully without crashing the application or corrupting other connections.
3. **High-Volume Library Responsiveness**: As a workspace user managing a large number of connected libraries, I want concurrent library operations and cancellations to complete reliably without deadlocks, resource exhaustion, or unbounded delays.
4. **Reliable CI Verification**: As an engineer maintaining the library subsystem, I want automated multi-threaded stress and race-condition integration tests that run reliably within bounded test timeouts and detect concurrency regressions early.

## Definition of Done

1. **Mid-Flight Concurrent Cancellation Coverage**:
   - Automated integration tests exercise mid-flight cancellation triggered from a separate thread while nested library lookups, manifest reads, and collection import resolutions are actively executing.
   - Cancelled operations terminate promptly and surface clean cancellation semantics without hangs or unhandled background thread exceptions.
2. **Concurrent Connection Deletion / Unregistration Coverage**:
   - Automated integration tests exercise the race condition where a library connection is deleted or disconnected concurrently while another thread is listing manifests, resolving connections, or reading collections.
   - Concurrent operations handle the disappearing connection gracefully without crashes, deadlocks, or corruption of remaining connections.
3. **High-Scale Concurrent Stress Coverage**:
   - Automated stress tests exercise high-volume connection sets and parallel import/lookup operations combined with rapid cancellation.
   - All concurrent workers complete cleanly within bounded execution timeouts without orphaned threads or resource leaks.
4. **Test Determinism and Quality Gates**:
   - New integration tests are deterministic (not flaky under normal or parallel CI execution) and declare explicit execution timeouts.
   - All repository quality gates (`make check`, including linting, typechecking, and test suites) pass.

## Task Description

### Problem Statement

PYPOST-1452 threaded cooperative cancellation tokens through nested library management and collection import workflows. However, the technical debt analysis (`ai-tasks/PYPOST-1452/60-tech-debt.md`) identified three missing test categories:
1. **Concurrent asynchronous cancellation race tests**: Existing tests only verify pre-cancelled tokens and single-threaded execution, leaving mid-flight cross-thread cancellation during manifest reads and catalog iteration untested.
2. **Concurrent connection unregistration/deletion during nested reads**: No test covers the race window where connection listing or manifest enumeration succeeds, and another thread deletes or disconnects that connection before nested resolution completes.
3. **High-scale connection stress tests**: Existing fixtures use 1–5 connections; behavior under high connection counts (e.g., 100+ connections) with rapid cancellation and parallel resolution is unverified.

### Business Reason

Concurrency defects in background library operations directly degrade user trust: they manifest as unresponsive dialogs, intermittent crashes when modifying library connections, or degraded performance as users scale up their workspaces. Validating these concurrency boundaries through automated integration tests ensures production stability and prevents future changes from silently reintroducing race conditions.

### Functional Requirements

1. **Mid-Flight Cross-Thread Cancellation Verification**:
   - Integration tests must verify that when a cancellation signal is triggered from one thread while another thread is mid-flight in nested library operations (connection lookup, manifest reading, collection listing, and import entry resolution), the active operation aborts at the earliest cooperative checkpoint.
2. **Simultaneous Connection Deletion / Disconnection Verification**:
   - Integration tests must verify that when one thread deletes or disconnects a library connection while another thread is concurrently performing nested lookups or collection reads on that connection, the system remains stable, does not deadlock, and produces predictable outcomes (clean cancellation or valid domain failure rather than unhandled crashes or corrupted state).
3. **High-Volume Parallel Stress Verification**:
   - Integration tests must exercise parallel library lookups and import resolutions across a large set of library connections (100+ connections) with rapid cancellation, verifying that all threads terminate cleanly and no orphaned work or resource leaks occur.
4. **Isolation and Cleanup**:
   - All tests must use isolated temporary storage and clean up all spawned threads before test completion.

### Non-Functional Requirements

- **Determinism**: Tests must synchronize concurrent phases reliably rather than relying on fragile wall-clock sleeps, avoiding intermittent CI flakiness.
- **Bounded Execution**: Every test must enforce an explicit timeout and complete within fast CI budgets.
- **Thread Safety**: Test harnesses and assertions must safely collect outcomes and exceptions across worker threads without masking failures.
- **Maintainability**: Tests must follow existing repository testing conventions and quality standards.

### System Boundaries and Scope

- **In Scope**:
  - Multi-threaded integration and stress tests covering nested cancellation in library management and collection import workflows.
  - Race-condition tests covering concurrent connection deletion/disconnection during active nested library operations.
  - High-volume connection stress tests with parallel operations and rapid cancellation.
- **Out of Scope**:
  - Defining static `Protocol` interfaces for library manager collaborators (tracked separately in PYPOST-1518).
  - Refactoring `_find_connection` double traversal or changing `read_collection` error types (tracked separately in PYPOST-1519), unless a concrete concurrency defect is uncovered that prevents safe execution.
  - UI widget or dialog changes.

### Constraints and Assumptions

- Cooperative cancellation relies on explicit checkpoints; active synchronous filesystem reads complete before the next checkpoint raises cancellation.
- Repository test execution must run exclusively via `make` targets (`make test`, `make check`) and every test must declare explicit timeout bounds.
- Production code modifications are out of scope unless a genuine race-condition bug or deadlock is discovered during verification that requires a minimal fix to satisfy the concurrency contract.

### Main Entities (Business Domain)

- **Library Connection**: A registered or cloned collection library known to the library manager, which can be queried, listed, or disconnected/deleted.
- **Collection Manifest & Entries**: The catalog metadata and collection files declared within a connected library.
- **Cancellation Signal**: A shared cooperative abort signal issued by a caller or user action to halt in-flight background work.
- **Concurrent Worker**: An independent execution flow performing library lookups, imports, or connection lifecycle mutations simultaneously.

### Edge Cases

1. **Cancellation Arriving Between Nested Checkpoints**:
   - Cancellation is signaled after outer validation succeeds but while iterating over multiple connections or collection entries.
2. **Connection Deleted Mid-Operation**:
   - Connection listing or manifest discovery observes a connection, and another thread disconnects or deletes that connection before the nested collection read completes.
3. **Rapid Repeated Cancellation Across Many Connections**:
   - Multiple parallel workers operate on 100+ connections while cancellation tokens are triggered at staggered or immediate intervals.
4. **Simultaneous Deletion of Already-Removed Connection**:
   - Concurrent disconnect/delete calls targeting the same connection alongside active read operations.

## Q&A

- **Q**: Why are multi-threaded stress and race-condition tests needed when single-threaded unit tests already pass?
  **A**: Single-threaded tests cannot reproduce timing-sensitive interleavings—such as a cancellation signal arriving mid-iteration or a connection being deleted between nested lookup stages—nor can they detect thread leaks, lock contention, or deadlocks under parallel load.
- **Q**: What is the source of this task?
  **A**: Follow-up Technical Debt item 3 in [ai-tasks/PYPOST-1452/60-tech-debt.md](file:///home/src/ai-tasks/PYPOST-1452/60-tech-debt.md).
