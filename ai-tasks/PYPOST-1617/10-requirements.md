# PYPOST-1617: Audit — observability and logging

## Goals

The last observability and logging audit (`PYPOST-688`, June 2026) looked at a much smaller
product. At that time it found `47` modules with loggers, `331` `logger.*` calls, `31` Prometheus
instruments, and a test `ERROR` log allowlist of `72` (+ `5` margin). It explicitly left
OpenTelemetry out of scope. Since then PyPost has added a headless daemon, Git-backed library
management, multi-server MCP supervision with worker processes, WebSocket sessions, agent
automation, an OpenTelemetry metrics backend (`pypost/core/metrics_otel.py`), and a
settings-driven log level. A quick Step 1 count finds about `179` modules that create a logger
and about `1,379` `logger.*` calls, and the test `ERROR` allowlist is now `195` (+ `5`). These
are indicators only; Step 4 recounts them.

The sibling audits under epic `PYPOST-1612` each found observability problems and passed the
policy questions to this task without deciding them:

- `PYPOST-1616` left the `ERROR` vs `WARNING` severity policy to `PYPOST-1617`.
- `PYPOST-1614` left log-sink hygiene, the `DEBUG` logging policy, `MetricsRegistry` label
  hygiene, and the operational posture of the `/metrics` endpoint to `PYPOST-1617`.
- `PYPOST-1615` left runtime log-severity hygiene, which drives the test `ERROR` allowlist, to
  `PYPOST-1617`.

Without a refreshed audit, the following risks stay invisible:

- Operators and maintainers cannot rely on logs and metrics to explain failures, cancellations,
  and timeouts in production runs.
- Log volume and severity drift make real errors hard to find and keep the test `ERROR`
  allowlist high.
- Sensitive values can reach log sinks or metric labels that no one has reviewed as a whole.
- Metrics can be missing for newer components or can be left unflushed when the application
  shuts down.

This audit gives maintainers, operators, and product owners an evidence-based, current view of
PyPost observability and logging, measured against `PYPOST-688`. The result is prioritized
follow-up Jira issues that do not duplicate work already ticketed by the sibling audits.

## Programming Language

Python. This is a strictly read-only audit and analysis task. No production, test, script, or
runtime configuration changes are in scope. Deliverables are structured Markdown findings under
`ai-tasks/PYPOST-1617/`, a refreshed developer audit summary (deferred to Step 8), and follow-up
Jira issues for remediation (Step 7 / closeout).

## User Stories

- As an **operator** running the desktop app, the daemon, or MCP servers, I want failure,
  cancellation, and timeout events to be logged with enough context at the default production
  log level, so I can diagnose problems without first re-running at `DEBUG`.
- As a **maintainer**, I want to know how well the codebase follows the documented
  `snake_case_event key=value` log convention and the event catalog, so new code follows one
  format and logs can be searched predictably.
- As a **developer**, I want a clear policy for when to use `DEBUG`, `INFO`, `WARNING`, and
  `ERROR`, and for limiting repeated log events, so expected conditions do not look like errors
  and noisy loops do not flood the logs.
- As a **security reviewer**, I want to know which log, alert, activity, and metric sinks can
  carry sensitive fields, and whether redaction is applied the same way everywhere, so policy gaps
  are found once and are not re-ticketed after `PYPOST-1614`.
- As a **monitoring user** scraping Prometheus or exporting through OpenTelemetry, I want the
  metrics inventory, label hygiene, and the documented metric list to match what the application
  emits, and metrics to be flushed and shut down cleanly, so dashboards and alerts are accurate.
- As a **CI and quality-gate owner**, I want runtime severity hygiene connected to the test
  `ERROR` log allowlist, so the allowlist can be lowered over time without hiding real failures.
- As a **tech-debt owner**, I want a measurable delta against `PYPOST-688` and prioritized
  follow-up Jira issues that are deduplicated against the sibling audits' tickets, so
  observability work can be scheduled.

## Definition of Done

- [ ] Structured audit findings are recorded under `ai-tasks/PYPOST-1617/`. They contain an
  executive summary, explicit scope and non-goals, a methodology summary, a `PYPOST-688` delta,
  prioritized findings, and remediation directions that can be read without local repository
  context.
- [ ] Logging configuration, structured format conformance, severity policy, rate limiting, and
  sensitive-field redaction are assessed across `pypost/` for the GUI, daemon, Git, and MCP
  components.
- [ ] Prometheus and OpenTelemetry metrics coverage, label hygiene, documentation alignment, and
  lifecycle and shutdown behavior are assessed.
- [ ] Failure, cancellation, and timeout diagnostics are assessed for actionability in production
  runs (default log level) and in debug runs.
- [ ] Every observability item that a sibling audit deferred to `PYPOST-1617` is either resolved
  as a finding or explicitly marked as covered by an existing ticket.
- [ ] Actionable remediation items are tracked as follow-up Jira issues linked from the audit
  deliverables. They do not duplicate tickets created by `PYPOST-1613`–`PYPOST-1616`.
- [ ] Production code (`pypost/`), automated tests (`tests/`), helper scripts (`scripts/`), build
  files, and CI workflows stay unmodified for the whole task. `doc/` stays unmodified through
  Step 7, and the developer audit summary is refreshed only in Step 8.

## Task Description

**Problem:** PyPost's observability surface has grown a lot since `PYPOST-688`:

- A second metrics backend (OpenTelemetry) was added.
- New long-running components (daemon, multi-server MCP supervisor and worker processes, Git
  library operations, WebSocket sessions, agent automation) were added.
- There are several process entry points that each configure logging.
- The test `ERROR` log allowlist has more than doubled.

Three completed sibling audits found individual logging defects. They ticketed the concrete code
fixes and deferred the cross-cutting policy questions to this task. No one has re-audited
observability and logging as a whole.

**Business intent:** Make PyPost diagnosable in production. Failures should be explained by
logs and metrics. Log severity and volume should carry real signal. Sensitive data should be kept
out of every telemetry sink. Metrics should be complete and should shut down cleanly. Remaining
gaps should be turned into prioritized, schedulable, non-duplicated backlog work.

### In Scope

- **Logging configuration and level control:** how each process entry point (desktop GUI,
  headless daemon, MCP worker process, agent and headless MCP runners) configures logging. This
  covers the default production level, settings-driven level changes, and how consistent the
  production and debug runs are.
- **Structured log format:** conformance to the `snake_case_event key=value` convention in
  `doc/dev/logging.md`, the remaining legacy message patterns, and whether the documented event
  catalog covers what the code emits.
- **Log severity policy:** when `DEBUG`, `INFO`, `WARNING`, `ERROR`, and exception-with-traceback
  logging are used, with the `ERROR` vs `WARNING` decision for expected versus unexpected
  failures. This item was deferred by `PYPOST-1616` and `PYPOST-1615`.
- **Log volume and rate limiting:** whether repeated or high-frequency events are bounded. This
  covers retry loops, heartbeats and supervision loops, streaming, polling, and periodic warnings.
- **Sensitive-field redaction across sinks:** application logs, the `DEBUG` logging policy, the
  alert log file and webhooks, the MCP activity log, Git and subprocess diagnostics, and metric
  labels. The question is whether one redaction policy applies the same way to every sink.
- **Metrics coverage and hygiene:** the Prometheus registry and OpenTelemetry tracker
  (`pypost/core/metrics_*.py`). This covers instrument inventory, coverage of the GUI, daemon,
  Git, and MCP components, parity between the two backends, label cardinality and label content,
  and alignment with `doc/prometheus_monitoring.md`.
- **Metrics lifecycle and shutdown:** startup and failure behavior of the metrics server, flush
  and shutdown of the OpenTelemetry backend, behavior in daemon and headless runs, and the
  operational posture of the `/metrics` endpoint.
- **Failure, cancellation, and timeout diagnostics:** whether these events are actionable across
  the GUI, daemon, Git, and MCP components. This covers the context carried in each event
  (operation, component, identifiers, duration, outcome), what is visible at the default
  production level versus `DEBUG`, and diagnostics that bypass the log sinks.
- **Baseline delta against `PYPOST-688`:** growth, the closure status of `PYPOST-688` follow-ups
  (`R-P1-001`–`R-P3-004`), and new surfaces that `PYPOST-688` did not cover (OpenTelemetry,
  daemon, Git library, multi-server MCP, agent).
- **Deliverables:** structured audit findings in `ai-tasks/PYPOST-1617/`, prioritized follow-up
  Jira issues (Step 7 / closeout), and a refreshed developer observability audit summary (Step 8).

### Delta Context vs `PYPOST-688`

`PYPOST-688` (summarized in `doc/dev/observability_audit.md`) recorded the following:

- `47` modules with loggers and `331` `logger.*` calls (`INFO` `124`, `DEBUG` `108`, `ERROR` `51`,
  `WARNING` `46`), `31` Prometheus instruments, `5` `print()` calls in `pypost/`, and a test
  `ERROR` allowlist baseline of `72` (+ `5`).
- A hardcoded `INFO` root log level (later remediated in `PYPOST-743`), `print()` in config paths
  (`PYPOST-742`), and resolved URLs in HTTP client `ERROR` logs (`PYPOST-741`).
- `12` follow-ups (`R-P1-001`–`R-P3-004`). Some of them, such as sanitizing the alert endpoint in
  application logs, splitting the metrics registry by domain, sanitizing the MCP activity
  `detail` field, and publishing a metrics inventory, still need their closure status verified.
- OpenTelemetry, external log aggregation, and metrics cardinality analysis were out of scope.

`PYPOST-1617` re-measures every continuing dimension, verifies which `PYPOST-688` follow-ups are
closed, partially closed, persistent, or regressed, and extends the scope to OpenTelemetry,
rate limiting, metrics lifecycle and shutdown, and the actionability of failure, cancellation,
and timeout diagnostics.

### Cross-Boundary Coordination with Sibling Audits (`PYPOST-1612`)

This task is part of Code Audit epic `PYPOST-1612`. It cross-references the findings and tickets
listed below and does not re-ticket them. It owns only the observability-policy residue that
those audits deferred.

| Sibling audit | Already found or ticketed there (cross-reference only) | Deferred to `PYPOST-1617` |
| --- | --- | --- |
| `PYPOST-1613` (architecture) | `MetricsTrackerProtocol` optional-guard regressions → `PYPOST-1625` (`TD-5`); uncapped `metrics_registry.py` and `metrics_otel.py` growth → `PYPOST-1626` (`TD-6`). | No policy deferred. Metrics wiring and composition are context only. |
| `PYPOST-1614` (security) | `HTTPClient` `hidden_keys` gaps, `CurlGenerator` / `MCPClientService` / worker log leaks, alert and metric `request.url` → `PYPOST-1632` (`TD-6`). Git argument, output, and environment scrubbing → `PYPOST-1628` (`TD-2`). `/metrics` and MCP HTTP/SSE authentication → `PYPOST-1630` (`TD-4`). `MCPProxyServerImpl` `_record_proxy_activity` omitting `extra_secrets` (values reach the MCP activity log), raw exception text in proxy error logs, and raw `str(e)` in MCP error responses → `PYPOST-1631` (`TD-5`; `F-P1-006`, `F-P2-006`). | Log-sink hygiene as a whole, the `DEBUG` logging policy, correlation of events across components, `MetricsRegistry` label hygiene, and the operational posture of `/metrics`. |
| `PYPOST-1615` (testing) | Local and CI wiring of `verify_test_log_guardrails.py` → `PYPOST-1635` (`TD-1`). Lowering the test `ERROR` allowlist (`195` + `5`) and burning down high-signal test lint → `PYPOST-1645` (`TD-10`). | The runtime `ERROR` vs `WARNING` severity hygiene that decides how far the allowlist can be lowered. |
| `PYPOST-1616` (code quality) | `22` broad-catch `logger.error` calls without traceback, unlogged `LibraryOperationWorker` failures, `4` dialog-only error paths, and the silent `LibraryConnectionStore` diagnostics → `PYPOST-1654` (`TD-9`). Catch narrowing → `PYPOST-1655` (`TD-10`). Non-uniform join-timeout and zombie logging → `PYPOST-1649` (`TD-4`). Native `QThread` aborts that bypass logging → `PYPOST-1646` (`TD-1`). Supervisor lock-held stalls → `PYPOST-1647` (`TD-2`). | The `ERROR` vs `WARNING` severity policy. |

Remaining sibling audits (`PYPOST-1618` performance, `PYPOST-1619` documentation and ADR
alignment, `PYPOST-1620` dependencies) own runtime performance profiling, documentation alignment
outside observability, and third-party dependency risk. If this audit finds something in those
areas, it notes it as a cross-reference and does not audit it further.

### Explicit Non-Goals (Out of Scope)

- **No code or configuration changes:** no edits to `pypost/`, `tests/`, `scripts/`, build files,
  or CI workflows. All remediation goes into follow-up Jira issues.
- **No Step 1–7 documentation edits:** `doc/` is not edited before Step 8. Follow-up Jira issues
  are created in Step 7 / closeout, not during requirements gathering.
- **No re-ticketing of sibling findings:** the defects listed in the coordination table are
  cross-referenced, not re-audited or re-ticketed. New findings in the same files are allowed
  only when they describe a different defect.
- **No security re-audit:** secret storage, authentication and authorization of endpoints, and
  transport security belong to `PYPOST-1614`. This audit covers redaction policy and consistency
  across sinks only.
- **No test-harness re-audit:** test coverage, determinism, and guardrail-script wiring belong to
  `PYPOST-1615`.
- **No performance benchmarking:** measuring metrics or logging overhead under load belongs to
  `PYPOST-1618`. Label cardinality is assessed by review only.
- **No new telemetry design:** distributed tracing, external log aggregation, and dashboard or
  alert-rule authoring are not designed or built here. Gaps can be recorded as findings.
- **No low-level remediation designs or code patches:** recommendations must be specific enough
  to scope Jira tickets, without prescribing implementation code.

## Functional Requirements

- **FR-1 (Logging Configuration and Level Control):** The audit must evaluate how every PyPost
  process entry point (desktop GUI, headless daemon, MCP worker process, agent and headless MCP
  runners) configures logging. It must cover the default production level, settings-driven level
  changes, output format, and consistency between entry points and between production and debug
  runs.
- **FR-2 (Structured Log Format Conformance):** The audit must evaluate how far application log
  messages follow the documented `snake_case_event key=value` convention. It must quantify the
  remaining legacy message patterns per component (GUI, daemon, Git, MCP, core services) and
  check that the event catalog in `doc/dev/logging.md` covers the events the code emits.
- **FR-3 (Log Severity Policy):** The audit must evaluate how `DEBUG`, `INFO`, `WARNING`,
  `ERROR`, and exception-with-traceback logging are used for expected versus unexpected
  conditions. It must recommend an `ERROR` vs `WARNING` policy (the item deferred by
  `PYPOST-1616` and `PYPOST-1615`) and state how that policy relates to lowering the test `ERROR`
  log allowlist.
- **FR-4 (Log Volume and Rate Limiting):** The audit must identify repeated or high-frequency log
  events that are not bounded (for example retry, heartbeat, supervision, streaming, polling, or
  periodic warning loops). It must state whether any de-duplication or rate limiting exists, and
  where unbounded volume could hide real signal or fill log storage.
- **FR-5 (Sensitive-Field Redaction Across Sinks):** The audit must inventory every telemetry sink
  that can carry user or secret data: application logs at every level, the alert log file and
  webhooks, the MCP activity log, Git and subprocess diagnostics, and metric labels. It must
  check whether one redaction policy applies the same way to all of them, covering the `DEBUG`
  logging policy and log-sink hygiene deferred by `PYPOST-1614`. Defects already ticketed in
  `PYPOST-1628`, `PYPOST-1630`, `PYPOST-1631`, and `PYPOST-1632` are only cross-referenced.
- **FR-6 (Metrics Coverage, Label Hygiene, and Documentation Alignment):** The audit must
  evaluate the Prometheus and OpenTelemetry metrics backends. It must cover the instrument
  inventory, coverage of the GUI, daemon, Git, and MCP components, parity between the backends,
  label cardinality and label content (the `MetricsRegistry` label hygiene deferred by
  `PYPOST-1614`), and alignment with `doc/prometheus_monitoring.md`.
- **FR-7 (Metrics Lifecycle and Shutdown):** The audit must evaluate how the metrics subsystems
  start, fail, flush, and shut down. This covers the metrics server listener, the OpenTelemetry
  provider, and behavior in GUI, daemon, and headless runs, including whether metrics are lost or
  threads linger at shutdown. It must also assess the operational posture of the `/metrics`
  endpoint; endpoint authentication stays with `PYPOST-1630`.
- **FR-8 (Failure, Cancellation, and Timeout Diagnostics):** The audit must evaluate whether
  failure, cancellation, and timeout events in the GUI, daemon, Git, and MCP components can be
  acted on in production runs (default level) and in debug runs. It must cover the context each
  event carries (operation, component, identifiers, duration, outcome, cause), what can only be
  seen at `DEBUG`, and failures that never reach a log sink. It must also assess whether the
  events of one logical operation can be correlated across the GUI, daemon, MCP worker, and Git
  components, for example through a shared request, session, or operation identifier (the
  correlation concern deferred by `PYPOST-1614`). The traceback, worker-logging,
  join-timeout, and native-abort defects already ticketed in `PYPOST-1654`, `PYPOST-1649`, and
  `PYPOST-1646` are only cross-referenced.
- **FR-9 (`PYPOST-688` Baseline Delta):** The audit must compare current observability and logging
  metrics and risk areas with the `PYPOST-688` baseline. It must report growth, the closure
  status of `R-P1-001`–`R-P3-004` (resolved, partially resolved, persistent, or regressed), and
  risks on surfaces that `PYPOST-688` did not cover.
- **FR-10 (Prioritized Findings and Deduplicated Follow-Up Issues):** The audit must document
  prioritized findings under `ai-tasks/PYPOST-1617/`. Each finding gives severity, the affected
  component, operational impact, and a high-level remediation direction, plus cross-audit
  boundary notes (`PYPOST-1613`–`PYPOST-1616`) and links to existing tickets where they apply.
  The audit must produce linked follow-up Jira issues only for actionable items that are not
  already ticketed.

## Non-Functional Requirements

- **Evidence-based accuracy:** every count, inventory, and conformance figure comes from direct,
  repeatable repository inspection and the standard `make` quality gates, not from estimates. The
  Step 1 indicator counts above are recounted in Step 4.
- **Production-first perspective:** whether a diagnostic is actionable is judged at the default
  production log level first and at `DEBUG` second.
- **Clarity and self-containment:** findings can be understood by contributors who do not know
  every component. Each one separates confirmed gaps from compliant practice.
- **Traceability:** every finding names its affected component, its `PYPOST-688` delta status
  where one applies, any sibling-audit cross-reference, and its follow-up Jira issue or existing
  ticket.
- **No duplication:** no follow-up ticket repeats a defect already ticketed by `PYPOST-1613`,
  `PYPOST-1614`, `PYPOST-1615`, or `PYPOST-1616`.
- **Strict non-intrusiveness:** the audit leaves production code, tests, scripts, CI
  configuration, and `doc/` unmodified until Step 8.
- **Proportionality:** the depth of review follows operational risk. Long-running and
  failure-prone components (MCP supervision, daemon, Git operations, request execution) get the
  most attention.

## Constraints and Assumptions

- This is a Python codebase audit under epic `PYPOST-1612`. No production fixes, test edits, or
  tooling configuration changes are allowed within `PYPOST-1617`.
- `PYPOST-688` (`ai-tasks/PYPOST-688/` and `doc/dev/observability_audit.md`) is the historical
  baseline. `doc/dev/logging.md` (`PYPOST-747`) is the reference log convention, and
  `doc/prometheus_monitoring.md` is the reference metrics inventory.
- The sibling audit artifacts under `ai-tasks/PYPOST-1613/` to `ai-tasks/PYPOST-1616/` and their
  Jira keys define the boundary of what is already found or ticketed.
- All verification commands run through the repository's `make` targets, wrapped with `td-log`
  where required. No raw tool invocations are used.
- Runtime log output is assessed from code inspection and existing quality-gate runs. The audit
  does not operate production deployments.
- Step 1 defines goals, requirements, scope boundaries, and acceptance criteria only. The
  inspection method, severity rubric, and delta rubric belong to Step 2.

## Main Entities and Interactions (Business View)

| Entity | Description |
| --- | --- |
| Process entry point | A way PyPost is started (desktop GUI, headless daemon, MCP worker process, agent or headless runner). Each one sets up its own logging and metrics. |
| Application log event | One diagnostic record with a severity, a component, an event name, and context fields, written to the log sinks. |
| Log convention and event catalog | The documented `snake_case_event key=value` message shape and list of known events that make logs searchable. |
| Severity policy | The rules for which conditions are `DEBUG`, `INFO`, `WARNING`, or `ERROR`, and when a traceback is required. |
| Telemetry sink | Any place diagnostics leave the process: application logs, the alert log file and webhooks, the MCP activity log, and metric labels. |
| Redaction policy | The rules that keep secrets and user data out of every telemetry sink. |
| Metrics backend | The Prometheus registry and server, and the OpenTelemetry tracker, that record operational measurements. |
| Metric instrument and label set | One counter, histogram, or gauge, and the label dimensions attached to its values. |
| Failure, cancellation, or timeout diagnostic | The log and metric evidence produced when an operation fails, is cancelled, or runs past its deadline. |
| Test `ERROR` log allowlist | The CI ceiling on expected `ERROR` records. It depends on how runtime severity is assigned. |
| `PYPOST-688` baseline and delta | The historical observability benchmark used to classify progress, persistent gaps, regressions, and new risks. |
| Sibling audit ticket | A remediation issue that `PYPOST-1613`–`PYPOST-1616` already created. It is cross-referenced, not duplicated. |
| Audit finding and follow-up Jira issue | A prioritized observability gap with its operational impact, plus the backlog ticket that tracks its remediation. |

**Interaction overview (business):**

1. Each process entry point sets up logging and metrics. Components then emit log events and
   metric values through that setup.
2. The log convention, severity policy, rate limiting, and redaction policy decide whether those
   events can be searched, carry the right severity, stay within a sensible volume, and are safe
   to keep in every telemetry sink.
3. Failure, cancellation, and timeout diagnostics are the events operators depend on most. They
   are assessed at the default production level and at `DEBUG`.
4. Metrics backends must cover the important components, use safe and bounded labels, match the
   documented inventory, and shut down without losing data.
5. Comparing the observed state with `PYPOST-688`, and setting aside sibling audit tickets, gives
   prioritized findings and non-duplicated follow-up Jira issues.

## Acceptance Criteria (Audit Deliverables)

| ID | Criterion |
| --- | --- |
| AC-1 | Structured audit artifacts exist under `ai-tasks/PYPOST-1617/`. They contain an executive summary, explicit scope and non-goals, a methodology overview, prioritized findings, and remediation recommendations. |
| AC-2 | The logging configuration assessment covers every process entry point (GUI, daemon, MCP worker, agent and headless runners), with the default production level, settings-driven level control, and consistency between production and debug runs (`FR-1`). |
| AC-3 | The structured format and severity assessment quantifies `snake_case_event key=value` conformance and legacy patterns per component, checks event-catalog coverage, and states a recommended `ERROR` vs `WARNING` policy with its effect on the test `ERROR` log allowlist (`FR-2`, `FR-3`). |
| AC-4 | The log volume assessment identifies unbounded repeated or high-frequency log events and states whether any rate limiting or de-duplication exists (`FR-4`). |
| AC-5 | The redaction assessment inventories every telemetry sink (application logs at every level, alert file and webhooks, MCP activity log, Git and subprocess diagnostics, metric labels), checks that redaction is applied the same way, and cross-references `PYPOST-1628`, `PYPOST-1630`, `PYPOST-1631`, and `PYPOST-1632` without re-ticketing them (`FR-5`). |
| AC-6 | The metrics assessment covers Prometheus and OpenTelemetry instrument inventory, component coverage (GUI, daemon, Git, MCP), backend parity, label hygiene and cardinality, alignment with `doc/prometheus_monitoring.md`, and lifecycle, flush, shutdown, and `/metrics` operational posture (`FR-6`, `FR-7`). |
| AC-7 | The diagnostics assessment judges whether failure, cancellation, and timeout events in the GUI, daemon, Git, and MCP components can be acted on at the default production level versus `DEBUG`, names the context gaps, states for each of the GUI, daemon, MCP worker, and Git components whether its events for one logical operation share an identifier (request, session, or operation) that links them to the other components' events, and cross-references `PYPOST-1646`, `PYPOST-1649`, and `PYPOST-1654` without re-ticketing them (`FR-8`). |
| AC-8 | The delta against `PYPOST-688` documents growth, the closure status of `R-P1-001`–`R-P3-004` (resolved, partially resolved, persistent, or regressed), and new risks on surfaces that `PYPOST-688` did not cover, including OpenTelemetry (`FR-9`). |
| AC-9 | Every finding gives severity, affected component, operational impact, cross-audit boundary notes (`PYPOST-1613`–`PYPOST-1616`), and a high-level remediation direction. Actionable items that are not already ticketed are tracked through linked follow-up Jira issues, and every observability item deferred to `PYPOST-1617` by a sibling audit is accounted for (`FR-10`). |
| AC-10 | Audit-only discipline holds: `pypost/`, `tests/`, `scripts/`, build files, and CI workflows stay unmodified for the whole task, and `doc/` is edited only in Step 8. |

## Q&A

| Question | Answer |
| --- | --- |
| Why re-audit observability after `PYPOST-688`? | Since `PYPOST-688`, logger usage grew roughly fourfold, an OpenTelemetry backend was added (`PYPOST-688` left it out of scope), new long-running components (daemon, multi-server MCP supervision, Git library, agent) were added, and the test `ERROR` allowlist grew from `72` to `195`. Three sibling audits also deferred observability policy questions to this task. |
| Will `PYPOST-1617` fix logging or metrics defects? | No. It is an audit-only task. All remediation goes into follow-up Jira issues. |
| How does it avoid duplicating sibling audit tickets? | The coordination table lists every observability defect that `PYPOST-1613`–`PYPOST-1616` already ticketed (`PYPOST-1625`, `PYPOST-1626`, `PYPOST-1628`, `PYPOST-1630`, `PYPOST-1631`, `PYPOST-1632`, `PYPOST-1635`, `PYPOST-1645`, `PYPOST-1646`, `PYPOST-1647`, `PYPOST-1649`, `PYPOST-1654`, `PYPOST-1655`). Those are cross-referenced only. `PYPOST-1617` owns the deferred policy items and any defect that is not covered yet. |
| What does "production vs debug runs" mean for this audit? | Production runs use the default configured log level (`INFO`), and debug runs raise it to `DEBUG`. A diagnostic counts as actionable in production only if the failure, cancellation, or timeout can be explained without switching to `DEBUG`. |
| Is the `/metrics` endpoint's lack of authentication in scope? | Authentication is owned by `PYPOST-1630` (`PYPOST-1614` `TD-4`). This audit covers only the operational posture of the endpoint: startup failure handling, lifecycle, and what it exposes through labels. |
| When are developer docs updated and follow-up issues created? | Follow-up Jira issues are created in Step 7 / closeout. `doc/dev/observability_audit.md` is refreshed in Step 8. Step 1 produces only the roadmap and this requirements baseline. |
