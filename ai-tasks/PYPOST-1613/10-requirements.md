# PYPOST-1613: Audit — architecture and package boundaries

## Goals

PyPost has evolved well beyond its earlier desktop footprint, expanding across core business
capabilities, shared data definitions, a rich user interface, agent automation support, and a
headless daemon entry point alongside desktop startup. As new capabilities, service contracts, and
architectural decisions accumulate, unverified boundary drift threatens modular independence,
testability, and safe deployment of headless versus interactive modes.

This audit establishes an up-to-date, evidence-based assessment of PyPost's layered architecture,
package dependency direction, service and presentation contracts, and conformance with recorded
architectural decisions and maintainability baselines so maintainers can address structural drift
through prioritized remediation work.

## Programming Language

Python (audit and analysis; no production code changes in scope; deliverables are markdown reports
and follow-up Jira issues).

## User Stories

- As a **maintainer**, I want an accurate assessment of layer boundaries and dependency direction
  across core, models, UI, agent, desktop startup, and daemon entry points so I can prevent
  unintended cross-layer coupling.
- As a **developer**, I want clarity on whether service and protocol contracts (such as library
  management abstractions and presenter-to-widget separation) are respected in practice so new
  features align with intended seams.
- As an **operations or runtime owner**, I want assurance that MCP server and headless daemon
  lifecycles remain cleanly isolated from graphical UI assumptions so headless and interactive
  modes operate reliably without hidden coupling.
- As a **tech-debt owner**, I want prioritized audit findings and tracked follow-up Jira issues
  where actual structure diverges from accepted Architecture Decision Records or SOLID/file-cap
  baselines so remediation can be planned deliberately.
- As a **code reviewer**, I want concrete, well-scoped boundary and contract criteria grounded in
  observed repository structure so incoming changes that erode boundaries are easy to catch.

## Definition of Done

- [ ] Structured audit findings are recorded under `ai-tasks/PYPOST-1613/` and are readable
  without local checkout context (executive summary, reviewed scope, findings, impact, and
  prioritized recommendations).
- [ ] Layer boundaries and dependency direction are evaluated across `pypost/core/`,
  `pypost/models/`, `pypost/ui/`, `pypost/agent/`, `pypost/main.py`, and `pypost/daemon.py`.
- [ ] Service and protocol contracts are assessed, covering library/service protocol seams (such
  as `LibraryManagerProtocol`), presenter separation from Qt widgets and dialogs, and lifecycle
  isolation for the MCP server and daemon entry point.
- [ ] Conformance against Architecture Decision Records in `doc/adr/` and established SOLID and
  file-cap baselines is explicitly checked, with drift and documentation gaps documented.
- [ ] Each significant finding states its severity or priority, concrete location context,
  maintainability or operational impact, and a high-level remediation direction (without prescribing
  detailed implementation design).
- [ ] Out-of-scope areas are explicitly documented so readers understand the exact boundaries of
  the review.
- [ ] Actionable follow-up Jira issues are created for remediation items requiring tracked work.
- [ ] No production source files or automated test suites are modified as part of this audit.

## Task Description

**Problem:** Previous boundary verification (such as PYPOST-684) pre-dated newer subsystems and
operational surfaces, including the `pypost/agent/` capabilities, the `pypost/daemon.py` headless
entry point, newer service/protocol contracts (e.g., `LibraryManagerProtocol`), and an expanded set
of Architecture Decision Records in `doc/adr/` alongside SOLID and file-cap baselines. Without a
focused re-audit, boundary erosion, leaked UI dependencies in headless paths, bypassed protocol
contracts, or silent baseline drift can accumulate unnoticed.

**Business intent:** Protect delivery velocity, runtime mode isolation (desktop, agent, and
headless daemon), and architectural integrity by surfacing boundary violations and baseline drift as
traceable, prioritized backlog items rather than discovering them during feature work or incidents.

### In Scope

- Evaluation of layer boundaries and dependency direction across:
  - `pypost/core/`
  - `pypost/models/`
  - `pypost/ui/`
  - `pypost/agent/`
  - `pypost/main.py`
  - `pypost/daemon.py`
- Evaluation of service and protocol contracts, specifically:
  - Protocol and service abstraction boundaries (including `LibraryManagerProtocol` and related
    service contracts)
  - Presentation boundary separation between presenters and Qt widgets/dialogs
  - Lifecycle and dependency isolation of MCP server components and the headless daemon entry point
- Alignment review against:
  - Architecture Decision Records cataloged in `doc/adr/` (and their linked developer documentation)
  - Established SOLID and file-cap baselines
- Delivery of audit findings under `ai-tasks/PYPOST-1613/` and creation of follow-up Jira issues for
  remediation.

### Out of Scope

- Modifying production source code or test files (audit and analysis only).
- Designing or implementing remediation refactors within this issue (handled via follow-up tickets).
- Security penetration testing, runtime performance benchmarking, or visual UX evaluation.
- Altering build configuration, CI workflows, or third-party dependency specifications.

## Functional Requirements

- The audit must evaluate whether each scoped package and entry point (`pypost/core/`,
  `pypost/models/`, `pypost/ui/`, `pypost/agent/`, `pypost/main.py`, `pypost/daemon.py`) respects
  its intended layer role and allowed dependency direction.
- The audit must identify inward/outward dependency inversions, cross-layer leaks (such as UI
  dependencies reaching headless, core, model, or daemon paths), and circular-dependency risks.
- The audit must assess whether service and protocol contracts (including `LibraryManagerProtocol`)
  are consistently honored by callers and implementations rather than bypassed via concrete
  coupling.
- The audit must assess whether UI orchestration remains separated in presenters rather than
  leaking business logic or cross-service wiring into Qt widgets and dialogs.
- The audit must evaluate MCP server and daemon lifecycle isolation, verifying whether startup,
  shutdown, state ownership, and entry-point responsibilities remain cleanly bounded.
- The audit must verify observed repository structure against accepted ADRs in `doc/adr/` and
  recorded SOLID/file-cap baselines, calling out conformance, drift, or stale records.
- The audit must produce prioritized findings under `ai-tasks/PYPOST-1613/` with clear impact
  statements and high-level remediation directions, and create follow-up Jira issues for actionable
  remediation items.

## Non-Functional Requirements

- **Clarity:** Findings must be understandable to contributors unfamiliar with every subsystem,
  clearly distinguishing confirmed violations from compliant areas.
- **Traceability:** Every finding must cite concrete module or documentation references and trace
  to the relevant ADR, baseline, or boundary rule; follow-up Jira tickets must link back to
  PYPOST-1613.
- **Actionability:** Recommendations must be specific enough to scope follow-up Jira tickets without
  prescribing low-level implementation details.
- **Non-intrusiveness:** The audit must remain strictly read-only with respect to production code
  and tests.
- **Proportionality:** Depth of analysis must match architectural risk, prioritizing cross-cutting
  entry points, shared contracts, and multi-layer seams.

## Constraints and Assumptions

- This is a Python codebase audit; no production code or test behavioral changes are in scope.
- Accepted ADRs in `doc/adr/` (together with their referenced canonical guides in `doc/dev/`) and
  the repository's SOLID/file-cap baselines serve as the authoritative baseline for conformance
  checks.
- Audit artifacts live under `ai-tasks/PYPOST-1613/` following the Top-Down workflow structure.
- Step 1 defines business goals, scope, and acceptance criteria only; audit methodology and
  technical inspection plans belong in subsequent workflow steps.
- Follow-up remediation Jira issues are created during audit closeout/tech-debt tracking using the
  team's standard backlog workflow.

## Main Entities and Interactions (Business View)

| Entity | Description |
| --- | --- |
| Data definitions (`pypost/models/`) | Shared domain structures for requests, responses, environments, and settings. |
| Core business layer (`pypost/core/`) | Domain capabilities, storage, execution, templating, and service contracts. |
| Presentation layer (`pypost/ui/`) | Interactive desktop views, Qt widgets/dialogs, and UI presenters. |
| Agent integration (`pypost/agent/`) | Agent-facing orchestration and automation integration surfaces. |
| Desktop entry point (`pypost/main.py`) | Interactive application startup and service composition boundary. |
| Headless daemon entry point (`pypost/daemon.py`) | Non-GUI background service startup and lifecycle boundary. |
| Service & protocol contracts | Explicit abstractions (such as `LibraryManagerProtocol`) decoupling consumers from concrete providers. |
| MCP server lifecycle | Setup, execution, and teardown of MCP server capabilities across interactive and headless modes. |
| ADR & baseline governance | Accepted architectural decisions (`doc/adr/`) and SOLID/file-cap maintainability baselines. |
| Audit finding & follow-up issue | Documented conformance result or boundary risk paired with a tracked remediation ticket when warranted. |

**Interaction overview (business):**

1. Entry points (`main.py` for desktop, `daemon.py` for headless operation) compose and govern
   the lifecycle of shared capabilities without leaking UI assumptions into headless paths.
2. Presentation delegates business orchestration to presenters and core services through defined
   contracts, keeping Qt widgets and dialogs focused on user interaction.
3. Agent and MCP integration surfaces consume core capabilities and contracts cleanly while
   isolating their own lifecycle and protocol responsibilities.
4. Core capabilities depend on shared data definitions rather than presentation or entry-point
   details.
5. The audit verifies these boundaries against `doc/adr/` and SOLID/file-cap baselines, converting
   material deviations into prioritized findings and follow-up Jira issues.

## Acceptance Criteria (Audit Deliverables)

| ID | Criterion |
| --- | --- |
| AC-1 | Audit artifacts exist under `ai-tasks/PYPOST-1613/` with an executive summary, explicit scope/out-of-scope statement, and prioritized findings. |
| AC-2 | Layer boundary and dependency-direction assessment covers `pypost/core/`, `pypost/models/`, `pypost/ui/`, `pypost/agent/`, `pypost/main.py`, and `pypost/daemon.py`. |
| AC-3 | Service and protocol contract assessment evaluates `LibraryManagerProtocol` and related contract adherence. |
| AC-4 | Presentation boundary assessment evaluates separation between presenters and Qt widgets/dialogs. |
| AC-5 | Lifecycle isolation assessment covers MCP server integration and `pypost/daemon.py` independence from GUI concerns. |
| AC-6 | Alignment assessment evaluates conformance with ADRs in `doc/adr/` and SOLID/file-cap baselines, noting any gaps or stale records. |
| AC-7 | Each significant finding documents priority/severity, location context, business/maintainability impact, and high-level remediation direction. |
| AC-8 | Follow-up Jira issues are created for actionable remediation items and linked from the audit artifacts. |

## Q&A

| Question | Answer |
| --- | --- |
| Why run this audit if PYPOST-684 already audited package boundaries? | Since PYPOST-684, the codebase expanded to include `pypost/agent/`, `pypost/daemon.py`, newer protocol seams such as `LibraryManagerProtocol`, and an ADR index in `doc/adr/` alongside SOLID/file-cap baselines that need fresh verification. |
| Are code fixes part of PYPOST-1613? | No. PYPOST-1613 is strictly an audit and analysis story; remediation changes are tracked via follow-up Jira issues. |
| What must be checked regarding UI vs logic separation? | Both package-level dependency direction (`ui/` vs `core/`/`models/`/`daemon.py`) and internal presentation boundaries (presenters vs Qt widgets/dialogs). |
| How are ADRs and baselines used? | Accepted ADRs in `doc/adr/` and existing SOLID/file-cap baselines act as the reference standard against which observed code structure is compared. |
| Who uses the audit outputs? | Maintainers, developers, reviewers, and tech-debt owners prioritizing structural improvements and guarding future changes. |
