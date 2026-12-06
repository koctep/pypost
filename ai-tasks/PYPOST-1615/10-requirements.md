# PYPOST-1615: Audit — test coverage and test quality

## Goals

PyPost relies on its automated unit, GUI (PySide6/Qt), and integration test suites as the primary
regression safety net across desktop workflows, headless services, and developer quality gates.
Since the previous test audit (`PYPOST-686`), the product and its verification infrastructure have
grown substantially across request execution, collections and libraries, MCP server capabilities,
worker cancellation lifecycles, Qt teardown hygiene, and parallel test execution. Without a fresh,
evidence-based assessment, coverage blind spots, flaky or order-dependent tests, incomplete UI
disposal, pre-existing baseline failures, or mismatches between local Make targets and CI quality
gates can erode release confidence and slow down engineering delivery.

This audit establishes an up-to-date, evidence-based assessment of PyPost's test coverage,
determinism, teardown hygiene, and Make/CI quality gates — measuring progress and drift relative to
the `PYPOST-686` baseline — so maintainers can remediate high-risk verification gaps and keep the
test suite trustworthy and fast.

## Programming Language

Python (audit and analysis; no production, test, script, or runtime configuration changes in scope;
deliverables are structured audit findings under `ai-tasks/PYPOST-1615/`, updated developer audit
documentation in Step 8, and follow-up Jira issues for remediation).

## User Stories

- As a **maintainer**, I want an accurate picture of current test coverage across critical product
  capabilities (request execution, collections/libraries, MCP servers, worker cancellation, and UI
  teardown) so I know where regressions could ship undetected.
- As a **developer**, I want clarity on test reliability, timeout marker enforcement
  (`@pytest.mark.timeout`), Qt widget disposal (`dispose_qt_root`), and any pre-existing baseline
  failures so local verification results are deterministic and easy to interpret.
- As a **CI and build owner**, I want to know whether Make test targets (`make test`,
  `make test-cov`, `make test-slow`), parallel test execution behavior, and CI test gates enforce
  consistent standards without silent skips, hangs, or parity gaps.
- As a **tech-debt owner**, I want prioritized audit findings and a clear delta comparison against
  the `PYPOST-686` baseline, backed by actionable follow-up Jira issues, so remediation work can be
  scheduled deliberately.
- As a **code reviewer**, I want clear evidence of teardown hygiene and testability patterns so new
  tests remain isolated, deterministic, and aligned with project conventions.

## Definition of Done

- [ ] Structured audit findings are documented under `ai-tasks/PYPOST-1615/` with an executive
  summary, explicit scope and out-of-scope boundaries, methodology summary, measured delta against
  `PYPOST-686`, prioritized findings, and remediation recommendations.
- [ ] Coverage assessment evaluates unit, GUI (PySide6/Qt), and integration layers with specific
  attention to critical paths: request execution, collections/libraries, MCP servers,
  cancellation/worker lifecycles, and UI teardown.
- [ ] Reliability and hygiene assessment evaluates test determinism, `@pytest.mark.timeout`
  compliance, Qt widget disposal (`dispose_qt_root`), and pre-existing baseline failures.
- [ ] Quality-gate assessment evaluates Make test targets (`make test`, `make test-cov`,
  `make test-slow`), parallel runner behavior, and CI test gates (including local vs CI parity).
- [ ] Each significant finding specifies priority/severity, affected capability area, business or
  verification impact, delta status relative to `PYPOST-686` (resolved, persistent, or new), and a
  high-level remediation direction without prescribing low-level implementation details.
- [ ] Follow-up Jira issues are created for actionable remediation items and linked from the audit
  deliverables.
- [ ] No production code, automated test files, build scripts, or CI definitions are modified during
  the audit.

## Task Description

**Problem:** The prior test coverage and quality audit (`PYPOST-686`, documented in
`doc/dev/test_audit.md`) established a baseline of 135 test modules, 1,423 fast-suite tests, ~88%
line coverage against a 70% CI gate, full timeout marker compliance, and 15 baseline test failures
across native Qt/server instability, baseline regression guards, environment-coupled Makefile checks,
and order-sensitive GUI tests. Since then, PyPost has expanded significantly in product scope and
test infrastructure (including parallel test execution, stricter Qt teardown/disposal patterns,
worker cancellation, library management, and additional MCP capabilities), while prior remediation
tickets may have resolved some risks and introduced or exposed others.

**Business intent:** Maintain high confidence in every release and pull request by verifying that
critical user and service workflows remain covered, test failures reflect real regressions rather
than flakiness or baseline drift, and Make/CI gates provide fast, reliable, parity-consistent
feedback.

### In Scope

- Unit, GUI (PySide6/Qt), and integration test coverage across the PyPost codebase, with focused
  evaluation of critical paths:
  - Request execution
  - Collections and libraries
  - MCP servers
  - Cancellation and worker lifecycle management
  - UI teardown
- Test reliability, determinism, and teardown hygiene:
  - Flaky, order-dependent, or environment-sensitive patterns
  - Timeout marker coverage and enforcement (`@pytest.mark.timeout`)
  - Qt widget disposal compliance and patterns (`dispose_qt_root`)
  - Pre-existing baseline failures across the suite
- Build and CI quality gates:
  - Make test targets (`make test`, `make test-cov`, `make test-slow`)
  - Parallel test runner behavior, isolation, and worker stability
  - CI test gates, coverage thresholds, and local-to-CI parity
- Baseline delta comparison against `PYPOST-686` (`doc/dev/test_audit.md` and `doc/dev/testability.md`
  context), capturing what improved, what persists, and what new risks emerged.
- Audit findings artifacts in `ai-tasks/PYPOST-1615/` and follow-up Jira issues for remediation.

### Out of Scope

- Modifying production application logic, test suites, test helpers, scripts, or CI workflows
  (strictly audit-only).
- Designing or implementing new tests, bug fixes, or refactors within this issue (handled via
  follow-up Jira issues).
- Runtime application performance benchmarking or security penetration testing (covered by sibling
  audits under epic `PYPOST-1612`).
- Manual exploratory QA outside automated verification gates.

## Functional Requirements

- The audit must measure and report overall and per-area automated test coverage across unit, GUI
  (PySide6/Qt), and integration suites, highlighting gaps below acceptable risk levels.
- The audit must specifically evaluate automated verification depth for critical product paths:
  request execution, collections/libraries, MCP servers, cancellation/worker lifecycles, and UI
  teardown.
- The audit must evaluate test determinism and teardown hygiene, including `@pytest.mark.timeout`
  compliance, consistent use of Qt widget disposal (`dispose_qt_root`), and isolation from shared or
  leaked state.
- The audit must inventory and triage any pre-existing baseline failures, distinguishing true
  regression-guard failures from environment, platform, or order-dependent instability.
- The audit must evaluate Make test targets (`make test`, `make test-cov`, `make test-slow`),
  parallel runner behavior (including batching, timeouts, and aggregation), and CI test gates for
  completeness and parity.
- The audit must compare observed metrics and risks against the `PYPOST-686` baseline to quantify
  suite growth, coverage movement, remediation closure, and newly emerging gaps.
- The audit must record prioritized findings in `ai-tasks/PYPOST-1615/` and produce actionable
  follow-up Jira issues for remediation.

## Non-Functional Requirements

- **Evidence-based accuracy:** All reported counts, coverage figures, failure observations, and
  gate behaviors must reflect direct verification results rather than assumptions.
- **Clarity and readability:** Findings must be understandable to contributors unfamiliar with
  every subsystem, clearly separating verified healthy areas from confirmed gaps.
- **Traceability:** Every finding must map to its affected capability area, cite its delta vs
  `PYPOST-686` where applicable, and link to resulting follow-up Jira issues.
- **Actionability:** Recommendations must be specific enough to scope follow-up Jira remediation
  tickets without prescribing low-level technical design.
- **Non-intrusiveness:** Audit execution must leave production code, tests, scripts, and CI
  configuration untouched.
- **Proportionality:** Audit depth must prioritize high-risk runtime paths (request execution, MCP,
  worker cancellation, Qt teardown) and merge-blocking quality gates.

## Constraints and Assumptions

- This is a Python codebase audit; no code fixes or test additions are permitted within
  `PYPOST-1615`.
- `PYPOST-686` (`ai-tasks/PYPOST-686/` and `doc/dev/test_audit.md`) and `doc/dev/testability.md`
  provide the historical baseline for delta comparison.
- Audit artifacts reside under `ai-tasks/PYPOST-1615/` in accordance with the Top-Down workflow;
  developer documentation updates are deferred to Step 8, and follow-up Jira Debt issues are
  handled in Step 7 / closeout.
- Step 1 defines business goals, scope, and acceptance criteria only; inspection plans and
  execution methodology belong in Step 2 and Step 4 respectively.
- Local test execution environment characteristics (such as OS, Python version, and headless Qt
  platform settings) are noted explicitly wherever they could differ from CI runner environments.

## Main Entities and Interactions (Business View)

| Entity | Description |
| --- | --- |
| Fast test suite (`make test`) | Primary developer and CI regression suite running non-slow tests via the parallel runner. |
| Coverage gate (`make test-cov`) | Fast suite execution coupled with line-coverage measurement against CI thresholds. |
| Slow verification suite (`make test-slow`) | Extended verification including packaging/wheel validation and slow-marked tests. |
| Parallel test runner | Orchestration layer distributing test execution across workers with bounded timeouts. |
| Critical path coverage | Automated verification depth across request execution, collections/libraries, MCP servers, worker cancellation, and UI teardown. |
| Timeout compliance (`@pytest.mark.timeout`) | Per-test execution ceiling preventing hung tests in local and CI runs. |
| Qt disposal hygiene (`dispose_qt_root`) | Deterministic teardown practice preventing leaked Qt widgets, timers, and cross-test instability. |
| Pre-existing baseline failures | Tests failing on the clean baseline due to guard drift, platform coupling, or flakiness. |
| CI test gates | Automated merge-validation checks enforcing tests, coverage, timeouts, logs, and lint rules. |
| `PYPOST-686` baseline & delta | Prior test audit findings and metrics used to measure improvement or regression over time. |
| Audit finding & follow-up issue | Prioritized verification risk paired with a tracked remediation ticket in Jira. |

**Interaction overview (business):**

1. Developers and CI pipelines rely on Make test targets (`make test`, `make test-cov`,
   `make test-slow`) and the parallel runner to execute unit, GUI, and integration tests reliably.
2. Timeout markers (`@pytest.mark.timeout`) and Qt disposal hygiene (`dispose_qt_root`) keep
   individual tests bounded and isolated so parallel and sequential runs stay deterministic.
3. Coverage across critical product paths and enforcement via CI test gates determine whether
   regressions are caught before merge.
4. Comparing current suite health against `PYPOST-686` highlights resolved risks, persistent
   baseline failures, and new gaps, driving prioritized findings and follow-up Jira tickets.

## Acceptance Criteria (Audit Deliverables)

| ID | Criterion |
| --- | --- |
| AC-1 | Audit artifacts exist under `ai-tasks/PYPOST-1615/` with an executive summary, explicit scope/out-of-scope boundaries, and prioritized findings. |
| AC-2 | Coverage assessment reports current unit, GUI (PySide6/Qt), and integration coverage and evaluates critical paths (request execution, collections/libraries, MCP servers, cancellation/worker lifecycle, UI teardown). |
| AC-3 | Reliability and hygiene assessment evaluates determinism, `@pytest.mark.timeout` compliance, `dispose_qt_root` Qt widget disposal usage, and any pre-existing baseline failures. |
| AC-4 | Quality-gate assessment evaluates `make test`, `make test-cov`, `make test-slow`, parallel runner behavior, and CI test gates (including local vs CI parity). |
| AC-5 | Delta comparison against `PYPOST-686` (`doc/dev/test_audit.md`) documents changes in scale, coverage, baseline failures, and remediation status of prior findings. |
| AC-6 | Each significant finding specifies priority/severity, affected capability area, verification/business impact, and high-level remediation direction. |
| AC-7 | Follow-up Jira issues are created for actionable remediation items and linked from the audit artifacts. |
| AC-8 | Production code, test suites, build scripts, and CI workflows remain unmodified throughout the audit. |

## Q&A

| Question | Answer |
| --- | --- |
| Why re-audit test coverage and quality after `PYPOST-686`? | Since `PYPOST-686`, PyPost added new capabilities (libraries/collections, expanded MCP servers, worker cancellation) and new test infrastructure (parallel runner, `dispose_qt_root` teardown hygiene), requiring a fresh health check and delta comparison. |
| Will `PYPOST-1615` fix failing tests or add missing coverage? | No. `PYPOST-1615` is strictly an audit and analysis task; remediation fixes and new tests are tracked as follow-up Jira issues. |
| How are `doc/dev/test_audit.md` and `doc/dev/testability.md` used? | `doc/dev/test_audit.md` (`PYPOST-686`) provides the historical audit metrics and risk baseline for delta comparison, while `doc/dev/testability.md` frames expected testability and teardown seams; updating dev docs occurs in Step 8. |
| What makes a test failure a "baseline failure" in this audit? | Any failure observed on an unmodified repository checkout under standard Make test targets, whether caused by environment coupling, baseline guard drift, or flaky/order-dependent state. |
| Who uses the audit outputs? | Maintainers, developers, CI owners, and tech-debt owners planning test stabilization and coverage investments under epic `PYPOST-1612`. |
