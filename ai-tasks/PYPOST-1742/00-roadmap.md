# Roadmap: PYPOST-1742

## Task Metadata

- **Implementation language**: Python (stdlib-only core helper module, pytest test suite, and
  Markdown documentation in `doc/dev/logging.md`)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Artifact: `ai-tasks/PYPOST-1742/10-requirements.md`.
  - Business reason: child `EID-1` of epic `PYPOST-1663` (`TD-6` / `F-P1-007` from observability
    audit `PYPOST-1617`, P1 — High; decomposed in `PYPOST-1673`). PyPost currently lacks a shared
    cross-component execution identifier; landing one canonical Qt-free context helper and logging
    propagation contract first unblocks parallel, zero-overlap delivery of all four operational
    chains (`PYPOST-1743`, `PYPOST-1744`, `PYPOST-1745`, `PYPOST-1746`) and downstream
    failure-context enrichment (`PYPOST-1669` / `TD-12`).
  - Sources read: Jira `PYPOST-1742` (Debt, High, 2 SP, parent `PYPOST-1663`, Sprint 2134, 4 ACs,
    0 comments), `ai-tasks/PYPOST-1663/decomposition-notes.md` (`PYPOST-1742` / `EID-1`),
    `ai-tasks/PYPOST-1673/20-architecture.md` (§ 1, § 6 `EID-1`), and `doc/dev/logging.md`.
  - Baseline verified at HEAD `8db39cc3`: `pypost/core/execution_context.py` and
    `tests/test_execution_context.py` do not exist yet; `doc/dev/logging.md` (648 LOC) has no
    `Execution Identifiers` section.
  - Scope boundary & dependencies: prerequisites none; pure additive foundation — zero existing
    production runtime callers modified, zero `PySide6` imports, zero distributed tracing / OTel
    spans. Unblocks `PYPOST-1743`, `PYPOST-1744`, `PYPOST-1745`, `PYPOST-1746`, and `PYPOST-1669`.
  - Review: PASS (`00-roadmap.md` and `10-requirements.md` verified against `decomposition-notes.md`).
- [x] **STEP 2: High-Level Architecture Design**
  - Artifact: `ai-tasks/PYPOST-1742/20-architecture.md`.
  - Designed `pypost/core/execution_context.py` (stdlib-only, zero `PySide6` imports,
    `from __future__ import annotations`, explicit `__all__` of 8 public symbols,
    `ContextVar[str | None]`, whitespace/empty normalization via `_normalize_execution_id`,
    `optional_execution_context(None)` strict no-op leaving context unchanged, `execution_id_or_dash`
    / `execution_id_suffix` straight-line helpers, every function `CC <= 3, ND <= 2`).
  - Specified Step 3 failing-repro test plan for `tests/test_execution_context.py` (10 test cases,
    `@pytest.mark.timeout(15)`, including `asyncio.gather` isolation,
    `starlette.concurrency.run_in_threadpool` propagation, and clean-subprocess Qt-free import check).
  - Outlined the `## Execution Identifiers` section for `doc/dev/logging.md` (Step 8), covering the
    canonical `execution_id` field, 16-hex format, unbound fallback/suffix rules, all 4 operation
    starts, 5 cross-boundary propagation rules, `TD-12` reuse, and tracing non-goals.
  - Review: PASS (8-symbol API, `optional_execution_context` no-op, `CC <= 3 / ND <= 1` verified).
- [x] **STEP 3: Failing Repro Test**
  - Artifact: `ai-tasks/PYPOST-1742/25-failing-repro.md`.
  - Red test: `tests/test_execution_context.py` (10 test cases, module-level
    `pytestmark = pytest.mark.timeout(15)`, bounded waits, `asyncio.gather` isolation,
    `starlette.concurrency.run_in_threadpool` propagation, `optional_execution_context` no-op,
    and clean-subprocess Qt-free check).
  - Red failure confirmed via `make test PYTEST_ARGS="tests/test_execution_context.py"`:
    `ModuleNotFoundError: No module named 'pypost.core.execution_context'`.
  - Verified `make lint` and `make verify-ai-tasks` pass with zero production (`pypost/`) or
    `doc/` edits.
  - Review: PASS (red `ModuleNotFoundError`, 10 tests, `timeout(15)`, zero production edits).
- [x] **STEP 4: Development**
  - [x] Implemented `pypost/core/execution_context.py` (102 LOC, stdlib-only, zero `PySide6`
    imports, `from __future__ import annotations`, 8-symbol `__all__`, `_normalize_execution_id`,
    `_resolve_execution_id`, `optional_execution_context(None)` strict no-op, all 9 functions
    measured `CC <= 3, ND <= 1`).
  - [x] Verified `tests/test_execution_context.py` green (`1/1` file passed, 0 failures) and all
    gates clean (`make complexity-report`, `make lint`, `make check-complexity`, `make typecheck`,
    `make check-baseline-metrics`, `make verify-ai-tasks`).
  - Artifact: `ai-tasks/PYPOST-1742/30-development.md`, `pypost/core/execution_context.py`.
  - Review: PASS (8-symbol API, `optional_execution_context` no-op, `CC <= 3 / ND <= 1`, all
    gates verified).
- [x] **STEP 5: Code Cleanup**
  - Audited `pypost/core/execution_context.py`, `tests/test_execution_context.py`, and
    `ai-tasks/PYPOST-1742/*.md` for PEP 8 formatting, `<= 100`-char line length, docstrings,
    unused imports/variables, dead code, type hints, complexity, and timeout markers.
  - Polished `execution_id_suffix` docstring in `pypost/core/execution_context.py` to reflect
    explicit-or-active identifier precedence consistently with `execution_id_or_dash` (no behavior
    change; zero edits to `doc/dev/logging.md` or existing runtime callers).
  - Verified all gates via `make`: `make lint`, `make check-complexity`,
    `make complexity-report MODULE=pypost/core/execution_context.py` (all 9 functions `CC <= 3,
    ND <= 1`), `make typecheck`, `make verify-ai-tasks`, and
    `make test PYTEST_ARGS="tests/test_execution_context.py"` (`1/1` passed in `1.03s`).
  - Artifact: `ai-tasks/PYPOST-1742/40-code-cleanup.md`.
  - Review: PASS (formatting, docstrings, complexity, and all `make` gates verified).
- [x] **STEP 6: Observability**
  - Documented in `ai-tasks/PYPOST-1742/50-observability.md` why `pypost/core/execution_context.py`
    emits zero direct log records and zero Prometheus metrics (pure-stdlib, Qt-free low-level
    correlation primitive invoked inside log call sites and context boundaries, avoiding recursive
    logging, hot-path noise/overhead, and third-party dependencies).
  - Documented `execution_id=<16-hex>` correlation enablement across `PYPOST-1743`–`PYPOST-1746`
    and `PYPOST-1669` (`TD-12`), sensitive-data safety (opaque 64-bit random hex, zero PII/secrets,
    whitespace normalization, `try...finally` reset hygiene), and zero impact on
    `tests/expected_log_allowlist.yaml` (`baseline_error_count: 255` untouched).
  - Preserved scope boundaries: zero edits to `pypost/core/execution_context.py`, `tests/`, or
    `doc/dev/logging.md`.
  - Artifact: `ai-tasks/PYPOST-1742/50-observability.md`.
  - Review: PASS (zero direct logs/metrics rationale, correlation enablement, allowlist verified).
- [x] **STEP 7: Technical Debt Analysis**
  - Audited `pypost/core/execution_context.py` (102 LOC, 9 functions `CC <= 3, ND <= 1`, stdlib-only
    / Qt-free), `tests/test_execution_context.py` (354 LOC, 10 tests,
    `pytestmark = pytest.mark.timeout(15)`, bounded waits), and `ai-tasks/PYPOST-1742/*.md`.
  - Assessed `AC-1`..`AC-5` (`AC-1`, `AC-2`, `AC-4` met; `AC-3` `doc/dev/logging.md`
    `## Execution Identifiers` and final full `make check` for `AC-5` scheduled for Step 8 before
    close) and classified every finding (`0 BLOCKERs`, `5 NON-BLOCKERs`).
  - Confirmed `0` new Jira follow-up issues needed (runtime wiring already tracked in
    `PYPOST-1743`–`PYPOST-1746` and `PYPOST-1669`); zero edits to `pypost/`, `tests/`, `doc/`, or
    Jira.
  - Artifact: `ai-tasks/PYPOST-1742/60-tech-debt.md`.
  - Review: PASS (`0 BLOCKER`, `5 NON-BLOCKER`, `AC-1`..`AC-5`, timeout markers verified).
- [x] **STEP 8: Dev Docs**
  - Updated `doc/dev/logging.md` by inserting `## Execution Identifiers` between `## Log Format`
    and `## Domain Event Catalog` per `ai-tasks/PYPOST-1742/20-architecture.md` and
    `ai-tasks/PYPOST-1742/10-requirements.md` (`AC-3`, `FR-8`, `NFR-6`):
    - Canonical field `execution_id` (`EXECUTION_ID_FIELD = "execution_id"`), opaque 16-char
      lowercase hex (`^[0-9a-f]{16}$`), non-secret rule, whitespace normalization, and `M-10`
      alignment.
    - Unbound fallback and optional suffix rules (`execution_id_or_dash()` → `"-"`;
      `execution_id_suffix()` → `" execution_id=<eid>"` or `""`) with `%`-formatting examples.
    - Complete 8-symbol `__all__` API table for stdlib-only, Qt-free
      `pypost/core/execution_context.py`, including `optional_execution_context(None)` strict
      no-op semantics.
    - All 4 operation starts (GUI HTTP send `PYPOST-1743`, MCP worker start `PYPOST-1744`,
      Library / Git operation `PYPOST-1745`, MCP tool call `PYPOST-1746`), noting per-chain
      runtime instrumentation lands in `PYPOST-1743`–`PYPOST-1746`.
    - All 5 cross-boundary propagation rules (`ContextVar` sync/async, AnyIO
      `run_in_threadpool`, Qt `QThread`/signal callbacks, `threading.Thread`, and
      `multiprocessing.Pipe` `MSG_V = 1` optional `"execution_id"`).
    - Downstream reuse by `PYPOST-1669` (`TD-12`) and explicit non-goal (no distributed tracing /
      OpenTelemetry spans).
  - Preserved all existing `## Domain Event Catalog` rows unchanged; zero edits to `pypost/` or
    `tests/`.
  - Verified via `make lint` (test lint, flake8, markdown lint, relative links OK) and
    `make verify-ai-tasks` (OK).
  - Review: FAIL (`eid=None` → `execution_id=None` at `doc/dev/logging.md:95-96`) → fixed → PASS.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1742/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1742/20-architecture.md`

### STEP 3: Failing Repro

- `tests/test_execution_context.py`
- `ai-tasks/PYPOST-1742/25-failing-repro.md`

### STEP 4: Development

- `pypost/core/execution_context.py`
- `tests/test_execution_context.py`
- `ai-tasks/PYPOST-1742/30-development.md`

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1742/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1742/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1742/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/logging.md` (`## Execution Identifiers`)

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
