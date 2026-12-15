# Function Complexity Gate (PYPOST-1717)

## Overview

`make check-complexity` measures the McCabe cyclomatic complexity (`CC`) and the maximum
nesting depth (`ND`) of every function listed in the registry `function-complexity-caps.toml`
and fails when one of them exceeds its cap or no longer exists. `make complexity-report` prints
the same metrics for every function of one module.

The gate makes the acceptance criterion of epic
[PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648) (`CC < 15`, `ND <= 3` per
function) provable under the make-only rule in `AGENTS.md`. It reproduces the formulas of the
[PYPOST-1616](https://pypost.atlassian.net/browse/PYPOST-1616) audit and is a per-function
ratchet: registered caps only go down.

- Script: `scripts/check_function_complexity.py` (standard library only: `ast`, `tomllib`).
- Registry: `function-complexity-caps.toml` at the repository root.
- Both targets depend only on the bare Makefile venv (`$(VENV_MARKER)`), install nothing, and
  modify no file.

## Quick Start

```bash
make check-complexity        # check every registered cap
make complexity-report MODULE=pypost/core/variable_resolver.py  # LOC / CC / ND per function
make check                   # lint, check-complexity, test, verify-ai-tasks
```

Successful check output is a single summary line:

```text
check-complexity: 111 entries checked, 0 violations
```

A failing check prints one line per violation, in sorted key order, `CC` before `ND` for the
same key, then the summary:

```text
pypost/x.py::A.f: CC 17 exceeds cap 14
pypost/x.py::A.f: ND 4 exceeds cap 3
pypost/y.py::g: not found
check-complexity: 111 entries checked, 3 violations
```

The report lists every function of the module, nested defs included, in source order (output
at `ef032ce3`, before PYPOST-1718 lowered `resolve` to `4 / 1`):

```text
qualname                                                            LOC    CC    ND
LibraryVariableResolver.resolve                                     267    79     5
LibraryVariableResolver.resolve.<locals>.is_other_collection_var     16     9     2
```

## Exit Codes

| Script exit | Meaning |
| --- | --- |
| `0` | Every entry exists and each measured value is `<=` its cap |
| `1` | At least one cap is exceeded, or a registered file or qualname no longer exists |
| `2` | Malformed input (registry, key, unparseable file, ambiguous qualname) or usage error |

Malformed input aborts the run before any violation is printed, because a partial result proves
nothing. Errors go to stderr as `check-complexity: error: <message>` or
`complexity-report: error: <message>` and name the file or key.

GNU make reports any recipe failure as exit `2`, so the `0` / `1` / `2` distinction is visible
only on the script. At make level the gate either succeeds (`0`) or fails (non-zero).

An unexpected exception (a bug in the script, not a `GateError`) is not mapped to `2`: Python
exits `1` with a traceback and no summary line. A missing summary line therefore means a crash,
not violations (see [Known Limits](#known-limits)).

## Counting Rules

The rules are fixed. No option or registry field changes what is counted.

### Measured unit

Every `def` and `async def` is measured on its own, methods and nested defs included. Lambdas
are not measured units. `LOC` is `end_lineno - lineno + 1` of the `def` statement (decorators
excluded).

### `CC`

`CC` starts at `1` and adds, over the nodes the function owns:

- `+1` per `if` (each `elif` too), `for`, `async for`, `while`, `except` / `except*` handler,
  conditional expression (`x if c else y`), and `assert`;
- `+1` per `if` filter of a list, set, dict, or generator comprehension;
- `+(n - 1)` per boolean operation with `n` operands (`a and b and c` adds 2);
- `+1` per `match` arm, except the wildcard arm. Only an unguarded `case _:` is a wildcard;
  `case _ if g:` and a capture `case x:` count.

Loop and `try` `else` / `finally` clauses, `with`, and `try` itself add nothing.

### `ND`

`ND` is the maximum nesting depth of `if`, `for`, `async for`, `while`, `try`, `try` with
`except*`, `with`, `async with`, and `match` statements in the function body (`0` when there are
none).

- An `elif` chain is flat: each `elif` sits at the depth of its `if`. An `if` written inside an
  `else:` block is one level deeper. The two produce the same tree; the gate tells them apart
  by column (an `elif` starts at the column of its `if`).
- Lambdas and comprehensions are expressions and add no depth.

### Ownership: nested defs, classes, and lambdas

A function owns its body, recursively, **except the bodies of nested `def`, `async def`, and
`class` statements**.

- A nested def is measured separately, under its own qualname, with `CC` and `ND` counted from
  its own body. Its branches never add to the enclosing function.
- A nested class body (class-level statements and methods) adds nothing to the enclosing
  function. Its methods are measured separately.
- The parts of a nested statement that Python evaluates in the enclosing scope stay with the
  enclosing function: decorators, argument defaults, annotations, class bases and keywords.
  Consequently a function's own decorators and defaults never count toward that function;
  module-level and class-level code belongs to no function.
- **Lambda rule:** a lambda has no qualname, so the nodes of its body count toward the innermost
  enclosing `def`. Moving a branch into a lambda therefore does not hide it. The four sort-key
  lambdas in `LibraryVariableResolver.resolve` (`key=lambda k: (1 if "." in k else 0)`) added
  `4` at `ef032ce3`, which is why `resolve` measured `CC 79`, the audit value, and not `75`.

Each AST node is counted in at most one function.

## Registry

### Format

```toml
schema = 1

[functions."pypost/core/variable_resolver.py::LibraryVariableResolver.resolve"]
# PYPOST-1717 seed: measured 79 / 5 at ef032ce3; audit (PYPOST-1616) 79 / 5.
cc = 79
nd = 5
```

- Top-level keys are exactly `schema` (the integer `1`) and `functions` (a non-empty table).
- Each entry has exactly `cc` (integer `>= 1`) and `nd` (integer `>= 0`). Booleans are rejected.
- Duplicate keys are rejected by the TOML parser.
- Comments carry the audit trail: ticket, measured value, and the reason of each change.

### Key format

A key is `"<repo path>::<qualname>"`:

- the path is relative to the repository root, uses `/`, ends in `.py`, and contains no `..`;
- the qualname follows Python's `__qualname__`: classes and functions joined by `.`, with
  `<locals>` after every enclosing function, for example
  `LibraryVariableResolver.resolve.<locals>._apply_entry` or `f.<locals>.C.m`.

A key that matches more than one def (a property getter / setter pair, a conditional def) is
malformed input (exit `2`); register a distinct function instead.

## Ratchet Policy

The gate checks caps, not their history. Review enforces the policy:

- Caps only go down. A cap is never raised to make a change pass.
- A new entry enters at `cc <= 14` and `nd <= 3`.
- A measured value below its cap passes. Tightening the cap is the job of the change that
  lowered the complexity, in the same change.

## Refactoring a Registered Function

The PYPOST-1648 children PYPOST-1718..PYPOST-1724 (all Done; PYPOST-1723 is tests only and owns
no entry), and any other change that decomposes a registered function, update the registry in the
same change as the code. The `Target:` comment of each entry names the child that owns it:

| Registry key (path omitted) | Owner |
| --- | --- |
| `LibraryVariableResolver.resolve` and its two nested defs | PYPOST-1718 (Done: `resolve` `4 / 1`; nested defs renamed to `_CollectionScope.is_other_collection_var` and `_LayerAccumulator.apply`) |
| `QtWebSocketTransport._on_ssl_errors` | PYPOST-1719 (Done: `_on_ssl_errors` `2 / 1`) |
| `worker_main` and `worker_main.<locals>._send_ipc` | PYPOST-1720 (Done: `worker_main` `4 / 2`; `_send_ipc` closure removed, replaced by `_WorkerSession.send`) |
| `MCPServerRegistry.reconcile_references` | PYPOST-1721 (Done: `reconcile_references` `3 / 2`; nine helpers `_unresolved_reference` .. `_fail_unresolved_reference` registered) |
| `_McpServerEditor.__init__` | PYPOST-1722 (Done: `__init__` `1 / 0`; 17 helpers `_init_state` .. `_apply_initial_state` registered) |
| `McpProcessSupervisor._monitor_loop` | PYPOST-1724 (Done: `_monitor_loop` `2 / 1`, lowered from `59 / 8` after PYPOST-1647 and `65 / 10` audit; 19 helpers `_monitor_tick` .. `_notify_unexpected` registered at `CC <= 8`, `ND <= 3`). PYPOST-1723 Done: characterization suite `tests/test_mcp_monitor_loop_characterization.py` |
| `_escalate_kill`, `_CondemnedProcesses.__init__` / `__enter__` / `add` / `__exit__`, `_reap_condemned` | PYPOST-1724 (Done: added by PYPOST-1647 at measured values, `CC <= 4`, `ND <= 3`; kept verbatim by PYPOST-1724) |
| 13 `MCPServerRegistry` claim / runner helpers (`_claim_stop` .. `_current_instance_for_worker`) | PYPOST-1647 (Done: registered at measured values, `CC <= 4`, `ND <= 2`; see [Lock Discipline](lock_discipline.md)) |

Steps:

1. Run `make complexity-report MODULE=<path>` before and after the refactor.
2. Lower the parent entry to its new measured values, or rename its key if the function was
   renamed. Remove a key only when the function itself is removed.
3. Add an entry for every extracted helper at its measured values; each must be `cc <= 14` and
   `nd <= 3`. Closures use the `outer.<locals>.inner` form.
4. Rename or remove the keys of nested defs that moved or disappeared. A stale key fails the
   gate as `not found`, which is intended.
5. Comment each changed entry with the ticket and the measured values.
6. Run `make check-complexity` (also part of `make check`).

A TOML key is the function's identity, so a rename is a delete plus an add: remove the old
`[functions."…"]` table and add the new one, keeping the audit trail in its comment. For
example, after extracting a helper from `resolve` (values illustrative; the real PYPOST-1718
entries are in `function-complexity-caps.toml`):

```toml
[functions."pypost/core/variable_resolver.py::LibraryVariableResolver.resolve"]
# PYPOST-1718: lowered 79 / 5 -> 12 / 3 after extracting _merge_scopes.
cc = 12
nd = 3

[functions."pypost/core/variable_resolver.py::LibraryVariableResolver._merge_scopes"]
# PYPOST-1718: new helper extracted from resolve; measured 9 / 2.
cc = 9
nd = 2
```

A child that closes before this gate exists keeps the PYPOST-1672 FR-9 fallback; a later change
back-fills its helpers (FR-6 of PYPOST-1717).

## Audit-Mismatch Policy

The calibration test `tests/test_check_function_complexity.py` measures frozen copies of the six
audit targets (`tests/fixtures/complexity/`, revision `ef032ce3`) and expects the audit values
`79/5`, `65/10`, `45/5`, `43/4`, `40/4`, `19/6`. If a measured value ever differs from the audit
value, the counting rules are **not** re-tuned to match. Instead (FR-5 of PYPOST-1717):

1. Check the node rule against the PYPOST-1616 metric definitions.
2. Record measured vs audit values in the task roadmap.
3. Seed or keep the registry at the **measured** value, with a TOML comment.
4. Assert the measured value in the calibration test, with the audit value noted next to it.
5. Comment the difference on PYPOST-1648.

The PYPOST-1717 seed matched the audit for all six targets, so no mismatch note exists.

## Calibration Set

The fixtures are verbatim spans with class shells, stored as `.py.txt` so that `lint-tests`,
pytest collection, and mypy ignore them. They never change when the live functions are
refactored, so the calibration stays green while the children reduce the live values. See
`tests/fixtures/complexity/README.md` for provenance.

## CI

The `test` job of `.github/workflows/test.yml` (Python 3.11 and 3.13) runs
`make check-complexity` right after `Run lint`. The step creates only the bare `.venv`; the later
`make test-gui-batch` step reuses it and installs the extras as before.

## Tests

| Test file | Covers |
| --- | --- |
| `tests/test_check_function_complexity.py` | Calibration, counting rules, key and registry validation, exit contract `0` / `1` / `2`, report mode, live registry schema |
| `tests/test_makefile_complexity_gate.py` | Make-level success / failure, prerequisites, `.PHONY` and help, CI step order, `AGENTS.md` rows |

## Known Limits

Follow-ups (Jira Debt issues) are recorded in
[60-tech-debt.md](../../ai-tasks/PYPOST-1717/60-tech-debt.md) of PYPOST-1717:

- **TD-1** ([PYPOST-1725](https://pypost.atlassian.net/browse/PYPOST-1725)): `scripts/` is outside
  `make lint` (flake8) and `make typecheck` (mypy). The gate script is kept flake8-clean and fully
  typed by convention and review only.
- **TD-2** ([PYPOST-1726](https://pypost.atlassian.net/browse/PYPOST-1726)): an unexpected exception
  exits `1`, the code for violations, with a traceback that contains absolute paths. Only the
  missing summary line tells a crash apart. At make level both are a plain failure.
- **TD-4** ([PYPOST-1727](https://pypost.atlassian.net/browse/PYPOST-1727)): the gate compares
  measured values with the caps in the working tree, so a change that raises a cap together with the
  code passes. Only review of the registry diff and its comments catches a raised cap.
