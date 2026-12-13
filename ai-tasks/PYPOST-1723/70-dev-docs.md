# PYPOST-1723: Dev Docs

## Updates

PYPOST-1723 adds a characterization suite only (`tests/test_mcp_monitor_loop_characterization.py`,
CH-01..CH-44, 60 items) and six allowlist rules. No production code, API, log text, metric,
configuration, or registry cap changed. Step 8 fixes one stale fact (the monitor tick) and records
the suite and the task status where the docs describe `_monitor_loop` (20-architecture.md
§ "Steps 4-8").

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/mcp_process_isolation.md` (§ Non-blocking deadline scheduling) | **Updated**: "every 100 ms" -> "every 50 ms (`_monitor_stop.wait(0.05)`)", plus a link to the new section | Code polls at `pypost/core/mcp_process_supervisor.py:745` `while not self._monitor_stop.wait(0.05)` |
| `doc/dev/mcp_process_isolation.md` (§ Automated tests) | **Added** subsection "Monitor loop characterization suite (PYPOST-1723)" and the `make test PYTEST_ARGS=...` command | Documents what the suite pins: the 5 per-record checks in order (CH-44 pins 4 before 5), the 12 log sites, fan-out order, kill escalation; sync driver (`TickBudget`, manual ticks, `NowProbe`) vs 4 threaded cases; the seam contract for PYPOST-1724; FR-14 known defect (CH-42 / CH-43) tracked by PYPOST-1735 |
| `doc/dev/function_complexity_gate.md` (`:168`, `:179`) | **Updated**: PYPOST-1723 marked Done; `_monitor_loop` owner row -> PYPOST-1724 open (after PYPOST-1647), PYPOST-1723 suite path, entry unchanged at `65 / 10` | Owner table reads as current state; cap not changed |
| `doc/dev/maintainability_audit.md` (§ Complexity Hotspots) | **Updated**: "PYPOST-1717 through PYPOST-1722 Done, two open" -> through PYPOST-1723 Done, PYPOST-1724 open; item 1 records the suite, `65` / `10` unchanged, and follow-ups PYPOST-1735 (monitor-thread survival) and PYPOST-1736 (autorestart `:766` flake) | Same pattern as PYPOST-1722; audit table figures (`:188`) stay the historical baseline |
| `doc/dev/test_audit.md` (`:121`, `:159`, `:280`), `doc/dev/observability_audit.md` (`:53`) | Verified, unchanged | `195` is the allowlist baseline at the dated PYPOST-1615 / PYPOST-1617 audits (snapshot, not a current-value claim); PYPOST-1645 owns the ratchet (`60-tech-debt.md`) |
| `doc/dev/test_log_guardrails.md` (`:123`, `:133`) | Verified, unchanged | `165` is an illustrative example of the YAML structure, not the current value |

Not edited: `ai-tasks/PYPOST-1672/`, `ai-tasks/PYPOST-1648/` (historical planning). Caps in
`function-complexity-caps.toml` are untouched.

## Validation

Run from the repository root on 2026-12-13 after the doc edits.

| Command | Exit | Output |
| --- | ---: | --- |
| `make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; flake8 clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (569 completed tasks; 2 grandfathered legacy gaps)` |

Changed non-table lines in `doc/dev/` were checked read-only for length: `0` over `100`
characters. Added links: PYPOST-1647, PYPOST-1724, PYPOST-1735, PYPOST-1736 (absolute Jira URLs),
three relative links to `ai-tasks/PYPOST-1723/` artifacts, one in-page anchor.

## Acceptance Checklist (Step 8)

- [x] `mcp_process_isolation.md`: tick 50 ms; characterization suite section and command.
- [x] `function_complexity_gate.md`: PYPOST-1723 Done; `_monitor_loop` row names the suite and
  PYPOST-1724; cap unchanged.
- [x] `maintainability_audit.md`: PYPOST-1723 Done; follow-ups PYPOST-1735, PYPOST-1736.
- [x] Allowlist `195` mentions checked: audit snapshots, unchanged.
- [x] Lines within `100` characters outside tables.
- [x] `make lint` and `make verify-ai-tasks` exit `0`.

## Related Docs

- [doc/dev/mcp_process_isolation.md](../../doc/dev/mcp_process_isolation.md)
- [doc/dev/function_complexity_gate.md](../../doc/dev/function_complexity_gate.md)
- [doc/dev/maintainability_audit.md](../../doc/dev/maintainability_audit.md)
- [50-observability.md](50-observability.md)
- [60-tech-debt.md](60-tech-debt.md)
