# PYPOST-1677 — Plan test suite improvements

## Goals

Give the team independently verifiable units of work to reduce test runtime
and maintenance effort while preserving regression coverage.

## User stories

- As a maintainer, I want focused issues with measurable outcomes so I can
  deliver and review each improvement separately.
- As a sprint lead, I want every estimate visible under the epic and in the
  active sprint so I can track scope and progress.

## Definition of done

- Create focused PYPOST Debt or Story issues covering all PYPOST-1644 outcomes.
- Give each issue independent acceptance criteria and an estimate of at most
  eight story points, preferring five or fewer.
- Verify through JQL that every new key belongs to epic PYPOST-1644 and
  active sprint 2138 alongside PYPOST-1677 before closing this story.

## Task description

The epic covers reducing setup CPU by at least 40% across four smoke suites,
consolidating stable regression and documentation checks, replacing polling
delays, explaining all six skipped modules and modernizing legacy test classes
incrementally. Preserve passing test, coverage and lint checks and 100% timeout
marker compliance across delivery. The child issues own those test changes.
The planning record uses Markdown. Assignees remain unchanged.

## Q&A

**What completes this story?** Verified sprint placement and epic linkage for
the full estimated issue set. Track delivery separately under each child.
