# PYPOST-1480: Add negative control for incomplete Qt dispose of EnvironmentListWidget

## Goals

During PYPOST-1315, the team resolved flaky post-PASS native worker crashes in the environment
export UI test suite by ensuring that Qt widget disposal completes full deferred deletion rather
than stopping after a partial teardown sequence. However, as recorded in
`ai-tasks/PYPOST-1315/60-tech-debt.md` (TD-3), the test suite currently only verifies the
successful complete-disposal outcome and lacks a negative control demonstrating that an
incomplete disposal sequence leaves the widget alive.

Without a negative control, a future refactor or simplification could silently weaken the
shared disposal behavior back to an incomplete teardown sequence. Because the resulting native
crash only manifests intermittently under load or parallel execution, that regression would go
undetected by single-run checks and reintroduce flaky CI failures and lost engineering time.

**Business goal**: Protect the reliability of the Make quality gate (`make check` / `make test`)
by establishing an automated negative-control verification proving that incomplete disposal
leaves `EnvironmentListWidget` alive, thereby locking in the necessity of complete disposal
(`dispose_qt_root`) and preventing silent regression of the PYPOST-1315 stability fix.

**Implementation language**: Python.

## User Stories

- **US1 (maintainer, regression protection)**: As a maintainer reviewing changes to test
  teardown helpers, I want an automated negative control that fails if incomplete disposal stops
  leaving `EnvironmentListWidget` live (or if complete disposal is silently weakened to
  incomplete behavior), so that the PYPOST-1315 fix cannot be accidentally undone.
- **US2 (contributor, clear failure signal)**: As a contributor running `make test` or
  `make check`, I want a fast, deterministic verification of the distinction between incomplete
  and complete widget disposal, so that I get an immediate, clear signal rather than a delayed
  intermittent native crash.
- **US3 (maintainer, non-invasive scope)**: As a maintainer, I want this safeguard added without
  altering production application behavior or weakening any existing export UI assertions or
  timeout guarantees, so that product functionality and existing coverage remain intact.

## Definition of Done

1. **Negative control established**: An automated test verifies that performing an incomplete
   disposal sequence (closing, scheduling deferred deletion, and processing events once without
   draining deferred deletions) leaves an `EnvironmentListWidget` instance alive.
2. **Contrast with complete disposal preserved**: The existing complete-disposal verification
   (`dispose_qt_root`) continues to pass and remains distinct from the incomplete-disposal
   negative control, demonstrating that the full disposal step is necessary.
3. **Deterministic and bounded**: The negative-control verification runs deterministically in
   both focused and full-suite executions, declares explicit test timeout bounds per project
   testing standards, and does not rely on skips or timing sleeps.
4. **No production behavior changes**: Production application code is not modified; the scope
   is strictly limited to automated test verification.
5. **Quality gates pass**: All repository quality gates (`make check`, including `lint`, `test`,
   and `verify-ai-tasks`) pass after the change.

## Task Description

### Problem

Following PYPOST-1315, the test suite verifies that `dispose_qt_root` destroys
`EnvironmentListWidget` cleanly. However, there is no automated negative control proving that
the prior incomplete disposal pattern (close, deferred-delete request, and a single event-loop
pass without draining deferred deletions) fails to destroy the widget. If `dispose_qt_root`
were later simplified or weakened to that incomplete pattern, no unit or contract check would
immediately demonstrate why the stronger disposal behavior is required.

### Scope

**In scope:**
- Adding an automated negative-control verification in the test suite for incomplete disposal
  of `EnvironmentListWidget`.
- Ensuring the verification integrates cleanly with existing `make test` / `make check`
  execution and explicit test timeout rules.

**Out of scope:**
- Modifying production application code.
- Changing `dispose_qt_root` behavior or refactoring `qt_activation` (tracked separately in
  PYPOST-1478).
- Adding collections export disposal contract tests or renaming existing env contract tests
  (tracked separately in PYPOST-1479 and PYPOST-1484).
- Modifying `conftest` session-level widget purge behavior (tracked separately in PYPOST-1485).

### Functional Requirements

- **FR1**: The test suite must include an automated check that creates an
  `EnvironmentListWidget` instance, applies an incomplete disposal sequence (closing,
  requesting deferred deletion, and running a single event-loop pass without draining deferred
  deletions), and asserts that the widget remains alive afterward.
- **FR2**: Any widget left alive by the negative-control assertion must be properly cleaned up
  before the test finishes so it does not leak into subsequent tests or cause post-test native
  crashes.
- **FR3**: Existing complete-disposal and environment export UI tests must continue to pass
  without weakened assertions or removed checks.

### Non-Functional Requirements

- **NFR1 (Determinism)**: The negative control must produce a deterministic pass/fail result
  on every run without relying on flaky timing, race conditions, or unbounded waits.
- **NFR2 (Test Isolation & Safety)**: The test must clean up its own Qt resources before exit
  so it does not destabilize adjacent or parallel test workers.
- **NFR3 (Timeout Compliance)**: All touched or added test modules must declare explicit
  timeout bounds in accordance with repository testing rules.
- **NFR4 (Tooling Compliance)**: All verification must run exclusively through documented
  `make` targets (`make test`, `make check`, `make verify-ai-tasks`).

### Constraints and Assumptions

- **Implementation language**: Python.
- **Origin**: Derived from PYPOST-1315 TD-3 (`ai-tasks/PYPOST-1315/60-tech-debt.md`).
- **Assumption**: In the current Qt runtime used by the repository, an incomplete disposal
  sequence without a deferred-deletion drain consistently leaves `EnvironmentListWidget` alive
  when checked immediately afterward.

### Main Domain Entities

- **EnvironmentListWidget**: The UI widget representing the list of environments whose lifecycle
  and disposal behavior are under verification.
- **Incomplete Disposal Sequence**: A partial teardown sequence (close, deferred-delete request,
  single event-loop pass) that does not drain deferred deletions and therefore leaves the
  widget alive.
- **Complete Disposal Contract (`dispose_qt_root`)**: The full teardown contract established in
  PYPOST-1315 that ensures the widget is destroyed rather than left alive.
- **Make Quality Gate**: The repository's automated verification workflow (`make check` /
  `make test`) that relies on deterministic, regression-proof tests.

## Q&A

- **Q1: Why is a negative control needed if the complete-disposal test already passes?**  
  A: A positive-only check confirms that `dispose_qt_root` currently destroys the widget, but it
  does not prove that the extra deferred-deletion drain is what makes the difference. Without a
  negative control, someone could weaken `dispose_qt_root` (or doubt its necessity) without a
  clear, reproducible baseline showing that partial teardown leaves a live widget.
- **Q2: Does this task require changes to production code?**  
  A: No. PYPOST-1315 TD-3 is purely a test-coverage / negative-control safeguard for the test
  harness.
- **Q3: Could leaving a widget alive during the negative control reintroduce worker crashes?**  
  A: Only if the widget is left dangling past the test's teardown. Requirement FR2 / NFR2
  mandates that the widget is properly disposed after the negative-control assertion completes.
