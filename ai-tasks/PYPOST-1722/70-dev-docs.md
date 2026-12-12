# PYPOST-1722: Dev Docs

## Updates

PYPOST-1722 is a behaviour-preserving split of `_McpServerEditor.__init__` (`CC 43` / `ND 4`
-> `1 / 0`) into 17 private section-builder helpers (`_init_state` .. `_apply_initial_state`,
all `CC <= 7`, `ND <= 2`). No public API, signature, log text, metric, or configuration
changed, so no new page is needed. Step 8 only corrected pages that state the old status as
current and one page that names the old log emitter.

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/maintainability_audit.md` | **Updated** § Complexity Hotspots: "PYPOST-1717 through PYPOST-1721 Done, three open" -> through PYPOST-1722 Done, two open; PYPOST-1722 item marked Done with measured `CC 1` / `ND 0` (was `43` / `4`), 17 helpers at `CC <= 7`, `ND <= 2`; leftover note after the PYPOST-1732 sentence: seven `_McpServerEditor` methods tracked by PYPOST-1734, two `McpServersDialog` description helpers tracked by PYPOST-1733 | Same pattern as PYPOST-1721 and its PYPOST-1732 leftover note; audit table figures stay as the historical baseline |
| `doc/dev/function_complexity_gate.md` | **Updated**: owner-table row for PYPOST-1722 -> "Done: `__init__` `1 / 0`; 17 helpers `_init_state` .. `_apply_initial_state` registered"; summary-line examples `56` -> `73` entries (live `make check-complexity`) | Examples read as current state; the registry now has 73 entries (TD-12) |
| `doc/dev/mcp_port_validation.md` (`:116`) | **Updated**: `mcp_server_editor_port_suggested` DEBUG emitter `_McpServerEditor.__init__` -> `_McpServerEditor._build_identity_fields` (called by `__init__`) | The log call moved into the helper (Step 6, TD-12); text and level unchanged |
| `doc/dev/mcp_port_validation.md` (`:11`, `:33`, `:91`-`:96`) | Verified, unchanged | Name the class or the `__init__` parameter default, both still accurate |
| `doc/dev/mcp_server_headers_editor.md` (`:210`-`:222`) | Verified, unchanged | Snippet is labelled "Initialization in `_McpServerEditor`" (class, not `__init__`); the widget and row still exist, now in `_build_proxy_fields` / `_add_form_rows` |
| `doc/dev/collection_scoped_variables.md`, `predefined_collection_library.md`, `mcp_server_registry.md`, `collection_variable_guidance.md` | Verified, unchanged | Describe slots, `configuration()`, or class-level behaviour, not construction internals |
| `doc/dev/architecture_audit.md` (`:93`) | Verified, unchanged | Historical audit row (1,520 lines); PYPOST-1626 owns the module length (TD-5) |

Not edited: `ai-tasks/PYPOST-1672/` and `ai-tasks/PYPOST-1648/` (historical planning, TD-11).
Follow-ups PYPOST-1652, PYPOST-1626, PYPOST-1668, and PYPOST-1731 concern code or tooling, not
these pages.

## Validation

Run from the repository root on 2026-12-12 after the doc edits.

| Command | Exit | Output |
| --- | ---: | --- |
| `make check-complexity` | `0` | `check-complexity: 73 entries checked, 0 violations` |
| `make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; flake8 clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (568 completed tasks; 2 grandfathered legacy gaps)` |

`make lint` does not cover `doc/dev/`, so the changed lines were checked read-only: `0`
non-table added lines over `100` characters; two links added (PYPOST-1734, PYPOST-1733,
absolute Jira URLs).

## Acceptance Checklist (Step 8)

- [x] `maintainability_audit.md`: PYPOST-1722 Done at `1 / 0`; two open; PYPOST-1734 and
  PYPOST-1733 named for the nine leftover functions.
- [x] `function_complexity_gate.md`: owner row Done; entry-count examples `73`.
- [x] `mcp_port_validation.md`: DEBUG emitter is `_build_identity_fields`.
- [x] Lines within `100` characters outside tables.
- [x] `make lint` and `make verify-ai-tasks` exit `0`.

## Related Docs

- [doc/dev/maintainability_audit.md](../../doc/dev/maintainability_audit.md)
- [doc/dev/function_complexity_gate.md](../../doc/dev/function_complexity_gate.md)
- [doc/dev/mcp_port_validation.md](../../doc/dev/mcp_port_validation.md)
- [60-tech-debt.md](60-tech-debt.md)
