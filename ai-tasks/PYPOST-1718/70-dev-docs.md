# PYPOST-1718: Dev Docs

## Updates

PYPOST-1718 is a behaviour-preserving split of `LibraryVariableResolver.resolve` (`CC 79` /
`ND 5` -> `4 / 1`). No public API, configuration, or log line changed, so no new page is needed.
Step 8 only corrected the pages that stated the old structure or figures as the current state.

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/maintainability_audit.md` | **Updated** § Complexity Hotspots: the PYPOST-1616 table is labelled the historical baseline (reproducible at `024814c4`); "All eight are open" -> PYPOST-1717 and PYPOST-1718 Done, six open; PYPOST-1718 row in the order list marked Done with measured `CC 4` / `ND 1` (was `79` / `5`), helpers at `CC <= 11`, `ND <= 3`; note that `resolve_detailed_variables` (`15` / `3`) is unregistered, tracked by PYPOST-1728 | Audit figures stay as the baseline; current values live in the registry |
| `doc/dev/function_complexity_gate.md` | **Updated**: summary-line examples `9` -> `24` entries (live registry); report example labelled as output at `ef032ce3`; lambda-rule sentence put in past tense at `ef032ce3`; owner table row for PYPOST-1718 marked Done with the renamed method keys; illustrative TOML example points to the real entries in `function-complexity-caps.toml` | Examples read as current state; the registry now has 24 entries and no `resolve.<locals>` keys |
| `doc/dev/collection_scoped_variables.md` | Verified, unchanged | Describes behaviour (3-tier precedence, prefix filtering, `[REDACTED]`); `is_other_collection_var` still exists, now as `_CollectionScope.is_other_collection_var` |
| `doc/dev/library_manifest_and_overlay.md` | Verified, unchanged | Names `resolve()` / `resolve_context()` and the result object only; public API unchanged |

Kept unchanged on purpose: the registry format example (`cc = 79`, comment already says
`at ef032ce3`), the key-format example `resolve.<locals>._apply_entry` (shows the `<locals>`
syntax), and the calibration values `79/5` (frozen fixtures at `ef032ce3`).

Follow-ups: PYPOST-1728 (TD-1) is mentioned in `maintainability_audit.md`. PYPOST-1729 (TD-6,
`make test` summary counts files) concerns test tooling, not these pages, so it is not mentioned.

## Validation

Run from the repository root on 2026-12-11 after the doc edits.

| Command | Exit | Output |
| --- | ---: | --- |
| `td-log run test --task PYPOST-1718 -- make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; flake8 clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `td-log run test --task PYPOST-1718 -- make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (564 completed tasks; 2 grandfathered legacy gaps)` |

`make lint` does not cover `doc/dev/`, so the changed lines were checked read-only: `0`
non-table lines over `100` characters; no new relative link was added (the existing
`../../ai-tasks/PYPOST-1648/decomposition-notes.md` and `function_complexity_gate.md` targets
exist).

## Acceptance Checklist (Step 8)

- [x] `maintainability_audit.md` § Complexity Hotspots: PYPOST-1718 Done at `4 / 1`; audit
  figures kept as the historical baseline.
- [x] `function_complexity_gate.md`: owner row Done; `resolve 79` examples labelled `ef032ce3`.
- [x] Resolver internals pages checked; none described `resolve`'s internal structure.
- [x] PYPOST-1728 mentioned where relevant; PYPOST-1729 not relevant to dev docs.
- [x] Lines within `100` characters outside tables; relative links resolve.
- [x] `make lint` and `make verify-ai-tasks` exit `0`.

## Related Docs

- [doc/dev/maintainability_audit.md](../../doc/dev/maintainability_audit.md)
- [doc/dev/function_complexity_gate.md](../../doc/dev/function_complexity_gate.md)
- [60-tech-debt.md](60-tech-debt.md)
