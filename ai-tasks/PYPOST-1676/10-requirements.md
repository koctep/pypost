# PYPOST-1676 — Plan the MCP reverse proxy audit

## Goals

Give sprint 2137 a complete set of independently verifiable work items for
[PYPOST-1670](https://pypost.atlassian.net/browse/PYPOST-1670).
Maintainers need evidence of which proxy workflows clients can rely on.
The existing tests cover only part of the transport matrix.

## User Stories

- As a contributor, I can select a focused audit issue and tell what evidence will satisfy it.
- As a sprint lead, I can trace every audit requirement to estimated work in the active sprint.

## Definition of Done

- Each new PYPOST Story or Debt has distinct scope, testable acceptance criteria,
  and a Fibonacci estimate of at most 8 story points in the story point estimate field.
- Together the children cover the scope below and account for existing work in
  PYPOST-1105, PYPOST-1577 and PYPOST-1580 without duplicating it.
- Before closing this task, verify through JQL that every new key belongs to
  parent PYPOST-1670 and active sprint 2137. Reconcile returned keys and estimates
  against the complete creation list. Preserve all assignees.

## Task Description

Use Markdown for planning records. This task covers Jira decomposition only.
Child issues own audit execution and must collectively address the following outcomes.

- Exercise every Streamable HTTP and SSE ingress and upstream pairing in thread
  and process modes with deterministic local services and real connections.
- Verify capabilities, tools, prompts, resources, large results and errors.
  Characterize session continuity, cursors, templates, notifications and cancellation.
- Check authorization, configuration changes, failure recovery and secret handling
  using synthetic credentials without external services.
- Assess concurrent load, instance isolation, shutdown, restart and cleanup.
  Compare direct and proxied performance under repeatable conditions.
- Provide reproducible CI instructions, machine-readable results, a compatibility
  matrix, documented limitations and minimal reproductions linked to defect tickets.

## Q&A

**Does an unsupported workflow imply a required proxy change?**

No. The audit distinguishes limitations from defects. Design changes require separate decisions.
