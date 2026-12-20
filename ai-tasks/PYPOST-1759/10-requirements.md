# PYPOST-1759 Consistent library messages and confirmations

**Programming language:** Python

## Goals

Library messages can drift from application conventions when each action owns
its own wording and buttons. Give maintainers one place to manage these prompts
while preserving what users see and how they respond.

## User Stories

- As a library user, I want the same validation, completion and failure feedback
  when I clone a library or publish changes.
- As a library manager, I want to see why an action is unavailable and whether
  copying a path worked.
- As a user protecting local files, I want disconnect and delete to require
  an affirmative choice. Accepting the default should decline both actions.

## Definition of Done

1. Preserve all 24 messages, including their type, title, exact text, available
   buttons and default selection. Both confirmations default to **No**.
2. Cover three validation warnings, ten completed operations, five operation
   failures, one copied path, three unavailable actions and two confirmations.
3. Record and verify these outcomes before changing the application. The same
   tests pass unchanged afterward. An automated check enforces shared ownership.
4. Existing failure handling and logging remain unchanged. Current audit figures
   reflect the new ownership. No quality limits are raised. Existing secrecy tests
   pass unchanged, and the full suite has no new failures.
5. Tests use explicit timeouts, bounded waits and verified expected error logs.

## Task Description

The scope covers commit and push validation, cloning and library management.
The same operation results, paths, restrictions and confirmation choices must
produce the same feedback and action outcomes. Error handling policy and other
application dialogs are outside scope. See the [roadmap](00-roadmap.md) for
the migration boundaries and verification order.

## Q&A

**Why capture existing behavior first?** The exact wording and default choices
are part of the current interface. Recording them first makes any unintended
change visible, especially for destructive actions.
