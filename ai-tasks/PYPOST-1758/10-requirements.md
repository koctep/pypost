# PYPOST-1758 Distinguish broken library files from unexpected faults

**Programming language:** Python

## Goals

A programming fault can look like missing library content or a blocked operation.
Failed server starts can also leave operators without a location for the fault.
Preserve useful recovery from damaged data while making unexpected failures
diagnosable without exposing sensitive data.

## User Stories

- As an operator, I need every server checked even when an earlier library is damaged.
- As a library user, I want a completed pull, branch switch or clone to retain its
  success indication when the refreshed library is unreadable.
- As a developer, I need the failing function and server context without secret
  payloads or exception messages.

## Definition of Done

1. Invalid typed YAML values and excessive YAML or JSON nesting become recognizable
   manifest or collection errors. Test every agreed input for both readers using
   the [roadmap matrix](00-roadmap.md).
2. A damaged first manifest or collection marks its server unresolved and permits
   the next check. Missing or damaged files leave the server table usable.
3. Refreshing a malformed manifest reports no manifest without raising. Completed
   pulls and branch switches still report success. A status failure leaves a
   visible error on its row.
4. An unexpected preflight defect prevents the pull or branch switch. The worker
   reports failure. Unexpected cleanup errors after clone deletion surface and
   the user can still remove the library row.
5. Refresh failures stay isolated by server. Reconfiguration failures preserve
   recovery of the previous server. Status wording stays unchanged. Each changed
   diagnostic identifies the failing function without revealing a secret message.
6. Each narrowed operation has tests for expected and unexpected failures.
   Existing secrecy tests pass unchanged. Ten broad handlers remain in the
   registry and 14 in the presenter. Both limits are tested, no broad handler
   is added and the application stays at or below 204.
7. New tests have explicit timeouts and bounded waits. No quality limit rises
   and no new full-suite failures appear.

## Task Description

A server references a collection within a library described by a manifest.
Library refresh and server checks share these files. Invalid input should affect
only the relevant library or reference. Failures before a change must prevent
unsafe work. Failures after a change must preserve accurate completion information
and a path to recovery.

## Q&A

**What is outside scope?** Other library callers retain their behavior.
PYPOST-1756 supplied shared diagnostics. This task covers one PYPOST-1654
site and precedes PYPOST-1626.
