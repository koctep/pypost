# PYPOST-1528: Cancel status notification in Collection Libraries Manager details panel

## Goals

When a user cancels an active library operation (such as cloning, pulling, committing, pushing, refreshing, or switching branches) or when an operation is cancelled in the Collection Libraries Manager, the system currently stops the background work and updates internal state without giving the user any visible confirmation in the details panel. From a business perspective, users need clear, immediate, and non-intrusive feedback confirming that an operation was cancelled so they are not left wondering whether the operation succeeded, failed silently, or is still running.

## User Stories

1. **As a user managing collection libraries**, when an active library operation is cancelled, I want to see a clear status notification in the library details panel indicating that the operation was cancelled, so that I have immediate confirmation that the action stopped cleanly.
2. **As a user managing collection libraries**, I want the cancellation notification to be non-blocking and transient (clearing automatically or when superseded by a new status/operation), so that it does not interrupt my workflow with modal popups or leave stale cancellation messages on screen indefinitely.
3. **As a user closing the Collection Libraries Manager while an operation is running**, I want the cancellation to complete cleanly without errors or hanging dialogs, even if the dialog is already closing.

## Definition of Done

1. **Cancellation Visibility**: Whenever a library operation is cancelled while the Collection Libraries Manager is open, a human-readable cancellation status message (identifying that the operation was cancelled, and including the operation name when available) is displayed in the library details panel.
2. **Non-Blocking Presentation**: The cancellation status notification is displayed inline/transiently in the details panel rather than as a modal error or blocking popup dialog.
3. **Transient Lifecycle**: The cancellation notification automatically clears after a short, bounded display period, or is replaced immediately if another operation or status update occurs, so stale cancellation messages do not persist.
4. **Safe Teardown Behavior**: If cancellation occurs while the dialog is closing or already torn down, no error, crash, or modal popup is triggered.
5. **No Regression to Existing Outcomes**: Successful operation completions, operation failures, and blocked-operation notifications continue to behave as before without interference.

## Task Description

### Problem Statement

Asynchronous library operations (e.g., refresh, pull, commit, push, clone, branch switch) can be cancelled. While the underlying library management workflow stops the operation and releases its concurrency lock, the Collection Libraries Manager details panel does not inform the user that the cancellation took place. This creates a UX gap where cancellation is indistinguishable from a silent no-op.

### Programming Language

- **Python**

### Functional Requirements

1. **Cancel Status Notification**: When an active library operation is cancelled, the Collection Libraries Manager details panel must display a clear status message indicating that the operation was cancelled.
2. **Operation Context**: Where the cancelled operation's name is known, the notification should reference it (for example, indicating which operation was cancelled) in a clear, user-friendly format.
3. **Transient Display**: The cancellation notification must be temporary—automatically clearing after a brief period or being superseded by subsequent status updates or user actions.
4. **Non-Intrusive UX**: Cancellation must not trigger a blocking modal dialog, distinguishing an intentional/cooperative cancellation from an unexpected failure.
5. **Teardown Safety**: Cancellation notifications emitted during dialog closure must be handled safely without attempting to display UI updates on a closed/destroyed view or raising errors.

### Non-Functional Requirements

- **Responsiveness**: The status notification must appear immediately upon cancellation without blocking the user interface.
- **Clarity & Accessibility**: The message text must be concise, readable, and consistent with the rest of the Collection Libraries Manager details panel.
- **Reliability**: Timer or transient state cleanup must not leak resources or fire after the dialog is closed.

### Scope & Boundaries

- **In Scope**:
  - Displaying a transient cancellation status notification in the Collection Libraries Manager details panel when a library operation is cancelled.
  - Automated tests verifying the notification appears on cancellation, clears/updates appropriately, and behaves safely during dialog close.
- **Out of Scope**:
  - Adding new cancel buttons or changing how users trigger cancellation.
  - Modifying the underlying cancellation mechanics, worker timeouts, or Git subprocess termination.
  - Changing existing modal notifications for completed or failed operations.

### Main Domain Entities

- **Collection Libraries Manager**: The user-facing window for viewing and managing collection libraries.
- **Library Details Panel**: The section of the manager displaying details, actions, and status for the selected library.
- **Library Operation**: An asynchronous action performed on a library (e.g., clone, pull, commit, push, refresh, switch branch) that can succeed, fail, or be cancelled.
- **Cancellation Notification**: A transient, non-blocking status message informing the user that a library operation was cancelled.

### Constraints and Assumptions

- The underlying library management logic already emits a cancellation notification event when an operation is cancelled; this task is solely concerned with presenting that cancellation to the user in the details panel.
- The Collection Libraries Manager may be closed while an operation is in flight, triggering cancellation during teardown.

## Q&A

1. **Why is this needed?**
   - **Answer**: Without a visible cancellation status, users cannot tell whether a cancelled operation actually stopped, failed silently, or is still pending. Showing a transient status message closes this UX feedback gap.
2. **Should cancellation show a modal popup like errors do?**
   - **Answer**: No. Errors require user acknowledgment via a modal dialog, whereas cancellation is an expected control flow and should be communicated via a non-blocking, transient status notification in the details panel.
3. **What should happen if the user closes the dialog while an operation is cancelled?**
   - **Answer**: Cancellation during dialog close must complete cleanly without errors, crashes, or stray popups after the dialog is dismissed.
