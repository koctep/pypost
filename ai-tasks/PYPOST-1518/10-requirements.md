# PYPOST-1518: Add Protocol and static typing for LibraryManager collaborator

## Goals

Ensure that the contract between the library collection import workflow (`LibraryCollectionImportService`) and its library manager collaborator is explicitly defined and statically verifiable.

**Business Value / Why this is needed**:
- **Prevent runtime integration failures**: Currently, the collaborator reference is untyped (`Any`) and its methods are discovered only at runtime. Missing methods, mismatched parameter signatures, or incompatible return types are not caught before execution, risking subtle bugs or broken cancellation handling in production.
- **Eliminate silent contract drift**: As library management and cancellation capabilities evolve, an explicit, statically checked contract ensures that both production library managers and test doubles remain aligned with what the import service actually requires.
- **Improve developer velocity and maintainability**: Contributors integrating with or testing `LibraryCollectionImportService` get clear, self-documenting expectations for required operations and cancellation support without having to inspect internal service code.

## User Stories

1. **As a PyPost Maintainer / Developer**, I want the library manager collaborator expected by `LibraryCollectionImportService` to have an explicit, statically checkable interface contract covering connection listing, single-connection lookup, and cancellation support, so that incompatible implementations or signature mismatches are caught by static analysis before runtime.
2. **As a QA / Automated Quality Gate**, I want existing and new quality checks (static type checking, linting, and unit tests) to verify that production library manager implementations satisfy the collaborator contract while preserving existing runtime behavior for library collection imports and cancellation.

## Definition of Done

1. A formal collaborator contract (`LibraryManagerProtocol`) is defined with explicit signatures for `list_connections`, `get_connection`, and cancellation token parameters.
2. `LibraryCollectionImportService` uses the formal collaborator contract instead of an untyped `Any` collaborator reference, eliminating purely untyped/unverified collaborator assumptions where the contract applies.
3. The production `LibraryManagerService` satisfies the formal collaborator contract without requiring changes to its external business behavior.
4. Existing library collection import and cancellation behaviors continue to function as before, and all existing tests pass without regression.
5. Repository quality gates (`make check` and `make typecheck`) pass without new errors or baseline regressions.

## Task Description

### Problem Statement

Following the end-to-end cancellation work in [PYPOST-1452](https://pypost.atlassian.net/browse/PYPOST-1452), `LibraryCollectionImportService` accepts its `library_manager` collaborator as `Any` and relies on runtime attribute lookups (`getattr`) and dynamic invocation to call `list_connections` and `get_connection` with optional cancellation tokens. While this preserved backward compatibility for legacy test doubles, it leaves the collaborator interface implicit and prevents static type checkers from verifying caller/callee compatibility.

### Programming Language

- **Python**

### Functional Requirements

1. **Formal Collaborator Contract**: Define `LibraryManagerProtocol` specifying the required operations for a library manager collaborator:
   - Listing available library connections (`list_connections`) with optional cancellation support.
   - Retrieving a single library connection by stable identifier (`get_connection`) with optional cancellation support.
2. **Typed Collaborator Reference**: Update `LibraryCollectionImportService` to declare its `library_manager` dependency using the formal contract rather than `Any`.
3. **Contract Compliance**: Ensure `LibraryManagerService` conforms to `LibraryManagerProtocol` statically and at runtime.
4. **Preserved Runtime Behavior**: Maintain existing collection import, error diagnostic, and cooperative cancellation behavior, including safe handling of collaborators in existing test suites.

### Non-Functional Requirements

1. **Static Verification**: Static type checking (`make typecheck`) must validate the collaborator contract without introducing new type errors.
2. **Quality Gate Compliance**: All repository checks (`make check`: lint, fast test suite, AI task verification) must pass.
3. **No Behavioral Regression**: Existing cancellation and library import workflows must remain functionally unchanged.

### Scope and Boundaries

- **In Scope**:
  - Defining `LibraryManagerProtocol` for the `library_manager` collaborator.
  - Replacing the untyped `Any` collaborator annotation and unverified runtime duck-typed lookups in `LibraryCollectionImportService` as appropriate for the contract.
  - Ensuring `LibraryManagerService` and existing tests conform to or remain compatible with the contract.
- **Out of Scope**:
  - Optimizing `_find_connection` double traversal or changing `assert record is not None` in `LibraryManagerService.read_collection` (tracked separately in [PYPOST-1519](https://pypost.atlassian.net/browse/PYPOST-1519)).
  - Adding multi-threaded stress and race-condition tests for nested cancellation (tracked separately in [PYPOST-1520](https://pypost.atlassian.net/browse/PYPOST-1520)).
  - Modifying unrelated services or presenters outside the `LibraryCollectionImportService` collaborator contract.

### Constraints and Assumptions

- **Backward Compatibility for Legacy Collaborators/Test Doubles**: Existing tests include simplified or legacy mock/fake library managers (some without `cancellation_token` parameters or with partial method sets). Any typing and lookup changes must account for these existing test cases or update them cleanly within scope without breaking valid legacy behavior.
- **Make-Only Tooling**: All verification must run through `make` targets (`make check`, `make typecheck`).

### Main Domain Entities

- **Library Collection Import Service (`LibraryCollectionImportService`)**: Coordinates listing and importing collections from connected libraries.
- **Library Manager Collaborator (`LibraryManagerProtocol` / `LibraryManagerService`)**: Provides authoritative access to configured library connection records (`list_connections`, `get_connection`) with cooperative cancellation support.
- **Library Connection Record (`LibraryConnectionRecord`)**: Represents a registered, cloned, or predefined library source.
- **Cancellation Token (`CancellationToken`)**: Cooperative signal used to abort in-progress library lookups and import operations.

## Q&A

1. **Q: Why is a formal `Protocol` needed if the current runtime duck-typing already works?**
   - **A**: Runtime duck-typing with `Any` hides contract mismatches (such as missing methods, wrong argument names, or incompatible return types) until code executes at runtime. A formal `Protocol` makes the contract explicit, enables static verification via `mypy`, and prevents silent drift between `LibraryCollectionImportService` and `LibraryManagerService` (source: `ai-tasks/PYPOST-1452/60-tech-debt.md`).
2. **Q: Are performance optimizations in `_find_connection` or `read_collection` error handling part of this ticket?**
   - **A**: No. Those were split into [PYPOST-1519](https://pypost.atlassian.net/browse/PYPOST-1519) and [PYPOST-1520](https://pypost.atlassian.net/browse/PYPOST-1520). PYPOST-1518 is strictly focused on the `LibraryManagerProtocol` and static typing for the `LibraryCollectionImportService` collaborator.
