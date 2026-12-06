# PYPOST-1523: Zombie thread tracking and reaper registry for timed-out workers

## Goals

PyPost uses bounded teardown deadlines when cancelling background workers (such as import dialogs, library operations, and local server workers) so the user interface remains responsive and never freezes indefinitely. When a background worker fails to terminate before its teardown deadline expires, the UI currently abandons its reference to that worker so the dialog or operation can close.

From a business and operational reliability perspective, this creates three problems:

1. **Silent resource accumulation**: In long-running desktop sessions where users repeatedly cancel unresponsive network or external-tool operations, unjoined ("zombie") workers remain alive in the background without visibility or lifecycle ownership.
2. **Lack of operational diagnostics**: When a worker hangs beyond its teardown deadline, only a single timeout warning is emitted at the moment of abandonment. Operators and developers have no ongoing visibility into whether the worker eventually finished on its own or remained stuck indefinitely.
3. **Unclean application exit**: Upon application shutdown, there is no centralized final pass to wait for, reap, or report any remaining tracked background workers before the process exits.

The goal of this task is to introduce centralized tracking, periodic visibility, and exit-time lifecycle cleanup for timed-out background workers while preserving responsive, non-blocking UI teardown.

## User Stories

1. **Desktop Application User**: As a user cancelling a slow or unresponsive background operation, I want the dialog or action to remain responsive when the teardown deadline expires, while ensuring the application still tracks and cleanly shuts down any lingering background work when I exit PyPost.
2. **Developer / Support Engineer**: As a developer or support engineer diagnosing hung operations or resource growth in long-running sessions, I want periodic warning diagnostics for still-running timed-out workers and automatic cleanup notices once they finish, so I can distinguish transient slow drains from permanently stuck workers.
3. **Application Lifecycle Owner**: As the application shutdown coordinator, I want a bounded final cleanup pass over any remaining timed-out workers during application exit so lingering threads are joined if possible and any still-unresponsive workers are explicitly reported before process termination.

## Definition of Done

- **Programming language**: Python.
- Timed-out background workers that fail to finish within their teardown join deadline are automatically retained in a central tracking registry rather than being silently dropped.
- Workers that subsequently terminate on their own are detected, joined/reaped, and removed from the active tracked set so references are not held indefinitely.
- While tracked workers remain alive, periodic warning messages are logged at a controlled interval identifying the lingering workers and their elapsed lifetime.
- Registering, inspecting, reaping, and cleaning up tracked workers are safe under concurrent access from UI and background contexts.
- During application exit/shutdown, a bounded final cleanup pass attempts to reap all remaining tracked workers and logs a clear summary of any workers that still could not be joined before exit.
- Normal (non-timed-out) worker teardown behavior and UI responsiveness remain unaffected.
- All automated quality and verification gates pass without regressions.

## Task Description

### Problem Statement

In PyPost (`PYPOST-1453` follow-up debt), cooperative cancellation and bounded worker joins release the UI after a short deadline when a worker is unresponsive. Once the caller drops its reference to the worker, the still-running worker becomes untracked ("zombie"). Over repeated cancellations in a desktop session, these abandoned workers can accumulate silently and are not accounted for during application shutdown.

### Functional Requirements

1. **Timed-Out Worker Registration**:
   - Whenever a bounded worker join expires with the worker still alive, the worker must be registered in a central tracking registry with identifying metadata (such as worker name and registration timestamp).
   - Duplicate registrations of the same active worker must be handled idempotently without creating duplicate tracking entries.
2. **Periodic Reaping and Warning Diagnostics**:
   - Tracked workers must be periodically checked to determine whether they have finished running.
   - Workers that have finished must be finalized/reaped and removed from the registry, releasing their references.
   - Workers that remain alive across check intervals must emit periodic warning logs containing diagnostic context (e.g., worker name and how long it has been lingering) without flooding logs on every tight polling loop.
3. **Application Exit Cleanup**:
   - During application shutdown, the registry must perform a final bounded cleanup pass to wait for and reap any remaining tracked workers.
   - Periodic background monitoring must stop cleanly during shutdown so no background checks outlive application teardown.
   - Any workers that remain alive after the shutdown cleanup budget expires must be logged clearly before the application finishes exiting.
4. **Inspection and Observability**:
   - The registry must expose the current count/state of tracked zombie workers so lifecycle owners and diagnostics can inspect whether any timed-out workers are currently active.

### Non-Functional Requirements

- **Responsiveness**: Registering a timed-out worker must be non-blocking so UI teardown returns immediately after the join deadline expires.
- **Thread Safety**: All registry operations (registration, reaping, status inspection, shutdown cleanup) must be safe for concurrent invocation.
- **Bounded Shutdown**: Application exit cleanup must honor a bounded time budget so a permanently hung native/network call cannot hang application exit indefinitely.
- **Resource Hygiene**: Completed workers must be released promptly so the registry itself does not leak memory over long sessions.
- **No Unbounded Log Spam**: Periodic warnings must be rate-limited to a sensible interval.

### Constraints and Assumptions

- **Implementation Language**: Python (consistent with the PyPost codebase).
- **Scope Boundaries**:
  - In scope: Central zombie worker tracking, periodic reaping and warning diagnostics, integration with bounded worker join timeouts, and bounded cleanup during application exit.
  - Out of scope: Force-killing OS threads (unsafe in Python/Qt), redesigning individual worker cancellation protocols, or modifying unrelated pre-existing test debt.
- **Compatibility**: Must work uniformly across all worker types supported by PyPost's bounded join mechanism (standard Python threads, Qt worker threads, and test doubles).

### Main Entities and Interactions (Business Domain)

- **Timed-Out Worker**: A background unit of work that exceeded its teardown join deadline and remains alive after the caller moved on.
- **Zombie Worker Registry**: The central lifecycle owner that holds references to timed-out workers, tracks their elapsed linger duration, reaps finished workers, and emits periodic warnings.
- **Reaper / Periodic Monitor**: The recurring check that sweeps tracked workers to reclaim finished ones and warn on persistent ones.
- **Application Shutdown Coordinator**: The application exit lifecycle owner that triggers final bounded cleanup and stops periodic monitoring when PyPost exits.

## Q&A

1. **Why is this needed if timed-out threads already stop when the OS process exits?**
   - In long-running desktop sessions, users may cancel multiple unresponsive operations hours before closing the app. Without tracking, those threads accumulate silently with no diagnostic warnings, no reference cleanup when they eventually finish, and no visibility during application shutdown.
   - Source: `ai-tasks/PYPOST-1453/60-tech-debt.md` (Performance Concerns #2 and Follow-up Item #3).

2. **Should the application force-terminate hung worker threads?**
   - No. Force-killing threads is unsafe and can corrupt shared state or native Qt/Python internals. The registry tracks, warns on, and reaps workers cooperatively within bounded deadlines.

3. **Does this change the existing UI teardown deadline for responsive cancellation?**
   - No. Callers still return promptly when their join deadline expires; the timed-out worker is handed off to the registry rather than blocking the UI further.
