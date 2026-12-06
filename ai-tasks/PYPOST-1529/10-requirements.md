# PYPOST-1529: Live child process Git cancel integration test

## Goals

Previously (in PYPOST-1497), cooperative cancellation of library operations was verified using simulated, in-memory workers. While that validates high-level coordination, it does not prove that a real, long-running Git clone operation spawns an OS-level process tree that is cleanly terminated when a user or lifecycle event cancels the operation.

The business goal of this task is to **prevent orphaned or zombie background Git processes** when a user cancels a slow library clone or closes the Library Manager dialog mid-operation, by establishing an automated integration test under `tests/integration/` that exercises a live slow Git clone and verifies complete process tree termination upon cancellation.

## User Stories

1. **As a PyPost user**, when I cancel an in-progress library clone (or close the Library Manager), I want the underlying Git operation and all of its background child processes to stop promptly so that my system resources, network bandwidth, and disk I/O are not consumed by orphaned processes.
2. **As a developer or CI maintainer**, I want an automated integration test under `tests/integration/` that triggers a live slow Git clone and verifies process tree termination upon cancellation, so that regressions in real subprocess cleanup are caught before release.
3. **As a developer running the fast unit test suite**, I want slow live-process integration tests to be isolated from the fast test suite so that everyday local development and default CI checks remain fast and deterministic.

## Definition of Done

1. **Live Slow Clone Triggered**: An automated integration test exists under `tests/integration/` that initiates a real Git clone operation which remains active long enough to be observed in-flight.
2. **In-Flight Cancellation**: The test cancels the clone operation while the live Git process (and any child processes it spawned) is actively running.
3. **Complete Process Tree Termination**: After cancellation, the test verifies that the Git process and all of its descendant child processes have terminated and no lingering/orphaned processes remain alive.
4. **Prompt & Bounded Completion**: Both the cancellation response and the overall test execution complete within bounded time limits without hanging.
5. **Clean Environment Isolation**: The test runs deterministically without depending on external public internet repositories, and leaves no stray temporary files or background processes after completion (whether passing or failing).
6. **Test Suite Segregation**: The integration test is categorized so that it can be executed on demand as an integration test while remaining excluded from the fast unit test suite.
7. **Quality Gates**: All project quality checks (linting, type checking, fast test suite, and the new integration test) pass.

## Task Description

### Programming Language

- **Python**

### Problem Statement

In PYPOST-1497 (TD-3 in `ai-tasks/PYPOST-1497/60-tech-debt.md`), cooperative cancellation and teardown were implemented for library operations, but test coverage relied solely on simulated workers. Because a real Git clone invokes an external Git executable that may spawn helper child processes, simulated tests cannot guarantee that OS-level process termination propagates to the entire process tree when cancellation is requested.

### Functional Requirements

1. **Live Git Clone Execution**: The integration test must trigger a real Git clone against a controlled, intentionally slow source so the clone is guaranteed to be in progress when cancellation is issued.
2. **Process Tree Observation**: The test must be able to identify the live Git process (and any child processes spawned as part of the clone) while the operation is running.
3. **Cancellation Trigger**: The test must issue a cancellation request through the application's cancellation mechanism while the live clone is in-flight.
4. **Process Tree Termination Verification**: Upon cancellation, the test must verify that the clone operation is reported as cancelled/aborted and that every process in the spawned Git process tree has exited.
5. **Cleanup Guarantee**: Any temporary repositories, destination directories, or spawned processes created during the test must be cleaned up when the test finishes.

### Non-Functional Requirements

1. **Determinism & Offline Reliability**: The slow clone scenario must not depend on external network availability or third-party remote Git hosting services.
2. **Bounded Execution**: The test must enforce strict upper bounds on waiting for clone startup, cancellation completion, and process termination so it can never hang indefinitely.
3. **Fast-Suite Isolation**: Because the test spawns real OS processes and simulates a slow clone, it must not slow down the fast unit test suite.
4. **Portability**: Process tree inspection and termination verification must work reliably in the supported execution environment.

### Constraints and Assumptions

- **Scope**: This task focuses on verifying live Git clone cancellation and process tree termination via an integration test under `tests/integration/` (and any production cancellation support required if live Git clone cancellation is not yet wired end-to-end).
- **Source Reference**: Derived from TD-3 in `ai-tasks/PYPOST-1497/60-tech-debt.md`.
- **Assumptions**: A `git` executable is available on the system `PATH` in environments where integration tests are executed.

### Main Business Entities

- **Library Repository**: A local or remote Git repository managed as a PyPost library.
- **Clone Operation**: An active, potentially long-running task that copies a Library Repository into local storage.
- **Child Process Tree**: The OS process and any descendant helper processes spawned to perform the Clone Operation.
- **Cancellation Request**: A signal triggered by user action or lifecycle teardown requesting immediate termination of an in-flight Clone Operation.
- **Integration Test Suite**: The isolated collection of tests under `tests/integration/` that validates end-to-end behavior against real OS processes.

## Q&A

- **Q**: Why is a simulated worker test insufficient for Git clone cancellation?
  **A**: Simulated workers only test in-memory cooperative flags and do not spawn real external `git` processes or child helper processes; therefore, they cannot catch regressions where an external subprocess tree survives cancellation as an orphaned/zombie process (see `ai-tasks/PYPOST-1497/60-tech-debt.md`, TD-3).
- **Q**: Should this test depend on a live public GitHub/GitLab repository?
  **A**: No. Depending on external internet repositories introduces flakiness and network latency variance. The slow clone source should be self-contained and deterministic.
