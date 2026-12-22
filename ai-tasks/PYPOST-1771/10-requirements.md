# PYPOST-1771 — Replace polling delays and explain skipped modules

## Goals

Give developers predictable test completion, clear timeout failures and a way
to recover coverage hidden by environment-dependent skips.

## User stories

- As a test author, I want checks to continue when the expected state becomes
  observable and fail within a known deadline when it never arrives.
- As a maintainer, I want to know why each audited module skips and how to
  exercise its coverage.

## Task description

Review Python tests that poll with sleeps or fixed Qt waits. Preserve the
meaning of intentional timing scenarios and distinguish them from polling.
Account for the six modules in PYPOST-1615 finding F-P3-02.

## Definition of done

- Replace applicable polling delays with bounded checks of observable state.
  Verify both success and timeout behavior.
- Identify retained delays and explain their purpose. Preserve isolation,
  responsiveness and 100% explicit timeout marker coverage.
- For each audited module document its skip trigger and enablement steps,
  or explain how the skip was removed.
- Run `make test`, `make test-cov` and `make lint` with no new failures
  relative to the baseline.

## Q&A

**When is a delay intentional?** Elapsed time can be part of the scenario,
for example when a test simulates slow work or verifies a deadline.
