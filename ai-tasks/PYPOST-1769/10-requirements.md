# PYPOST-1769 — Reduce Makefile smoke suite CPU

## Goals

Reduce repeated dependency setup so contributors spend less CPU validating
changes while retaining confidence in real installation behavior.

## User stories

- As a contributor, I need fast feedback on target selection and installation.
- As a CI maintainer, I need independent workspaces and reliable timeout
  limits when multiple workers run concurrently.

## Task description

The Python test scope covers four Makefile suites for target filtering,
test installation, test stamp idempotency and OpenTelemetry stamp idempotency.
Each workspace owns its writes. Dependency setup may be reused across runs.
Retain existing parallel timeout safeguards coordinated with PYPOST-1555.

## Definition of done

- Reduce total user plus system CPU by at least 40% for the same 16 passing
  cases under equivalent host and cache conditions. Report both measurements.
- Preserve real installations, bare environments and marker filtering.
  Verify current stamps skip installation and missing or stale stamps trigger
  it for both dependency sets. Prevent cross-workspace contamination.
- Pass `make test`, `make test-cov` and `make lint` with explicit timeout
  markers covering 100% of tests.

## Q&A

**What is the budget?** The baseline was 13.966 user seconds plus 4.212
system seconds. The target is at most 10.9068 CPU seconds from 18.178 seconds.
