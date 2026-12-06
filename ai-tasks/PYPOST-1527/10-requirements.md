# PYPOST-1527: Configurable per-operation join grace period in LibraryPresenter.cancel_all_operations

## Goals

When a user cancels all active library operations or closes the Library Manager, PyPost must balance two competing needs:

1. **Prevent premature abandonment of heavy operations**: Long-running operations (such as cloning a large Git repository or fetching from a remote) need a sufficient grace period to wind down cleanly and terminate child processes when cancelled, rather than being abandoned in the background until application exit.
2. **Keep UI teardown responsive**: Lightweight operations (such as status refresh, dirty-tree checks, or branch listing) should not block the user interface with an unnecessarily long wait budget, and an idle Library Manager must continue to close instantaneously.

Currently, bulk cancellation and teardown apply a single flat default grace period (1000 ms) shared across all active operations. This task introduces configurable grace-period policies so that different operation types and deployment contexts can specify appropriate cancellation wait budgets while preserving safe, bounded UI teardown.

## User Stories

- **As a PyPost user closing the Library Manager during a heavy Git operation (e.g., clone)**, I want the application to allow a configurable, longer grace period for that operation to clean up and stop its background work, so that resources and child processes are not left running unmonitored.
- **As a PyPost user cancelling lightweight operations (e.g., status refresh)**, I want cancellation and dialog close to remain fast and bounded, so that the UI does not feel sluggish.
- **As a PyPost integrator or developer**, I want to configure default and per-operation cancellation grace periods via presenter settings or cancellation policy parameters, while retaining backward-compatible defaults when no custom configuration is provided.

## Definition of Done

1. **Configurable default and per-operation grace periods**:
   - Callers and configuration can specify a default cancellation grace period as well as per-operation grace periods (for example, distinguishing heavy operations such as `clone` from lightweight operations such as `refresh`).
2. **Precedence and fallback behavior**:
   - Explicit grace-period overrides provided at the point of bulk cancellation or teardown take precedence over configured defaults when supplied.
   - Operations without a specific per-operation override fall back to the configured default grace period.
   - When no custom configuration is provided, existing default behavior (1000 ms) is preserved for full backward compatibility.
3. **Bounded and predictable edge-case handling**:
   - Non-positive grace periods (e.g., `0` or negative) request asynchronous cancellation without blocking.
   - Idle cancellation or teardown (when no operations are running) completes immediately without waiting.
   - Multiple concurrent operations with different configured grace periods are each respected within bounded total wait behavior so the UI remains responsive.
4. **Quality gates**:
   - Implementation is written in Python.
   - All automated tests (unit/contract tests covering default, per-operation, explicit override, zero/non-positive, and multi-operation scenarios) pass, and repository quality checks (`make check`) succeed without regressions.

## Task Description

### Problem Statement

In PyPost, bulk cancellation of active library operations and presenter teardown currently rely on a fixed, flat 1000 ms timeout shared across all active workers. Heavy operations such as cloning large repositories may require more than 1000 ms to respond to cooperative cancellation and clean up subprocesses, whereas lightweight operations such as status checks need minimal wait time. Without configurable per-operation grace periods, callers cannot tune shutdown responsiveness versus clean termination guarantees.

### Programming Language

- **Python**

### Functional Requirements

1. **Grace Period Configuration**:
   - Support defining a presenter-level default cancellation grace period.
   - Support defining per-operation cancellation grace periods mapped by operation name (e.g., `clone`, `connect`, `refresh`, `check_dirty`, `list_branches`, `disconnect`, `delete`).
2. **Resolution Rules**:
   - When bulk cancellation or teardown is invoked without an explicit caller timeout, resolve the grace period for each active operation using its configured per-operation grace period if present, or otherwise the configured default grace period.
   - When an explicit timeout is passed by the caller at invocation time, honor the caller's explicit value.
3. **Asynchronous & Idle Behavior**:
   - A resolved grace period of zero or less triggers cooperative cancellation asynchronously without waiting for worker exit.
   - If no operations are active, bulk cancellation and teardown return immediately without delay.
4. **Teardown Consistency**:
   - Presenter teardown and close flows use the same configurable grace-period behavior as bulk cancellation, and remain idempotent.

### Non-Functional Requirements

- **Backward Compatibility**: Existing callers that instantiate the presenter or invoke bulk cancellation/teardown without new settings or arguments must experience the same default 1000 ms behavior.
- **Responsiveness**: Idle teardown must remain near-instantaneous; active teardown must remain strictly bounded by the resolved grace periods.
- **Observability**: Teardown and cancellation logging must accurately reflect the effective timeout/grace period applied.
- **Maintainability**: Configuration must be clear, typed, and validated against invalid inputs in a predictable manner.

### Constraints and Assumptions

- Cooperative cancellation remains the underlying mechanism; grace periods bound how long the presenter waits for workers to exit after requesting cancellation, rather than forcefully terminating threads.
- This task covers grace-period configuration and resolution in the library presenter layer; UI status banners for cancelled operations (PYPOST-1528) and live Git subprocess integration tests (PYPOST-1529) are out of scope and tracked separately.

### Main Business Entities

- **Library Presenter Settings / Policy**: Configuration entity holding the default cancellation grace period and optional per-operation grace-period overrides.
- **Library Operation**: A named background task managed for a library (e.g., `clone`, `refresh`, `check_dirty`, `list_branches`, `connect`, `disconnect`, `delete`).
- **Cancellation Grace Period**: The bounded duration (in milliseconds) the presenter waits for an operation's background worker to terminate cleanly after cancellation is requested.

## Q&A

- **Q: Why is a flat 1000 ms timeout insufficient?**
  - **A**: Heavy operations like cloning large Git repositories may need longer than 1000 ms to abort cleanly and tear down child processes, whereas lightweight operations like refreshing status should not delay dialog closure. See [PYPOST-1497/60-tech-debt.md](file:///home/src/ai-tasks/PYPOST-1497/60-tech-debt.md).
- **Q: What happens if a caller does not provide any settings?**
  - **A**: The presenter uses the existing 1000 ms default grace period, preserving full backward compatibility with all existing callers and tests.
- **Q: Are UI notifications or live Git subprocess tests included in this task?**
  - **A**: No. Those are tracked separately as PYPOST-1528 and PYPOST-1529.
