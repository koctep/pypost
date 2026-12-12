# PYPOST-1721: Dev Docs

## Updates

PYPOST-1721 is a behaviour-preserving split of `MCPServerRegistry.reconcile_references`
(`CC 40` / `ND 4` -> `3 / 2`) into `_unresolved_reference` (kind dispatch), four per-kind checks
(`_proxy_` / `_bundled_` / `_library_` / `_workspace_unresolved_reference`), and shared helpers
`_optional_environment_resolves`, `_required_reference_resolves`, `_library_connection_resolves`,
and `_fail_unresolved_reference` (all `CC <= 8`, `ND <= 1`). No public API, status text, log
line, metric, or configuration changed, so no new page is needed. Step 8 only corrected pages
that state the old status as current and one page that describes where the branches live.

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/maintainability_audit.md` | **Updated** § Complexity Hotspots: "PYPOST-1717..PYPOST-1720 Done, four open" -> PYPOST-1717 through PYPOST-1721 Done, three open; PYPOST-1721 item marked Done with measured `CC 3` / `ND 2` (was `40` / `4`), nine helpers at `CC <= 8`, `ND <= 1`; leftover note after the PYPOST-1728 sentence: `stop`, `refresh_collection`, `_reconfigure_process`, `_validate_replacement_references` over cap, tracked by PYPOST-1732 | Same pattern as PYPOST-1720 and the PYPOST-1728 leftover; audit table figures stay as the historical baseline |
| `doc/dev/function_complexity_gate.md` | **Updated**: owner-table row for PYPOST-1721 -> "Done: `reconcile_references` `3 / 2`; nine helpers ... registered"; summary-line examples `47` -> `56` entries (live `make check-complexity`) | Examples read as current state; the registry now has 56 entries |
| `doc/dev/collection_scoped_variables.md` | **Updated** § 3 (`:342`): "introduces dedicated branches" -> dispatches each row to a per-kind check (`_unresolved_reference`, PYPOST-1721) with dedicated branches | Step 6 flagged it; the branches now live in helpers, not in the method body |
| `doc/dev/mcp_server_registry.md` (`:99`, `:443`) | Verified, unchanged | Behaviour-level text; `_ordinary_library_collection_resolves` is still the library collection check |
| `doc/dev/predefined_collection_library.md` (`:261`-`:280`) | Verified, unchanged | Built-in rules (`list_entries()`, `_environment_lookup`, status texts) unchanged |
| `doc/dev/mcp_proxy.md` (`:114`), `environment_mcp_signals.md`, `presenter_architecture.md` | Verified, unchanged | Name the public method or caller only |

Not edited: `ai-tasks/PYPOST-1672/` (historical planning, TD-10). Follow-ups PYPOST-1622,
PYPOST-1626, and PYPOST-1731 concern code or tooling, not these pages.

## Validation

Run from the repository root on 2026-12-12 after the doc edits.

| Command | Exit | Output |
| --- | ---: | --- |
| `make check-complexity` | `0` | `check-complexity: 56 entries checked, 0 violations` |
| `make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; flake8 clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (567 completed tasks; 2 grandfathered legacy gaps)` |

`make lint` does not cover `doc/dev/`, so the changed lines were checked read-only: `0`
non-table added lines over `100` characters; one link added (PYPOST-1732, absolute Jira URL).

## Acceptance Checklist (Step 8)

- [x] `maintainability_audit.md`: PYPOST-1721 Done at `3 / 2`; three open; PYPOST-1732 named
  for the four leftover methods.
- [x] `function_complexity_gate.md`: owner row Done; entry-count examples `56`.
- [x] `collection_scoped_variables.md`: dispatch helper named; behaviour text kept.
- [x] Lines within `100` characters outside tables.
- [x] `make lint` and `make verify-ai-tasks` exit `0`.

## Related Docs

- [doc/dev/maintainability_audit.md](../../doc/dev/maintainability_audit.md)
- [doc/dev/function_complexity_gate.md](../../doc/dev/function_complexity_gate.md)
- [doc/dev/collection_scoped_variables.md](../../doc/dev/collection_scoped_variables.md)
- [60-tech-debt.md](60-tech-debt.md)
