# PYPOST-1720: Dev Docs

## Updates

PYPOST-1720 is a behaviour-preserving split of `worker_main` (`CC 45` / `ND 5` -> `4 / 2`) into
a private `_WorkerSession` (locked `send`, `run` / `_step` loop, `_handle` version gate and seven
message handlers) plus module helpers `_snapshot_fields`, `_build_impl`, and `_proxy_settings`.
No public API, IPC message, configuration, or log line changed, so no new page is needed. Step 8
only corrected pages that state the old figures as current, and the page that names the removed
`_send_ipc` closure.

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/maintainability_audit.md` | **Updated** § Complexity Hotspots: "PYPOST-1717, PYPOST-1718, and PYPOST-1719 Done, five open" -> PYPOST-1717..PYPOST-1720 Done, four open; PYPOST-1720 row marked Done with measured `CC 4` / `ND 2` (was `45` / `5`), session, handlers, and helpers at `CC <= 6`, `ND <= 2` | Audit table figures stay as the historical baseline; current values live in the registry |
| `doc/dev/function_complexity_gate.md` | **Updated**: owner-table row for PYPOST-1720 -> "Done: `worker_main` `4 / 2`; `_send_ipc` closure removed, replaced by `_WorkerSession.send`"; summary-line examples `32` -> `47` entries (live `make check-complexity`) | Examples read as current state; the registry now has 47 entries |
| `doc/dev/mcp_process_isolation.md` | **Updated**: § `mcp_worker_process.worker_main` and § Thread-safe worker emission now name `_WorkerSession.send()` / `_send_lock` instead of `_send_ipc()` / `send_lock`, and `_build_impl` (from `_WorkerSession._handle_start`) as the creator of the worker `McpActivityLog`; touched lines rewrapped to `<= 100` characters | The page described the removed closure |
| `doc/dev/mcp_proxy.md` | Updated (Step 8 review) | `TemplateService` creation attributed to `_build_impl` (called from `_WorkerSession._handle_start`), not `worker_main`; same fix in `mcp_process_isolation.md` § `worker_main` |
| `mcp_process_supervisor_evaluation.md`, `architecture_audit.md`, `performance_audit.md`, `security_audit.md` | Verified, unchanged | Name the module, entrypoint, or message behaviour only; none describes the internal structure |
| `doc/dev/observability_audit.md` | Verified, unchanged | `mcp_worker_process.py:151` `basicConfig` reference is still line `151` |

Kept unchanged on purpose: the message-protocol text in `mcp_process_isolation.md` (ingress
rejection, `UPDATE_TOOLS`, `HEARTBEAT` echo "in `mcp_worker_process.worker_main`"). Behaviour
is identical and `worker_main` is still the spawn entrypoint that owns the loop via the session.

Follow-ups: PYPOST-1654 (`TD-9`), PYPOST-1660, PYPOST-1661, PYPOST-1731, PYPOST-1553, and
PYPOST-1636 concern code or tooling, not these pages, so they are not mentioned.

## Validation

Run from the repository root on 2026-12-11 after the doc edits.

| Command | Exit | Output |
| --- | ---: | --- |
| `make check-complexity` | `0` | `check-complexity: 47 entries checked, 0 violations` |
| `make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; flake8 clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (566 completed tasks; 2 grandfathered legacy gaps)` |

`make lint` does not cover `doc/dev/`, so the changed lines were checked read-only: `0`
non-table added lines over `100` characters; no link was added or changed.

## Acceptance Checklist (Step 8)

- [x] `maintainability_audit.md` § Complexity Hotspots: PYPOST-1720 Done at `4 / 2`; four open;
  audit figures kept as the historical baseline.
- [x] `function_complexity_gate.md`: owner row Done; entry-count examples `47`.
- [x] `mcp_process_isolation.md`: `_send_ipc` closure references replaced; protocol text kept.
- [x] Lines within `100` characters outside tables; relative links resolve.
- [x] `make lint` and `make verify-ai-tasks` exit `0`.

## Related Docs

- [doc/dev/maintainability_audit.md](../../doc/dev/maintainability_audit.md)
- [doc/dev/function_complexity_gate.md](../../doc/dev/function_complexity_gate.md)
- [doc/dev/mcp_process_isolation.md](../../doc/dev/mcp_process_isolation.md)
- [60-tech-debt.md](60-tech-debt.md)
