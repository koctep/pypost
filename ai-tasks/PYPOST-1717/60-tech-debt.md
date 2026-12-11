# PYPOST-1717: Technical Debt Analysis

## Scope and Method

[PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717) adds `make check-complexity` and
`make complexity-report`: the stdlib script `scripts/check_function_complexity.py`, the registry
`function-complexity-caps.toml`, two test files, fixtures, a CI step, `AGENTS.md` rows, and
`doc/dev/function_complexity_gate.md`. No file under `pypost/` changed.

Evidence was collected read-only on 2026-12-11 at detached HEAD `1483980b` plus the working tree:

- Artifacts `10-requirements.md` .. `50-observability.md` (deviations, cleanup notes, and the
  Step 6 residual).
- The script's exception handling (`main`, `run_check`, `run_report`), the exit-code table in
  `doc/dev/function_complexity_gate.md`, the registry header, the `Makefile` `lint` /
  `typecheck` recipes, and `.github/workflows/test.yml` job `test`.
- Jira reads only: JQL text probes for an owner of `scripts/` lint / type coverage; PYPOST-1626,
  PYPOST-1635, and PYPOST-1636 status. PYPOST-1626 covers `pypost/agent/`, `pypost/main.py`,
  and `pypost/daemon.py` mypy scope only, not `scripts/`. No open issue covers `scripts/`.
- AC-4 re-verified here: `make lint`, `make typecheck`, and `make check-baseline-metrics` each
  exit 0 (`td-log run test --task PYPOST-1717 -- make <target>`).

## Shortcuts Taken

- **`scripts/` style and types are checked by hand only.** `make lint` runs flake8 on `pypost/`
  and `make typecheck` runs mypy on parts of `pypost/`. The new script was checked with flake8
  and `mypy --strict` through a scratch Makefile in Step 4, outside the make-only rule. No
  make target repeats that check, so it can regress unnoticed (TD-1).
- **No catch-all exit mapping.** Only `GateError` maps to exit 2. Any other exception
  (`RecursionError` on pathologically nested source, `MemoryError`) exits 1 with a traceback
  (TD-2). This fails closed, and at make level every failure is exit 2 anyway.
- **The ratchet is a policy, not a check** (TD-4). "Caps only go down" is stated in the
  registry header and the doc page; review enforces it.
- **Shared `.venv` incident (resolved, not debt).** A scratch `pip install -e` briefly
  repointed the shared editable install in Step 4. `make install` restored it, and the Step 4
  review verified the mapping.

## Code Quality Issues

- Script self-report: 37 functions, max `CC 7`, max `ND 3`; it meets the epic limits it
  enforces.
- Two TOML section headers exceed 100 columns (`function-complexity-caps.toml:33` 112 and
  `:39` 101). The keys are `path::qualname` strings and cannot be split. TOML is not linted,
  and the Step 5 review accepted them (TD-7).

## Missing Tests

- **No test pins "no absolute path in output".** The property holds by construction (registry
  named by base name, keys are repository-relative). A refactor could leak `tmp_path` into a
  message without a failing test (TD-3).
- **The traceback path of TD-2 is untested.** No test drives an unexpected exception.
- **Timeout markers:** both new test files set `pytestmark` (30 s and 60 s), and the one
  subprocess test has a bounded wait. No `do-testing` blocker.

## Performance Concerns

- None. `make check-complexity` parses 6 modules and depends on `$(VENV_MARKER)` only (NFR-3).

## Technical Debt Items

Blocker means one of PYPOST-1717's own Jira acceptance criteria is broken. Deferred work owned
by another issue is never a blocker for this task.

| ID | Item | Severity | Blocker for PYPOST-1717 | Owner / Jira |
| -- | ---- | -------- | ----------------------- | ------------ |
| TD-1 | `scripts/` is outside `make lint` (flake8) and `make typecheck` (mypy) | Medium | NON-BLOCKER | [PYPOST-1725](https://pypost.atlassian.net/browse/PYPOST-1725) (Medium, 5 SP) |
| TD-2 | Unexpected exception exits 1 (same as violations) with an absolute-path traceback | Low | NON-BLOCKER | [PYPOST-1726](https://pypost.atlassian.net/browse/PYPOST-1726) (Low, 2 SP) |
| TD-3 | No test asserts output is free of absolute paths | Low | NON-BLOCKER | [PYPOST-1726](https://pypost.atlassian.net/browse/PYPOST-1726) (with TD-2) |
| TD-4 | Ratchet cannot detect a raised cap; enforced by review only | Low | NON-BLOCKER | [PYPOST-1727](https://pypost.atlassian.net/browse/PYPOST-1727) (Low, 3 SP) |
| TD-5 | Lower caps, register extracted helpers, rename keys after each refactor | Medium | NON-BLOCKER | [PYPOST-1718](https://pypost.atlassian.net/browse/PYPOST-1718) .. [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) |
| TD-6 | `test_collection_import_async_gaps.py` native teardown crash (SIGSEGV) | High | NON-BLOCKER — pre-existing | [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) |
| TD-7 | Two TOML section headers over 100 columns | Low | NON-BLOCKER | None needed (accepted) |
| TD-8 | CI job `test` still calls raw `flake8` / `pytest` beside `make check-complexity` | Low | NON-BLOCKER | [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635) |
| TD-9 | 11 baseline failing test files (sprint 2133 baseline) | Medium | NON-BLOCKER — pre-existing | Per `ai-tasks/PYPOST-1620/60-tech-debt.md` § FT (PYPOST-1474, 1554, 1567, ...) |

**Blocker verdict: 0 BLOCKER items.** AC-1..AC-6 hold (AC-1 "exits 1" holds for the script;
make reports a recipe failure as non-zero exit 2, per the 10-requirements.md FR wording). AC-4 was re-run in this step: `make
lint`, `make typecheck`, and `make check-baseline-metrics` exit 0. NFR-5 asks that the script
pass `make lint` / `make typecheck` "without growing either baseline". That holds, but only
because neither target covers `scripts/` (TD-1).

New Jira issues proposed: **3** (TD-1, TD-2 with TD-3, TD-4). This step created none.

### TD-1: `scripts/` outside flake8 and mypy gates

- **Description:** `Makefile` `lint` runs `flake8 pypost/` plus `lint-tests`; `typecheck` runs
  `scripts/check_mypy_baseline.py` over `pypost/core`, `models`, and `ui`. The 497-line gate
  script, and every other script in `scripts/`, has no automated style or type check.
- **Impact:** Style and type regressions in repository tooling go unnoticed. The `mypy
  --strict` result recorded in Step 4 cannot be reproduced through a make target.
- **Owner:** [PYPOST-1725](https://pypost.atlassian.net/browse/PYPOST-1725) (created in Phase D). PYPOST-1626 extends mypy to `pypost/agent/`, `main.py`, and
  `daemon.py` only.
- **Proposed Debt:** "Extend make lint and make typecheck to scripts/ with a frozen baseline
  for existing findings" — priority **Medium**. Start with `scripts/check_function_complexity.py`
  as a strict, zero-baseline entry.

### TD-2: Unexpected exceptions exit 1 with a traceback

- **Description:** `main` catches `GateError` only. Any other exception escapes with exit 1,
  the code reserved for "cap exceeded or entry missing", and prints a traceback that contains
  absolute paths. NFR-2 (deterministic, no environment dependence) does not hold for that
  output. The Step 6 residual flagged this.
- **Impact:** Low. The run still fails (fail-closed), the summary line is missing, and make
  reports exit 2 for any recipe failure. Only a direct script caller could misread a crash as
  violations.
- **Owner:** [PYPOST-1726](https://pypost.atlassian.net/browse/PYPOST-1726) (created in Phase D).
- **Proposed Debt:** "check_function_complexity: map unexpected exceptions to exit 2 with a
  path-free error line, and pin path-free output in tests" — priority **Low**. It also covers
  TD-3.

### TD-3: No test pins path-free output

- **Description:** No test asserts that `str(tmp_path)` is absent from stdout or stderr in
  check, report, and error modes.
- **Owner:** [PYPOST-1726](https://pypost.atlassian.net/browse/PYPOST-1726); folded into the TD-2 issue (one assertion per mode).

### TD-4: Raised caps are not detected

- **Description:** The gate compares measured values to the caps in the working tree. A change
  that raises a cap together with the code passes. The registry header and
  `doc/dev/function_complexity_gate.md` state the "caps only go down" rule, so review enforces
  it.
- **Impact:** The epic AC-1 guarantee depends on reviewers reading registry diffs.
- **Owner:** [PYPOST-1727](https://pypost.atlassian.net/browse/PYPOST-1727) (created in Phase D).
- **Proposed Debt:** "check-complexity: fail when a cap rises against the merge base or a
  committed cap snapshot" — priority **Low**. Accepting the policy as is would also be a valid
  decision.

### TD-5: Sibling refactors own cap updates

- **Description:** The registry holds the 9 entries measured at `ef032ce3`. Each child must
  lower its target's caps to `CC < 15` / `ND <= 3`, register the helpers it extracts, and
  rename keys that move. PYPOST-1718..PYPOST-1724 were To Do, so no helper was registered here
  (FR-6). This closes PYPOST-1672 TD-4 for this task.
- **Owner:** PYPOST-1718..PYPOST-1724 (one per target). PYPOST-1724 stays blocked by
  PYPOST-1647.

### TD-6: Native teardown crash in `test_collection_import_async_gaps.py`

- **Description:** `tests/test_collection_import_async_gaps.py`: 4 / 4 pass, then the worker
  segfaults (exit -11) at interpreter teardown on a warm bytecode cache. It passes on a cold
  cache and in a clean `git archive HEAD` export. This task changes no code that the test loads.
- **Owner:** [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) (native Qt crashes;
  a comment was added in Step 4).

### TD-7: Long TOML section headers

- **Description:** Keys are `"<path>::<qualname>"` and TOML has no line continuation for keys.
- **Owner:** none needed; accepted in Step 5 review. A future key-length lint would need an
  exemption for this file.

### TD-8: Raw CI tool calls

- **Description:** Job `test` runs `python -m flake8 --jobs=1 pypost/` and raw `pytest`; only
  the new step uses make. PYPOST-1672 TD-10 recorded the same gap.
- **Owner:** [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635) (local-vs-CI
  parity). Replacing every raw call is not in its AC; decide at pickup, as in PYPOST-1672 TD-10.

### TD-9: Baseline failing tests

- **Description:** The 11 failing files of the sprint 2133 baseline fail again with unchanged
  causes (`30-development.md` § Full Suite). Node ids and keys are listed in
  `ai-tasks/PYPOST-1620/60-tech-debt.md` (FT table).
- **Owner:** existing keys in that table. NON-BLOCKER — pre-existing.

## Follow-up Tasks

- Create (orchestrator): Debt, Medium — "Extend make lint and make typecheck to scripts/ with a
  frozen baseline for existing findings" (TD-1).
- Create (orchestrator): Debt, Low — "check_function_complexity: map unexpected exceptions to
  exit 2 with a path-free error line, and pin path-free output in tests" (TD-2, TD-3).
- Create (orchestrator): Debt, Low — "check-complexity: fail when a cap rises against the merge
  base or a committed cap snapshot" (TD-4).
- Existing owners, no action here: PYPOST-1718..PYPOST-1724 (TD-5), PYPOST-1636 (TD-6),
  PYPOST-1635 (TD-8), the PYPOST-1620 FT keys (TD-9).
