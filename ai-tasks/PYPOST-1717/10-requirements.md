# PYPOST-1717: Make-only complexity gate for per-function `CC` and `ND`

## Goals

Epic [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648) must bring six
extreme-complexity functions down to McCabe `CC < 15` and nesting depth `ND <= 3` (epic AC-1).
Today no make target measures either value. `make lint` does not enable McCabe, and
`make check-baseline-metrics` checks module LOC only. Under the make-only rule in `AGENTS.md`,
the epic's main acceptance criterion is therefore unverifiable, and each function child would
have to close with the PYPOST-1672 FR-9 fallback "unverifiable — no make target".

This task adds a repeatable, make-only measurement of the PYPOST-1616 audit formulas. It also
adds a per-function ratchet that keeps measured complexity from growing back. The business value:

- The epic and its six function children can close on evidence rather than on judgement.
- Reviewers and CI see a regression (a function growing past its cap) as a failing gate.
- The audit numbers become reproducible project facts instead of a one-off measurement.

The task is tooling only. It owns no product function (PYPOST-1672 `DCF-7`).

## User Stories

- As a developer on a PYPOST-1648 function child, I run one make target to list every function
  in a module with its size, `CC`, and `ND`. I use it to find and register the helpers I extract.
- As a developer, I run one make target that tells me whether any registered function exceeds
  its cap. A failure names the function, the metric, the measured value, and the cap.
- As a reviewer, I verify a child's AC-1 by reading the gate result and the registry change,
  without re-deriving the audit formulas by hand.
- As a CI maintainer, I get the same gate in the CI `test` job as locally, invoked through make.
- As a maintainer of the audit, I can trust that the gate counts what PYPOST-1616 counted, and
  that every rule the audit text leaves open is decided and documented.
  A frozen calibration set proves it and does not change when children refactor the live code.

## Definition of Done

Acceptance criteria map 1:1 to the Jira AC of PYPOST-1717.

- **AC-1 (Jira AC-1):** A calibration test over frozen fixture copies of the six function bodies
  (revision `ef032ce3`) reproduces the audit values `79/5, 65/10, 45/5, 43/4, 40/4, 19/6`. If it
  does not, the measured vs audit values are recorded per the mismatch policy (FR-5). Synthetic
  tests cover each counted node: `BoolOp`, `IfExp`, comprehension `if`, `match` arms, `elif`
  flatness, and the lambda rule (FR-2). They also show that nested defs are measured separately.
  The gate script exits 1, and `make check-complexity` fails (non-zero exit), on an exceeded cap
  or on a registered qualname that no longer exists.
- **AC-2 (Jira AC-2):** A red test for the measuring script is written first (Step 3) and fails
  before the implementation exists. Existing tests pass unchanged.
- **AC-3 (Jira AC-3):** No product function, public signature, Qt signal, log event name, or IPC
  message changes. Existing make targets keep their behaviour. `make check` only gains one
  prerequisite (FR-8).
- **AC-4 (Jira AC-4):** `make lint`, `make typecheck`, and `make check-baseline-metrics` exit 0.
  `make test` has no new failures against the sprint baseline (`ai-tasks/sprint-2133` state:
  11 pre-existing failing files). Neither the mypy-baseline totals nor the `FILE_CAPS` values
  increase.
- **AC-5 (Jira AC-5):** New or changed tests use `@pytest.mark.timeout` and bounded waits
  (`do-testing`).
- **AC-6 (Jira AC-6):** Ordering constraints: none. This child runs first in sprint 2133. This is
  recorded in `00-roadmap.md` (Step 1 sub-items).

## Task Description

### Problem

PYPOST-1616 measured complexity with a one-off AST method. The method is defined in
`ai-tasks/PYPOST-1616/20-architecture.md` § Architecture ("Deterministic AST metric
definitions"), but nothing in the repository runs it. The existing tools do not fit:

- `flake8 --max-complexity` has no `ND` metric and counts boolean operators differently.
- `radon` would add a new dependency and also has no `ND` metric.

Both were rejected in PYPOST-1672 (D-2). Without a gate, nothing can prove the six function
children's AC-1, and helpers extracted later could grow back unnoticed.

### Implementation language

Python, standard library only. The work covers a repository tooling script, Make targets, a CI
step, tests with frozen fixtures, and documentation.

### Scope

- A make target that checks a registry of per-function caps against measured `CC` / `ND`
  (`make check-complexity`).
- A make target that reports per-function metrics for one module
  (`make complexity-report MODULE=<path>`).
- The registry, seeded for the six PYPOST-1648 targets (FR-6).
- Calibration tests over frozen fixture copies of the six bodies and synthetic per-rule tests.
- Wiring into `make check` and into the CI `test` job via a make step.
- Documentation: the `AGENTS.md` command table and a developer guide under `doc/dev/` that
  defines the counting rules, registry policy, and mismatch policy.

### Out of scope

- Refactoring any product function, including the six targets. That is the work of PYPOST-1718
  to PYPOST-1724.
- Repository-wide complexity enforcement or caps for unregistered functions.
- Configurable counting rules, thresholds per directory, or alternative metrics (parameter
  counts, class size, clones).
- Replacing the CI job's other raw `flake8` / `pytest` calls with make targets. PYPOST-1635
  owns general local vs CI parity (TD-10).
- Changing the Jira issues of other children or the epic, except the comment that FR-5 requires
  when there is a mismatch.

### Main entities (business view)

- **Measured function:** any `def` / `async def` in a Python source file, nested ones included.
  Attributes: repo path, qualname, LOC, `CC`, `ND`.
- **Registry entry:** a function the project has decided to cap. Attributes: key
  `"<repo path>::<qualname>"`, `CC` cap, `ND` cap.
- **Registry:** the set of all entries, kept in the repository. Policy: caps only go down, and
  new helpers enter at `<= 14` / `<= 3`.
- **Calibration set:** frozen copies of the six target bodies at `ef032ce3` with their audit
  values. Attributes: source copy, expected `CC` / `ND`, audit vs measured note.
- **Violation:** a registry entry that fails. Attributes: key, kind (`CC` exceeded, `ND`
  exceeded, not found), measured value, cap.

The qualname follows Python's `__qualname__` convention. Examples:
`LibraryVariableResolver.resolve`, `worker_main`, and closures as
`LibraryVariableResolver.resolve.<locals>._apply_entry`.

### Functional requirements

- **FR-1 — Measured unit.** Every `def` and `async def` in a module is measured on its own,
  methods and nested defs included. LOC is `end_lineno - lineno + 1`, as in PYPOST-1616.
- **FR-2 — Counting rules (PYPOST-1616 where it is explicit; gaps decided here).**
  - `CC` starts at 1 per function. It adds `+1` for each `If`, `For`, `AsyncFor`, `While`,
    `ExceptHandler`, `IfExp`, and `Assert`, and for each `if` filter in a list, set, dict, or
    generator comprehension. It adds `+(n - 1)` for each `BoolOp` with `n` operands, and `+1`
    for each non-wildcard `match` arm.
  - `ND` is the maximum nesting depth of `If`, `For`, `AsyncFor`, `While`, `Try`, `TryStar`,
    `With`, `AsyncWith`, and `Match` in the function body. An `elif` chain is flat: it sits at
    the same depth as its `if`.
  - **Nested `def` / `class` rule (CC: PYPOST-1616; ND: decided here, the source is silent):**
    the bodies of nested `def` and `class` statements count toward neither the `CC` nor the
    `ND` of the enclosing function. A nested `def` is measured as its own function (FR-1), with
    its `ND` counted from its own body.
  - **Lambda rule (decided; the PYPOST-1616 text is silent):** a `lambda` has no qualname of its
    own, so nodes inside a lambda body count toward the enclosing function. The four sort-key
    lambdas in `resolve` (`key=lambda k: (1 if "." in k else 0)`) therefore add 4. The expected
    `resolve` value is `CC 79` (the audit value), not 75. Lambdas add no `ND`.
  - The counting rules cannot be configured. The gate must not offer switches that change what
    is counted.
- **FR-3 — `make check-complexity`.**
  - The target runs the gate script, which measures every registry entry and compares it with
    that entry's caps.
  - Exit contract **of the gate script**: 0 when every entry is found and each measured value
    is `<=` its cap; 1 when any entry exceeds a cap, or when its file or qualname no longer
    exists (renamed or removed functions are caught); 2 on malformed input.
  - Malformed input: an unparseable registered file, a malformed registry key, or a registry
    key matching more than one def (for example a property getter / setter pair or a
    conditional def). The message names the file or key.
  - At make level, `make check-complexity` succeeds (exit 0) only when the script exits 0, and
    fails (non-zero exit) otherwise. GNU make reports any recipe failure as exit 2, so the
    0 / 1 / 2 distinction is visible only on the script.
  - It reports **every** violation, not only the first. Each violation has one line, in a fixed
    format:
    - `<repo path>::<qualname>: CC <measured> exceeds cap <cap>`
    - `<repo path>::<qualname>: ND <measured> exceeds cap <cap>`
    - `<repo path>::<qualname>: not found`
  - A one-line summary follows (entries checked, violations). On success the summary is the only
    output.
  - A measured value below its cap passes. The gate does not force a cap down to the measured
    value. Tightening is the job of the child that does the refactor (ratchet policy, FR-6).
- **FR-4 — `make complexity-report MODULE=<path>`.**
  - It prints one row per function in the module, nested defs included, with the columns
    `qualname, LOC, CC, ND`, in source order.
  - The report script exits 0 on success. A missing `MODULE`, a nonexistent path, or an
    unparseable file is a usage error: script exit 2 with a clear message, and the make target
    fails (non-zero exit).
  - The report is informational. It does not consult the registry.
- **FR-5 — Audit-mismatch policy.** If a calibration value differs from the audit value, the
  counting rules are not tuned to match. Instead:
  1. Check the node rule against PYPOST-1616 § Architecture.
  2. Record measured vs audit values in `00-roadmap.md` (Step 4 sub-items).
  3. Seed the registry with the **measured** values.
  4. Assert the measured value in the calibration test, with the audit value noted next to it.
  5. Comment the difference on PYPOST-1648. This is the only Jira write this task allows, and
     the orchestrator makes it.

  Child targets stay `CC < 15` / `ND <= 3` as measured by this gate.
- **FR-6 — Registry seed and ratchet policy.**
  - The seed contains the six targets at their measured values:

    | Key | Audit `CC` / `ND` |
    | --- | --- |
    | `pypost/core/variable_resolver.py::LibraryVariableResolver.resolve` | 79 / 5 |
    | `pypost/core/mcp_process_supervisor.py::McpProcessSupervisor._monitor_loop` | 65 / 10 |
    | `pypost/core/mcp_worker_process.py::worker_main` | 45 / 5 |
    | `pypost/ui/dialogs/mcp_servers_dialog.py::_McpServerEditor.__init__` | 43 / 4 |
    | `pypost/core/mcp_server_registry.py::MCPServerRegistry.reconcile_references` | 40 / 4 |
    | `pypost/core/qt/websocket_transport.py::QtWebSocketTransport._on_ssl_errors` | 19 / 6 |

  - The seed also contains, at their measured values, the nested defs that already exist inside
    those six bodies: `resolve.<locals>.is_other_collection_var`, `resolve.<locals>._apply_entry`,
    and `worker_main.<locals>._send_ipc`. The epic's AC covers every helper, closures included.
  - **Closed siblings (Jira comment, TD-4):** any helper extracted by a PYPOST-1648 child that
    closes before this gate lands is registered at its measured value. At Step 1 (2026-12-09)
    all siblings are To Do, so this is expected to be empty. Step 4 re-checks it.
  - **Policy, documented and enforced in review:** children only lower caps or add entries. A new
    helper enters at `CC <= 14` and `ND <= 3`. A cap is never raised to make a change pass.
- **FR-7 — Calibration and rule tests independent of live code.**
  - Frozen fixture copies of the six bodies as of `ef032ce3` live under the tests tree. The
    calibration test measures the fixtures, not the live modules or the live registry, so it
    keeps passing while the children refactor the live functions.
  - Synthetic tests cover each counted node in FR-2: `BoolOp` operand counting, `IfExp`,
    comprehension `if`, non-wildcard vs wildcard `match` arms, `elif` flatness, nested-def
    exclusion with separate measurement, the lambda rule, and each `ND` construct.
  - Script exit-code tests assert the exact status: 0 for pass; 1 for an exceeded `CC` cap, an
    exceeded `ND` cap, a missing qualname, a missing file, and multiple violations reported
    together; 2 for a malformed key, an unparseable file, and a key matching more than one
    def. They run against a temporary registry and sources, never the live registry.
  - Make-level tests assert only success vs failure (`!= 0`), following the precedent in
    `tests/test_makefile_test_lint_gate.py`.
- **FR-8 — Wiring.**
  - `check-complexity` becomes a prerequisite of `make check`.
  - The `test` job (matrix Python 3.11 / 3.13) in `.github/workflows/test.yml` gains a
    `make check-complexity` step next to its `Run lint` step (CI never runs `make check`).
  - Both targets carry a `##` help string so `make help` lists them.
- **FR-9 — Documentation.**
  - The `AGENTS.md` command table lists `make check-complexity` and
    `make complexity-report MODULE=…`, and the `make check` row mentions the new gate.
  - A `doc/dev/` page defines the counting rules (including the lambda rule and the nested-def
    rule), the registry key format, the ratchet policy, the mismatch policy, and how a child
    registers helpers.
  - `doc/dev/maintainability_audit.md` § Complexity Hotspots links to that page.

### Non-functional requirements

- **NFR-1 — No new dependency.** The script uses the standard library only. No lock-file,
  `pyproject.toml`, or license-inventory change.
- **NFR-2 — Deterministic.** The same sources give the same output and exit status on every run
  and supported Python version: stable ordering, no timestamps, and no dependence on the
  environment or working directory beyond the repository root.
- **NFR-3 — Fast.** `make check-complexity` finishes in a few seconds on a developer machine
  (target: under 5 s, excluding first-time venv creation). It needs only the bare Makefile venv,
  no dev or OTel extras.
- **NFR-4 — Read-only.** Neither target modifies any file.
- **NFR-5 — Repository conventions.**
  - The script and tests pass `make lint` and `make typecheck` without growing either baseline.
  - New tests follow `do-testing` (timeouts, bounded subprocess waits).
  - Markdown lines are at most 100 characters.

### Constraints and assumptions

- **Make-only (`AGENTS.md`):** developers, agents, and CI invoke the gate only through make.
- **Pip-based CI job (TD-10):** the `test` job (matrix 3.11 / 3.13), which holds the `Run lint`
  step, installs with `pip install -e ".[dev,otel]"` on the runner interpreter. A make step
  there needs the Makefile `.venv`, which the same job already creates later for
  `make test-gui-batch`. The step must not cause a second full dependency install. Step 2
  decides the step placement.
- **Live code equals the calibration revision:** `git diff ef032ce3 HEAD` shows no change under
  `pypost/`, `scripts/`, `Makefile`, or `.github/`. The fixtures are copied from `ef032ce3`.
- **Registry location:** a new script, or next to `FILE_CAPS` in
  `scripts/audit_baseline_metrics.py`. The issue defers this decision to Step 2.
- **Precedents:**
  - `scripts/audit_baseline_metrics.py` (`FILE_CAPS`, `make check-baseline-metrics`) for a
    script-backed ratchet.
  - PYPOST-1303 (`lint-tests`, `tests/test_test_lint_baseline.py`,
    `tests/test_makefile_test_lint_gate.py`) for a gate with Make-level tests.

### Risks

- **Lambda ambiguity:** the audit text does not define the lambda rule. This task fixes it
  (FR-2), tests it, and documents it. If the chosen rule gives `resolve` a value other than 79,
  FR-5 applies.
- **Formula drift vs the audit (for example decorators, defaults, class-level statements in
  nested classes):** the frozen calibration set detects drift, and FR-5 says how to handle it.
  The rules cannot be configured, which prevents silent re-tuning.
- **Ratchet semantics:** the gate checks caps, not their history. A raised cap would pass the
  tool. Review and the documented policy guard against that. Encoding cap history is out of
  scope.
- **Stale keys after refactors:** a renamed or moved helper fails as "not found". This is
  intended, and the fix is a registry update in the same change.
- **Soft dependency of siblings:** a child that closes before this lands keeps the FR-9 fallback.
  FR-6 back-fills its helpers.

## Q&A

**Q: Why build a script instead of enabling `flake8 --max-complexity`?**
A: `mccabe` has no `ND` and counts boolean operators differently, so it can neither prove
`ND <= 3` nor reproduce the audit values. `radon` would add a dependency and still lacks `ND`
(PYPOST-1672 D-2).

**Q: Do lambda bodies count?** (Jira comment, TD-5)
A: Yes, toward the enclosing function, because a lambda has no qualname of its own. Excluding
lambdas would let branching moved into a lambda escape the gate. The expected `resolve` value is
then 79 (75 without lambdas). A synthetic test and the `doc/dev/` page state the rule.

**Q: Must the helpers of already-closed sibling children be registered?** (Jira comment, TD-4)
A: Yes, conditionally (FR-6). All siblings were To Do at Step 1. Step 4 re-checks before seeding.

**Q: Does the gate fail when a function is well below its cap?**
A: No. Lowering caps is the refactoring child's job. Only exceeding a cap or a missing entry
fails.

**Q: Why exit 2 for malformed input?**
A: To separate "the code regressed" (script exit 1, Jira AC-1) from "the gate or registry is
broken" (script exit 2). This matches common CLI conventions. The distinction holds for the
script only; `make check-complexity` simply fails (non-zero) in both cases.

**Q: Where does the registry live?**
A: Deferred to Step 2, as the issue states. The requirements do not depend on the location.

**Q: Is the six-row table in `doc/dev/maintainability_audit.md` complete?**
A: It lists five rows. `_on_ssl_errors` (`CC 19`, `ND 6`) comes from
`ai-tasks/PYPOST-1616/30-audit-report.md` (`F-P1-003` locations). Both sources are the
calibration reference.
