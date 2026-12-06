# PYPOST-1521: Define Protocol for Polymorphic Thread Join Objects

## Goals

### Business Goal
Improve software reliability, static analysis coverage, and developer maintainability for background worker lifecycle management in PyPost. Currently, adaptive thread-joining and dialog worker teardown helpers accept untyped worker references, allowing incompatible worker objects to pass static checks and fail only at runtime. Formalizing the polymorphic worker contract enables automated type checking to catch contract violations early in development while preserving seamless support for all existing worker kinds (standard OS threads, Qt worker threads, and test doubles).

### Programming Language
- **Implementation language**: Python

## User Stories

1. **As a PyPost developer**, I want a formal static type contract (`SupportsWaitOrJoin`) for polymorphic worker thread objects so that passing an incompatible object to adaptive thread-joining or dialog worker cancellation helpers is flagged by static type analysis before runtime.
2. **As a PyPost maintainer**, I want all existing worker types—standard Python threads, Qt worker threads, and lightweight test doubles—to satisfy the contract naturally through structural compatibility without requiring adapter wrappers or inheritance changes.
3. **As a QA / CI engineer**, I want all existing adaptive thread-join and dialog worker teardown behaviors and tests to remain fully intact with zero runtime regressions after introducing the static type contract.

## Definition of Done

1. A formal structural type contract (`SupportsWaitOrJoin`) representing polymorphic waitable/joinable worker objects is defined and exported in the cancellation subsystem (`pypost.core.cancellation`).
2. Adaptive thread-joining (`adaptive_thread_join`) and dialog worker cancellation helpers (such as `_cancel_and_join_worker` in `ImportCollectionVariablesDialog`) use the formal contract instead of untyped (`Any`) worker annotations.
3. Static type checking passes with zero new errors across the codebase, and incompatible objects are rejected by static analysis when passed to the typed helpers.
4. All existing worker kinds (standard `threading.Thread`, Qt `QThread` workers, and test doubles) remain compatible with no runtime behavioral changes.
5. Repository quality gates (linting, static type checking, and test suites) pass cleanly.

## Task Description

### Problem Statement
Follow-up technical debt item 1 from `PYPOST-1453` (`ai-tasks/PYPOST-1453/60-tech-debt.md`) identified that `adaptive_thread_join` (in `pypost/core/cancellation.py`) and dialog worker teardown helpers (such as `_cancel_and_join_worker` in `pypost/ui/dialogs/import_collection_variables_dialog.py`) accept untyped `Any` worker references. While runtime duck-typing supports multiple worker interfaces (`is_alive`/`join`, `isRunning`/`is_running`/`isFinished`/`wait`), the lack of a formal static contract prevents static type checkers from verifying caller compatibility and leaves the supported worker interface implicit.

### Functional Requirements
- **FR-1 (Polymorphic Worker Contract)**: Define a formal structural contract (`SupportsWaitOrJoin`) in `pypost.core.cancellation` that captures the liveness-checking and wait/join capabilities expected of polymorphic worker objects.
- **FR-2 (Cancellation Helper Typing)**: Apply the contract to `adaptive_thread_join` (and its internal helper signatures where appropriate) so that `None` or any conforming worker object is accepted, while non-conforming objects are flagged by static analysis.
- **FR-3 (Dialog Worker Helper Typing)**: Apply the contract to dialog worker cancellation helpers (e.g., `_cancel_and_join_worker` in `ImportCollectionVariablesDialog`) so dialog teardown paths benefit from the same static guarantees.
- **FR-4 (Backward Compatibility)**: Preserve 100% of existing runtime behavior for standard threads, Qt workers, test doubles, and `None` inputs.

### Non-Functional Requirements
- **NFR-1 (Zero Runtime Overhead)**: Introducing the static type contract must not degrade adaptive join polling latency, timeout enforcement, or UI responsiveness.
- **NFR-2 (No Inheritance Coupling)**: Existing and third-party worker classes (including `threading.Thread`, `PySide6.QtCore.QThread`, and test doubles) must satisfy the contract structurally without needing to inherit from a new base class.
- **NFR-3 (Static Analysis Compliance)**: Changes must pass `make typecheck` and `make lint` cleanly.

### Main Domain Entities (High-Level)
- **Polymorphic Worker (`SupportsWaitOrJoin`)**: Any background execution unit that exposes liveness state and a bounded wait/join mechanism, allowing callers to wait for cooperative termination without coupling to a single threading framework.
- **Adaptive Thread Joiner**: The cancellation subsystem capability that polls a polymorphic worker's liveness using bounded slices until it exits or a deadline expires.
- **Dialog Worker Teardown Helper**: UI dialog lifecycle logic that requests cancellation on an active worker and delegates bounded waiting to the adaptive thread joiner.

### Scope, Constraints, and Assumptions
- **In Scope**:
  - Formalizing `SupportsWaitOrJoin` in `pypost.core.cancellation`.
  - Updating type annotations in `adaptive_thread_join` and dialog worker cancellation helpers.
  - Verifying static type checking and existing/targeted unit tests.
- **Out of Scope**:
  - Changing runtime adaptive polling, timeout, or backoff algorithms.
  - Adding real `PySide6.QtCore.QThread` OS integration tests (tracked separately in `PYPOST-1522`).
  - Implementing zombie thread tracking or reaper registries (tracked separately in `PYPOST-1523`).
- **Constraints**:
  - Must comply with `make`-only repository tooling (`make check`, `make typecheck`, `make lint`, `make test`).
  - Must not introduce circular imports between UI and core modules.

## Q&A

- **Q**: Why is a formal contract needed if runtime duck-typing already works?
  - **A**: Runtime duck-typing only catches missing or mismatched worker methods when that specific teardown path executes. A formal structural contract enables static type checkers to detect incompatible worker arguments at development/CI time while documenting the exact supported worker capabilities (Source: `ai-tasks/PYPOST-1453/60-tech-debt.md`).
- **Q**: Are there related follow-up tasks that should remain separate?
  - **A**: Yes. Native `QThread` OS lifecycle tests (`PYPOST-1522`) and zombie thread reaper registries (`PYPOST-1523`) are separate tickets and out of scope for `PYPOST-1521`.
