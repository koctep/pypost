# PYPOST-1648 Decomposition Notes: Decompose Six Extreme-Complexity Functions

## Epic Overview

**Epic Key**: [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648)  
**Summary**: Decompose six extreme-complexity functions (`LibraryVariableResolver.resolve`,
`McpProcessSupervisor._monitor_loop`, `worker_main`, `_McpServerEditor.__init__`,
`reconcile_references`, `_on_ssl_errors`) into CC<15 / ND<=3 helpers  
**Sprint**: 2133 (Decompose Complex Functions)  
**Decomposed by**: [PYPOST-1672](https://pypost.atlassian.net/browse/PYPOST-1672)
(`ai-tasks/PYPOST-1672/10-requirements.md`, `ai-tasks/PYPOST-1672/20-architecture.md`)

### Problem Statement

The epic is follow-up debt `TD-3` of the maintainability audit
[PYPOST-1616](https://pypost.atlassian.net/browse/PYPOST-1616), finding `F-P1-003` (P1 — High).
Six functions concentrate variable resolution, MCP worker supervision, worker IPC dispatch, MCP
server editing, reference reconciliation, and TLS error handling in monolithic control flow.
Values are quoted from `doc/dev/maintainability_audit.md` § Complexity Hotspots and
`ai-tasks/PYPOST-1616/30-audit-report.md` `F-P1-003`:

| # | Function (owner) | Module:line | LOC / `CC` / `ND` |
| - | ---------------- | ----------- | ----------------- |
| 1 | `resolve` (`LibraryVariableResolver`) | `pypost/core/variable_resolver.py:43` | 267 / 79 / 5 |
| 2 | `_monitor_loop` (`McpProcessSupervisor`) | `pypost/core/mcp_process_supervisor.py:743` | 340 / 65 / 10 |
| 3 | `worker_main` (module function) | `pypost/core/mcp_worker_process.py:149` | 209 / 45 / 5 |
| 4 | `__init__` (`_McpServerEditor`) | `pypost/ui/dialogs/mcp_servers_dialog.py:458` | 229 / 43 / 4 |
| 5 | `reconcile_references` (`MCPServerRegistry`) | `pypost/core/mcp_server_registry.py:720` | 169 / 40 / 4 |
| 6 | `_on_ssl_errors` (`QtWebSocketTransport`) | `pypost/core/qt/websocket_transport.py:88` | 63 / 19 / 6 |

A 13 SP epic touching six unrelated subsystems cannot be delivered, reviewed, or rolled back as
one unit. No make target measured `CC` / `ND` at decomposition time (HEAD `ef032ce3`).

### Scope and Constraints

- **Granularity & Sizing**: Fibonacci estimates (1, 2, 3, 5); no child exceeds 5 SP.
- **Sprint Alignment**: all 8 children are in **Sprint 2133** ("Decompose Complex Functions").
- **Type and labels**: every child is `Debt`, priority `High`, labels `audit`, `code-quality`,
  `tech-debt`, parent PYPOST-1648.
- **Workflow Compliance**: each child runs the full Top-Down lifecycle (Steps 1–8).
- **No behaviour change**: helpers are extracted in place (same class or module, after the
  target); log event names, IPC messages, signals, and public signatures stay identical.
- **Quality Gates**: `make lint`, `make typecheck`, `make check-baseline-metrics` exit 0;
  `make test` without new failures; mypy-baseline totals and `FILE_CAPS` values never increase.

---

## Business Goals & Acceptance Criteria

### Core Business Concepts

1. **Measured complexity target**: every target function and every extracted helper reaches
   `CC < 15` and `ND <= 3`, measured with the PYPOST-1616 AST formulas by a make target.
2. **Characterization first**: each refactor lands behind tests written before it, which pass on
   the original code and unchanged after the refactor.
3. **Explicit ordering**: overlaps with neighbouring debt (`TD-2` PYPOST-1647, PYPOST-1626,
   PYPOST-1652, PYPOST-1569) are recorded on the child before work starts.

### Child Acceptance Criteria (template, filled per child in Jira)

1. `<function>` and every extracted helper have `CC < 15` and `ND <= 3`, shown by
   `make check-complexity` ([PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717)), or
   recorded as "unverifiable — no make target" if the child closes before PYPOST-1717 merges.
2. Characterization tests for `<behaviours>` are added before the refactor, pass on the original
   code, and pass unchanged after it; `<covering test files>` pass unchanged.
3. Public signatures, signals, log event names, and IPC messages of the owner are unchanged.
   The per-site log list to preserve (file:line, level, format string) is in
   `ai-tasks/PYPOST-1672/50-observability.md` § Downstream Observability Expectations.
4. The Quality Gates list above holds.
5. New or changed tests use `@pytest.mark.timeout` and bounded waits (`do-testing`).
6. Ordering constraints are met and recorded in the child's roadmap.

---

## Scope Breakdown and Slicing Strategy

One function per child, plus a tooling child that makes AC-1 verifiable and a split of the
`_monitor_loop` work into an unblocked test-only half and a decomposition half blocked by
PYPOST-1647. Table order is the intended execution order.

| Child ID | Jira Key | Summary | SP | Dependencies | Focus Area | Sprint |
| --- | --- | --- | --- | --- | --- | --- |
| `DCF-7` | [PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717) | Add make check-complexity gate measuring McCabe CC and nesting depth ND per function | 5 SP | None | Tooling: stdlib-`ast` script, ratchet registry, `make check-complexity` / `complexity-report`, CI | Sprint 2133 |
| `DCF-1` | [PYPOST-1718](https://pypost.atlassian.net/browse/PYPOST-1718) | Decompose LibraryVariableResolver.resolve into per-layer resolution helpers (CC<15, ND<=3) | 5 SP | PYPOST-1717 (soft) | Row 1, `variable_resolver.py` | Sprint 2133 |
| `DCF-6` | [PYPOST-1719](https://pypost.atlassian.net/browse/PYPOST-1719) | Decompose QtWebSocketTransport._on_ssl_errors into TLS error parsing helpers (CC<15, ND<=3) | 2 SP | PYPOST-1717 (soft) | Row 6, `qt/websocket_transport.py` | Sprint 2133 |
| `DCF-3` | [PYPOST-1720](https://pypost.atlassian.net/browse/PYPOST-1720) | Decompose worker_main into per-message IPC dispatch handlers (CC<15, ND<=3) | 3 SP | PYPOST-1717 (soft) | Row 3, `mcp_worker_process.py` | Sprint 2133 |
| `DCF-5` | [PYPOST-1721](https://pypost.atlassian.net/browse/PYPOST-1721) | Decompose MCPServerRegistry.reconcile_references into per-server-kind reference checks (CC<15, ND<=3) | 3 SP | PYPOST-1717 (soft); order with PYPOST-1626 | Row 5, `mcp_server_registry.py` | Sprint 2133 |
| `DCF-4` | [PYPOST-1722](https://pypost.atlassian.net/browse/PYPOST-1722) | Decompose _McpServerEditor.__init__ into section builders (CC<15, ND<=3) | 5 SP | PYPOST-1717 (soft); order with PYPOST-1626, PYPOST-1652, PYPOST-1569 | Row 4, `mcp_servers_dialog.py` | Sprint 2133 |
| `DCF-2a` | [PYPOST-1723](https://pypost.atlassian.net/browse/PYPOST-1723) | Add characterization tests for McpProcessSupervisor._monitor_loop transitions | 3 SP | None | Row 2 tests only, no production change | Sprint 2133 |
| `DCF-2b` | [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) | Decompose McpProcessSupervisor._monitor_loop into per-check monitor helpers (CC<15, ND<=3) | 5 SP | PYPOST-1647 (hard), PYPOST-1723 (hard), PYPOST-1717 (soft); order with PYPOST-1626 | Row 2, `mcp_process_supervisor.py` | Sprint 2133 |

All Jira summaries carry the `[PYPOST-1648]` prefix (omitted above for width).

**Total Estimated Effort**: 31 SP across 8 child issues (estimates 5, 5, 2, 3, 3, 5, 3, 5),
against the epic's 13 SP. The difference comes from a characterization suite before each
refactor, the tooling child, and the `_monitor_loop` split.

---

## Detailed Child Task Descriptions

Jira descriptions are authoritative; each has the sections Origin & Context, Problem & Scope,
Affected files, Acceptance Criteria, Dependencies & Coordination. Helper plans are in
`ai-tasks/PYPOST-1672/20-architecture.md` § Architecture (one section per `DCF-*` ID).

### [PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717) (DCF-7): Complexity gate

- **Parent**: PYPOST-1648 · **Sprint**: 2133 · **SP**: 5 · **Depends on**: none (run first)
- **Scope**: stdlib-`ast` script implementing the PYPOST-1616 `CC` / `ND` formulas, a
  per-function ratchet registry seeded with the six targets at measured values,
  `make check-complexity` and `make complexity-report MODULE=<path>`, wired into `make check`
  and the CI lint job; `AGENTS.md` and `doc/dev/` updated. No product function changes.
- **Files**: `scripts/`, `Makefile`, `.github/workflows/test.yml`, `AGENTS.md`, `doc/dev/`,
  `tests/test_check_function_complexity.py`, `tests/fixtures/complexity/`.
- **AC**: frozen-fixture calibration reproduces `79/5, 65/10, 45/5, 43/4, 40/4, 19/6` (or
  records measured vs audit per the mismatch policy); exit 1 on an exceeded cap or a missing
  qualname; nested defs measured separately; red test for the script first; gates per template.

### [PYPOST-1718](https://pypost.atlassian.net/browse/PYPOST-1718) (DCF-1): `resolve`

- **Parent**: PYPOST-1648 · **Sprint**: 2133 · **SP**: 5 · **Depends on**: PYPOST-1717 (soft)
- **Scope**: 267 LOC / CC 79 / ND 5 → `_CollectionScope`, `_LayerAccumulator`, per-layer,
  validation, logging, and strict-mode helpers. Caller `LibraryRuntimeResolver._resolve`.
- **Files**: `pypost/core/variable_resolver.py`,
  `tests/test_variable_resolver_characterization.py` (new).
- **AC**: characterize layer precedence and provenance, namespace prefixes, validation / strict
  codes, and key order; the 9 covering files of row 1 pass unchanged; template items 1–6.

### [PYPOST-1719](https://pypost.atlassian.net/browse/PYPOST-1719) (DCF-6): `_on_ssl_errors`

- **Parent**: PYPOST-1648 · **Sprint**: 2133 · **SP**: 2 · **Depends on**: PYPOST-1717 (soft)
- **Scope**: 63 LOC / CC 19 / ND 6 → SSL-error classification and certificate-detail helpers;
  broad catches kept as is. Caller: Qt slot on `QWebSocket.sslErrors`
  (`websocket_transport.py:46`).
- **Files**: `pypost/core/qt/websocket_transport.py`, `tests/test_websocket_tls_policy.py` or a
  new characterization file.
- **AC**: classification and certificate details forwarded to `on_tls_errors` are pinned; the 4
  covering files of row 6 pass unchanged; moved catch lines noted for PYPOST-1655.

### [PYPOST-1720](https://pypost.atlassian.net/browse/PYPOST-1720) (DCF-3): `worker_main`

- **Parent**: PYPOST-1648 · **Sprint**: 2133 · **SP**: 3 · **Depends on**: PYPOST-1717 (soft)
- **Scope**: 209 LOC / CC 45 / ND 5 → `_WorkerSession` state object, a dispatch table, and
  per-message handlers. Callers `spawn_worker`, `_attempt_restart`.
- **Files**: `pypost/core/mcp_worker_process.py`,
  `tests/test_mcp_worker_main_characterization.py` (new).
- **AC**: per-message IPC replies, start / stop / exit handshake, version gate, and debug gating
  pinned; the 2 covering files of row 3 pass unchanged; coordinate PYPOST-1660, PYPOST-1661.

### [PYPOST-1721](https://pypost.atlassian.net/browse/PYPOST-1721) (DCF-5): `reconcile_references`

- **Parent**: PYPOST-1648 · **Sprint**: 2133 · **SP**: 3 · **Depends on**: PYPOST-1717 (soft);
  before PYPOST-1626 or follow its layout
- **Scope**: 169 LOC / CC 40 / ND 4 → per-kind missing-reference checks and a shared fail
  helper. Callers in `McpControlsPresenter`.
- **Files**: `pypost/core/mcp_server_registry.py`,
  `tests/test_mcp_registry_reconcile_characterization.py` (new).
- **AC**: kept vs failed per kind, status text, return value, and lookup call order pinned; the
  7 covering files of row 5 pass unchanged; overlap with PYPOST-1647 noted.

### [PYPOST-1722](https://pypost.atlassian.net/browse/PYPOST-1722) (DCF-4): editor `__init__`

- **Parent**: PYPOST-1648 · **Sprint**: 2133 · **SP**: 5 · **Depends on**: PYPOST-1717 (soft);
  before PYPOST-1626 / PYPOST-1652 or follow their layout
- **Scope**: 229 LOC / CC 43 / ND 4 → section builders called in HEAD order. Out of scope: the
  16-parameter count (PYPOST-1652) and `_conflicting_server_for_port` (PYPOST-1569). Callers
  `McpServersDialog._add` / `_edit`.
- **Files**: `pypost/ui/dialogs/mcp_servers_dialog.py`,
  `tests/test_mcp_server_editor_construction_characterization.py` (new).
- **AC**: construction per server mode (widgets, defaults, row order, bindings) pinned; the 13
  covering files of row 4 pass unchanged; template items 1–6.

### [PYPOST-1723](https://pypost.atlassian.net/browse/PYPOST-1723) (DCF-2a): monitor tests

- **Parent**: PYPOST-1648 · **Sprint**: 2133 · **SP**: 3 · **Depends on**: none; should land
  before PYPOST-1647 starts
- **Scope**: tests only. Fake `_WorkerRecord`s and processes with injected policies and samplers
  drive the real monitor thread; cases cover counter reset, restart scheduling, exit reaping,
  soft / hard RSS, heartbeat send and timeout, and callback errors.
- **Files**: `tests/test_mcp_monitor_loop_characterization.py` (new).
- **AC**: AC-1 N/A (no production change); tests pass on HEAD; the 9 covering files of row 2
  pass unchanged; no file under `pypost/` changes.

### [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) (DCF-2b): `_monitor_loop`

- **Parent**: PYPOST-1648 · **Sprint**: 2133 · **SP**: 5 · **Depends on**: PYPOST-1647 Done and
  PYPOST-1723 Done (hard); PYPOST-1717 (soft); before PYPOST-1626 or follow its layout
- **Scope**: 340 LOC / CC 65 / ND 10 → `_MonitorTick`, per-check helpers, and post-lock
  dispatch. **If PYPOST-1647 is not Done when picked, skip or escalate — do not start.** The
  estimate assumes PYPOST-1647 lands the snapshot-then-act shape; re-estimate at pickup if the
  post-1647 structure differs.
- **Files**: `pypost/core/mcp_process_supervisor.py`,
  `tests/test_mcp_monitor_loop_characterization.py` (cases added only).
- **AC**: the PYPOST-1723 suite passes before and unchanged after the refactor; the 9 covering
  files of row 2 pass unchanged; template items 1–6.

---

## Coordination With Neighbouring Issues

| Issue | Relation | Children |
| --- | --- | --- |
| [PYPOST-1647](https://pypost.atlassian.net/browse/PYPOST-1647) (`TD-2`, lock discipline, outside sprint) | Hard blocker (`Blocks` link) | PYPOST-1724; protected by PYPOST-1723 |
| [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626) (split `> 1,000` LOC modules, outside sprint) | Children go first or follow its layout; caps never raised | PYPOST-1721, PYPOST-1722, PYPOST-1724 |
| [PYPOST-1652](https://pypost.atlassian.net/browse/PYPOST-1652) (Epic, parameter objects, `TD-7`) | Owns the 16-parameter reduction | PYPOST-1722 |
| [PYPOST-1569](https://pypost.atlassian.net/browse/PYPOST-1569) (`_conflicting_server_for_port`) | Method left untouched | PYPOST-1722 |
| [PYPOST-1655](https://pypost.atlassian.net/browse/PYPOST-1655) (Epic, narrow broad catches, `TD-10`) | Catches kept; moved lines noted | PYPOST-1719, PYPOST-1724 |
| [PYPOST-1654](https://pypost.atlassian.net/browse/PYPOST-1654) (`TD-9`) | May adjust catches later; children keep them | PYPOST-1720 |
| [PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660), [PYPOST-1661](https://pypost.atlassian.net/browse/PYPOST-1661) | May edit `worker_main` (logging setup, metrics over IPC) | PYPOST-1720 |
| [PYPOST-1637](https://pypost.atlassian.net/browse/PYPOST-1637), [PYPOST-1643](https://pypost.atlassian.net/browse/PYPOST-1643) (coverage Debts) | Complementary coverage | PYPOST-1723, PYPOST-1719 |
| [PYPOST-1621](https://pypost.atlassian.net/browse/PYPOST-1621) (registry signals) | Does not touch `reconcile_references` | PYPOST-1721 |

Jira links created (best effort, descriptions remain authoritative): PYPOST-1724 is blocked by
PYPOST-1647 and PYPOST-1723; PYPOST-1718, 1719, 1720, 1721, 1722, 1724 relate to PYPOST-1717;
PYPOST-1722 relates to PYPOST-1652 and PYPOST-1569; PYPOST-1721, 1722, 1724 relate to
PYPOST-1626; PYPOST-1719, 1724 relate to PYPOST-1655; PYPOST-1720 relates to PYPOST-1660 and
PYPOST-1661.

---

## Dependency Graph and Execution Sequence

```mermaid
flowchart LR
    T2["PYPOST-1647 TD-2<br/>lock discipline<br/>(outside sprint)"]
    D7["PYPOST-1717 DCF-7<br/>check-complexity gate (5 SP)"]
    D1["PYPOST-1718 DCF-1 resolve (5 SP)"]
    D6["PYPOST-1719 DCF-6 _on_ssl_errors (2 SP)"]
    D3["PYPOST-1720 DCF-3 worker_main (3 SP)"]
    D5["PYPOST-1721 DCF-5 reconcile_references (3 SP)"]
    D4["PYPOST-1722 DCF-4 _McpServerEditor.__init__ (5 SP)"]
    D2a["PYPOST-1723 DCF-2a monitor characterization (3 SP)"]
    D2b["PYPOST-1724 DCF-2b _monitor_loop (5 SP)"]
    P1626["PYPOST-1626 host splits<br/>(outside sprint)"]
    P1652["PYPOST-1652 param objects<br/>(epic, outside sprint)"]
    D7 -.soft.-> D1 & D6 & D3 & D5 & D4 & D2b
    T2 ==blocks==> D2b
    D2a ==blocks==> D2b
    D2a -.protects.-> T2
    D5 -.before.-> P1626
    D4 -.before.-> P1626
    D2b -.before.-> P1626
    D4 -.before.-> P1652
```

### Execution Strategy

1. **Phase 1 (Gate)**: PYPOST-1717 adds `make check-complexity`, so every later child proves
   AC-1 with a make target. PYPOST-1723 can run in parallel (tests only, unblocked) and should
   land before PYPOST-1647 starts.
2. **Phase 2 (Function refactors)**: PYPOST-1718, PYPOST-1719, PYPOST-1720, PYPOST-1721,
   PYPOST-1722 in that order. Each may run Steps 1–3 before PYPOST-1717 merges; a child that
   closes earlier records AC-1 as "unverifiable — no make target" with a link to PYPOST-1717.
3. **Phase 3 (Blocked refactor)**: PYPOST-1724 starts only when PYPOST-1647 and PYPOST-1723 are
   Done; otherwise the sprint runner skips or escalates it.

---

## Sprint 2133 Allocation Summary

All children are assigned to **Sprint 2133** ("Decompose Complex Functions") and linked to parent
epic **PYPOST-1648** (verified with `jira_get_issue` and JQL on 2026-12-09):

| Task Key | Story Points | Sprint | Hierarchy | Target Milestone |
| --- | --- | --- | --- | --- |
| PYPOST-1717 (DCF-7) | 5 SP | Sprint 2133 | Child of PYPOST-1648 | Phase 1 (Gate) |
| PYPOST-1718 (DCF-1) | 5 SP | Sprint 2133 | Child of PYPOST-1648 | Phase 2 |
| PYPOST-1719 (DCF-6) | 2 SP | Sprint 2133 | Child of PYPOST-1648 | Phase 2 |
| PYPOST-1720 (DCF-3) | 3 SP | Sprint 2133 | Child of PYPOST-1648 | Phase 2 |
| PYPOST-1721 (DCF-5) | 3 SP | Sprint 2133 | Child of PYPOST-1648 | Phase 2 |
| PYPOST-1722 (DCF-4) | 5 SP | Sprint 2133 | Child of PYPOST-1648 | Phase 2 |
| PYPOST-1723 (DCF-2a) | 3 SP | Sprint 2133 | Child of PYPOST-1648 | Phase 1 (parallel) |
| PYPOST-1724 (DCF-2b) | 5 SP | Sprint 2133 | Child of PYPOST-1648 | Phase 3 (blocked by PYPOST-1647) |
| **Total** | **31 SP** | **Sprint 2133** | **8 child issues** | **Complete Epic Delivery** |
