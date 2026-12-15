# PYPOST-1742: Add `execution_id` context helper and document propagation contract

## Research

### Inputs and Codebase Verification

- **Approved requirements**: `ai-tasks/PYPOST-1742/10-requirements.md` (`AC-1`..`AC-5`,
  `FR-1`..`FR-8`, `NFR-1`..`NFR-6`, user scenarios 1–6).
- **Parent architecture and decomposition**:
  - `ai-tasks/PYPOST-1673/20-architecture.md` (§ 1 Execution Identifier & Context Propagation
    Contract, § 3 complexity preservation, § 4 IPC envelope compatibility, § 6 `EID-1` scope).
  - `ai-tasks/PYPOST-1663/decomposition-notes.md` (`PYPOST-1742` / `EID-1` specification,
    downstream consumers `PYPOST-1743`–`PYPOST-1746` and `PYPOST-1669` / `TD-12`).
- **Live repository baseline inspected read-only**:
  - `pypost/__init__.py` is empty and `pypost/core/__init__.py` contains only
    `from __future__ import annotations`. Importing a stdlib-only module at
    `pypost/core/execution_context.py` therefore pulls zero third-party or `PySide6` modules into
    `sys.modules`.
  - `pypost/core/lifecycle.py` (141 LOC) establishes the core module style: module docstring,
    `from __future__ import annotations`, full PEP 484 type annotations (`str | None`), and
    `uuid4().hex` identifier generation.
  - `pypost/core/mcp_server_impl.py:13` already imports
    `from starlette.concurrency import run_in_threadpool` (transitive dependency of `mcp>=1.27,<2`),
    so no new runtime or dev dependency is required to test threadpool propagation.
  - `tests/test_conftest_lazy_qt_import.py` demonstrates the repository's established pattern for
    verifying Qt-free importability in an isolated child Python interpreter via
    `subprocess.run([sys.executable, "-c", ...], timeout=10, check=False)` asserting
    `"PySide6" not in sys.modules`.
  - `doc/dev/logging.md` (648 LOC) currently has top-level sections `## Overview`, `## Log Format`
    (`### Preferred message shape`, `### Exceptions`), `## Domain Event Catalog`,
    `## Legacy Migration`, `## Sensitive Data`, `## Maintaining the Catalog`, and
    `## Related Documentation`, with no `## Execution Identifiers` section.
  - **Quality gates inspected**:
    - `.flake8`: `max-line-length = 100`, `extend-select = T201` (no `print()` in `pypost/`).
    - `pyproject.toml`: `requires-python = ">=3.11"`; `[tool.mypy]` checks `pypost/core`,
      `pypost/models`, `pypost/ui` with `python_version = "3.11"`, `warn_return_any = true`,
      `check_untyped_defs = true`, `no_implicit_optional = true`.
    - `scripts/check_function_complexity.py`: AST-based McCabe `CC` (base 1; `+1` per `If`,
      `For`, `AsyncFor`, `While`, `ExceptHandler`, `IfExp`, `Assert`, `comprehension.ifs`,
      `BoolOp` operand beyond first, non-wildcard `match_case`) and nesting depth `ND` (`+1` per
      `If`, `For`, `AsyncFor`, `While`, `Try`, `TryStar`, `With`, `AsyncWith`, `Match`; `elif` is
      flat).
    - `scripts/audit_baseline_metrics.py`: `FILE_CAPS` does not cap `execution_context.py`, and
      `PYPOST-1742` modifies zero capped files.

### Python 3.11+ `contextvars` and Starlette/AnyIO Propagation Research

Web research on Python 3.11+ `contextvars.ContextVar` and Starlette `run_in_threadpool` / AnyIO
threadpool execution confirmed three runtime semantics that directly govern this design:

1. **Explicit `Token` capture and `try...finally` reset on Python 3.11–3.13**:
   `ContextVar.set(value)` returns a `Token`, and `ContextVar.reset(token)` restores the exact
   prior state (including reverting to the default `None`). Because native `with var.set(value):`
   context manager support does not exist in Python 3.11 (PyPost's minimum supported version),
   context-manager wrappers must explicitly pair `.set()` with `.reset(token)` inside `try...finally`
   to guarantee zero context bleeding across recycled ASGI/worker tasks on exception paths
   ([Python `contextvars` documentation][py-contextvars]).
2. **One-way snapshot across `starlette.concurrency.run_in_threadpool`**:
   `run_in_threadpool` delegates to `anyio.to_thread.run_sync`, which snapshots the caller's
   `contextvars.Context` via `contextvars.copy_context()` and runs the synchronous target inside
   `ctx.run(...)` ([AnyIO threads documentation][anyio-threads]). Concurrent `asyncio.gather` tasks
   therefore stay strictly isolated from one another while their offloaded sync work reads the
   caller's active `execution_id` automatically. Mutations inside the worker thread stay local to
   the copied context and do not leak back to the parent async task.
3. **No implicit inheritance across OS threads or spawned processes**:
   Neither `PySide6.QtCore.QThread.start()` nor `threading.Thread.start()` copies `contextvars`,
   and `multiprocessing` `"spawn"` subprocesses share no memory. Those boundaries require explicit
   `execution_id` handoff (constructor/thread argument, Qt signal closure capture, or IPC envelope
   field) paired with `execution_context(...)` or `optional_execution_context(...)` at target entry.

[py-contextvars]: https://docs.python.org/3/library/contextvars.html
[anyio-threads]: https://anyio.readthedocs.io/en/stable/threads.html

## Implementation Plan

### Step-by-Step Delivery Plan (`PYPOST-1742`)

1. **Step 2 (this step — Architecture)**: finalize the public API, internal helpers, normalization
   edge cases, complexity budget, Step 3 failing-repro test design, and Step 8 `doc/dev/logging.md`
   outline in `ai-tasks/PYPOST-1742/20-architecture.md`. Verify with `make lint` and
   `make verify-ai-tasks`.
2. **Step 3 (Failing Repro)**: write the complete automated test suite in
   `tests/test_execution_context.py` without touching production code under `pypost/` or
   `doc/dev/logging.md`. Confirm the suite fails red with `ModuleNotFoundError` for
   `pypost.core.execution_context`.
3. **Step 4 (Development)**: create `pypost/core/execution_context.py` implementing the exact
   design below until `tests/test_execution_context.py` passes green. Run `make check`,
   `make typecheck`, `make check-baseline-metrics`, and
   `make complexity-report MODULE=pypost/core/execution_context.py` to confirm every function stays
   within `CC <= 3, ND <= 2` and all baselines stay unchanged.
4. **Step 5 (Code Cleanup)**: verify formatting, imports, type annotations, docstrings, and
   `make lint` / `make typecheck` / `make check`; record in `ai-tasks/PYPOST-1742/40-code-cleanup.md`.
5. **Step 6 (Observability)**: document in `ai-tasks/PYPOST-1742/50-observability.md` that
   `execution_context.py` is a low-level correlation primitive deliberately emitting zero logs or
   metrics of its own (avoiding recursive logging hazards and keeping child worker overhead near
   zero) while supplying the canonical `execution_id` field for all operational chains.
6. **Step 7 (Technical Debt)**: inspect the implementation and record residual notes (none
   expected beyond downstream chain wiring already tracked in `PYPOST-1743`–`PYPOST-1746` and
   `PYPOST-1669`) in `ai-tasks/PYPOST-1742/60-tech-debt.md`.
7. **Step 8 (Dev Docs)**: add the `## Execution Identifiers` section to `doc/dev/logging.md` per
   the outline in § Architecture below, preserving all existing domain event catalog rows
   unchanged; run `make check`, `make typecheck`, and `make check-baseline-metrics`.

### Mandatory — Failing Repro (next Step 3)

- **Location**: `tests/test_execution_context.py` (new test module; `pytestmark = pytest.mark.timeout(15)`
  at module scope per `do-testing` and `AC-2`).
- **How failure is forced without external dependencies**: the test module imports
  `pypost.core.execution_context` directly (and inside an isolated child Python subprocess for the
  Qt-free check). Because `pypost/core/execution_context.py` does not exist prior to Step 4,
  collection/execution fails deterministically with
  `ModuleNotFoundError: No module named 'pypost.core.execution_context'`, using zero network calls,
  zero Qt widgets, and zero external services.
- **Sequencing**: Step 2 architecture approval → Step 3 red test creation & independent review →
  Step 4 production module creation until green → Steps 5–8 cleanup, observability, debt, and
  `doc/dev/logging.md` update.
- **What `tests/test_execution_context.py` asserts (10 focused test cases)**:
  1. `test_public_exports_and_canonical_field`: verifies `EXECUTION_ID_FIELD == "execution_id"` and
     `__all__` exposes the exact 8 public symbols.
  2. `test_new_execution_id_format_and_uniqueness`: generates a bounded batch (200 calls), asserts
     every token matches `^[0-9a-f]{16}$`, and asserts all 200 tokens are unique.
  3. `test_get_execution_id_defaults_to_none`: confirms unbound context returns `None`.
  4. `test_execution_context_binds_mints_nests_and_resets`: verifies explicit binding, `None` /
     omitted auto-minting, whitespace trimming (`"  abc123  "` → `"abc123"`), empty/whitespace
     fallback to fresh 16-hex mint (`""`, `"   "`), nested override, and restoration to the prior
     value (`"outer"` then `None`) on normal exit.
  5. `test_execution_context_resets_on_exception`: verifies both top-level (`None`) and nested
     (`"outer"`) restoration when an exception propagates out of the `with` block.
  6. `test_ensure_execution_context_reuses_mints_overrides_and_resets`: verifies fresh mint when
     unbound, reuse of an already-active outer ID when called with no argument / `None` / blank,
     explicit override of an active outer ID, and exact prior-state restoration on both normal exit
     and exception.
  7. `test_optional_execution_context_binds_or_noop`: verifies binding + reset (normal exit and
     exception) for non-empty IDs (both unbound and nested), and strict no-op behavior for `None`,
     `""`, and `"   "` — yielding `None` while leaving an unset context as `None` (never minting a
     random ID) and leaving an already-active outer ID intact, including when an exception is
     raised inside the block.
  8. `test_execution_id_or_dash_and_suffix_resolution`: verifies the full precedence matrix
     (explicit non-blank arg > active context > fallback `"-"` / `""`), including whitespace
     trimming (`"  trimmed  "`) and blank/whitespace fallback (`""`, `"   "`).
  9. `test_async_gather_isolation_and_run_in_threadpool_propagation`: runs 8 concurrent coroutines
     via `asyncio.run(...)` and `asyncio.gather(...)`; each task enters `execution_context()`,
     yields (`await asyncio.sleep(0)`), runs a synchronous worker through
     `starlette.concurrency.run_in_threadpool` that reads `get_execution_id()` /
     `execution_id_or_dash()` and performs a thread-local nested override, then verifies the
     offloaded call saw the task's exact ID, the thread-local override did not leak back to the
     parent task, all 8 tasks observed distinct IDs with zero cross-talk, and context resets to
     `None` afterward.
  10. `test_import_does_not_load_pyside6`: spawns a bounded clean Python subprocess
      (`subprocess.run([sys.executable, "-c", ...], timeout=10, check=False)` matching
      `tests/test_conftest_lazy_qt_import.py`) that imports `pypost.core.execution_context`, calls
      `new_execution_id()` and `execution_context()`, and asserts `"PySide6" not in sys.modules`
      and no loaded module begins with `"PySide6."`.

## Architecture

### System Module Diagram

```mermaid
flowchart TB
    subgraph Foundation["PYPOST-1742 Scope (Pure Additive)"]
        EC["pypost/core/execution_context.py\n(stdlib-only, Qt-free ContextVar helper)"]
        TEST["tests/test_execution_context.py\n(unit, async/threadpool, Qt-free tests)"]
        DOC["doc/dev/logging.md\n(Execution Identifiers contract section)"]
    end

    subgraph Stdlib["Python 3.11+ Standard Library"]
        CV["contextvars.ContextVar"]
        CL["contextlib.contextmanager"]
        UU["uuid.uuid4"]
    end

    subgraph Downstream["Downstream Consumers (Unmodified in PYPOST-1742)"]
        E2["PYPOST-1743: GUI HTTP chain\nTabsPresenter / RequestWorker / RequestService / HTTPClient"]
        E3["PYPOST-1744: MCP IPC & Worker\nmcp_worker_ipc / McpProcessSupervisor / mcp_worker_process"]
        E5["PYPOST-1745: Git Library\nLibraryManagerService / GitLibraryService"]
        E4["PYPOST-1746: MCP Tool Call\nMCPServerImpl / McpActivityLog / mcp_observability"]
        T12["PYPOST-1669 (TD-12)\nHTTP & Git failure/timeout/cancel enrichment"]
    end

    EC --> CV
    EC --> CL
    EC --> UU
    TEST --> EC
    DOC -.documents.-> EC

    E2 -.will import.-> EC
    E3 -.will import.-> EC
    E5 -.will import.-> EC
    E4 -.will import.-> EC
    T12 -.will reuse.-> EC
```

### Modules and Responsibilities

| Module / Artifact | Owner Step | Responsibility | Dependencies |
| --- | --- | --- | --- |
| `pypost/core/execution_context.py` | Step 4 | Canonical `execution_id` field constant, opaque 16-hex ID minting, process-local `ContextVar[str \| None]` storage, scoped binding context managers (`execution_context`, `ensure_execution_context`, `optional_execution_context`), and log-formatting lookups (`get_execution_id`, `execution_id_or_dash`, `execution_id_suffix`). | Python stdlib only (`collections.abc`, `contextlib`, `contextvars`, `typing`, `uuid`). **Zero `PySide6` or third-party imports.** |
| `tests/test_execution_context.py` | Step 3 (red) / Step 4 (green) | Automated verification of public exports, ID format/uniqueness, scoping/reset/exception safety, normalization edge cases, concurrent `asyncio.gather` isolation, `run_in_threadpool` propagation, and clean-subprocess Qt-free importability. | `pytest`, `asyncio`, `re`, `subprocess`, `sys`, `starlette.concurrency.run_in_threadpool`, `pypost.core.execution_context`. |
| `doc/dev/logging.md` (`## Execution Identifiers`) | Step 8 | Authoritative developer and operator contract defining `execution_id`, 16-hex format, fallback/suffix formatting, the 4 operation starts, cross-boundary propagation rules, `TD-12` reuse, and tracing non-goals. | Markdown documentation only; references `pypost/core/execution_context.py` and existing `doc/dev/` files. |

### Context Propagation Interaction Scheme

```mermaid
sequenceDiagram
    participant Caller as Operation Start / Caller
    participant EC as execution_context.py
    participant CV as _current_execution_id (ContextVar)
    participant Callee as Sync / Threadpool / Optional Callee

    Note over Caller,Callee: 1. Scoped bind & reuse (same thread or AnyIO run_in_threadpool)
    Caller->>EC: with execution_context() as eid
    EC->>CV: token = set(eid)
    Caller->>Callee: sync call or await run_in_threadpool(fn)
    Callee->>EC: with ensure_execution_context()
    EC->>CV: get() -> eid (reused)
    Callee->>EC: execution_id_or_dash() -> eid
    Callee-->>Caller: returns (or raises)
    EC->>CV: finally: reset(token) -> None

    Note over Caller,Callee: 2. Optional bind (IPC / legacy path with eid=None)
    Caller->>EC: with optional_execution_context(None)
    EC-->>Caller: yields None (no set(), no mint)
    Callee->>EC: get_execution_id() -> None
    Callee->>EC: execution_id_or_dash() -> "-"
    Callee->>EC: execution_id_suffix() -> ""
```

### Selected Architectural Patterns and Justification

1. **Ambient Context via `contextvars.ContextVar` (with explicit boundary handoff)**:
   - *Why*: preserves 100% backward compatibility on `@runtime_checkable` protocols
     (`ExecuteRequestProtocol.execute`, `HTTPClientProtocol.send_request`) while providing native
     per-task isolation under `asyncio` and automatic snapshot propagation into
     `starlette.concurrency.run_in_threadpool`.
   - *Alternative rejected*: threading `execution_id` as a mandatory parameter through every
     service signature (breaks protocol mocks/doubles across existing test suites) or using
     `threading.local` (leaks across concurrent `asyncio` coroutines sharing one event-loop thread).
2. **Scoped RAII Context Managers (`@contextlib.contextmanager` + `Token` reset in `finally`)**:
   - *Why*: guarantees deterministic cleanup on both normal exit and exception propagation across
     reused worker threads and ASGI tasks (`NFR-4`). Three distinct managers encode the exact three
     caller intents without boolean flag parameters:
     - `execution_context`: always starts a fresh or explicit scope (operation starts, worker thread
       entries).
     - `ensure_execution_context`: joins an outer operation when present or starts one when called
       directly (layered facades/services like `LibraryManagerService` → `GitLibraryService`).
     - `optional_execution_context`: binds only when an ID was supplied, leaving unset contexts
       strictly unset when `None` (legacy IPC envelopes and worker characterization paths).
3. **Straight-Line Formatting Helpers (`execution_id_or_dash`, `execution_id_suffix`)**:
   - *Why*: callers under strict `function-complexity-caps.toml` limits (`mcp_worker_process.py`,
     `mcp_process_supervisor.py`) must add zero `if` / `or` / `IfExp` branches. Encapsulating
     fallback resolution and `" execution_id=<id>"` formatting inside pure helpers lets capped
     callers log with `+0 CC` and `+0 ND`.
4. **Defensive Whitespace Normalization (`_normalize_execution_id`)**:
   - *Why*: strips leading/trailing whitespace and collapses empty/whitespace-only strings (`""`,
     `"   "`) to `None`. Prevents malformed `execution_id=` log tokens while still accepting
     arbitrary non-empty opaque test IDs (for example `"eid-123"`) without raising in logging paths.

### Public API Specification (`pypost/core/execution_context.py`)

#### Module Header, Constants, and `__all__`

```python
"""Qt-free execution identifier context and log-formatting helpers."""

from __future__ import annotations

from collections.abc import Iterator
import contextlib
from contextvars import ContextVar
from typing import Final
import uuid

EXECUTION_ID_FIELD: Final[str] = "execution_id"

_EXECUTION_ID_HEX_LENGTH: Final[int] = 16
_UNBOUND_PLACEHOLDER: Final[str] = "-"

_current_execution_id: ContextVar[str | None] = ContextVar(
    "pypost_execution_id",
    default=None,
)

__all__ = (
    "EXECUTION_ID_FIELD",
    "ensure_execution_context",
    "execution_context",
    "execution_id_or_dash",
    "execution_id_suffix",
    "get_execution_id",
    "new_execution_id",
    "optional_execution_context",
)
```

#### Function Signatures, Semantics, and Edge Cases

| Symbol | Exact Signature | Behavior & Edge Cases |
| --- | --- | --- |
| `_normalize_execution_id` (private) | `(execution_id: str \| None) -> str \| None` | Returns `None` if `execution_id is None`; otherwise strips leading/trailing whitespace and returns `stripped or None`. Never rejects custom non-empty strings. |
| `_resolve_execution_id` (private) | `(execution_id: str \| None) -> str \| None` | Returns `_normalize_execution_id(execution_id) or _current_execution_id.get()`. Precedence: explicit non-blank argument > active `ContextVar` > `None`. |
| `new_execution_id` | `() -> str` | Returns `uuid.uuid4().hex[:_EXECUTION_ID_HEX_LENGTH]` (16 lowercase hex chars, `^[0-9a-f]{16}$`, 64-bit random opaque token). |
| `get_execution_id` | `() -> str \| None` | Returns `_current_execution_id.get()` (`None` when unbound). |
| `execution_id_or_dash` | `(execution_id: str \| None = None) -> str` | Returns `_resolve_execution_id(execution_id) or _UNBOUND_PLACEHOLDER` (`"-"` when neither explicit non-blank argument nor active context exists). |
| `execution_id_suffix` | `(execution_id: str \| None = None) -> str` | Resolves via `_resolve_execution_id(execution_id)`; returns `""` when `None`, else `f" {EXECUTION_ID_FIELD}={eid}"`. |
| `execution_context` | `(execution_id: str \| None = None) -> Iterator[str]` | Binds `_normalize_execution_id(execution_id) or new_execution_id()` via `_current_execution_id.set(eid)`, yields `eid`, and always calls `_current_execution_id.reset(token)` in `finally`. Always mints when passed `None`, `""`, or whitespace. |
| `ensure_execution_context` | `(execution_id: str \| None = None) -> Iterator[str]` | Binds `_resolve_execution_id(execution_id) or new_execution_id()` via `_current_execution_id.set(eid)`, yields `eid`, and always calls `_current_execution_id.reset(token)` in `finally`. Reuses active context when `execution_id` is omitted/`None`/blank; overrides when explicit non-blank `execution_id` is supplied; mints when unbound. |
| `optional_execution_context` | `(execution_id: str \| None) -> Iterator[str \| None]` | Normalizes `execution_id`. When `None` (including `""` / whitespace), yields `None` immediately and returns without calling `.set()` or minting any ID (an unset context stays `None`; an active outer context stays untouched). When non-`None`, binds normalized ID, yields it, and resets token in `finally`. Parameter has no default so callers explicitly pass the optional ID rather than confusing it with `execution_context()`. |

#### Complexity & Constraints Budget

Every function in `pypost/core/execution_context.py` stays strictly within `CC <= 3, ND <= 2`
(measured against `scripts/check_function_complexity.py` AST rules) and the module stays ~80–95
LOC with zero `PySide6` imports and zero `mypy` issues:

| Function | Expected `CC` | Expected `ND` | Within `CC <= 3, ND <= 2` |
| --- | ---: | ---: | --- |
| `_normalize_execution_id` | 3 | 1 | Yes |
| `_resolve_execution_id` | 2 | 0 | Yes |
| `new_execution_id` | 1 | 0 | Yes |
| `get_execution_id` | 1 | 0 | Yes |
| `execution_id_or_dash` | 2 | 0 | Yes |
| `execution_id_suffix` | 2 | 1 | Yes |
| `execution_context` | 2 | 1 | Yes |
| `ensure_execution_context` | 2 | 1 | Yes |
| `optional_execution_context` | 2 | 1 | Yes |

### `doc/dev/logging.md` — `Execution Identifiers` Section Outline (Step 8)

Insert `## Execution Identifiers` immediately after `## Log Format` (between `### Exceptions` and
`## Domain Event Catalog`) so the cross-cutting correlation contract precedes every domain catalog
table. Existing domain event catalog rows remain untouched in `PYPOST-1742` (`AC-4`).

Planned structure for `## Execution Identifiers`:

1. **Purpose and Canonical Field**:
   - Names `execution_id` (`EXECUTION_ID_FIELD = "execution_id"` in
     `pypost/core/execution_context.py`) as the single cross-component correlation field in
     `execution_id=<value>` `key=value` format.
   - States the opaque 16-character lowercase hex format (`^[0-9a-f]{16}$`, generated via
     `uuid.uuid4().hex[:16]`), non-secret privacy rule (no user data, URLs, or credentials; safe at
     all log levels), and alignment with the audit `M-10` identifier pattern.
2. **Unbound Fallback and Optional Suffix Formatting**:
   - Standard log sites emit `execution_id=%s` using `execution_id_or_dash()`, producing
     `execution_id=-` when called outside an operation start (for example in isolated unit tests).
   - Optional/characterization-sensitive sites append `%s` using `execution_id_suffix()`, emitting
     `" execution_id=<id>"` when active and `""` when unbound.
   - Documents blank/whitespace normalization to unbound (`None`).
3. **Helper Module (`pypost/core/execution_context.py`)**:
   - Concise API table covering all 8 exported symbols (`EXECUTION_ID_FIELD`, `new_execution_id`,
     `get_execution_id`, `execution_id_or_dash`, `execution_id_suffix`, `execution_context`,
     `ensure_execution_context`, `optional_execution_context`), emphasizing stdlib-only / Qt-free
     importability for headless worker processes.
4. **Operation Starts (Where `execution_id` Is Minted)**:
   - Table listing all four operation starts:
     - **GUI HTTP send** (`pypost/ui/presenters/tabs_presenter.py`)
     - **MCP tool call** (`pypost/core/mcp_server_impl.py`)
     - **Library / Git operation** (`pypost/core/library_manager_service.py` /
       `pypost/core/git_service.py`)
     - **MCP worker start** (`pypost/core/mcp_process_supervisor.py`)
5. **Cross-Boundary Propagation Rules**:
   - Table specifying exact handoff mechanics across all five boundaries:
     - Same-thread synchronous calls (`ContextVar` + `ensure_execution_context()`).
     - Async coroutine → threadpool (`starlette.concurrency.run_in_threadpool` / AnyIO automatic
       one-way `copy_context()` snapshot; concurrent `asyncio` task isolation).
     - Qt `QThread` and `threading.Thread` (explicit handoff via constructor/thread arg +
       `execution_context(eid)` at thread entry).
     - Qt signal callbacks (explicit closure capture or owning tab/worker attribute).
     - Multiprocessing `spawn` & IPC pipes (optional additive `"execution_id"` on `MSG_V = 1`
       envelopes and `McpActivityEntry` + `optional_execution_context(eid)` at receiver dispatch).
6. **Downstream Reuse and Non-Goals**:
   - Notes that failure/timeout/cancel log enrichment (`PYPOST-1669` / `TD-12`) reuses
     `pypost/core/execution_context.py` verbatim on HTTP and Git chains.
   - Explicitly states that distributed tracing (OpenTelemetry traces/spans, `traceparent`,
     external tracing exporters) is out of scope.

## Q&A

- **Q: Why does `_normalize_execution_id` strip whitespace and collapse empty strings to `None`,
  instead of validating `^[0-9a-f]{16}$`?**
  **A:** Production entry points mint tokens via `new_execution_id()` (which always produces
  16 lowercase hex chars), while stripping whitespace and treating `""` / `"   "` as `None`
  prevents malformed `execution_id=` pairs in plain-text `key=value` logs. Rejecting non-hex
  strings would unnecessarily break readable test identifiers in downstream suites and risk raising
  inside diagnostic logging paths.
- **Q: Why does `optional_execution_context(execution_id: str | None)` omit a default value while
  `execution_context` and `ensure_execution_context` default to `None`?**
  **A:** `execution_context()` and `ensure_execution_context()` have meaningful zero-argument
  semantics (mint or reuse). Calling `optional_execution_context()` with no argument would always
  be a silent no-op and likely a bug; requiring an explicit argument (including explicit `None`)
  makes caller intent unmistakable and matches `ai-tasks/PYPOST-1673/20-architecture.md` § 1.
- **Q: Why does `ensure_execution_context` still call `.set(eid)` and `.reset(token)` even when
  reusing an active outer ID?**
  **A:** Doing a uniform `set` / `try...finally: reset` keeps `ensure_execution_context` at
  `CC = 2, ND = 1` (zero extra `if` branch), has negligible cost (nanoseconds in CPython), and
  defensively restores the outer value even if nested code mutates `_current_execution_id` directly.
- **Q: Should `pypost/core/execution_context.py` be registered in `function-complexity-caps.toml`
  or `FILE_CAPS`?**
  **A:** No. `AC-5` requires zero increases to `FILE_CAPS` or `function-complexity-caps.toml`
  (the complexity registry governs refactored high-complexity targets and their extracted helpers).
  We still run `make complexity-report MODULE=pypost/core/execution_context.py` in Step 4 to prove
  every function stays within `CC <= 3, ND <= 2`.
- **Q: Why is the `doc/dev/logging.md` update scheduled for Step 8 rather than Step 4?**
  **A:** Per `td-roadmap`, Step 3–4 own the red/green behavioral code and tests
  (`tests/test_execution_context.py` and `pypost/core/execution_context.py`), while Step 8
  (`td-70-dev-docs`) owns `doc/dev/` updates. Delivering the `Execution Identifiers` section in Step
  8 using the reviewed outline above keeps each Top-Down step strictly scoped to its designated
  artifacts.
