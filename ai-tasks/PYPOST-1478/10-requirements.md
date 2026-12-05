# PYPOST-1478: Align GUI Window Activation Teardown with Complete Widget Disposal

## Goals

### Business Goal

Ensure that automated GUI tests using the shared window-activation test helper reliably destroy their temporary top-level windows before the test session ends, eliminating the risk of sporadic native crashes after test completion and keeping test-suite teardown behavior consistent across the repository.

### Why This Matters

In prior work (PYPOST-1315), incomplete teardown of top-level GUI test widgets was identified as a source of native instability at process exit because deferred widget destruction was not fully drained while the GUI application instance remained active. While export UI tests were updated to use complete widget disposal, the shared window-activation test helper still uses the weaker teardown pattern. Leaving this inconsistency in place exposes other GUI test suites to the same class of post-test native teardown failures under load or varying execution order.

## Implementation Language

- **Python**

## User Stories

1. **As a PyPost developer**, I want GUI tests that use the shared window-activation helper to completely destroy temporary top-level windows upon exiting the test context, so that tests do not leave dangling native window objects that can cause flaky or fatal process-exit crashes.
2. **As a PyPost maintainer**, I want the window-activation helper's cleanup behavior to match the repository's established complete-disposal standard, so that there is a single reliable teardown guarantee across GUI test helpers without duplicated cleanup logic.
3. **As a CI/quality gate owner**, I want a lightweight automated verification confirming that exiting the window-activation context leaves the temporary window destroyed, so that future regressions in teardown completeness are caught immediately.

## Functional Requirements

1. **Complete Window Disposal on Context Exit**: Exiting the window-activation test context must close and completely destroy the temporary top-level window and its child widgets while the GUI application instance is still active, rather than leaving deferred destruction pending until process exit.
2. **Consistent Disposal Behavior**: The window-activation helper's teardown must provide the same completeness guarantee as the repository's existing GUI root-disposal standard.
3. **Idempotent / Safe Teardown**: Teardown must remain safe if the window was already closed, hidden, or never activated (for example, when a test skips due to platform activation constraints).
4. **Teardown Contract Verification**: An automated test must verify that after exiting the window-activation context, the temporary window is no longer alive/valid.

## Non-Functional Requirements

1. **Reliability & Determinism**: Teardown must deterministically complete native widget destruction without relying on arbitrary sleeps or process-exit garbage collection.
2. **Performance**: Teardown overhead per test must remain negligible relative to GUI test execution time and comply with existing test timeout budgets.
3. **Zero Production Impact**: Production application behavior and public production interfaces must remain completely unchanged; this change is strictly scoped to test infrastructure.
4. **Backward Compatibility for Callers**: Existing GUI tests that use the window-activation helper must continue to work without requiring changes to their test bodies.

## Scope

### In Scope

- Updating the teardown behavior of the shared GUI window-activation test helper to guarantee complete deferred-deletion cleanup.
- Adding a lightweight automated contract assertion/test verifying that the temporary window is destroyed on context exit.
- Verifying that existing GUI tests and repository quality gates pass.

### Out of Scope

- Changes to production application code.
- Refactoring unrelated GUI test suites or export UI fixtures (tracked separately in PYPOST-1479 through PYPOST-1486).
- Session-wide or module-wide orphan widget purging in global test configuration (tracked separately in PYPOST-1485).
- Adding test-directory linting to the repository lint target (tracked separately in PYPOST-1303).

## Main Entities (Domain Perspective)

- **GUI Test Runner / Test Case**: Automated test that exercises keyboard or focus interactions on a temporary window.
- **Activation Window Context**: A managed test lifecycle wrapper that creates, optionally activates, and tears down a temporary top-level window for a single test.
- **GUI Application Instance**: The active desktop event-loop host required to process widget closure and deferred destruction before test teardown completes.
- **Teardown Contract Check**: An automated verification confirming that the managed window has been fully destroyed after the context exits.

## Constraints and Assumptions

- **Constraints**:
  - Must operate within the repository's Python test harness and `make`-based quality gates.
  - All new or modified test modules must adhere to repository timeout rules.
- **Assumptions**:
  - A live GUI application instance is available during test execution and teardown when using the window-activation helper.
  - Some environments may skip window activation when the platform display backend cannot activate windows; teardown must still execute cleanly in those cases.

## Definition of Done

- [ ] Exiting the shared window-activation test context completely destroys its temporary top-level window while the GUI application instance is active.
- [ ] Teardown remains safe when window activation is skipped or the window is already closed.
- [ ] A lightweight automated test/assertion verifies that the temporary window is no longer valid after context exit.
- [ ] All existing GUI tests using the window-activation helper continue to pass without modification.
- [ ] No production code is modified.
- [ ] All repository quality gates (`make check`) pass.

## Task Description

This task addresses Technical Debt item TD-1 from [PYPOST-1315](ai-tasks/PYPOST-1315/60-tech-debt.md). During PYPOST-1315, it was discovered that standard event processing alone does not guarantee immediate destruction of top-level GUI test widgets; explicit draining of deferred deletion events while the application instance is alive is required. While export UI test suites were updated to use complete root disposal, the shared window-activation test helper retained the incomplete teardown sequence. This task aligns the window-activation helper with the complete disposal guarantee and adds a focused verification test.

## Q&A

- **Q: Why is this needed if existing activation tests currently pass?**  
  **A:** Incomplete deferred-deletion teardown leaves native C++ widget objects alive until process exit, which can trigger sporadic native crashes (such as segmentation faults after tests pass) depending on test ordering and system load. Aligning all GUI helpers eliminates this latent instability.
- **Q: Are production files affected by this task?**  
  **A:** No. This task is strictly scoped to test helper infrastructure and automated test verification.
- **Q: Should other PYPOST-1315 tech-debt items (e.g., collections export contract tests, autouse fixture refactors) be included here?**  
  **A:** No. Those items have their own dedicated Jira tickets (PYPOST-1479 through PYPOST-1486) and are explicitly out of scope.
