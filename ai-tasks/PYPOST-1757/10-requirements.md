# PYPOST-1757 Make worker and WebSocket failures diagnosable

**Programming language:** Python

## Goals

Unexpected errors currently look like routine cleanup or unavailable certificate
details. Developers need to locate defects while users retain reliable worker
monitoring, restarts and message processing. Worker data may contain secrets.

## User Stories

- As a user, I want worker shutdown and concurrent cleanup to tolerate resources
  that have already closed, so other workers remain monitored.
- As an operator, I need a failed restart to leave the restarting state and identify
  the failure location without exposing message contents.
- As a developer, I need to distinguish unavailable certificate information and
  invalid close requests from programming mistakes.

## Definition of Done

1. Each of six worker cleanup operations and three WebSocket fallbacks handles its
   agreed errors and surfaces unexpected ones. Tests prove both outcomes per site.
   Unexpected forced termination failures reach the supervisor log.
2. Malformed entries retain existing handling. Unexpected decoding and callback
   failures identify the failing function, exclude secret messages and allow the
   reader to process subsequent messages.
3. Both restart failure paths record tracebacks, preserve existing message wording
   and complete failure handling. Tests verify the failing function in each changed log.
4. The supervisor retains 13 justified broad handlers and WebSocket transport retains
   none. Automated checks cover both. No broad handlers are added and the application
   total stays at or below 204.
5. Existing secrecy tests pass unchanged. Quality gates pass without raised limits
   and the full suite has no new failures. New tests have time limits and bounded waits.

## Task Description

The supervisor manages worker processes, communication channels and restart state.
Shutdown and monitoring can release the same channel concurrently. This expected race
must leave monitoring available. WebSocket connections may close with an invalid
value, and certificate metadata can become unavailable after deletion or invalid
input. Preserve the existing fallback in those cases. See the [roadmap](00-roadmap.md)
for exact site boundaries and verification.

## Q&A

**Why limit scope?** PYPOST-1756 supplied shared diagnostics. This work covers two
restart sites in PYPOST-1654 and precedes PYPOST-1626. General isolation of unrelated
monitor failures belongs to PYPOST-1735.
