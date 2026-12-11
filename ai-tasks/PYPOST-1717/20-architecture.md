# PYPOST-1717: Make-only complexity gate for per-function `CC` and `ND`

## Research

### Inputs

- Approved `10-requirements.md` (FR-1..FR-9, AC-1..AC-6, NFR-1..NFR-5).
- Jira PYPOST-1717 (read-only, 2026-12-10): In Progress, sprint 2133. The issue names
  `scripts/check_function_complexity.py`, `tests/test_check_function_complexity.py`, and
  `tests/fixtures/complexity/` as the affected files, and suggests a Python mapping
  `FUNCTION_COMPLEXITY_CAPS: dict[str, tuple[int, int]]`. Registry location is left to this step.
- `ai-tasks/PYPOST-1672/20-architecture.md` § Complexity formulas, § Tooling options (D-1, D-2).
- `ai-tasks/PYPOST-1616/20-architecture.md` § Deterministic AST metric definitions
  (lines 387–407): the authoritative `CC` / `ND` / LOC formulas.
- `ai-tasks/PYPOST-1616/30-audit-report.md` `F-P1-003`: audit locations and LOC
  (`resolve` 267, `_monitor_loop` 340, `worker_main` 209, `_McpServerEditor.__init__` 229,
  `reconcile_references` 169, `_on_ssl_errors` 63).
- `doc/dev/maintainability_audit.md` § Complexity Hotspots (five rows; `_on_ssl_errors` missing).

### Repository precedents (reused, not reinvented)

| Concern | Precedent | What this task reuses |
| --- | --- | --- |
| Script-backed cap ratchet | `scripts/audit_baseline_metrics.py` (`FILE_CAPS`, `--check`) | Frozen dataclass per measurement, `main(argv) -> int`, `REPO_ROOT = parents[1]`, `raise SystemExit(main())` |
| Fail-closed gate with data file | `scripts/check_test_lint_baseline.py` + root `test-lint-baseline.json` | `GateError(ValueError)` → exit 2, strict schema validation, `--root` / `--baseline` overrides for tests, data file at repo root |
| Bare-venv gate target | `check-baseline-metrics`, `verify-ai-tasks` | `target: $(VENV_MARKER) ## help` + `$(BIN)/python scripts/<name>.py` (no `venv-test`) |
| Make-level gate test | `tests/test_makefile_test_lint_gate.py` | Temp workspace: copied `Makefile` + script, fake `.venv/bin/python` wrapper, touched marker, `_run_make`, assert `!= 0` |
| Prerequisite assertions | `tests/test_makefile_recipes.py` (`_prerequisites`) | `MARKER_REL in prereqs`, `"venv-test" not in prereqs` |
| CI step contract | `tests/helpers/ci_workflow_yaml.workflow_job_block` | Slice the `test` job block and assert step order |
| Script unit tests | `tests/test_test_lint_baseline.py` | In-process `gate.main([...])` with `tmp_path` root and `capsys` |
| Frozen fixture provenance | `tests/fixtures/legacy_collections/README.md` | README listing each frozen file and its origin |
| Gate doc page | `doc/dev/static_type_checking.md`, `doc/dev/README.md` index lines 173–176 | Overview / Quick Start / Architecture layout; index entry |

### Lint and typecheck scope (affects NFR-5)

- `make lint` runs `flake8 --jobs=1 pypost/` plus `lint-tests` (`flake8 tests/` against
  `test-lint-baseline.json`, new findings fail). `scripts/` is **not** linted.
- `make typecheck` covers `pypost/core`, `pypost/models`, `pypost/ui` only (`MYPY_PATHS`).
  `scripts/` and `tests/` are **not** type-checked.
- Consequences:
  - New tests under `tests/` must be flake8-clean (they fall under `lint-tests`).
  - Frozen fixtures must **not** be `.py` files: they are partial copies with undefined names
    (`F821`) and would also be collected by `lint-tests`. They use the `.py.txt` suffix.
  - The script itself is outside both gates. It is written fully typed and flake8-clean by
    convention (`# noqa: T201` on CLI prints, as in the precedents); review enforces this.

### CI `test` job (matrix 3.11 / 3.13)

`Install package and dependencies` (`pip install -e ".[dev,otel]"` on the runner interpreter) →
`Run lint` (raw flake8 + doc scripts) → `Run tests` (raw pytest) → `make test-gui-batch`
(first use of the Makefile `.venv`; pulls `venv-test` / `venv-otel`). A `make check-complexity`
step that depends only on `$(VENV_MARKER)` creates the bare `.venv` (`python -m venv`,
`ensurepip`, pip upgrade) earlier. `test-gui-batch` then finds the marker and installs the extras
exactly as it does today, so there is no second full dependency install.

### Python facts verified (scratch interpreter, not the repo)

- `elif` vs `else: if`: both produce `If(orelse=[If])`. For `elif`, the inner `If.col_offset`
  equals the outer `If.col_offset` (it points at the `elif` keyword). For a real nested `if`
  under `else:`, the inner node is indented (`col_offset` greater). This is the elif-flatness
  discriminator. Synthetic tests run it on both CI interpreters.
- `tomllib` (stdlib since 3.11; `requires-python = ">=3.11"`) parses TOML 1.0, keeps comments
  out of the data, and rejects a duplicated table key with `TOMLDecodeError`, a `ValueError`
  subclass ("Cannot declare ('functions', 'a.py::f') twice").

### External references

- [tomllib — Parse TOML files](https://docs.python.org/3/library/tomllib.html) (added 3.11;
  `TOMLDecodeError` subclasses `ValueError`).
- [ast — Abstract Syntax Trees](https://docs.python.org/3/library/ast.html) (`match_case`,
  `MatchAs`, `TryStar`, `end_lineno`).
- PYPOST-1672 § Research already covers `mccabe` / `radon` (rejected, D-2).

## Implementation Plan

1. **Step 3 (red):** add frozen fixtures `tests/fixtures/complexity/*.py.txt` + `README.md`, and
   the red repro `tests/test_check_function_complexity.py`. No production or script code.
2. **Step 4 (green):**
   1. `scripts/check_function_complexity.py` (measurement, registry, check, report, CLI).
   2. Measure the six live targets with `make complexity-report MODULE=<path>` (live code equals
      `ef032ce3`). Apply FR-5 if any value differs from the audit.
   3. Re-check sibling status (Jira read via orchestrator). Register helpers of any closed
      PYPOST-1718..1724 child (expected: none).
   4. Write `function-complexity-caps.toml` with the **measured** values.
   5. Append exact nested-helper values to the calibration test; record measured vs audit values
      in the roadmap Step 4 sub-items.
   6. Makefile targets + `make check` wiring + `.PHONY`; CI step; Make-level tests
      `tests/test_makefile_complexity_gate.py`.
   7. `AGENTS.md` table rows.
3. **Step 5:** `make lint`, `make typecheck`, `make check-baseline-metrics`, `make test`
   against the sprint baseline (11 pre-existing failing files).
4. **Step 6:** N/A for runtime observability (CLI tool; its output is the observable).
5. **Step 8:** `doc/dev/function_complexity_gate.md`, `doc/dev/README.md` index entry,
   `doc/dev/maintainability_audit.md` link.

### Mandatory — Failing Repro (next Step 3)

- **File:** `tests/test_check_function_complexity.py` (name taken from the Jira issue), plus the
  frozen inputs under `tests/fixtures/complexity/`.
- **How it fails without live external deps:** a cached helper `_gate()` (`functools.cache`)
  loads `scripts/check_function_complexity.py` with `importlib.util.spec_from_file_location`.
  While the file does not exist, it calls `pytest.fail("scripts/check_function_complexity.py
  missing (PYPOST-1717 red)")`. Each test calls `_gate()` in its body, so each is reported
  FAILED with that message, not as a fixture setup ERROR and not as one collection error. No
  network, Qt, venv extras, or live `pypost/` code is involved.
- **What it asserts (desired behaviour):**
  1. **Calibration (AC-1, FR-7):** parametrized over the six fixtures. `measure_file(fixture)`
     returns the target qualname with `(LOC, CC, ND)` equal to the audit values
     `267/79/5`, `340/65/10`, `209/45/5`, `229/43/4`, `169/40/4`, `63/19/6`.
  2. **Nested defs measured separately (FR-1, FR-2):** the fixture measurements also contain
     `LibraryVariableResolver.resolve.<locals>.is_other_collection_var`,
     `LibraryVariableResolver.resolve.<locals>._apply_entry`, and
     `worker_main.<locals>._send_ipc`, each with `cc >= 1`. Exact values are not known before
     measurement; Step 4 appends them (see § Seed values policy).
  3. **Synthetic rules (FR-2):** one parametrized case per rule, each with a tiny source and an
     expected `(CC, ND)` (table in § Test plan).
  4. **Script exit contract (FR-3):** `gate.main(["--root", tmp, "--registry", caps])` returns
     0 / 1 / 2 for each case in FR-7, with the exact violation lines and the summary line.
     One subprocess case (`sys.executable scripts/check_function_complexity.py ...`,
     `timeout=20`) proves the process exit status, not only the return value.
  5. **Report (FR-4):** rows in source order with nested defs; exit 2 for an empty `MODULE`, a
     nonexistent path, and an unparseable file.
- **Sequencing:** research (this step) → red file reviewed (Step 3) → script until green
  (Step 4). Existing tests are not touched (AC-2).

## Architecture

### Component diagram

```mermaid
flowchart LR
    subgraph Make["Makefile (make-only entry)"]
        CK["check-complexity<br/>(dep: VENV_MARKER)"]
        RP["complexity-report MODULE=path<br/>(dep: VENV_MARKER)"]
        CHK["check: lint check-complexity<br/>test verify-ai-tasks"]
    end
    CI[".github/workflows/test.yml<br/>job test: step after Run lint"] --> CK
    CHK --> CK
    CK --> CLI
    RP --> CLI
    subgraph Script["scripts/check_function_complexity.py"]
        CLI["main(argv) -> int<br/>argparse, exit 0/1/2"]
        REG["load_registry()<br/>tomllib + schema validation"]
        CHECK["check_registry()<br/>-> list of Violation"]
        MEAS["measure_source() / measure_file()<br/>-> list of FunctionMetrics"]
        FMT["format_report()"]
        CLI --> REG
        CLI --> CHECK
        CLI --> FMT
        CHECK --> MEAS
        FMT --> MEAS
    end
    TOML[("function-complexity-caps.toml<br/>repo root")] --> REG
    SRC[("pypost/**/*.py<br/>live sources")] --> MEAS
    FIX[("tests/fixtures/complexity/*.py.txt<br/>frozen at ef032ce3")] -.-> T1
    T1["tests/test_check_function_complexity.py"] -.-> MEAS
    T1 -.-> CLI
    T2["tests/test_makefile_complexity_gate.py"] -.-> Make
```

### Components and responsibilities

| Component | Path | Responsibility |
| --- | --- | --- |
| Measurement layer | `scripts/check_function_complexity.py` (`measure_*`, private visitors) | Parse a source, enumerate every `def` / `async def` with its `__qualname__`, compute LOC / `CC` / `ND` per FR-1 / FR-2. Pure: no I/O except `measure_file` reading one file. |
| Registry layer | same script (`parse_key`, `load_registry`) | Read and strictly validate the TOML registry; return `dict[str, Caps]`. |
| Check layer | same script (`check_registry`) | Measure each registered file once, look up each qualname, produce ordered `Violation`s; raise `GateError` on malformed input. |
| Report layer | same script (`format_report`) | Render one module's measurements as a fixed-width table. |
| CLI | same script (`main`, `run_check`, `run_report`) | Argument parsing, stdout / stderr, exit codes. |
| Registry data | `function-complexity-caps.toml` (repo root) | Per-function caps with comments (audit values, ticket, reason for each change). |
| Make targets | `Makefile` | `check-complexity`, `complexity-report`, `check` prerequisite, `.PHONY`, `##` help. |
| CI step | `.github/workflows/test.yml` job `test` | `make check-complexity` right after `Run lint`. |
| Calibration fixtures | `tests/fixtures/complexity/` | Frozen verbatim copies of the six bodies at `ef032ce3` + provenance README. |
| Tests | `tests/test_check_function_complexity.py`, `tests/test_makefile_complexity_gate.py` | Rules, calibration, exit contract, report, Make / CI / docs wiring. |
| Docs | `AGENTS.md`, `doc/dev/function_complexity_gate.md`, `doc/dev/README.md`, `doc/dev/maintainability_audit.md` | Command table, rules, registry and ratchet policy, mismatch policy. |

Dependencies are one-directional: CLI → check / report → measurement; CLI → registry. The
measurement layer depends only on `ast`; the registry layer only on `tomllib`; nothing imports
`pypost`. Tests import the script, never the reverse.

### Interfaces (Step 4 implements these signatures)

```python
REPO_ROOT: Final = Path(__file__).resolve().parents[1]
REGISTRY_NAME: Final = "function-complexity-caps.toml"
SCHEMA_VERSION: Final = 1


class GateError(ValueError):
    """Malformed input (registry, key, source, usage): the gate cannot run. Exit 2."""


@dataclass(frozen=True)
class FunctionMetrics:
    qualname: str   # __qualname__ convention, e.g. "A.f.<locals>.g"
    lineno: int     # line of the `def` keyword (decorators excluded)
    loc: int        # end_lineno - lineno + 1
    cc: int
    nd: int


@dataclass(frozen=True)
class Caps:
    cc: int
    nd: int


@dataclass(frozen=True)
class Violation:
    key: str                       # "<repo path>::<qualname>"
    metric: Literal["CC", "ND"] | None   # None means "not found"
    measured: int | None
    cap: int | None

    def render(self) -> str: ...   # one fixed-format line (FR-3)


def measure_source(source: str, filename: str = "<unknown>") -> list[FunctionMetrics]: ...
    # Source order (by def position, nested after parent). Raises SyntaxError.
def measure_file(path: Path) -> list[FunctionMetrics]: ...
    # Wraps OSError / UnicodeDecodeError / SyntaxError into GateError naming the file.
def parse_key(key: str) -> tuple[str, str]: ...          # (repo path, qualname) or GateError
def load_registry(path: Path) -> dict[str, Caps]: ...    # validated; GateError on any defect
def check_registry(registry: Mapping[str, Caps], root: Path) -> list[Violation]: ...
def format_report(metrics: Sequence[FunctionMetrics]) -> str: ...
def run_check(root: Path, registry_path: Path) -> int: ...   # 0 / 1 / 2
def run_report(root: Path, module: str) -> int: ...          # 0 / 2
def main(argv: Sequence[str] | None = None) -> int: ...
```

Private helpers (names indicative): `_FunctionCollector(ast.NodeVisitor)` keeps the qualname
stack; `_owned_nodes(fn)` yields the nodes a function owns; `_cyclomatic(fn)`;
`_nesting(stmts, depth)`; `_is_elif(node)`; `_is_wildcard(case)`.

### Measurement rules (exact algorithm for FR-1 / FR-2)

- **Enumeration and qualnames.** A visitor walks the module with a name stack, as CPython builds
  `__qualname__`: a class pushes `Name`; a function pushes `name` and, for its children,
  `<locals>`. So `A.f`, `A.f.<locals>.g`, `f.<locals>.C.m`, `A.B.m`. Every `FunctionDef` and
  `AsyncFunctionDef` yields one `FunctionMetrics`. Lambdas yield none.
- **Ownership (one rule for lambda and nested-def isolation).** A function owns the nodes of its
  `body`, recursively, except the **bodies** of nested `def` / `async def` / `class` statements.
  The parts of a nested statement that Python evaluates in the enclosing scope stay with the
  enclosing function: decorators, argument defaults, annotations, class bases and keywords.
  Lambda bodies and lambda defaults are expressions of the enclosing scope, so they belong to
  the innermost enclosing `def` (FR-2 lambda rule; `resolve` keeps its four sort-key `IfExp`).
  A function's own decorators and defaults belong to its enclosing scope (module-level code
  belongs to no function). Class-body statements outside methods belong to no function. Each
  AST node is therefore counted in at most one function.
- **`CC`** = `1` + over owned nodes: `+1` per `If`, `For`, `AsyncFor`, `While`, `ExceptHandler`
  (including `except*`), `IfExp`, `Assert`; `+len(ifs)` per `comprehension`;
  `+(len(values) - 1)` per `BoolOp`; `+1` per non-wildcard `match_case`.
  - Each `elif` is an `If` node and adds `+1`, as in PYPOST-1616.
  - **Wildcard arm** (decided; the audit says only "non-wildcard"): `case _:` exactly, that is
    `MatchAs(pattern=None, name=None)` with no guard. A guarded `case _ if g:` and a capture
    `case x:` count `+1`.
  - Loop / `try` `else` and `finally` clauses, `With`, and `Try` add nothing.
- **`ND`** = `_nesting(fn.body, 0)`. Walking statement lists only: each `If`, `For`,
  `AsyncFor`, `While`, `Try`, `TryStar`, `With`, `AsyncWith`, `Match` sits at `depth + 1`; its
  child blocks (`body`, `orelse`, handler bodies, `finalbody`, case bodies) are walked at that
  depth. `ND` is the maximum depth seen (0 for a function without such statements).
  - **elif flatness:** when `orelse == [If]` and `orelse[0].col_offset == node.col_offset`, the
    inner `If` is walked at the outer `If`'s own depth. A real nested `if` under `else:` is
    deeper.
  - Nested `def` / `class` statements are not descended into (their `ND` is their own). Lambdas
    and comprehensions are expressions and add no depth.
- **LOC** = `end_lineno - lineno + 1` of the `def` node (decorators excluded), as in PYPOST-1616.
- The rules have **no switches** (FR-2): no CLI option or registry field changes what is counted.

### Registry: format, location, validation

**Decision D-1: a checked-in TOML data file at the repo root, `function-complexity-caps.toml`.**

```toml
# Per-function CC / ND caps checked by `make check-complexity` (PYPOST-1717).
# Policy: caps only go down; new helpers enter at cc <= 14, nd <= 3.
# See doc/dev/function_complexity_gate.md.
schema = 1

[functions."pypost/core/variable_resolver.py::LibraryVariableResolver.resolve"]
# PYPOST-1717 seed: measured at ef032ce3; audit (PYPOST-1616) 79 / 5. Target: PYPOST-1718.
cc = <measured in Step 4>
nd = <measured in Step 4>
```

(The `<measured in Step 4>` placeholders are illustrative; the file is written only in Step 4.)

- **Schema (any defect → `GateError`, exit 2, message names the file and key):**
  - Top-level keys exactly `{"schema", "functions"}`; `schema` is an `int` equal to `1`.
  - `functions` is a non-empty table (an empty registry would check nothing).
  - Each entry has exactly `{"cc", "nd"}`; values are `int` but not `bool`; `cc >= 1`,
    `nd >= 0`.
  - Each key passes `parse_key`: `<path>::<qualname>`; path is relative POSIX, ends in `.py`,
    has no `..`, no backslash, no leading `/`, and resolves under `--root`; qualname is
    dot-separated identifiers with optional `<locals>` segments that are neither first, last,
    nor adjacent.
  - Duplicate keys are rejected by `tomllib` itself (`TOMLDecodeError` → exit 2).
- **Comments** carry the audit trail: audit value, mismatch note (FR-5), the ticket that
  lowered or added a cap. `FILE_CAPS` uses the same comment-per-change practice.

Alternatives considered:

| Option | Pros | Cons | Verdict |
| --- | --- | --- | --- |
| Python dict `FUNCTION_COMPLEXITY_CAPS` in the script (Jira suggestion) | `FILE_CAPS` precedent; comments; no parser | Policy and mechanism in one file, so every child's registry change edits the gate script; exit-code tests must monkeypatch module globals; the Make-level test cannot point the copied script at a temp registry without rewriting it | Rejected |
| Caps next to `FILE_CAPS` in `scripts/audit_baseline_metrics.py` | One cap file | Mixes module LOC with function metrics; that script's `--check` and markdown snapshot test (`test_solid_audit_baseline.py`, already drifted per PYPOST-1554) would change behaviour (AC-3) | Rejected |
| JSON (like `test-lint-baseline.json`) | Precedent; stdlib | No comments, so the audit / mismatch notes need a `reason` field per entry; duplicate keys need a custom hook | Rejected |
| **TOML at repo root** | Stdlib `tomllib` (3.11+); comments; duplicate keys rejected natively; `--registry` override makes temp registries trivial; small reviewable diffs | Second data format among gates | **Chosen** |

Location: the repo root, next to `test-lint-baseline.json`, the existing home of gate data.
It is outside `pypost/`, so it is not packaged (the wheel lists `pypost.*` packages only).

### Check flow and error handling

```mermaid
flowchart TD
    A["main(argv)"] --> B{"--report given?"}
    B -- no --> C["load_registry(path)"]
    C -- GateError --> E2["stderr: check-complexity: error: msg<br/>exit 2"]
    C --> D["for key in sorted(registry)"]
    D --> F{"file exists under root?"}
    F -- no --> V1["Violation: not found"]
    F -- yes --> G["measure_file (cached per path)"]
    G -- GateError: unreadable / syntax --> E2
    G --> H{"matches for qualname"}
    H -- 0 --> V1
    H -- ">1" --> E2
    H -- 1 --> I["CC > cap? then ND > cap?"]
    I --> V2["Violation lines (CC first, then ND)"]
    V1 --> J["print all violations + summary"]
    V2 --> J
    J --> K{"any violation?"}
    K -- yes --> X1["exit 1"]
    K -- no --> X0["summary only, exit 0"]
    B -- yes --> R["run_report(root, module)"]
    R -- "empty / missing / unparseable" --> E2b["stderr: complexity-report: error: msg<br/>exit 2"]
    R --> R0["table on stdout, exit 0"]
```

- **Exit contract (script):** 0 = all entries found and within caps; 1 = at least one violation;
  2 = malformed input or usage error. Malformed input wins over violations: the run aborts at the
  first `GateError`, before printing violations, because a partial result cannot be trusted.
- **argparse usage errors** (unknown option, `--report` and `--registry` together; they are a
  mutually exclusive group) exit 2 through argparse's own `SystemExit(2)`.
- **Make level:** recipe failure → GNU make exit 2; tests assert `!= 0` only (FR-3 / FR-7).
- **Caught exceptions:** `GateError`, `OSError`, `UnicodeDecodeError`, `SyntaxError`,
  `tomllib.TOMLDecodeError` (all mapped to exit 2 with the path or key in the message). Anything
  else propagates (a bug, not an input error).

### Output formats

- **Check, stdout** (keys in sorted order, `CC` line before `ND` line for the same key):

  ```text
  pypost/x.py::A.f: CC 17 exceeds cap 14
  pypost/x.py::A.f: ND 4 exceeds cap 3
  pypost/y.py::g: not found
  check-complexity: 9 entries checked, 3 violations
  ```

  On success, only `check-complexity: 9 entries checked, 0 violations`.
- **Check / report errors, stderr:** `check-complexity: error: <message>` or
  `complexity-report: error: <message>`. Messages name the file or key, and for duplicate
  qualnames the line numbers of every match.
- **Report, stdout:** header plus one row per function in source order; the qualname column is
  left-aligned and padded to the longest qualname, numbers right-aligned:

  ```text
  qualname                         LOC  CC  ND
  LibraryVariableResolver.resolve  ...  ..  ..
  ```

- No timestamps, absolute paths, or environment-dependent text (NFR-2). Paths in output are the
  registry keys or the `MODULE` argument as given.

### CLI

```text
check_function_complexity.py [--root DIR] [--registry FILE]   # check (default mode)
check_function_complexity.py [--root DIR] --report PATH       # report one module
```

- `--root` defaults to `REPO_ROOT`; `--registry` defaults to `<root>/function-complexity-caps.toml`.
- `--report` paths are resolved against `--root` when relative. An empty value (from an unset
  `MODULE`) is a usage error (exit 2, message `MODULE is required`).
- Read-only (NFR-4): the script opens files for reading only and imports only stdlib modules, so
  no `__pycache__` for repository code is written.

### Makefile and `make check` wiring

```make
check-complexity: $(VENV_MARKER) ## Verify registered functions stay within CC / ND caps
	$(BIN)/python scripts/check_function_complexity.py

complexity-report: $(VENV_MARKER) ## Print LOC / CC / ND per function (MODULE=<path>)
	$(BIN)/python scripts/check_function_complexity.py --report "$(MODULE)"

check: lint check-complexity test verify-ai-tasks ## Convenience quality gate: ...
```

- Only `$(VENV_MARKER)` (bare venv, stdlib only): no `venv-test`, no pip install of extras
  (NFR-1, NFR-3). Same shape as `check-baseline-metrics`.
- `check-complexity` sits after `lint` and before the slow `test`, so a regression fails fast.
  This is the only change to `check` (AC-3); the `check` help string gains "complexity caps".
- Both targets are appended to `.PHONY`; the `##` strings make `make help` list them (FR-8).
- `MODULE` is passed through quoted, and the script validates it, so the usage message comes from
  one place (FR-4).

### CI step placement

In job `test` of `.github/workflows/test.yml`, directly after `Run lint` and before `Run tests`:

```yaml
      - name: Check function complexity caps
        run: make check-complexity
```

- Runs on both matrix interpreters (3.11 / 3.13), which also exercises `tomllib` and the
  `elif` `col_offset` rule on both.
- Creates only the bare `.venv`; `make test-gui-batch` later reuses the marker and installs the
  extras as before, so there is no second full install (constraint from TD-10).
- The other raw `flake8` / `pytest` calls in the job stay unchanged (out of scope, PYPOST-1635).

### Frozen calibration fixtures

- **Location:** `tests/fixtures/complexity/`, one file per target, suffix `.py.txt` (not linted
  by `lint-tests`, not collected by pytest, not type-checked):
  `variable_resolver_resolve.py.txt`, `mcp_process_supervisor_monitor_loop.py.txt`,
  `mcp_worker_process_worker_main.py.txt`, `mcp_servers_dialog_editor_init.py.txt`,
  `mcp_server_registry_reconcile_references.py.txt`, `websocket_transport_on_ssl_errors.py.txt`.
- **Content:** a provenance comment header (source path, revision `ef032ce3`, line span, audit
  values), then for methods a bare class shell line (`class LibraryVariableResolver:`) so the
  qualname matches the live key, then the `def` span copied verbatim, decorators through
  `end_lineno` (`git show ef032ce3:<path> | sed -n '<a>,<b>p'`, a read-only command). Method
  bodies keep their original 4-space indent, so no re-indentation is needed and LOC is
  identical to the original.
- **README.md** lists each file, source span, and audit `LOC / CC / ND`, and states that the
  files never change when children refactor the live functions.
- **Independence:** the calibration test calls `measure_file()` on fixture paths only. It never
  reads `pypost/` or the live registry (FR-7), so it stays green while children refactor.

### Test plan (mapped to FR / AC)

`tests/test_check_function_complexity.py` (Step 3 red; Step 4 adds exact nested values and the
live-registry schema test). `pytestmark = pytest.mark.timeout(30)`; subprocess cases use
`timeout=20` (AC-5).

| Group | Cases | Covers |
| --- | --- | --- |
| Calibration | 6 fixtures → audit `LOC / CC / ND`; 3 nested qualnames present | AC-1, FR-1, FR-7 |
| `CC` nodes | `pass` → 1/0; `if` → 2/1; `for` / `async for` / `while` → 2/1 each; `try` + 2 handlers → 3/1; `except*` → 2/1; `assert` → 2/0; `IfExp` → 2/0 | FR-2 |
| `BoolOp` | `a and b and c` → 3; `(a and b) or c` → 3 | FR-2 |
| Comprehension `if` | list / set / dict / generator with two `if` filters → 3 each | FR-2 |
| `match` | 3 arms incl. `case _:` → `CC` 3, `ND` 1; `case _ if g:` counts; `case x:` counts | FR-2, D-4 |
| `elif` | `if / elif / elif / else` → `CC` 4, `ND` 1; `else:` + nested `if` → `CC` 3, `ND` 2 | FR-2 |
| `ND` constructs | each of `If`, `For`, `AsyncFor`, `While`, `Try`, `TryStar`, `With`, `AsyncWith`, `Match` nested twice → `ND` 2 | FR-2 |
| Nested def / class | parent excludes nested body; `f.<locals>.g` measured with own `CC` / `ND`; `f.<locals>.C.m`; nested decorator / default with `IfExp` counts to parent | FR-1, FR-2, D-3 |
| Lambda | `key=lambda k: 1 if c else 0` adds 1 to enclosing; lambda in `if` adds no `ND` | FR-2 |
| Exit 0 | registry within caps; stdout is only the summary; registry bytes unchanged | FR-3, NFR-4 |
| Exit 1 | `CC` exceeded; `ND` exceeded; missing qualname; missing file; several violations all printed in order + count | FR-3, AC-1 |
| Exit 2 | malformed key; unparseable file; duplicate qualname; bad `schema`; extra field; `bool` / negative cap; empty `functions`; TOML duplicate key | FR-3 |
| Process exit | subprocess run returns 1 for a violation fixture and 0 for a pass | FR-3 |
| Report | source-order rows incl. nested; exit 2 for empty `MODULE`, nonexistent path, unparseable file | FR-4 |
| Determinism | two runs give identical stdout | NFR-2 |
| Live registry (Step 4) | `load_registry(REPO_ROOT / REGISTRY_NAME)` validates; all keys under `pypost/` | FR-6 |

`tests/test_makefile_complexity_gate.py` (Step 4). `pytestmark = pytest.mark.timeout(60)`;
`_run_make(..., timeout=20)`. Workspace fixture modelled on `lint_workspace`: copied `Makefile`
and script, temp `function-complexity-caps.toml`, a tiny `pypost/` module, fake
`.venv/bin/python` wrapper, touched marker, `PIP_NO_INDEX=1`.

| Case | Assertion | Covers |
| --- | --- | --- |
| `make check-complexity` within caps | exit 0, summary printed, no `pip install` | FR-3, NFR-3 |
| exceeded cap / missing qualname | exit `!= 0`, violation line in output | FR-3, AC-1 |
| `make complexity-report MODULE=pypost/m.py` | exit 0, row present | FR-4 |
| `make complexity-report` without `MODULE` | exit `!= 0`, `MODULE is required` | FR-4 |
| `_prerequisites("check")` | contains `check-complexity`, still `lint`, `test`, `verify-ai-tasks` | FR-8, AC-3 |
| `_prerequisites("check-complexity")` | `MARKER_REL` present; no `venv-test`, `venv-otel`, `install` | NFR-3 |
| `.PHONY` and help | both targets in `.PHONY`; `makefile_target_help_comment` non-empty | FR-8 |
| CI | `workflow_job_block(text, "test")` has `run: make check-complexity` after `Run lint` and before `Run tests` | FR-8 |
| Docs | `AGENTS.md` lists both targets and `check-complexity` in the `make check` row | FR-9 |

AC-4 is proven by running the gates in Step 5, not by a test. AC-6 is already in the roadmap.

### Documentation updates

- **`AGENTS.md` command table:** `make check` row → "runs `lint`, `check-complexity`, `test`,
  and `verify-ai-tasks`"; new rows `make check-complexity` ("Verify registered functions stay
  within their `CC` / `ND` caps") and `make complexity-report MODULE=<path>` ("Print `LOC`,
  `CC`, `ND` per function of one module"). Written in Step 4 with the targets, so the table never
  names a missing target.
- **`doc/dev/function_complexity_gate.md`** (Step 8): Overview, Quick Start, counting rules
  (incl. lambda, nested-def ownership, wildcard, elif), registry key format and schema, ratchet
  policy, how a child registers helpers (run the report, add entries `<= 14 / <= 3`, lower or
  delete the parent entry in the same change), mismatch policy, calibration set, exit codes, CI.
- **`doc/dev/README.md`:** index entry next to Static Type Checking.
- **`doc/dev/maintainability_audit.md` § Complexity Hotspots:** link to the new page.

### Seed values policy (no invented numbers)

- This document fixes **no** registry values. Step 4 measures them on live code (equal to
  `ef032ce3`, verified in Step 1) with `make complexity-report MODULE=<path>` for each of the
  six modules.
- The six targets and the three existing nested defs (`is_other_collection_var`,
  `_apply_entry`, `_send_ipc`) are seeded at exactly their measured `CC` / `ND`. Each entry's
  comment carries the audit value (targets) or "no audit value" (nested defs).
- If a target's measured value differs from the audit value, FR-5 applies unchanged: check the
  node rule against PYPOST-1616, record measured vs audit in roadmap Step 4, seed the measured
  value, assert the measured value in the calibration test with the audit value in a comment,
  and the orchestrator comments on PYPOST-1648. The rules are not re-tuned.
- Exact nested-helper values are appended to the calibration test in Step 4 from the same
  measurement. They are measured from the fixtures, which equal the live code.
- Closed-sibling helpers (FR-6): Step 4 re-reads PYPOST-1718..1724 status; any closed child's
  helpers are registered at their measured values (expected: none).
- After seeding, `make check-complexity` must exit 0 on the live tree.

### Decisions

| ID | Decision | Alternatives | Reason |
| --- | --- | --- | --- |
| D-1 | Registry = `function-complexity-caps.toml` at repo root | Python dict in script; next to `FILE_CAPS`; JSON | § Registry table |
| D-2 | One script `scripts/check_function_complexity.py` with check (default) and `--report` modes, layered internally | Two scripts; a `scripts/complexity/` package | Precedent is one script per gate with mode flags; `scripts/` has no packages; one shared measurer |
| D-3 | Ownership: a function owns its body minus nested `def` / `class` bodies; decorators, defaults, annotations, bases go to the evaluating scope; lambdas belong to the innermost `def` | Count a function's own decorators / defaults to itself; skip whole nested nodes | Literal reading of FR-2 ("bodies"), matches Python evaluation scope, counts every node at most once. The six targets have no branching in decorators or defaults, so calibration is unaffected |
| D-4 | Wildcard arm = `case _:` without guard only | Treat any irrefutable capture as wildcard | Narrowest reading of "non-wildcard"; a guard is a branch |
| D-5 | `elif` detected by equal `col_offset` | Token scan of source; treat all `else: if` as `elif` | AST-only, verified on 3.13, tested on CI 3.11 / 3.13 |
| D-6 | Exit 2 aborts before printing violations | Report violations and errors together | A partially valid run cannot prove anything |
| D-7 | Targets depend on `$(VENV_MARKER)` only | Use `$(PYTHON)` without venv; depend on `venv-test` | Same interpreter as other gates; stdlib only; no extras install |
| D-8 | CI step after `Run lint` in job `test` | New job; after `Run tests` | Fast, early signal; no second install; runs on both interpreters |
| D-9 | Fixtures as `.py.txt` verbatim spans with class shells | Whole-module copies (~5,500 lines); `.py` files | Partial copies would fail `lint-tests` (`F821`); spans keep qualnames and LOC with ~1,300 lines |
| D-10 | Red loader is a cached `_gate()` helper called in each test body; it uses `pytest.fail` while the script is missing (a fixture would report setup ERROR) | Top-level import (one collection error) | Per-test, self-explaining red results |

### Risks

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Audit used a rule that differs from D-3 / D-4 / D-5 | Calibration mismatch | FR-5 handles it without re-tuning; targets have no `match` and no branching in decorators / defaults |
| `elif` `col_offset` semantics change in a future Python | Wrong `ND` | Synthetic `elif` and `else: if` cases run on every CI interpreter |
| Script outside `make lint` / `make typecheck` | Style or typing drift unnoticed | Full type hints and flake8-clean style by convention; review checks it; candidate tech debt for PYPOST-1635 / PYPOST-1626 scope (Step 7) |
| Raised caps pass the tool | Ratchet bypass | Documented policy, TOML comments, review (cap history is out of scope) |
| Renamed helper fails as "not found" | Child change blocked | Intended; doc explains updating the key in the same change |
| CI bare venv step adds runner time | Slower job | Venv + ensurepip only (seconds); `test-gui-batch` needed the venv anyway |
| Exit 2 from make hides the script code | Confusing in CI logs | Script prints its own `error:` / violation lines; doc explains |
| Bare `.venv` exists during `Run tests` | Tests that look at the repo `.venv` behave differently | Checked: only slow-marked `make_workspace_full_deps` (`tests/makefile_test_helpers.py:502`) reads it (adds a `.pth` to the bare `site-packages`), and CI excludes slow tests; the `uv` lookup in `tests/test_lockfile_verification.py:30` is unaffected |

## Q&A

**Q: Why TOML when the Jira issue suggests a Python dict?**
A: The issue leaves the location to Step 2. A data file keeps policy out of the gate code, lets
tests and the Make-level workspace use a temp registry through `--registry`, and still allows
comments. `tomllib` is stdlib on the supported Pythons (`>=3.11`), so NFR-1 holds.

**Q: Why are fixtures `.py.txt` rather than `.py`?**
A: `make lint` runs `lint-tests` (flake8 over `tests/`); partial copies have undefined names and
would add findings. A non-`.py` suffix also keeps pytest and mypy away from them.

**Q: Do decorators or default values of a function count toward that function?**
A: No (D-3). They run in the enclosing scope and count there. None of the six targets has
branching in them, so the calibration is unaffected; the doc page states the rule.

**Q: Does the gate need the dev extras?**
A: No. Only the bare Makefile venv (`$(VENV_MARKER)`); the script imports `ast`, `argparse`,
`tomllib`, `dataclasses`, `pathlib`, `sys`, `typing`.

**Q: Where are seed values decided?**
A: In Step 4, by measurement (§ Seed values policy). This document contains none.
