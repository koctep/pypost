# PYPOST-1742: Step 3 — Failing Repro

Base commit: `8db39cc3`. Zero production code (`pypost/`) or documentation (`doc/`) files were
created or edited in this step.

## Scope and Test Suite

Created `tests/test_execution_context.py` implementing all 10 test cases specified in
`ai-tasks/PYPOST-1742/20-architecture.md` (§ Mandatory — Failing Repro) with module-level
`pytestmark = pytest.mark.timeout(15)`, bounded waits (`asyncio.wait_for(..., timeout=5.0)`,
`subprocess.run(..., timeout=10)`), and zero wall-clock sleeps or external dependencies.

### Test Cases (`tests/test_execution_context.py`)

1. `test_public_exports_and_canonical_field` — verifies `EXECUTION_ID_FIELD == "execution_id"` and
   exact 8-symbol `__all__` export contract.
2. `test_new_execution_id_format_and_uniqueness` — generates 200 tokens and asserts every token
   matches `^[0-9a-f]{16}$` with 200 unique values.
3. `test_get_execution_id_defaults_to_none` — confirms unbound context returns `None`.
4. `test_execution_context_binds_mints_nests_and_resets` — verifies omitted/`None`/empty/whitespace
   auto-minting, whitespace trimming (`"  abc123  "` → `"abc123"`), nested overrides, and prior
   state restoration on normal exit.
5. `test_execution_context_resets_on_exception` — confirms top-level (`None`) and nested
   (`"outer"`) restoration when exceptions propagate.
6. `test_ensure_execution_context_reuses_mints_overrides_and_resets` — verifies fresh mint when
   unbound, reuse of active outer ID for omitted/`None`/blank inputs, explicit override with
   trimming, and restoration on both normal exit and exception (top-level, reuse, and override).
7. `test_optional_execution_context_binds_or_noop` — verifies non-blank binding + reset (unbound
   and nested, normal and exception paths) and strict no-op behavior for `None`, `""`, and `"   "`
   (yields `None`, never mints, leaves unset context unset and active outer context intact even on
   exception).
8. `test_execution_id_or_dash_and_suffix_resolution` — verifies full precedence matrix (explicit
   non-blank arg > active context > `"-"` / `""`), including whitespace trimming and blank fallback.
9. `test_async_gather_isolation_and_run_in_threadpool_propagation` — runs 8 concurrent coroutines
   via `asyncio.run` + `asyncio.gather` synchronized by a bounded `asyncio.Event` barrier, offloads
   synchronous checks via `starlette.concurrency.run_in_threadpool`, verifies per-task isolation,
   thread-local override non-leakage, 8 distinct 16-hex IDs, and cleanup to `None`.
10. `test_import_does_not_load_pyside6` — runs an isolated child Python subprocess
    (`subprocess.run([sys.executable, "-c", ...], timeout=10, check=False)`) that imports
    `pypost.core.execution_context`, exercises `new_execution_id()` and `execution_context()`, and
    asserts no `"PySide6"` or `"PySide6.*"` module is loaded in `sys.modules`.

## Verification Commands and Results

### Red Repro Run

Command:

```bash
if command -v td-log >/dev/null; then
  td-log run test --task PYPOST-1742 -- make test PYTEST_ARGS="tests/test_execution_context.py"
else
  make test PYTEST_ARGS="tests/test_execution_context.py"
fi
```

Observed red failure (exit code 2 from pytest collection / make exit 1, intended reason only):

```text
_______________ ERROR collecting tests/test_execution_context.py _______________
ImportError while importing test module '/home/src/tests/test_execution_context.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
/usr/lib/python3.13/importlib/__init__.py:88: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_execution_context.py:14: in <module>
    import pypost.core.execution_context as ec
E   ModuleNotFoundError: No module named 'pypost.core.execution_context'
=========================== short test summary info ============================
ERROR tests/test_execution_context.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
=============================== 1 error in 0.16s ===============================
```

### Lint and Artifact Integrity

- `make lint` → PASS (`Test lint OK (408 accepted legacy occurrences)`, `flake8 pypost/` clean,
  `Markdown lint OK (17 files checked)`, `Relative link check OK (19 files checked)`).
- `make verify-ai-tasks` → PASS (`ai-tasks artifacts baseline OK`).
