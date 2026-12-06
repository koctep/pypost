# PYPOST-1614: Audit — security and secrets handling

## Goals

PyPost handles sensitive credentials, personal data, external network connections, and local
process integrations across an expanding set of operating surfaces: the interactive desktop GUI,
inbound and outbound Model Context Protocol (MCP) flows, Git-backed collection synchronization,
HTTP and WebSocket request execution, and a headless local daemon. Since the earlier security audit
(`PYPOST-685`, summarized in `doc/dev/security_audit.md`), the platform has introduced new
secret-bearing capabilities and execution boundaries — including collection-scoped variables,
hidden response fields, Git hybrid authentication, expanded MCP server configurations, WebSocket
sessions, and headless daemon operation.

Without a fresh, end-to-end verification against this expanded footprint, credentials or
personally identifiable information (PII) may leak through unreviewed persistence, export, logging,
or agent-visible paths, and newly added network or subprocess boundaries may introduce trust or
validation gaps. This audit establishes a current, evidence-based security baseline, measures the
delta since `PYPOST-685`, and turns confirmed gaps into prioritized, actionable follow-up Jira Debt
issues.

## Programming Language

Python (read-only audit and analysis task; deliverables are markdown audit reports under
`ai-tasks/PYPOST-1614/`, developer documentation updates under `doc/dev/` in Step 8, and follow-up
Jira Debt issues in Step 7, with no production or test code changes).

## User Stories

- As a **PyPost operator**, I want confidence that secrets stored in environments, collection-scoped
  variables, hidden response fields, Git credentials, and MCP server configurations remain protected
  at rest, in the UI, and in exported or persisted files so normal usage and file sharing do not
  expose credentials.
- As an **AI agent operator**, I want strict enforcement of the boundary between operator-only
  secrets and agent-visible MCP surfaces so integrating external AI agents or tools does not leak
  credentials, headers, or sensitive payloads.
- As a **headless daemon or Git workflow user**, I want assurance that Git authentication,
  subprocess invocations, local daemon endpoints, and transport connections validate inputs and
  protect credentials against unintended exposure or misuse.
- As a **security reviewer or maintainer**, I want a clear comparison against the `PYPOST-685`
  baseline showing which prior findings were remediated, which remain open, and what new security
  risks emerged in recent features.
- As a **tech-debt owner**, I want every confirmed security or secrets-handling gap captured with
  clear severity, impact, and high-level remediation direction so follow-up Jira Debt issues can be
  prioritized and scheduled without guesswork.
- As a **product owner**, I want explicit visibility into trust assumptions, residual risks, and
  unreviewed areas so risk acceptance decisions are deliberate rather than implicit.

## Definition of Done

- [ ] A structured audit report is produced under `ai-tasks/PYPOST-1614/` with an executive summary,
  explicit scope and non-goals, methodology overview, delta summary against `PYPOST-685`
  (`doc/dev/security_audit.md`), prioritized findings, and high-level remediation directions.
- [ ] Secret and credential handling is evaluated across environments, collection-scoped variables,
  hidden response fields, Git hybrid authentication, and MCP server configurations.
- [ ] PII and secret leakage risks are evaluated across structured logs, error messages, and
  exported or persisted files across GUI, MCP, Git, and daemon flows.
- [ ] Subprocess execution, transport security, and input validation boundaries are evaluated across
  Git, HTTP/WebSocket, MCP, and local daemon surfaces.
- [ ] Documented security, masking, encryption, and trust policies under `doc/dev/` are compared
  against observed system behavior, with policy-to-runtime drift identified.
- [ ] Each significant finding documents its severity/priority, affected capability surface,
  concrete exposure impact, and high-level remediation direction without prescribing low-level
  implementation design.
- [ ] Follow-up Jira Debt issues are created in Step 7 for confirmed remediation items, and the
  developer-facing audit summary in `doc/dev/` is updated in Step 8.
- [ ] No production source files, automated tests, or build scripts are modified during this audit.

## Task Description

**Problem:** Security controls in PyPost span storage encryption, UI masking, response redaction,
execution-time variable resolution, diagnostic logging, file export/import, MCP tool and client
boundaries, Git synchronization, WebSocket/HTTP transport, and local daemon startup. Earlier
verification (`PYPOST-685`) captured a snapshot prior to newer capabilities such as collection-scoped
variables, hidden response fields, Git hybrid authentication, expanded MCP server configuration
surfaces, and headless daemon operation. Unaudited interactions among these surfaces create risk of
credential leakage, unmasked error/log output, unsafe subprocess invocation, weak transport posture,
or inconsistent input validation.

**Business intent:** Maintain user trust and safe operation across interactive, automated, and
headless deployments by verifying end-to-end secrets protection and boundary controls against the
`PYPOST-685` baseline and converting material gaps into tracked remediation backlog items.

### In Scope

- **Secret and credential handling across configuration and execution surfaces**
  - Environment variables (including hidden keys, masking, and encryption at rest).
  - Collection-scoped variables (persistence, visibility, precedence, and masking behavior).
  - Hidden response fields (redaction across UI views, copies, history, and agent-facing outputs).
  - Git hybrid authentication (credential acquisition, storage, caching, and non-exposure).
  - MCP server configurations (auth headers, tokens, environment overrides, and credential storage
    for both hosted and connected MCP servers).
- **PII and secret leakage across operational and persistence outputs**
  - Structured logs, diagnostic traces, and metrics metadata across GUI, MCP, Git, and daemon flows.
  - User-facing and agent-facing error messages, failure diagnostics, and exception propagation.
  - Exported and persisted files (collections, environments, request/response history, application
    settings, and interchange or backup artifacts).
- **Subprocess execution, transport security, and input validation boundaries**
  - Subprocess invocation boundaries (Git commands, local MCP server/proxy processes, argument
    construction, and environment-variable inheritance).
  - Transport security assumptions and defaults (HTTP/WebSocket TLS verification, bind addresses,
    authentication expectations, and local vs network reachability for MCP and daemon listeners).
  - Input validation boundaries across Git operations, HTTP/WebSocket requests, MCP tool/client
    interactions, and local daemon interfaces.
- **Baseline delta and policy alignment**
  - Comparison against `PYPOST-685` (`doc/dev/security_audit.md`) to track remediated, persistent,
    and newly introduced findings.
  - Alignment check against security, masking, encryption, and trust-model policies in `doc/dev/`.
- **Deliverables**
  - Audit findings and supporting analysis artifacts in `ai-tasks/PYPOST-1614/`.
  - Prioritized follow-up Jira Debt issues created in Step 7.
  - Developer-facing security audit documentation update in `doc/dev/` in Step 8.

### Explicit Non-Goals / Out of Scope

- **No production or test edits:** Modifying production code, automated test suites, or helper
  scripts is strictly out of scope. This is a read-only code and documentation audit; all code or
  test remediations belong in follow-up Jira Debt tickets created in Step 7.
- **Documentation scope boundary:** Developer documentation updates are limited to updating the
  audit summary under `doc/dev/` in Step 8; broader user-guide rewrites are out of scope unless
  flagged as follow-up work.
- **No implementation design in requirements or findings:** Prescribing specific code refactors,
  module restructurings, or low-level API/schema designs is out of scope for Step 1 and should be
  deferred to remediation tickets.
- **No external penetration testing or formal compliance certification:** Dynamic exploit
  campaigns, third-party CVE/license supply-chain audits (covered by separate audit scope), and
  formal compliance certifications (e.g., SOC 2, ISO 27001, GDPR legal assessment) are excluded.
- **No unrelated refactoring or build changes:** Altering build tooling, dependency lockfiles, CI
  pipelines, or non-security architectural boundaries is excluded.

## Functional Requirements

- **FR-1 (Baseline Delta Tracking):** The audit must compare current behavior against the
  `PYPOST-685` baseline (`doc/dev/security_audit.md`) and clearly distinguish resolved prior
  findings, unchanged/re-confirmed findings, and newly introduced risks.
- **FR-2 (Variable & Secret Lifecycle):** The audit must trace how secrets are created, persisted,
  masked in presentation layers, resolved during execution, and withheld from unauthorized surfaces
  for environments, collection-scoped variables, and hidden response fields.
- **FR-3 (Git Hybrid Auth Assessment):** The audit must assess how Git synchronization acquires,
  persists, passes, and redacts credentials under hybrid authentication flows across interactive and
  headless contexts.
- **FR-4 (MCP Configuration & Boundary Assessment):** The audit must assess how MCP server
  configurations (including custom headers, tokens, and environment inputs) are stored, displayed,
  sanitized, and isolated between operator-only controls and external agent surfaces across hosted
  and client/proxy MCP flows.
- **FR-5 (Leakage in Logs & Errors):** The audit must verify whether structured logs, operational
  diagnostics, and error messages across GUI, MCP, Git, and daemon flows can emit resolved secrets,
  authorization headers, credentials, or sensitive PII.
- **FR-6 (Leakage in Persisted & Exported Files):** The audit must evaluate persisted application
  state and user-triggered exports/imports (collections, environments, history, settings) for
  unintended plaintext secrets, hidden values, or sensitive response data.
- **FR-7 (Subprocess Boundary Assessment):** The audit must evaluate all subprocess execution paths
  (such as Git and MCP server/proxy launches) for command/argument injection risks, shell invocation
  posture, and sensitive environment-variable leakage.
- **FR-8 (Transport & Input Validation Assessment):** The audit must evaluate transport security
  defaults (TLS validation, host binding, authentication requirements) and input validation
  boundaries across Git, HTTP/WebSocket, MCP, and local daemon surfaces.
- **FR-9 (Policy-to-Behavior Alignment):** The audit must verify whether documented security,
  masking, encryption, and trust policies in `doc/dev/` accurately reflect observed runtime
  behavior across all four operational flows (GUI, MCP, Git, daemon).
- **FR-10 (Prioritized Reporting & Remediation Tracking):** The audit must classify findings by
  severity and exposure risk, state clear impact and high-level remediation direction, and produce
  tracked follow-up Jira Debt tickets in Step 7 and a `doc/dev/` summary update in Step 8.

## Non-Functional Requirements

- **Evidence-Based Accuracy:** Every finding and verification status must rest on directly observed
  repository behavior and documentation, distinguishing confirmed gaps from compliant controls and
  latent/conditional risks.
- **Zero-Implementation-Prescription Discipline:** Requirements and findings describe *what* risk
  exists, *why* it matters, and *what outcome* remediation must achieve, without locking future
  implementers into specific internal code designs.
- **Read-Only Non-Intrusiveness:** Audit execution must leave production code, tests, and scripts
  completely untouched.
- **Clarity & Self-Containment:** Deliverables under `ai-tasks/PYPOST-1614/` must be understandable
  by maintainers, reviewers, and tech-debt owners without requiring ad-hoc verbal context.
- **Proportionality:** Investigation depth must prioritize high-exposure boundaries — externally
  reachable listeners, agent-visible MCP surfaces, persisted/exported credentials, and subprocess
  boundaries.
- **Traceability:** Findings must cross-reference prior `PYPOST-685` identifiers where applicable,
  relevant `doc/dev/` policy baselines, and resulting Step 7 Jira Debt tickets.

## Risk and Compliance Focus Areas

- **Credential Exposure at Rest and on Export:** Plaintext persistence or export of secrets in
  environments, collection-scoped variables, MCP server configurations, Git credentials, or settings.
- **Masking & Redaction Completeness:** Bypass or inconsistency of masking across hidden environment
  variables, collection-scoped variables, hidden response fields, history, UI copy actions, and
  WebSocket/HTTP execution paths.
- **Agent Trust-Boundary Integrity:** Leakage of operator secrets, internal configuration headers, or
  unredacted upstream payloads across MCP server, proxy, client, or UI-action agent surfaces.
- **Structured Logging & Error-Message Hygiene:** Emission of resolved URLs with query credentials,
  bearer tokens, authentication headers, Git remote credentials, or PII in logs and user/agent
  error messages.
- **Subprocess & Command Execution Safety:** Shell invocation hazards, unvalidated arguments/paths,
  and unintended inheritance of process secrets into child processes (Git and MCP process launches).
- **Transport & Listener Posture:** Cleartext or unverified TLS connections in HTTP/WebSocket/Git
  flows, non-loopback listener defaults, and unauthenticated local daemon or MCP endpoints.
- **Input Validation & Path/Resource Boundaries:** Insufficient validation of untrusted inputs
  entering via MCP arguments, WebSocket/HTTP targets, Git repository metadata, imported files, or
  daemon control interfaces.
- **Policy-to-Implementation Drift:** Divergence between operator-facing security guarantees
  documented in `doc/dev/` and actual system behavior.

## Constraints and Assumptions

- `PYPOST-1614` is an 8-story-point audit story under parent epic `PYPOST-1612` (`audit`,
  `security`).
- The baseline reference for delta comparison is the prior security audit `PYPOST-685` documented in
  `doc/dev/security_audit.md` alongside existing security/trust policies in `doc/dev/`.
- PyPost is a single-operator desktop application that also supports external/local MCP integration,
  Git collection synchronization, and a headless local daemon; external MCP clients and untrusted
  remote/imported inputs are treated as lower-trust boundaries than the interactive operator.
- All workflow steps execute sequentially under the Top-Down process; audit methodology belongs in
  Step 2, audit execution and reporting in Step 4, follow-up Jira Debt ticket creation in Step 7,
  and `doc/dev/` audit summary updates in Step 8.
- Existing automated verification gates (`make verify-ai-tasks`, `make lint`) must continue to pass
  throughout the audit with zero diffs to production code, tests, or scripts.

## Main Entities and Interactions (Business View)

| Entity | Description |
| --- | --- |
| Operator | Human user interacting with the PyPost desktop GUI or configuring headless/Git/MCP workflows. |
| Secret / Credential | Sensitive values such as API keys, tokens, passwords, auth headers, and Git credentials. |
| Environment | Named variable set supporting optional hidden variables and encryption at rest. |
| Collection-Scoped Variable | Variable defined at collection scope that participates in masking, persistence, and execution resolution. |
| Hidden Response Field | Response data field designated to be masked or suppressed from standard display and sensitive outputs. |
| Git Hybrid Authentication | Authentication mechanism supporting interactive and automated Git library synchronization. |
| MCP Server Configuration | Settings defining hosted or connected MCP servers, including transport, endpoints, and auth headers/tokens. |
| External MCP Client / Agent | Local or network AI agent invoking exposed tools or interacting through MCP boundaries. |
| Headless Local Daemon | Non-GUI background runtime exposing PyPost services without an interactive desktop window. |
| Persisted / Exported Artifact | Saved collections, environments, history records, settings, and exported/imported interchange files. |
| Diagnostic Output | Structured logs, metrics metadata, and error messages produced across GUI, MCP, Git, and daemon flows. |
| Subprocess Boundary | Boundary where PyPost launches and communicates with external executables (e.g., Git, MCP processes). |
| Transport & Validation Boundary | Network, protocol, and input-checking seams for HTTP, WebSocket, MCP, Git, and daemon traffic. |
| Baseline Audit (`PYPOST-685`) | Prior security audit baseline used to measure remediation progress and newly introduced drift. |
| Audit Finding & Follow-Up Debt | Prioritized risk observation with impact statement and a tracked Step 7 Jira Debt issue. |

**Interaction overview (business):**

1. Operators configure secrets in environments, collection-scoped variables, Git authentication, and
   MCP server configurations, and designate sensitive response fields as hidden.
2. Execution flows (GUI, MCP, Git, and daemon) resolve or consume credentials when communicating over
   HTTP/WebSocket, Git remotes, or MCP transports and when spawning subprocesses.
3. Persistence, export, logging, error reporting, and agent-facing surfaces must enforce masking,
   redaction, and trust-boundary rules consistently across all operating modes.
4. Transport listeners and input boundaries must enforce safe defaults and reject malformed or
   unsafe inputs before reaching execution or filesystem operations.
5. The audit compares observed protections across all four flows against `doc/dev/` policies and the
   `PYPOST-685` baseline, recording deltas and prioritizing gaps into follow-up Jira Debt tickets.

## Acceptance Criteria

| ID | Criterion |
| --- | --- |
| AC-1 | Audit artifacts exist under `ai-tasks/PYPOST-1614/` and present an executive summary, explicit scope/non-goals, methodology note, and prioritized findings readable without local checkout context. |
| AC-2 | Findings explicitly measure the delta since `PYPOST-685` (`doc/dev/security_audit.md`), identifying remediated, persistent, and newly introduced items. |
| AC-3 | Secret and credential handling is audited for environments, collection-scoped variables, hidden response fields, Git hybrid authentication, and MCP server configurations. |
| AC-4 | PII and secret leakage risks are audited across structured logs, error messages, and exported/persisted files in GUI, MCP, Git, and daemon flows. |
| AC-5 | Subprocess execution, transport security, and input validation boundaries are audited across Git, HTTP/WebSocket, MCP, and local daemon surfaces. |
| AC-6 | Observed behavior is compared against documented security, masking, encryption, and trust policies under `doc/dev/`, calling out gaps or stale documentation. |
| AC-7 | Each significant finding states severity/priority, affected surface, risk/impact rationale, and high-level remediation direction without prescribing implementation design. |
| AC-8 | Prioritized follow-up Jira Debt issues are created in Step 7, `doc/dev/` audit summary documentation is updated in Step 8, and zero edits are made to production code, tests, or scripts. |

## Q&A

| Question | Answer |
| --- | --- |
| Why re-audit security and secrets handling after PYPOST-685? | Since `PYPOST-685`, PyPost gained collection-scoped variables, hidden response fields, Git hybrid auth, expanded MCP server configurations, WebSocket support, and headless daemon operation; a re-audit verifies new boundaries and tracks remediation delta. |
| Are code or test fixes included in PYPOST-1614? | No. `PYPOST-1614` is strictly a read-only audit story. Remediation items become follow-up Jira Debt issues in Step 7, and developer docs are updated in Step 8. |
| Which operational flows must be covered? | All four primary operational flows specified in scope: interactive desktop GUI, MCP (server/client/proxy/UI-actions), Git synchronization, and the headless local daemon. |
| How should findings avoid prescribing design? | Findings describe the observed vulnerability or policy gap, affected boundary, risk impact, and required security outcome without dictating internal module layouts, class hierarchies, or code-level designs. |
| What is the baseline for measuring delta? | The `PYPOST-685` security audit (`doc/dev/security_audit.md`) and existing security/masking/encryption/trust-model documents under `doc/dev/`. |
