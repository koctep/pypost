# PYPOST-1717: Dev Docs

## Updates

Step 4 wrote the developer docs (at the orchestrator's request). Step 8 verified them against
the final script, registry, `Makefile`, CI workflow, and FR-9, and made the edits below.

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/function_complexity_gate.md` | **Updated** (written in Step 4): § Exit Codes gains a note that an unexpected exception exits `1` with a traceback and no summary line; § Refactoring a Registered Function names PYPOST-1718..PYPOST-1724, adds an owner table from the registry `Target:` comments, a rename-is-delete-plus-add rule, a TOML example (parent lowered, helper registered), and the FR-6 back-fill note; § Known Limits rewritten as TD-1 / TD-2 / TD-4 with Jira links PYPOST-1725 / 1726 / 1727 and a link to `60-tech-debt.md` | Step 8 brief: sibling authors must know how to lower caps, register helpers, and rename keys in the same change; known limits must match `60-tech-debt.md` |
| `doc/dev/README.md` | Verified, unchanged (Step 4 index entry `Function Complexity Gate (PYPOST-1717)`) | FR-9 |
| `doc/dev/maintainability_audit.md` | Verified, unchanged (Step 4 § Complexity Hotspots link) | FR-9 |
| `AGENTS.md` | Verified, unchanged (`make check` row, `check-complexity`, `complexity-report MODULE=<path>` rows) | FR-9 |

Known Limits links TD-1 / TD-2 / TD-4 to their Jira Debt issues PYPOST-1725 / PYPOST-1726 /
PYPOST-1727 (keys taken from `60-tech-debt.md`) and to `60-tech-debt.md`.

## Accuracy Check

Each claim of `function_complexity_gate.md` was read against the code (read-only):

- Targets: `check-complexity` and `complexity-report` depend on `$(VENV_MARKER)` only, are
  `.PHONY`, have `##` help; `check: lint check-complexity test verify-ai-tasks` (`Makefile`).
- CI: step `Check function complexity caps` runs `make check-complexity` after `Run lint` in job
  `test` (`.github/workflows/test.yml`).
- Script output: `<key>: <metric> <value> exceeds cap <cap>`, `<key>: not found`, sorted keys,
  summary `N entries checked, M violations`, stderr `<prefix>: error: <message>`, report header
  `qualname / LOC / CC / ND`, booleans rejected as `cc` / `nd`, `..` rejected in paths, misplaced
  `<locals>` rejected; `main` catches `GateError` only (TD-2).
- Registry: `schema = 1`, `9` entries, per-entry `Target:` comments; live run `9 entries checked,
  0 violations`.
- FR-9: counting rules (lambda and nested-def rules), key format, ratchet policy, mismatch policy,
  and helper registration are all present.

No inaccuracy was found in the Step 4 text; the edits only add the missing sibling guidance
and the TD-2 / TD-4 detail.

## Validation

Run from the repository root on 2026-12-11 after the doc edits.

| Command | Exit | Output |
| --- | ---: | --- |
| `td-log run test --task PYPOST-1717 -- make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; flake8 clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `td-log run test --task PYPOST-1717 -- make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (563 completed tasks; 2 grandfathered legacy gaps)` |
| `td-log run test --task PYPOST-1717 -- make check-complexity` | `0` | `check-complexity: 9 entries checked, 0 violations` |

`make lint` does not cover `doc/dev/`, so the page was also checked read-only: `0` non-table
lines over `100` characters; the new relative link target `ai-tasks/PYPOST-1717/60-tech-debt.md`
exists and `git check-ignore` reports it as not ignored; the in-page anchor `#known-limits`
matches a heading.

## Acceptance Checklist (Step 8)

- [x] `doc/dev/function_complexity_gate.md` matches the final script, registry, `Makefile`, and
  CI step.
- [x] FR-9: counting rules, key format, ratchet, mismatch policy, helper registration;
  `AGENTS.md` rows; README index; `maintainability_audit.md` link.
- [x] Sibling guidance (PYPOST-1718..PYPOST-1724): lower caps, register helpers, rename keys in
  the same change, with an owner table and a TOML example.
- [x] Known limits TD-1, TD-2, TD-4 stated, linking `60-tech-debt.md` and PYPOST-1725 / 1726 / 1727.
- [x] No links into git-ignored paths; relative links resolve; lines within `100` characters
  outside tables.
- [x] `make lint` and `make verify-ai-tasks` exit `0`.

## Related Docs

- [doc/dev/function_complexity_gate.md](../../doc/dev/function_complexity_gate.md)
- [60-tech-debt.md](60-tech-debt.md)
