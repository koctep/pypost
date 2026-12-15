# PYPOST-1673: Technical Debt Analysis

## Scope and Method

[PYPOST-1673](https://pypost.atlassian.net/browse/PYPOST-1673) is a pure planning and Jira
decomposition task. It decomposed epic
[PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663) (13 SP, `TD-6` / `F-P1-007` from
[PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617)) into 5 `Debt` children —
[PYPOST-1742](https://pypost.atlassian.net/browse/PYPOST-1742) through
[PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746)
(20 SP total) — in active **Sprint 2134 ("Execution ID Propagation")**, created 23 cross-issue
links, and authored `ai-tasks/PYPOST-1663/decomposition-notes.md`. It modifies zero production
code, tests, build configuration, or `doc/` files (`AC-9`). The debt analyzed below is debt that
the decomposition **introduced, accepted, or surfaced**: estimate drift, `FILE_CAPS` and
complexity-cap tightness, test-allowlist margin pressure, IPC `MSG_V = 1` schema evolution,
`TD-12` (`PYPOST-1669`) boundary coordination, neighbour file overlaps, and Step 4 worklog
accounting gaps.

Evidence was verified read-only on 2026-12-15 at base HEAD `31548c5f`:

- **Task and epic artifacts reviewed:** `ai-tasks/PYPOST-1673/00-roadmap.md`,
  `10-requirements.md`, `20-architecture.md`, `25-failing-repro.md`, `30-development.md`,
  `40-code-cleanup.md`, `50-observability.md`, and `ai-tasks/PYPOST-1663/decomposition-notes.md`.
- **Live Jira reads (zero writes):**
  - AC-6 positive JQL (`ORDER BY rank ASC`) → `5` children (`PYPOST-1742`..`PYPOST-1746`); AC-6
    negative JQL → `0`.
  - Full Sprint 2134 query (`ORDER BY priority DESC, rank ASC`) → `6` issues in exact DAG order
    (`PYPOST-1673`, `PYPOST-1742`, `PYPOST-1743`, `PYPOST-1744`, `PYPOST-1745`, `PYPOST-1746`).
  - Parent epic `PYPOST-1663` and 13 neighbouring issues (`PYPOST-1628`, `PYPOST-1645`,
    `PYPOST-1652`, `PYPOST-1654`, `PYPOST-1659`–`PYPOST-1662`, `PYPOST-1664`–`PYPOST-1666`,
    `PYPOST-1668`, `PYPOST-1669`) verified for status, SP, sprint, and scope ownership.
- **Live repository reads (zero edits to code/tests/docs):**
  - `git rev-parse --short HEAD` (`31548c5f`), `git diff --stat` (empty), `git status --short`
    (untracked `ai-tasks/PYPOST-1663/`, `ai-tasks/PYPOST-1673/`, `ai-tasks/sprint-2134/` only).
  - `scripts/audit_baseline_metrics.py` `FILE_CAPS` (`worker.py` `180/180`, `mcp_server_impl.py`
    `403/407`, `http_client.py` `399/418`, `tabs_presenter.py` `1,080/1,165`).
  - `function-complexity-caps.toml` (`111` total entries: `17` in `mcp_worker_process.py`, `26` in
    `mcp_process_supervisor.py`).
  - `tests/expected_log_allowlist.yaml` (`baseline_error_count: 255`, `error_margin: 5`, ceiling
    `260`).

Live state confirmed now:

- All 5 children (`PYPOST-1742`..`PYPOST-1746`): type `Debt`, priority `High`, status `To Do`,
  labels `audit` / `observability` / `tech-debt`, parent `PYPOST-1663`, Sprint `2134`, Fibonacci SP
  `2, 5, 5, 3, 5` (`20 SP` total), and `23` cross-issue links (`9 Blocks` + `14 Relates`).
- Sprint 2134 rank order matches the planned execution DAG with **zero external sprint blockers**
  (unlike Sprint 2133's `PYPOST-1647` stall in `PYPOST-1672`).

## Shortcuts Taken

- **Tactical in-file compaction instead of waiting for `PYPOST-1652` headroom restoration:**
  `pypost/core/qt/worker.py` (`180/180`) and `pypost/core/mcp_server_impl.py` (`403/407`) sit at
  zero/near-zero `FILE_CAPS` headroom, and epic `PYPOST-1652` is outside Sprint 2134. To keep
  Sprint 2134 self-contained (`NFR-1`) without raising `FILE_CAPS`, `20-architecture.md` § 2 uses
  comment/expression compaction and delegation to uncapped `mcp_observability.py` (with an optional
  `_resolve_worker_service` extraction fallback for `worker.py`). See TD-2.
- **Additive `MSG_V = 1` IPC envelope instead of a versioned `v = 2` schema:** keeping `MSG_V = 1`
  with optional `"execution_id"` / `"instance_id"` keys preserves
  `tests/test_mcp_ipc_protocol_version_repro.py` unchanged and avoids version collisions with
  `PYPOST-1660` and `PYPOST-1661`, at the cost of an unversioned additive dict schema. See TD-5.
- **Dual-shape compatibility shims for Sprint 2133 characterization suites:** `PYPOST-1744` uses
  `execution_id_suffix(None) -> ""`, `optional_execution_context(None)`, and a 5-tuple vs 7-tuple
  `_uvicorn_args` helper so 30+ monitor assertions, `conn.sent` checks, and both strict 5-param
  `uvicorn_hook` tests stay green unchanged. See TD-3.
- **Test-only pre-`worker_main` `FileHandler` wrapper to stay independent of `PYPOST-1660`:**
  `PYPOST-1746`'s process-mode Epic AC-6 test relies on stdlib `logging.basicConfig` being a no-op
  when root already has a handler so Sprint 2134 does not block on `PYPOST-1660`. See TD-5.
- **Epic SP left at 13 SP and 3 of 5 estimation worklogs skipped at `tokens_used: 0`:** the epic's
  `customfield_10016` remains `13` while children sum to `20 SP` (TD-1), and 3 draft estimators
  reported `tokens_used: 0` so no worklog was posted on `PYPOST-1744`–`PYPOST-1746` (TD-8).
- **Single automated estimation pass:** all five SP values came from one parallel read-only pass
  rather than team calibration (TD-10).

## Code Quality Issues

- **None in product code for `PYPOST-1673`:** zero files under `pypost/`, `tests/`, `scripts/`,
  `Makefile`, or `doc/` were modified (`git diff --stat` empty). Implementation quality belongs to
  `PYPOST-1742`–`PYPOST-1746`.
- **Artifact hygiene:** Step 5 (`40-code-cleanup.md`) already wrapped all 11 non-table lines over
  100 characters across `00-roadmap.md` and `20-architecture.md` and verified key, count, fence,
  and link consistency across all artifacts. No residual artifact defect was found in Step 7.
- **Surfaced for child execution:** tight `FILE_CAPS` budgets (`worker.py`, `mcp_server_impl.py`),
  zero-slack complexity caps (`17 + 26 = 43` functions), and dual-shape characterization shims in
  `PYPOST-1744` require disciplined straight-line helper design during Steps 2–5 of those children
  (TD-2, TD-3).

## Missing Tests

- **None for `PYPOST-1673`:** Step 3 is `N/A — no behavioral change` (`25-failing-repro.md`). Zero
  tests were added or modified, so there is no missing `@pytest.mark.timeout` blocker
  (`do-testing`).
- **Surfaced for child execution (`PYPOST-1742`–`PYPOST-1746`):**
  - All five new correlation suites (`tests/test_execution_context.py`,
    `tests/test_http_execution_id_propagation.py`,
    `tests/test_mcp_worker_execution_id_propagation.py`,
    `tests/test_git_execution_id_propagation.py`,
    `tests/test_mcp_tool_call_execution_id_propagation.py`) are deferred to their owning children
    with explicit `@pytest.mark.timeout(...)` budgets (`15 s`, `30 s`, `30 s`, `30 s`, `60 s`) and
    bounded waits (TD-9).
  - Forced worker/supervisor `ERROR` tests in `PYPOST-1744` must explicitly satisfy
    `tests/expected_log_allowlist.yaml` and `do-testing` `C1`–`C5` (TD-4).

## Performance Concerns

- **None at runtime for `PYPOST-1673`:** zero product code executes.
- **Downstream runtime & test-suite cost:**
  - `pypost/core/execution_context.py` is strictly stdlib-only (`contextlib`, `contextvars`, `uuid`)
    and Qt-free, preventing accidental `PySide6` import into MCP worker subprocess RSS.
  - Per-operation `uuid.uuid4().hex[:16]` minting and `ContextVar.get()` reads on log sites have
    negligible overhead; all 3 new child log sites are `DEBUG` only.
  - Real `spawn` MCP worker startup (`PYPOST-1746`), offscreen Qt `QThread` execution
    (`PYPOST-1743`), and real local `git` subprocess tests (`PYPOST-1745`) add modest CI wall-clock
    time and require bounded polling rather than sleeps (TD-9).

## Technical Debt Items

A **BLOCKER** is any defect that leaves an acceptance criterion of `PYPOST-1673` (`AC-1`..`AC-9`)
broken or incomplete. Deferred implementation work or coordination owned by an existing Jira issue
is `NON-BLOCKER` for `PYPOST-1673`.

| ID | Item | Priority | Blocker for `PYPOST-1673` | Owner |
| --- | --- | --- | --- | --- |
| TD-1 | Epic SP drift: `PYPOST-1663` says `13 SP`; its 5 Debt children total `20 SP` (`22 SP` incl. `PYPOST-1673`) | Low | NON-BLOCKER | [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663) |
| TD-2 | `FILE_CAPS` tightness on `worker.py` (`180/180`, 0 headroom) and `mcp_server_impl.py` (`403/407`, 4 headroom) | Medium | NON-BLOCKER | [PYPOST-1652](https://pypost.atlassian.net/browse/PYPOST-1652), [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743), [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746) |
| TD-3 | Zero-slack complexity caps (`17 + 26 = 43` functions) and dual-shape characterization shims in `PYPOST-1744` | Medium | NON-BLOCKER | [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744) |
| TD-4 | `tests/expected_log_allowlist.yaml` tight margin (`255/260`) and unlisted worker/supervisor `ERROR` loggers | Medium | NON-BLOCKER | [PYPOST-1645](https://pypost.atlassian.net/browse/PYPOST-1645), [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744), [PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745) |
| TD-5 | Additive `MSG_V = 1` IPC schema and `PYPOST-1746` `basicConfig` assumption vs `PYPOST-1660` / `PYPOST-1661` | Medium | NON-BLOCKER | [PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660), [PYPOST-1661](https://pypost.atlassian.net/browse/PYPOST-1661), [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744), [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746) |
| TD-6 | Strict `TD-12` (`PYPOST-1669`) boundary: HTTP/Git failure/timeout/cancel events stay unlinked until `PYPOST-1669` lands | Medium | NON-BLOCKER | [PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669), [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743), [PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745) |
| TD-7 | File & doc overlaps with 8 open neighbour Debt tickets (`PYPOST-1659`, `1662`, `1664`, `1665`, `1666`, `1668`, `1654`, `1628`) | Low | NON-BLOCKER | [PYPOST-1659](https://pypost.atlassian.net/browse/PYPOST-1659), [PYPOST-1662](https://pypost.atlassian.net/browse/PYPOST-1662), [PYPOST-1664](https://pypost.atlassian.net/browse/PYPOST-1664), [PYPOST-1665](https://pypost.atlassian.net/browse/PYPOST-1665), [PYPOST-1666](https://pypost.atlassian.net/browse/PYPOST-1666), [PYPOST-1668](https://pypost.atlassian.net/browse/PYPOST-1668), [PYPOST-1654](https://pypost.atlassian.net/browse/PYPOST-1654), [PYPOST-1628](https://pypost.atlassian.net/browse/PYPOST-1628) |
| TD-8 | Estimation worklog gap: `tokens_used: 0` on 3 of 5 draft estimators (`PYPOST-1744`–`PYPOST-1746` skipped worklog) | Low | NON-BLOCKER | [PYPOST-1673](https://pypost.atlassian.net/browse/PYPOST-1673) (accepted process gap) |
| TD-9 | Real `spawn` MCP, offscreen Qt `QThread`, and local `git` subprocess correlation test timing risk | Low | NON-BLOCKER | [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743), [PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745), [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746) |
| TD-10 | Single-pass draft SP estimates (`5 SP` risk on `PYPOST-1744`/`1746`) and `file:line` anchor drift from `31548c5f` | Low | NON-BLOCKER | [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744), [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746) |
| TD-11 | Audit § 8.4 WebSocket session and Daemon rows remain `Partial` (explicitly outside `PYPOST-1663` scope) | Low | NON-BLOCKER | [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663) (accepted scope boundary) |

New Jira issues needed: **none** (`0` unticketed follow-ups). Every item maps to an existing Jira
owner or an accepted non-blocker boundary.

### TD-1: Epic SP drift (`13 SP` vs `20 SP`)

- **Description:** `PYPOST-1663` still carries `customfield_10016 = 13`. Its 5 Debt children
  (`PYPOST-1742`–`PYPOST-1746`) total `20 SP` (`2, 5, 5, 3, 5`), and `PYPOST-1673` (`2 SP`, also a
  child of the epic) brings total child SP to `22 SP`. The +7 SP delta was planned (`NFR-3`): five
  independent Top-Down Steps 1–8 cycles, three real-runtime correlation suites (offscreen Qt, real
  `spawn` MCP worker, real local Git), `FILE_CAPS` preservation, and 43 complexity-capped
  functions.
- **Impact:** Epic-level roadmap views reading the epic field show `13 SP` instead of `20 SP`.
  Sprint 2134 velocity is **not** affected because `PYPOST-1663` is not in any sprint
  (`customfield_10020` is null).
- **Options (project owner decision; outside `PYPOST-1673` scope):**
  - (a) Update `PYPOST-1663` to `20 SP` to match its Debt children.
  - (b) Clear `customfield_10016` on the epic so child roll-up is the single source of truth.
  - (c) Keep `13 SP` as original audit sizing with a comment pointing to
    `ai-tasks/PYPOST-1663/decomposition-notes.md`.
- **Owner:** Jira: [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663).

### TD-2: `FILE_CAPS` tightness on `worker.py` (`180/180`) and `mcp_server_impl.py` (`403/407`)

- **Description:** `scripts/audit_baseline_metrics.py` pins `pypost/core/qt/worker.py` at `180/180`
  (**0 lines headroom**) and `pypost/core/mcp_server_impl.py` at `403/407` (**4 lines headroom**),
  plus `pypost/core/http_client.py` at `399/418` (19 lines headroom). Epic
  [PYPOST-1652](https://pypost.atlassian.net/browse/PYPOST-1652) (`TD-7` from `PYPOST-1616`, Epic,
  Medium, 13 SP, To Do, outside Sprint 2134) explicitly owns restoring `>= 10%` headroom on six
  zero/near-zero headroom modules — including **both** `core/qt/worker.py` (`180/180`) and
  `mcp_server_impl.py` (`403/407`) — strictly via extraction without raising caps.
- **Impact:** Because `PYPOST-1743` and `PYPOST-1746` run in Sprint 2134 ahead of `PYPOST-1652`
  and must never raise `FILE_CAPS`, they must recover lines tactically (deleting 4 redundant
  comments + blank lines and compacting calls in `worker.py`, or extracting
  `_resolve_worker_service` to `pypost/core/qt/worker_service_factory.py`; compacting multi-line
  blocks in `mcp_server_impl.py` and delegating call-start logging to uncapped
  `mcp_observability.py`). Even after compaction, remaining headroom stays tight (~4–8 lines in
  `worker.py`, ~5–11 lines in `mcp_server_impl.py`, ~13 lines in `http_client.py`) for downstream
  `PYPOST-1659`, `PYPOST-1664`, `PYPOST-1665`, `PYPOST-1666`, and `PYPOST-1669`.
- **Mitigation:** `20-architecture.md` § 2 and both child Jira descriptions prescribe exact line
  recovery plans and the extraction fallback. Structural `>= 10%` headroom restoration remains with
  `PYPOST-1652`.
- **Owner:** Jira: [PYPOST-1652](https://pypost.atlassian.net/browse/PYPOST-1652) (structural
  headroom restoration); [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743) and
  [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746) (zero-raise compliance).

### TD-3: Complexity-cap tightness (`17 + 26 = 43` functions) and characterization shims

- **Description:** `function-complexity-caps.toml` pins `17` functions in
  `pypost/core/mcp_worker_process.py` and `26` functions in
  `pypost/core/mcp_process_supervisor.py` to their exact post-Sprint-2133 `(CC, ND)`. Adding any
  `if`, `and`, `or`, conditional expression, or `with` block inside a capped function fails
  `make check-complexity`. Simultaneously, `tests/test_mcp_worker_main_characterization.py` pins
  exact `conn.sent` dicts, 3 worker log events across 8 constant/assertion lines, and two strict
  5-parameter `uvicorn_hook` callables (`:701`, `:1074`), while
  `tests/test_mcp_monitor_loop_characterization.py` pins 30+ exact monitor log lines and
  `HEARTBEAT` dict shape (`:1049`).
- **Impact:** `PYPOST-1744` must route every change inside capped functions through straight-line
  helpers (`_dispatch_with_context`, `_record_start_identity`, `_uvicorn_args`,
  `_instance_id_label`, `execution_id_suffix`) and maintain a small dual-shape adapter
  (`optional_execution_context(None)` / 5-vs-7-tuple `_uvicorn_args` / empty suffix when
  `record.execution_id is None`) solely to preserve legacy test fixtures that omit `execution_id`.
- **Mitigation:** `PYPOST-1744` registers any new extracted helpers in
  `function-complexity-caps.toml` at `cc <= 14, nd <= 3` and verifies with
  `make complexity-report` and `make check-complexity`.
- **Owner:** Jira: [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744).

### TD-4: `tests/expected_log_allowlist.yaml` margin (`255/260`) and unlisted `ERROR` loggers

- **Description:** At HEAD `31548c5f`, `tests/expected_log_allowlist.yaml` sets
  `baseline_error_count: 255` with `error_margin: 5` (hard ceiling `260`, enforced by
  `scripts/verify_test_log_guardrails.py`). The baseline has already grown from `195` (when
  `PYPOST-1645` was filed) to `255` across `PYPOST-1723` (`+36`), `PYPOST-1647` (`+19`), and
  `PYPOST-1724` (`+5`). Meanwhile, `pypost.core.mcp_worker_process` and `pypost.core.git_service`
  have **0** allowlist rules, and supervisor `:814` (`mcp_worker_start_failed`) / `:828`
  (`mcp_worker_ipc_error`) are also unlisted.
- **Impact:** `PYPOST-1744` deliberately triggers `mcp_worker_start_failed` (`:140`) and
  `mcp_worker_update_tools_failed` (`:298`) in `tests/test_mcp_worker_execution_id_propagation.py`.
  Any unlisted `ERROR` record that reaches pytest's root `--log-file` fails CI immediately, and
  even listed records could breach the 5-record margin unless explicitly accounted for. The same
  applies if `PYPOST-1745` adds a negative test triggering `git_binary_not_found` (`:219`).
  Appending `execution_id=%s` *after* existing event names preserves all existing `message_prefix`
  rules (`worker.py:173`, `http_client.py:162`, and the 8 supervisor prefixes).
- **Mitigation:** `50-observability.md` documents the exact allowlist contract per child;
  `PYPOST-1744` (and `PYPOST-1745` if testing `:219`) must either keep forced errors contained or
  register exact structured rules and documented `baseline_error_count` deltas in the same PR.
  Ratcheting `baseline_error_count` downward belongs to `PYPOST-1645` (Debt, Medium, 5 SP, To Do).
- **Owner:** Jira: [PYPOST-1645](https://pypost.atlassian.net/browse/PYPOST-1645) (baseline
  ratchet); [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744) and
  [PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745) (per-PR guardrail compliance).

### TD-5: IPC `MSG_V = 1` additive schema and `basicConfig` assumption vs `PYPOST-1660` / `1661`

- **Description:** Two design choices keep Sprint 2134 independent of `PYPOST-1660` (`TD-3`, High,
  5 SP, To Do, outside Sprint 2134) and `PYPOST-1661` (`TD-4`, High, 8 SP, To Do):
  1. `mcp_worker_ipc.py` keeps `MSG_V = 1` and adds optional `"execution_id"` (and `"instance_id"`
     on `START`) rather than bumping `MSG_V = 2`, leaving
     `tests/test_mcp_ipc_protocol_version_repro.py` unchanged while `PYPOST-1660` (`log_level` on
     `START`) and `PYPOST-1661` (metrics IPC messages) also plan additive fields under `v = 1`.
  2. `PYPOST-1746`'s process-mode Epic AC-6 test
     (`tests/test_mcp_tool_call_execution_id_propagation.py`) attaches a `FileHandler` at `DEBUG`
     before calling unmodified `worker_main(conn)`, relying on `mcp_worker_process.py:151`'s
     `logging.basicConfig(level=logging.WARNING)` being a no-op when root already has handlers.
- **Impact:**
  - `MSG_V = 1` remains an unversioned additive dict contract across three sequential tickets; each
    ticket must read optional keys defensively via `.get(...)` and omit `None` fields when
    unpopulated.
  - When `PYPOST-1660` later replaces `logging.basicConfig(level=logging.WARNING)` at
    `mcp_worker_process.py:151` with PyPost's shared logging setup, if that setup clears or forces
    root handlers (`force=True`) unconditionally, `PYPOST-1746`'s pre-`worker_main` `FileHandler`
    wrapper would stop capturing `DEBUG` records unless `PYPOST-1660` updates that test to use the
    new shared `log_level` / file-sink configuration.
- **Owner:** Jira: [PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660) (shared logging
  replacement & `START` `log_level`),
  [PYPOST-1661](https://pypost.atlassian.net/browse/PYPOST-1661) (metrics IPC messages),
  [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744) (IPC `execution_id` delivery), and
  [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746) (process-mode test).

### TD-6: Strict `TD-12` (`PYPOST-1669`) boundary coordination

- **Description:** Per `PYPOST-1663` Epic AC-2 and the `PYPOST-1617` `M-10` partition rule, all
  failure, timeout, and cancel log events across the § 8.2 HTTP-chain (`31` total across 8 files;
  `20` sites plus 1 pre-mint gate inside the 5 `PYPOST-1743`-owned modules) and Git-chain (`22`
  total across 5 files; `13` sites inside the 2 `PYPOST-1745`-owned modules) are excluded from
  `PYPOST-1663` and owned by [PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669)
  (`TD-12`, High, 8 SP, To Do, outside Sprint 2134). Three `Blocks` links (`PYPOST-1742`,
  `PYPOST-1743`, `PYPOST-1745` → `PYPOST-1669`) encode this sequencing in Jira.
- **Impact:**
  - Between Sprint 2134 completion and `PYPOST-1669` completion, start/intermediate/success events
    (plus MCP worker failures `mcp_worker_start_failed` and `mcp_worker_update_tools_failed`) carry
    `execution_id`, whereas HTTP/Git failure/timeout/cancel events do not yet log `execution_id`,
    cause, or `elapsed_ms`.
  - Three unclassified sites retained by `TD-6` (`worker.py:173`, `http_client.py:162`,
    `git_service.py:219`) sit on the `TD-2` (`PYPOST-1659`) seam: if `PYPOST-1659` renames
    `worker.py:173` into an `M-10` token before `PYPOST-1743` starts, ownership shifts to
    `PYPOST-1669` by rule; otherwise `PYPOST-1743` instruments it and later tickets preserve
    `execution_id`.
- **Owner:** Jira: [PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669) (downstream
  failure/timeout/cancel instrumentation);
  [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743) and
  [PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745) (strict boundary enforcement).

### TD-7: File and doc overlaps with 8 open neighbour Debt tickets

- **Description:** Eight open `To Do` Debt issues outside Sprint 2134 touch files also edited by
  `PYPOST-1743`–`PYPOST-1746` (all 14 `Relates` links created and verified in Step 4):
  - [PYPOST-1659](https://pypost.atlassian.net/browse/PYPOST-1659) (`TD-2`, High, 8 SP): HTTP & MCP
    log levels/legacy names (`PYPOST-1743`, `PYPOST-1746`).
  - [PYPOST-1662](https://pypost.atlassian.net/browse/PYPOST-1662) (`TD-5`, High, 5 SP): supervisor
    & Git failure counters (`PYPOST-1744`, `PYPOST-1745`).
  - [PYPOST-1664](https://pypost.atlassian.net/browse/PYPOST-1664) (`TD-7`, High, 5 SP): MCP rate
    limiter & per-call summary in `mcp_server_impl.py` / `mcp_observability.py` (`PYPOST-1746`).
  - [PYPOST-1665](https://pypost.atlassian.net/browse/PYPOST-1665) (`TD-8`, High, 5 SP): HTTP
    counter ownership in `tabs_presenter*` / `http_client.py` (`PYPOST-1743`).
  - [PYPOST-1666](https://pypost.atlassian.net/browse/PYPOST-1666) (`TD-9`, Medium, 5 SP): unified
    URL redaction on HTTP & Git logs (`PYPOST-1743`, `PYPOST-1745`).
  - [PYPOST-1668](https://pypost.atlassian.net/browse/PYPOST-1668) (`TD-11`, Low, 8 SP): legacy log
    shapes & `doc/dev/logging.md` catalog alignment (`PYPOST-1746`).
  - [PYPOST-1654](https://pypost.atlassian.net/browse/PYPOST-1654) (Medium, 5 SP) and
    [PYPOST-1628](https://pypost.atlassian.net/browse/PYPOST-1628) (High, 3 SP): distinct Git /
    library tracebacks and security hardening (`PYPOST-1745`).
- **Impact:** Rebase conflict resolution for whichever ticket merges second; zero logical scope
  duplication (`AC-7`).
- **Owner:** Jira: the 8 existing neighbour tickets above (and `PYPOST-1743`–`PYPOST-1746` carry
  explicit coordination sections and `Relates` links).

### TD-8: Estimation worklog gap (`tokens_used: 0` on 3 of 5 estimators)

- **Description:** In Step 4 (`30-development.md` § 1), parallel read-only draft estimation
  produced non-zero token counts and Jira worklogs for `EID-1` (`PYPOST-1742`: `18,500` tokens →
  `185m`) and `EID-2` (`PYPOST-1743`: `38,000` tokens → `380m`), whereas the estimators for `EID-3`
  (`PYPOST-1744`), `EID-5` (`PYPOST-1745`), and `EID-4` (`PYPOST-1746`) returned `tokens_used: 0`.
  Per the worklog protocol (skip when `tokens_used == 0`), no estimation worklog was logged on
  `PYPOST-1744`–`PYPOST-1746`.
- **Impact:** Jira time-spent reporting under-counts Step 4 estimation effort on those 3 keys.
  Story points (`customfield_10016`), sprint membership, and link integrity are unaffected.
- **Decision:** Accepted process gap — do not fabricate retroactive worklog entries; the gap is
  transparently documented in `00-roadmap.md`, `30-development.md`, `50-observability.md`, and this
  report.
- **Owner:** Jira: [PYPOST-1673](https://pypost.atlassian.net/browse/PYPOST-1673) (accepted process
  gap; no follow-up ticket needed).

### TD-9: Real-process / Qt / Git correlation test timing and flakiness risk

- **Description:** Three planned child suites drive real OS/framework concurrency rather than pure
  mocks: `PYPOST-1743` (`tests/test_http_execution_id_propagation.py`, 30 s, offscreen Qt `QThread`
  + loopback `ThreadingHTTPServer`), `PYPOST-1745` (`tests/test_git_execution_id_propagation.py`,
  30 s, real local `git` subprocesses), and `PYPOST-1746`
  (`tests/test_mcp_tool_call_execution_id_propagation.py`, 60 s, real `multiprocessing` `"spawn"`
  Uvicorn worker + IPC `ACTIVITY_RECORDED` + loopback HTTP stub).
- **Impact:** Slow CI runners can cause startup or async IPC races if tests use fixed sleeps or
  hardcoded ports.
- **Mitigation:** Each child specification mandates `@pytest.mark.timeout(...)`,
  `reserve_ephemeral_ports`, `wait_for_port`, `wait_until` bounded polling (`do-testing`), and
  `finally` teardown of server and supervisor.
- **Owner:** Jira: [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743),
  [PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745),
  [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746).

### TD-10: Single-pass estimate variance and `file:line` anchor drift from `31548c5f`

- **Description:** All five Fibonacci estimates (`2, 5, 5, 3, 5` = `20 SP`) come from one parallel
  automated estimation pass. `PYPOST-1744` (`5 SP`, 43 capped functions + characterization contract
  updates) and `PYPOST-1746` (`5 SP`, 4-line `FILE_CAPS` headroom + real `spawn` Epic AC-6 test)
  are the tightest 5 SP slices. Additionally, every `file:line` reference in `20-architecture.md`,
  `50-observability.md`, `decomposition-notes.md`, and Jira descriptions is anchored to HEAD
  `31548c5f`.
- **Impact:** Production file ownership across `PYPOST-1742`–`PYPOST-1746` is 100% disjoint, so
  intra-sprint drift affects only shared `doc/dev/logging.md`; external drift occurs only if a
  neighbour ticket from TD-7 lands first.
- **Mitigation:** Each child re-anchors by symbol and event name in Step 1/Step 2 rather than by
  line number, and re-estimates only if unexpected structural changes land ahead of it.
- **Owner:** Jira: [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744),
  [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746).

### TD-11: Audit § 8.4 WebSocket session and Daemon rows remain `Partial`

- **Description:** `PYPOST-1617` § 8.4 lists six operational rows: four scoped by `PYPOST-1663`
  (MCP worker `Unlinked` → Linked, plus GUI HTTP, MCP tool call, and Git library) and two
  additional rows (WebSocket session with `session_id` and Daemon with `pid`) already rated
  `Partial`.
- **Impact:** Re-running § 8.4 after Sprint 2134 reports **zero `Unlinked` components** (satisfying
  `PYPOST-1663` Epic AC-3), while WebSocket session and Daemon remain `Partial` as intentionally
  outside `PYPOST-1663`'s four operation starts (`10-requirements.md` § Problem Statement).
- **Owner:** Jira: [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663) (accepted scope
  boundary; no new issue needed).

## PYPOST-1673 Acceptance Criteria Status

**Blocker verdict: `0 BLOCKER` items — SAFE TO PROCEED to Step 8.** Every acceptance criterion
(`AC-1`..`AC-9`) from `ai-tasks/PYPOST-1673/10-requirements.md` holds:

| AC | Status | Evidence |
| --- | --- | --- |
| **AC-1** Epic analysed and fully covered | Met | `20-architecture.md` and `ai-tasks/PYPOST-1663/decomposition-notes.md`: all 6 Epic ACs and all 4 operation starts map 1:1 across `PYPOST-1742`–`PYPOST-1746` with zero gaps, zero double ownership, and disjoint production files |
| **AC-2** Sizing | Met | Live Jira `customfield_10016` re-verified: `2, 5, 5, 3, 5` SP (`20 SP` total); all Fibonacci `<= 5 SP`; zero `8 SP` or larger children |
| **AC-3** Independently testable | Met | Every child specifies its new red/correlation test file (`@pytest.mark.timeout`), covering suites, and `make` targets; closed DAG inside Sprint 2134 with zero external sprint blockers (`NFR-1`) |
| **AC-4** Jira creation and linking | Met | Live Jira JQL re-verified: 5 issues (`PYPOST-1742`–`PYPOST-1746`), all `Debt`, `High`, labels `audit`/`observability`/`tech-debt`, `[PYPOST-1663]` summary prefix, parent `PYPOST-1663`, SP set |
| **AC-5** Sprint placement | Met | Live Jira re-verified: all 5 children in active **Sprint 2134** (board 34), ranked in exact DAG order (`1742` → `1743` → `1744` → `1745` → `1746`) |
| **AC-6** JQL verification | Met | Recorded in `00-roadmap.md` § STEP 4 and `30-development.md` § 5, and re-run live in Step 7: positive query → `5` (`PYPOST-1742`–`PYPOST-1746`), negative query → `0` |
| **AC-7** No duplicates and clean boundaries | Met | `10-requirements.md` § Duplicate and Ownership Check; strict `TD-12` (`PYPOST-1669`) partition tables and 11 neighbour overlaps recorded on affected children with `23/23` Jira links (`9 Blocks` + `14 Relates`) |
| **AC-8** Artifacts and gates | Met for Step 7 | `00-roadmap.md`, `10-requirements.md`, `20-architecture.md`, `25-failing-repro.md`, `30-development.md`, `40-code-cleanup.md`, `50-observability.md`, `60-tech-debt.md`, and `ai-tasks/PYPOST-1663/decomposition-notes.md` exist; `make lint` and `make verify-ai-tasks` exit 0 (§ Validation); `make check` runs at COMMIT per AC-8 |
| **AC-9** No product change | Met | `git diff --stat` empty at HEAD `31548c5f`; `git status --short` shows only untracked `ai-tasks/PYPOST-1663/`, `ai-tasks/PYPOST-1673/`, `ai-tasks/sprint-2134/`; zero changes under `pypost/`, `tests/`, `Makefile`, or `doc/` |

## Follow-up Tasks

### Blockers

- **None (`0 BLOCKER` items).** All `PYPOST-1673` acceptance criteria (`AC-1`..`AC-9`) are met.

### Non-Blockers (covered by existing issues)

- TD-1, TD-11: Jira: [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663). Epic SP
  decision (`13` vs `20 SP`) for project owner; WebSocket/Daemon `Partial` rows accepted outside
  epic scope.
- TD-2: Jira: [PYPOST-1652](https://pypost.atlassian.net/browse/PYPOST-1652) (structural
  `FILE_CAPS` headroom restoration), [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743)
  (`worker.py`), [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746)
  (`mcp_server_impl.py`).
- TD-3: Jira: [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744).
- TD-4: Jira: [PYPOST-1645](https://pypost.atlassian.net/browse/PYPOST-1645) (allowlist baseline
  ratchet), [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744),
  [PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745).
- TD-5: Jira: [PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660) (shared logging
  interaction with `PYPOST-1746` spawn test and `START` `log_level`),
  [PYPOST-1661](https://pypost.atlassian.net/browse/PYPOST-1661),
  [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744),
  [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746).
- TD-6: Jira: [PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669),
  [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743),
  [PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745).
- TD-7: Jira: [PYPOST-1659](https://pypost.atlassian.net/browse/PYPOST-1659),
  [PYPOST-1662](https://pypost.atlassian.net/browse/PYPOST-1662),
  [PYPOST-1664](https://pypost.atlassian.net/browse/PYPOST-1664),
  [PYPOST-1665](https://pypost.atlassian.net/browse/PYPOST-1665),
  [PYPOST-1666](https://pypost.atlassian.net/browse/PYPOST-1666),
  [PYPOST-1668](https://pypost.atlassian.net/browse/PYPOST-1668),
  [PYPOST-1654](https://pypost.atlassian.net/browse/PYPOST-1654),
  [PYPOST-1628](https://pypost.atlassian.net/browse/PYPOST-1628).
- TD-8: Jira: [PYPOST-1673](https://pypost.atlassian.net/browse/PYPOST-1673) (accepted process gap;
  no follow-up issue needed).
- TD-9: Jira: [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743),
  [PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745),
  [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746).
- TD-10: Jira: [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744),
  [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746).

### New Issues

- **None required.** Zero unticketed follow-ups; every item is covered by an existing Jira issue or
  explicitly accepted as non-blocker scope/process status.

### Pre-Existing Test Failures

- None observed in Step 7. No test suite was executed because zero files under `pypost/` or
  `tests/` were modified (`AC-9`; full `make check` runs at COMMIT).

## Validation

All gates run exclusively through `make` targets (`AGENTS.md`):

- [x] `make lint`: exit 0
- [x] `make verify-ai-tasks`: exit 0
