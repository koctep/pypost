# PYPOST-1618: Audit — performance and scalability

## Goals

The last performance and scalability audit (`PYPOST-689`, 2026-06-12) looked at a much smaller
product. It counted `4` `QThread` worker modules and `3` daemon `threading.Thread` modules. It
found two P1 risks: unbounded HTTP response buffering and a synchronous collection load at
startup. It filed `12` follow-ups (`R-P1-001`–`R-P3-004`, Jira `PYPOST-753`–`PYPOST-764`), and
all of them are now `Done` in Jira.

Since then PyPost has added features that change its performance profile:

- code folding with background structure scanners for JSON, YAML, and XML;
- WebSocket message streams and a stream inspector;
- MCP result views;
- multi-server MCP supervision with worker processes and IPC;
- Git-backed library management with sync and cancellation;
- collection import with parse workers and conflict handling;
- YAML-as-JSON conversion;
- a headless daemon.

A quick Step 1 count finds:

- `333` Python modules and about `70,191` lines in `pypost/`;
- `QThread` referenced in `23` modules, with `14` `QThread` subclasses;
- `threading.Thread(` created in `8` modules;
- YAML handling in `12` modules;
- about `99` direct `json` load and dump calls.

These numbers are indicators only, and Step 4 recounts them. Some `PYPOST-689` fixes are visible
in the code, such as `DEFAULT_MAX_RESPONSE_BYTES = 52_428_800` at `pypost/core/http_client.py:42`.
Jira status `Done` is not evidence that a fix is complete, still effective, or has not regressed.

Without a refreshed audit, these risks stay invisible:

- The UI freezes when users open large responses, fold or search large documents, or reload large
  collections.
- Memory grows without limit on large payloads, long streams, or big imports.
- Concurrent MCP servers and Git library operations compete for threads, locks, or the GUI event
  loop. Slow cancellation or shutdown leaves the application hanging.
- Startup time and serialization cost grow with the size of a user's workspace, and nobody
  notices.

This audit gives maintainers and product owners an evidence-based, current view of PyPost latency,
memory, concurrency, and UI responsiveness, measured against `PYPOST-689`. The result is
prioritized follow-up Jira issues that do not duplicate work already ticketed by the sibling
audits under epic `PYPOST-1612`.

## Programming Language

Python. This is a strictly read-only audit and analysis task. No production, test, script, or
runtime configuration changes are in scope. The deliverables are:

- structured Markdown findings under `ai-tasks/PYPOST-1618/`;
- a refreshed developer audit summary (deferred to Step 8);
- follow-up Jira issues for remediation (Step 7 / closeout).

## User Stories

- As a **user handling large responses**, I want large HTTP, SSE, WebSocket, and MCP payloads to
  be received, shown, folded, searched, and masked without multi-second UI freezes or runaway
  memory. Then I can keep working with the application and cancel slow operations.
- As a **user with a large workspace**, I want startup, collection reload, import, and saving to
  scale with the number and size of my collections, environments, and history entries. They should
  not block the main window.
- As an **MCP operator** running several MCP servers at once, I want concurrent tool calls,
  server start and stop, health supervision, and worker-process traffic to stay responsive and
  bounded. Adding a server should not slow the GUI or the other servers.
- As a **library user**, I want Git library sync to finish in a predictable time and to stop
  quickly when I cancel. A slow remote should not freeze the UI or leave operations hanging.
- As a **maintainer**, I want an up-to-date map of threads, workers, processes, and main-thread
  work, with each risk tied to the input size that drives it. Then new features follow the
  existing patterns for running work in the background and keeping it bounded.
- As a **tech-debt owner**, I want a measurable delta against `PYPOST-689` and prioritized,
  deduplicated follow-up Jira issues, so that I can schedule performance work.

## Definition of Done

- [ ] Structured audit findings are recorded under `ai-tasks/PYPOST-1618/`. They contain an
  executive summary, explicit scope and non-goals, a methodology summary, an inventory of threads,
  workers, and main-thread work, a `PYPOST-689` delta, prioritized findings, and remediation
  directions. A reader can follow them without local repository context.
- [ ] Every scope bullet of the Jira description is assessed. Each one maps to at least one
  functional requirement below and to at least one section of the audit report.
- [ ] Each of the `12` `PYPOST-689` follow-ups (`PYPOST-753`–`PYPOST-764`) is scored Resolved,
  Partially resolved, Regressed, or Not addressed, with code evidence.
- [ ] Actionable remediation items are tracked as follow-up Jira `Debt` issues linked from the
  audit deliverables. They do not duplicate tickets created by `PYPOST-1613`–`PYPOST-1617`.
- [ ] Every test failure seen in the Step 4 `make test` run on the unmodified tree (the task base
  commit) is triaged per `AC-11`. It is linked to an existing open Jira issue only if that issue names
  the same node ID or file. Otherwise it is recorded in `60-tech-debt.md` as `NON-BLOCKER —
  pre-existing` and filed in Phase D as a `Debt` issue (labels `tech-debt`, `failing-test`).
- [ ] Production code (`pypost/`), automated tests (`tests/`), helper scripts (`scripts/`), build
  files, and CI workflows stay unmodified for the whole task. `doc/` stays unmodified through
  Step 7, and the developer audit summary is refreshed only in Step 8.

## Task Description

**Problem:** Performance work after `PYPOST-689` landed one ticket at a time:

- response size cap;
- background collection load and reload;
- streaming throttling;
- MCP `call_tool` concurrency limit;
- background history load.

In the same period, large new subsystems were added: folding scanners, WebSocket streams,
multi-server MCP worker processes, the Git library, collection import, and the daemon. No one has
checked whether the `PYPOST-689` fixes hold up, or whether the new subsystems keep latency, memory,
concurrency, and UI responsiveness bounded under large collections, payloads, and concurrent
operations.

**Business intent:** Make PyPost scale predictably for large workspaces, large payloads, and
concurrent operations. Find where freezes, memory growth, contention, and slow cancellation can
happen, and which input dimension drives each one. Turn the remaining gaps into prioritized,
schedulable, non-duplicated backlog work.

### Jira Scope Coverage Map

| Jira scope bullet | Scope item | Requirement |
| --- | --- | --- |
| Bullet 1 | Large response payload handling | `FR-1` |
| Bullet 1 | Code folding and editor scanners | `FR-2` |
| Bullet 1 | Search flows | `FR-3` |
| Bullet 1 | UI main-thread responsiveness in PySide6 | `FR-4` |
| Bullet 2 | Concurrent MCP multi-server operations | `FR-5` |
| Bullet 2 | Git library sync and cancellation | `FR-6` |
| Bullet 2 | Worker and thread lifecycle overhead | `FR-7` |
| Bullet 3 | Startup time | `FR-8` |
| Bullet 3 | Storage and JSON/YAML serialization | `FR-9` |
| Bullet 3 | Collection import scalability | `FR-10` |
| Deliverable 1 | Findings in `ai-tasks/PYPOST-1618/` | `FR-11`, `FR-12` |
| Deliverable 2 | Follow-up Jira issues for remediation | `FR-12` |

### In Scope

- **Large response payload handling:** the full path of a large payload from the network to the
  screen. This covers HTTP bodies near and above the response size cap, SSE and chunked streaming,
  WebSocket message streams, and MCP tool results. It includes memory copies, decoding, display,
  pretty-printing, syntax highlighting, sensitive-value masking, and storing payloads in history.
- **Code folding and editor scanners:** the JSON, YAML, and XML structure scanners, background
  folding scans, applying fold regions, and editor features that rescan or re-render on edit
  (variable autocomplete, strict rendering, highlighting). Related docs:
  `doc/dev/background_folding_scanner.md`, `doc/dev/strict_rendering_performance.md`, and
  `doc/dev/variable_autocomplete_performance.md`.
- **Search flows:** response search and match counting, collection tree search and filtering,
  stream inspector search, and other incremental search or filter features over large documents
  or large collections. Related docs: `doc/dev/response_search.md` and
  `doc/dev/collection_tree_performance.md`.
- **UI main-thread responsiveness:** synchronous file I/O, CPU-heavy work, lock waits, nested
  `processEvents` calls, and signal floods on the Qt main thread. This covers the triggers and the
  input size each one scales with.
- **Concurrent MCP multi-server operations:** start, stop, and reconfiguration of many servers;
  concurrent inbound tool calls and their limits; worker-process supervision, heartbeats, and IPC
  throughput; the proxy path; and whether one slow server can affect other servers or the GUI.
- **Git library sync and cancellation:** sync, clone, and fetch latency; subprocess timeouts; how
  quickly cancellation takes effect; manifest discovery on large repositories; and whether Git
  work blocks the UI.
- **Worker and thread lifecycle overhead:** how threads, `QThread` workers, pools, and processes
  are created, reused, joined, and disposed. This covers per-operation thread creation, shutdown
  and join latency, and leaked or zombie threads (`doc/dev/zombie_thread_registry.md`).
- **Startup time:** the critical path to first usable window for the desktop GUI, and to ready
  state for the headless daemon. This covers the work that is still synchronous and how it
  scales with workspace size.
- **Storage and JSON/YAML serialization:** how collections, environments, history, settings,
  library manifests, and overlays are read and written. This covers full-file rewrites, write
  amplification, pretty-print cost, YAML↔JSON conversion, and model validation and dump cost as
  data grows.
- **Collection import scalability:** decoding, parsing, conflict detection, and applying large
  import files and library collection imports. This covers off-thread execution, cancellation, and
  the memory peak.
- **Baseline delta against `PYPOST-689`:** growth since `PYPOST-689`, the closure status of every
  `PYPOST-689` follow-up, the unticketed `PYPOST-689` findings, and new surfaces that
  `PYPOST-689` did not cover.
- **Deliverables:** structured audit findings in `ai-tasks/PYPOST-1618/`, prioritized follow-up
  Jira issues (Step 7 / closeout), and a refreshed `doc/dev/performance_audit.md` (Step 8).

### Reference Workload Profiles

The Jira description says "large", "concurrent", and "scalability" without numbers. To make
those words measurable, the audit judges each flow against the reference profiles below. Step 2
may refine a profile, but it must record the reason.

| Dimension | Reference sizes |
| --- | --- |
| Response payload | `100 KB` (current UI large-document threshold), `1 MB`, `10 MB`, `50 MiB` (current default response cap), and above the cap |
| Streaming | Sustained SSE or WebSocket traffic of `≥ 100` messages per second, and a long-lived stream with `≥ 10,000` retained messages |
| Collections | `100` collection files and `5,000` requests in total, plus a single collection of `≥ 1,000` requests |
| Import file | A single import file of `10 MB` |
| History | At the `500`-entry cap, with large stored bodies |
| MCP | `10` configured servers, with concurrent tool calls up to the configured concurrency limit |
| Git library | A library repository with `≥ 1,000` files, and an operation cancelled while in flight |

### Delta Context vs `PYPOST-689`

`PYPOST-689` (summarized in `doc/dev/performance_audit.md`, full report
`ai-tasks/PYPOST-689/30-audit-report.md`) recorded the following:

- `4` `QThread` worker modules, `3` daemon `threading.Thread` modules, `28` `render_string`
  references, about `0.7 ms` template render work per typical request, a `500`-entry history
  cap, a `100 KB` large-document UI threshold, and a `100`-entry MCP activity cap.
- `13` findings `P-003`–`P-015` (P1 `2`, P2 `8`, P3 `3`), using a P1–P3 rubric.
- `12` follow-ups in `ai-tasks/PYPOST-689/60-tech-debt.md`, all `Done` in Jira on 2026-12-07:

| Follow-up | Finding | Topic | Jira |
| --- | --- | --- | --- |
| `R-P1-001` | `P-003` | Cap HTTP response body size | `PYPOST-753` |
| `R-P1-002` | `P-013` | Load collections off the main thread at startup | `PYPOST-754` |
| `R-P2-001` | `P-008` | Guard JSON pretty-print for large bodies | `PYPOST-755` |
| `R-P2-002` | `P-006` | Mask history without re-rendering templates | `PYPOST-756` |
| `R-P2-003` | `P-014` | Background collection reload | `PYPOST-757` |
| `R-P2-004` | `P-009` | Incremental tree updates instead of full `refresh_tree` | `PYPOST-758` |
| `R-P2-005` | `P-012` | Limit MCP `call_tool` threadpool concurrency | `PYPOST-759` |
| `R-P2-006` | `P-011` | Throttle streaming chunk UI updates | `PYPOST-760` |
| `R-P3-001` | `P-007` | Template render duration histogram | `PYPOST-761` |
| `R-P3-002` | blocking I/O table | Defer or async `HistoryManager` startup load | `PYPOST-762` |
| `R-P3-003` | `P-010` | Large-document guard for `set_indent_size` | `PYPOST-763` |
| `R-P3-004` | worker inventory | Document the client thread model | `PYPOST-764` |

- Three findings had no follow-up: `P-004` (retry backoff sleep occupies the worker), `P-005`
  (post-request script blocks the worker), and `P-015` (history save copies the whole list). There
  were also main-thread items without a follow-up, listed in the blocking I/O table of
  `ai-tasks/PYPOST-689/30-audit-report.md:276`–`284` with their original ratings:
  synchronous config load and save (P3), the style directory scan (P3), the synchronous
  environment load when encryption is off (P2 if there are many environments), and `wait_idle`
  plus `processEvents` reentrancy (P3).
- Load tests, flame graphs, memory profiling, connection-pool tuning, and Qt rendering or GPU
  performance were out of scope.

The `PYPOST-689` follow-up list is `PYPOST-753`–`PYPOST-764`, not `PYPOST-754`–`PYPOST-762`. In
`ai-tasks/PYPOST-689/60-tech-debt.md`, the `Jira:` line for `R-P1-002` and `R-P2-006` sits under
the next priority heading. The mapping above comes from the order of the items and from the Jira
summaries.

`PYPOST-1618` re-measures every dimension that continues from `PYPOST-689` and scores each
follow-up. It extends the scope to folding and editor scanners, search flows, WebSocket streams,
multi-server MCP worker processes, the Git library, collection import, YAML serialization, the
daemon, and worker lifecycle overhead.

### Cross-Boundary Coordination with Sibling Audits (`PYPOST-1612`)

This task is part of Code Audit epic `PYPOST-1612`. No sibling audit deferred a specific policy
question to `PYPOST-1618`. All of them excluded runtime performance and scalability and named
`PYPOST-1618` as the owner. The tickets below touch performance. They are cross-referenced and
not re-ticketed. A new finding in the same code is allowed only when it describes a different
defect, such as a different input dimension, trigger, or resource.

| Sibling audit | Performance-adjacent keys (cross-reference only) | Left for `PYPOST-1618` |
| --- | --- | --- |
| `PYPOST-1613` (architecture) | `QCoreApplication.processEvents()` in `websocket_mcp_tools.py` and the Qt coupling in the MCP registry and runner → `PYPOST-1621`. Three duplicate unshared `LibraryManagerService` instances → `PYPOST-1622`. Oversized modules → `PYPOST-1626`. | Runtime performance and scalability as a whole. |
| `PYPOST-1614` (security) | Large or non-JSON `ResponseView` payload masking, which must stay safe without unbounded UI-thread blocking → `PYPOST-1634`. `hidden_keys` gaps in `SensitiveDataMaskingPolicy` → `PYPOST-1632`. Template sandboxing, which may change render cost → `PYPOST-1627`. | Performance cost of the masking and rendering paths, as long as it is not the security defect itself. |
| `PYPOST-1615` (testing) | Teardown-latency budget mismatch and `--cov`-only timing or benchmark failures → `PYPOST-1640`. Test-suite runtime bloat → `PYPOST-1644`. MCP stress port contention → `PYPOST-1639`. Native Qt crashes in GUI suites → `PYPOST-1636`. `QThread.run()` coverage blind spot → `PYPOST-1641`. | Production runtime performance. Test-suite speed stays with `PYPOST-1615`. |
| `PYPOST-1616` (code quality) | Unsafe `QThread` wrapper disposal → `PYPOST-1646`. Lock-held stalls: `McpProcessSupervisor._lock` held up to `400 ms` per killed worker, `MCPServerRegistry._reconfiguration_lock` held across synchronous stop/start and emits, and `EnvPresenter._lifecycle_lock` held across synchronous storage I/O on the UI thread → `PYPOST-1647` (`ai-tasks/PYPOST-1616/60-tech-debt.md:31`, `:93`). Timed-out joins not routed through `adaptive_thread_join` or `ZombieThreadRegistry` → `PYPOST-1649`. `Signal(object)` payloads and missing `.disconnect()` → `PYPOST-1656`. | Thread and worker lifecycle overhead, contention, and responsiveness beyond those defects. |
| `PYPOST-1617` (observability) | Inbound MCP log volume driven by remote input → `PYPOST-1664`. Process-mode MCP worker metrics → `PYPOST-1661`. Duration and cause context on failure events → `PYPOST-1669`; execution-identifier propagation across signals and IPC → `PYPOST-1663`. Metric instrument accuracy → `PYPOST-1665`. | Logging and metrics overhead under load, if found during this audit. |

Remaining sibling audits (`PYPOST-1619` documentation and ADR alignment, `PYPOST-1620`
dependencies) own documentation alignment outside performance and third-party dependency risk. If
this audit finds something in those areas, it notes it as a cross-reference and does not audit it
further.

### Explicit Non-Goals (Out of Scope)

- **No code or configuration changes:** no edits to `pypost/`, `tests/`, `scripts/`, build files,
  lock files, or CI workflows. All remediation goes into follow-up Jira issues.
- **No new benchmark or profiling code in the repository:** no new tests, benchmark modules,
  fixtures, or `make` targets. Measurements use existing `make` targets, plus read-only scratch
  scripts kept outside the repository (see `FR-12` and `AC-10`).
- **No Step 1–7 documentation edits:** `doc/` is not edited before Step 8. Follow-up Jira issues
  are created in Step 7 / closeout, not during requirements gathering.
- **No re-ticketing of sibling findings:** the keys in the coordination table are
  cross-referenced, not re-audited or re-ticketed.
- **No production load testing or APM:** no sustained load against real services, no flame graphs
  of a live session, and no external network traffic for measurement.
- **No server-side, network-stack, or GPU tuning:** remote service performance, TCP, DNS, and TLS
  tuning, and Qt rendering or GPU performance stay out of scope, as they were in `PYPOST-689`.
- **No test-suite speed audit:** test runtime belongs to `PYPOST-1615` (`PYPOST-1640`,
  `PYPOST-1644`).
- **No low-level remediation designs or code patches:** recommendations must be specific enough
  to scope Jira tickets, without prescribing implementation code.

## Functional Requirements

- **FR-1 (Large Response Payload Handling):** The audit must trace how large payloads move from
  receipt to display for HTTP (including SSE and chunked streaming), WebSocket message streams, and
  MCP tool results. It must report:
  - the number of in-memory copies of a payload;
  - which bounds exist (response cap, retained-message caps, history body size) and where they
    are missing;
  - which processing steps run on the main thread (decoding, pretty-printing, highlighting,
    masking, display);
  - how memory and latency scale across the Response payload and Streaming rows of the
    reference workload profiles.

  The response-masking defect already ticketed as `PYPOST-1634` is only cross-referenced.
- **FR-2 (Code Folding and Editor Scanners):** The audit must evaluate the JSON, YAML, and XML
  structure scanners, the background folding scan, how fold regions are applied, and editor
  features that rescan or re-render as the user types (variable autocomplete, strict rendering,
  highlighting). It must state:
  - which work runs off the main thread;
  - how stale or superseded scans are cancelled or coalesced;
  - how scan cost and the main-thread share scale with document size;
  - whether a size threshold or guard exists.
- **FR-3 (Search Flows):** The audit must evaluate response search and match counting, collection
  tree search and filtering, stream inspector search, and other incremental search or filter
  features. It must state for each flow:
  - its trigger and debounce;
  - its result caps;
  - whether it runs on the main thread;
  - how its cost scales with document size or collection size.
- **FR-4 (UI Main-Thread Responsiveness):** The audit must produce an inventory of work that runs
  on the Qt main thread and can block it: synchronous file I/O, CPU-heavy transforms, lock
  acquisition, nested `processEvents` calls, and high-frequency signal delivery. Each entry gives:
  - the trigger;
  - the input dimension it scales with;
  - any guard or background path;
  - an estimated or measured blocking time against the reference workload profiles.

  The stalls already ticketed as `PYPOST-1647` and `PYPOST-1621` are only cross-referenced.
- **FR-5 (Concurrent MCP Multi-Server Operations):** The audit must evaluate how PyPost behaves
  with several MCP servers running at once:
  - start, stop, and reconfiguration latency as the number of servers grows;
  - concurrency limits and queueing for inbound tool calls;
  - worker-process supervision and heartbeat cost;
  - IPC and proxy throughput, including the size of payloads crossing process boundaries;
  - whether one slow or failing server can delay the other servers or the GUI.

  The registry reconfiguration-lock stall already ticketed as `PYPOST-1647` is only
  cross-referenced.
- **FR-6 (Git Library Sync and Cancellation):** The audit must evaluate sync, clone, fetch, and
  manifest-discovery latency, and how it scales with repository size. It must cover subprocess
  timeouts, how long it takes from a user's cancel to the operation actually stopping, and whether
  any Git work or waiting happens on the main thread. Git argument and environment hardening
  (`PYPOST-1628`) stays with `PYPOST-1614`.
- **FR-7 (Worker and Thread Lifecycle Overhead):** The audit must inventory every `QThread`
  subclass, `threading.Thread` creation site, executor or pool, and child process. For each one it
  must state:
  - how often it is created (per application, per operation, per item);
  - whether it is reused;
  - its join and dispose behavior and shutdown latency;
  - whether threads can leak or become zombies.

  It must compare the inventory with the `PYPOST-689` counts. The disposal and join defects already
  ticketed as `PYPOST-1646` and `PYPOST-1649` are only cross-referenced.
- **FR-8 (Startup Time):** The audit must map the critical path to the first usable window for the
  desktop GUI, and to ready state for the headless daemon. It must name each step that is still
  synchronous and the input dimension it scales with (collections, environments, history,
  libraries, MCP servers, settings, styles). It must report startup timing evidence obtained under
  the rules of `FR-12`.
- **FR-9 (Storage and JSON/YAML Serialization):** The audit must evaluate how collections,
  environments, history, settings, library manifests, and overlays are read and written. It must
  cover:
  - full-file rewrites versus incremental writes, and write amplification per user action;
  - pretty-print and indentation cost;
  - YAML↔JSON conversion cost;
  - model validation and dump cost;
  - whether each read or write runs on the main thread or in the background, and how its cost
    scales with data size.
- **FR-10 (Collection Import Scalability):** The audit must evaluate decoding, parsing, conflict
  detection, and applying for collection imports and library collection imports, using the
  `10 MB` import file profile. It must report the off-thread boundaries, cancellation, the memory
  peak, and any step that is quadratic or runs on the main thread.
- **FR-11 (`PYPOST-689` Baseline Delta):** The audit must compare current inventories and risk
  areas with the `PYPOST-689` baseline. It must:
  - score each of the `12` follow-ups `R-P1-001`–`R-P3-004` (`PYPOST-753`–`PYPOST-764`) as exactly
    one of **Resolved**, **Partially resolved**, **Regressed**, or **Not addressed**, with
    `file:line` evidence of the current behavior;
  - re-check the unticketed findings `P-004`, `P-005`, and `P-015` and the unticketed main-thread items;
  - report growth in the inventory metrics;
  - name the new surfaces that `PYPOST-689` did not cover.
- **FR-12 (Evidence, Prioritized Findings, and Deduplicated Follow-Ups):** The audit must document
  prioritized findings under `ai-tasks/PYPOST-1618/`. Each finding gives:
  - a severity (`P0`–`P3`);
  - the affected component and user flow;
  - the driving input dimension;
  - the user-visible impact (freeze, memory growth, throughput loss, slow cancel or shutdown);
  - `file:line` evidence;
  - a high-level remediation direction;
  - cross-audit boundary notes and links to existing tickets where they apply.

  Every measurement follows the evidence discipline in `AC-10`. Every pre-existing test failure is
  handled by the triage rule in `AC-11`. The audit must define actionable items for follow-up Jira
  `Debt` issues only where the item is not already ticketed. The items are consolidated so that
  each finding is owned by exactly one ticket.

## Non-Functional Requirements

- **Evidence-based accuracy:** every count, inventory row, scaling claim, and delta score comes
  from repeatable repository inspection, existing `make` targets, or bounded scratch measurements.
  None of them comes from estimates without a source. The Step 1 indicator counts above are
  recounted in Step 4.
- **Measurement honesty:** every runtime figure records its method, environment (CPU, OS, Python
  and Qt versions), input size, and repetition count. It is labelled indicative, not a guarantee.
  A scaling claim made without measurement is labelled "by code analysis".
- **User-perceived impact first:** severity follows what the user experiences: main-thread
  blocking time, memory growth up to failure, throughput, and how quickly cancellation takes
  effect. Theoretical complexity alone does not set severity.
- **Clarity and self-containment:** a contributor who does not know every component can follow
  the findings. Each one separates confirmed gaps from compliant practice.
- **Traceability:** every finding names its affected component, its `PYPOST-689` delta status where
  one applies, any sibling-audit cross-reference, and its follow-up Jira issue or existing ticket.
- **No duplication:** no follow-up ticket repeats a defect already ticketed by `PYPOST-1613`–
  `PYPOST-1617` or by a `PYPOST-689` follow-up (`PYPOST-753`–`PYPOST-764`). A residual of a
  Partially resolved or Regressed follow-up becomes a new item that cites the original key.
- **Strict non-intrusiveness:** the audit leaves production code, tests, scripts, CI
  configuration, lock files, and `doc/` unmodified until Step 8. Measurements never write to the
  repository or to the user's PyPost data directories.
- **Proportionality:** review depth follows user impact. Flows that can freeze the GUI or exhaust
  memory at the reference workload sizes get the most attention.

## Constraints and Assumptions

- This is a Python codebase audit under epic `PYPOST-1612`. No production fixes, test edits, or
  tooling configuration changes are allowed within `PYPOST-1618`.
- `PYPOST-689` (`ai-tasks/PYPOST-689/` and `doc/dev/performance_audit.md`) is the historical
  baseline. The existing performance docs in `doc/dev/` (`collection_tree_performance.md`,
  `strict_rendering_performance.md`, `variable_autocomplete_performance.md`,
  `background_folding_scanner.md`, `response_search.md`, `response-streaming-display.md`,
  `mcp_concurrent_multiserver.md`, `zombie_thread_registry.md`) state the intended behavior that
  the code is checked against.
- The sibling audit artifacts under `ai-tasks/PYPOST-1613/` to `ai-tasks/PYPOST-1617/` and their
  Jira keys define the boundary of what is already found or ticketed.
- All repository commands run through existing `make` targets, wrapped as
  `td-log run test --task PYPOST-1618 -- make <target>`. `pytest`, `flake8`, `mypy`, and `pip` are
  never invoked directly (`AGENTS.md`).
- The audit cannot use an interactive display. GUI responsiveness is assessed from code analysis
  of main-thread call paths, from existing test evidence, and from bounded measurements of logic
  that does not need a GUI.
- Step 1 defines goals, requirements, scope boundaries, and acceptance criteria only. Step 2 owns
  the inspection method, the measurement plan, the `P0`–`P3` severity rubric, and the delta rubric
  definitions.

## Main Entities and Interactions (Business View)

| Entity | Description |
| --- | --- |
| User flow | A user-visible operation such as sending a request, opening a large response, folding, searching, importing, syncing a library, or starting the app. |
| Payload | Response, stream, or tool-result content whose size drives memory use and processing time. |
| Workspace | The user's collections, environments, history, settings, libraries, and MCP server configuration. Its size drives startup, storage, and search cost. |
| Main thread | The Qt GUI thread. Any long work on it is a visible freeze. |
| Background worker | A `QThread`, thread, pool, or child process that runs work away from the main thread, with a lifecycle cost. |
| MCP server and worker process | A configured MCP endpoint, possibly isolated in its own process, supervised and reached through IPC or a proxy. |
| Git library operation | A sync, clone, fetch, or discovery run against a library repository, which the user can cancel. |
| Bound or guard | A cap, threshold, debounce, or concurrency limit that keeps cost bounded. |
| Reference workload profile | The agreed "large" and "concurrent" input sizes that findings are judged against. |
| `PYPOST-689` baseline and delta | The historical performance benchmark and the four-state score for each of its follow-ups. |
| Sibling audit ticket | A remediation issue that `PYPOST-1613`–`PYPOST-1617` already created. It is cross-referenced, not duplicated. |
| Audit finding and follow-up Jira issue | A prioritized scalability gap with its user impact, plus the `Debt` ticket that tracks its remediation. |

**Interaction overview (business):**

1. A user flow takes a payload or workspace data of some size and does its work on the main
   thread, on background workers, or in MCP or Git child processes.
2. Bounds and guards decide whether the cost of that work stays acceptable as the input grows to
   the reference workload sizes.
3. Concurrent flows (several MCP servers, Git operations, streams) share threads, locks, and the
   main thread. Lifecycle and cancellation decide whether they stay responsive and shut down
   cleanly.
4. Comparing the observed state with `PYPOST-689`, and setting aside sibling audit tickets, gives
   prioritized findings and non-duplicated follow-up Jira issues.

## Acceptance Criteria (Audit Deliverables)

| ID | Criterion |
| --- | --- |
| AC-1 | Structured audit artifacts exist under `ai-tasks/PYPOST-1618/`. They contain an executive summary, explicit scope and non-goals, a methodology overview, the inventory of threads, workers, and main-thread work, prioritized findings, remediation recommendations, and an appendix with every scratch measurement source. Every row of the Jira scope coverage map points to at least one report section. |
| AC-2 | The payload assessment covers HTTP (including SSE and chunked streaming), WebSocket streams, and MCP tool results. For each one it states the copy count, the bounds that exist and are missing, the processing steps on the main thread, and memory and latency scaling at each payload and streaming size in the reference workload profiles (`FR-1`). |
| AC-3 | The folding, editor, and search assessment lists each scanner and search flow with its thread, trigger, debounce or coalescing, result caps, size threshold, and scaling with document or collection size, and checks the behavior against the corresponding `doc/dev/` performance docs (`FR-2`, `FR-3`). |
| AC-4 | The main-thread inventory lists every blocking operation found, with its trigger, input dimension, guard or background path, and estimated or measured blocking time. It cross-references `PYPOST-1621` and `PYPOST-1647` without re-ticketing them (`FR-4`). |
| AC-5 | The MCP assessment covers start, stop, and reconfiguration scaling to `10` servers, inbound tool-call concurrency and queueing, supervision and heartbeat cost, IPC and proxy payload throughput, and whether a slow server is isolated from the others and from the GUI (`FR-5`). |
| AC-6 | The Git and lifecycle assessment states Git operation latency and timeouts, how long cancellation takes to stop an operation, and main-thread exposure. It also gives a complete inventory of `QThread` subclasses, thread creation sites, pools, and child processes with creation frequency, reuse, join and dispose behavior, and shutdown latency, compares it with the `PYPOST-689` counts, and cross-references `PYPOST-1646` and `PYPOST-1649` (`FR-6`, `FR-7`). |
| AC-7 | The startup, storage, and import assessment maps the GUI and daemon startup critical paths with each synchronous step and its input dimension. It covers read and write patterns, write amplification, and JSON/YAML and model serialization cost for every persisted data type, and evaluates collection import at the `10 MB` profile with off-thread boundaries, cancellation, and memory peak (`FR-8`, `FR-9`, `FR-10`). |
| AC-8 | The delta against `PYPOST-689` scores each of the `12` follow-ups (`PYPOST-753`–`PYPOST-764`) as exactly one of Resolved, Partially resolved, Regressed, or Not addressed with `file:line` evidence. It re-checks `P-004`, `P-005`, `P-015` and the unticketed main-thread items, reports inventory growth, and names new uncovered surfaces (`FR-11`). |
| AC-9 | Every finding gives severity (`P0`–`P3` per the Step 2 rubric), component and user flow, driving input dimension, user-visible impact, `file:line` evidence, a remediation direction, and cross-audit boundary notes (`PYPOST-1613`–`PYPOST-1617`). Actionable items that are not already ticketed are consolidated into follow-up `Debt` items, each finding owned by exactly one item. No item duplicates a sibling key. Each item is created as a Jira `Debt` issue under epic `PYPOST-1612` (Phase D), and its key is written back into `60-tech-debt.md` and linked from the report's finding rows (`FR-12`). |
| AC-10 | Evidence discipline holds. Each claim cites `file:line` or a named `make` output. Repository commands use only this allowlist of existing `make` targets, through `td-log`: `test`, `lint`, `typecheck`, `verify-ai-tasks`, `check-baseline-metrics`, `check-mcp-fixtures`, and `check-ci-duration-evidence` (the three `check-*` targets run their scripts in `--check` mode, which reads files only and makes no network calls). Targets that write files, install packages, make network calls, or start the app are not used. The allowed targets are used only while the `venv-test` / `venv-otel` stamps are newer than `pyproject.toml`, so they install nothing. Examples: `lock*` and `check-lock*` (write `*.check` files and resolve packages over the network), `install`, `check-license-inventory` and `security-audit` (depend on `install`), `check-package-data` (builds a wheel with `pip` in the tree), `test-slow` (depends on `check-package-data`), `baseline-metrics` and `generate-*` (write repository files), `refresh-ci-duration-evidence` (fetches timings from the GitHub Actions API), and `run*` (start the app). Any scratch script lives outside the repository, only reads the repository, uses synthetic inputs in the scratch directory, makes no network calls, does not touch the user's PyPost data directories, has an explicit time and input-size bound, and has its source included in the report appendix. Runtime figures record environment, input size, and repetition count. |
| AC-11 | Failing-test triage follows `failing-tests-triage.md` (the shared top-down skill rule). `make test` runs once in Step 4 through `td-log` on the unmodified tree. Because the audit changes no code, that tree is the task base commit, and the run is the baseline run. Its exit code and failing node IDs are recorded. Each failing node ID may be re-run once through `make test PYTEST_ARGS="<node id>"` (`Makefile:26`, `:173`) to tell flaky failures from reproducible ones. A flaky failure records its observed pass/fail rate. A failure is linked to an existing open Jira issue (found with JQL `text ~ "<node id>"`) only if it names the same node ID or file. Every other failure is recorded in `60-tech-debt.md` as `NON-BLOCKER — pre-existing` and filed in Phase D as a `Debt` issue (labels `tech-debt`, `failing-test`) with the full node IDs (one per line), the repro command exactly as run, the base commit, a per-test failure excerpt (assertion or exception plus the last ~15 lines of output), the suspected cause in one line or `root cause not investigated`, and the task key `PYPOST-1618`; one issue per failure cluster, priority from impact. No failure is fixed, skipped, or marked `xfail` within `PYPOST-1618`. |
| AC-12 | Audit-only discipline holds. `pypost/`, `tests/`, `scripts/`, build files, lock files, and CI workflows stay unmodified for the whole task. `doc/` is edited only in Step 8. Apart from files that were already untracked before the task started, `git status` at each step shows changes only under `ai-tasks/PYPOST-1618/` (and under `doc/` in Step 8). |

## Workflow Notes for Later Steps

- **Step 2 (Architecture)** must define:
  - the `P0`–`P3` severity rubric, tied to user-perceived thresholds. Suggested anchors: `P0` for
    a crash, out-of-memory, or indefinite hang reachable at the reference workload sizes with
    default settings; `P1` for main-thread blocking `≥ 1 s`, unbounded memory growth, or
    cancellation or shutdown that does not finish in a bounded time; `P2` for blocking between
    `100 ms` and `1 s`, or noticeable throughput loss; `P3` for hygiene, missing guards with low
    reachability, or documentation gaps;
  - how the `PYPOST-689` P1–P3 ratings map onto the new rubric;
  - exact definitions of the four delta states;
  - the measurement plan, including which existing `make` targets are run;
  - the inventory method;
  - the scope of any scratch scripts.
- **Step 3 (Failing Repro):** prepared rationale: `Step 3: N/A — no behavioral change (audit/
  analysis only)`. The task changes no runtime behavior, and `AC-12` forbids edits to `tests/`.
  Each follow-up ticket created in Step 7 runs its own Top-Down Step 3.
- **Step 7 (Technical Debt):** consolidated `Debt` items with acceptance criteria. The
  orchestrator creates the Jira issues in Phase D and writes the keys back into `60-tech-debt.md`.
- **Step 8 (Dev Docs):** refresh `doc/dev/performance_audit.md`, with `PYPOST-689` figures
  relabelled as the historical baseline, and fix its stale self-referential thread-model link.

## Q&A

There was no user available during Step 1. Each answer below is a documented default decision
that later steps may revisit only with recorded justification.

| Question | Answer |
| --- | --- |
| Why re-audit performance after `PYPOST-689`? | All `12` `PYPOST-689` follow-ups are `Done` in Jira, but none has been re-verified as a whole. Thread usage grew from `4` + `3` modules to `23` `QThread`-referencing modules (`14` subclasses) and `8` thread-creating modules. Folding scanners, WebSocket streams, multi-server MCP worker processes, the Git library, collection import, YAML serialization, and the daemon were never audited for scalability. |
| Will `PYPOST-1618` fix performance defects? | No. It is an audit-only task. All remediation goes into follow-up Jira issues (`AC-12`). |
| What do "large" and "concurrent" mean? | The reference workload profiles define them (for example `10 MB` and `50 MiB` payloads, `5,000` requests, `10` MCP servers). Step 2 may refine the sizes with a recorded reason. |
| Can the audit run benchmarks? | Only bounded ones. Repository commands use existing `make` targets via `td-log`. No benchmark code is added to the repository. Read-only scratch scripts outside the repository are allowed under the `AC-10` limits, and their sources go into the report appendix. GUI responsiveness without a display is assessed by code analysis and labelled that way. |
| Which `make` targets may be used? | Only the `AC-10` allowlist: `test`, `lint`, `typecheck`, `verify-ai-tasks`, `check-baseline-metrics`, `check-mcp-fixtures`, and `check-ci-duration-evidence`. `test-slow` is excluded because it depends on `check-package-data`, which builds a wheel with `pip` in the tree. Slow-test evidence comes from reading the existing slow tests, not from running them. `check-lock*`, `check-license-inventory`, `check-package-data`, `security-audit`, `refresh-ci-duration-evidence`, and every target that writes files, installs packages, makes network calls, or starts the app are excluded. |
| Does Jira `Done` count as Resolved for a `PYPOST-689` follow-up? | No. Each score comes from current code evidence (`file:line`), and existing tests are supporting evidence. A fix that landed and later weakened is scored Regressed. A fix that covers only some paths, such as only HTTP and not WebSocket, is scored Partially resolved. |
| What is the `PYPOST-689` key range? | `PYPOST-753`–`PYPOST-764` (`12` items), confirmed through Jira summaries. Some `Jira:` lines in `ai-tasks/PYPOST-689/60-tech-debt.md` are misplaced, and the mapping table above fixes the order. |
| How are overlaps with sibling audits handled? | Keys in the coordination table are cross-referenced only. A finding in the same code is new only if it describes a different defect (a different input dimension, trigger, or resource). Example: `PYPOST-1647` owns the supervisor lock stall, but MCP start-up scaling with `N` servers would be new. |
| What happens to failing tests? | They are triaged per `AC-11` and `failing-tests-triage.md`. The Step 4 `make test` run on the unmodified tree is the base-commit baseline. A failing node ID may be re-run once with `make test PYTEST_ARGS="<node id>"` to find flaky tests. Sibling audits recorded failures linked to `PYPOST-1474`, `PYPOST-1552`, `PYPOST-1553`, `PYPOST-1554`, `PYPOST-1566`, `PYPOST-1567`, `PYPOST-1636`, `PYPOST-1639`, and `PYPOST-1640`. A failure is linked to one of those keys, or to another existing open Jira issue found with JQL `text ~ "<node id>"`, only if it names the same node ID or file and is still open. Any other failure is recorded `NON-BLOCKER — pre-existing` in `60-tech-debt.md` and filed in Phase D as a `Debt` issue (labels `tech-debt`, `failing-test`) with the full node IDs (one per line), the repro command exactly as run, the base commit, a per-test failure excerpt (assertion or exception plus the last ~15 lines of output), the suspected cause in one line or `root cause not investigated`, and the task key `PYPOST-1618`; one issue per failure cluster, priority from impact. Nothing is fixed. A failing timing or latency test can also be used as evidence for a finding. |
| Who creates the follow-up Jira issues? | The orchestrator, in Phase D after Step 7, as consolidated `Debt` issues under epic `PYPOST-1612`. Step 7 writes the items with acceptance criteria. Keys are written back into `60-tech-debt.md`. |
| Is a P0 level needed when `PYPOST-689` used P1–P3? | Yes. The sibling audits use `P0`–`P3`. Step 2 defines the rubric and its mapping from the `PYPOST-689` ratings. |
| Why is Step 3 `N/A`? | The task changes no runtime behavior, and `AC-12` forbids edits to `tests/`. A red test would break the audit boundary. Each follow-up ticket writes its own failing repro. |
| When are developer docs updated? | `doc/dev/performance_audit.md` is refreshed in Step 8 only. Step 1 produces only the roadmap and this requirements baseline. |
