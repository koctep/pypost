# Testing via MCP and Prometheus

## Overview

PyPost testing spans **automated pytest** (local and CI) and **optional AI-assisted checks**
(MCP tools, Prometheus metrics). This document is the developer reference for pytest, CI
guardrails, and coverage. Agent authoring rules live in
[`.cursor/lsr/do-testing.md`](../../.cursor/lsr/do-testing.md) — not a substitute for
`make test`.

### Automated pytest (primary)

```bash
make test            # fast suite (excludes -m slow)
make test-cov        # with coverage report
make test-slow       # network-heavy Makefile smoke
make test-agent-e2e  # broader agent e2e beyond golden (primary packaging)
make test-mcp-collection-e2e  # credential-free Jira MCP collection e2e
make test-jira-mcp-live  # protected, explicit opt-in Jira MCP smoke (maintainers only)
make check-jira-mcp-path-freshness  # offline jira_mcp critical REST paths vs catalog (PYPOST-1030 / PYPOST-1056)
```

`make test` and `make test-cov` run through the parallel file-level orchestrator
(`scripts/run_parallel_tests.py`, PYPOST-1149): each `tests/test_*.py` module
executes in an isolated subprocess with `QT_QPA_PLATFORM=offscreen`. Control
concurrency with `WORKERS` (default is tuned automatically; override with
`make test WORKERS=4`). Full CLI flags,
coverage combine, JSON reports, and troubleshooting:
[Parallel Test Runner Orchestrator](parallel_test_runner.md).

`make test-agent-e2e` is the **primary packaging** path for the **broader**
agent e2e pack **beyond golden** (PYPOST-922). Agent UI e2e (in-process
offscreen harness) is documented in [agent_e2e.md](agent_e2e.md). The reusable
env pack model (seed, isolation, fixture areas) is in
[agent_e2e_env.md](agent_e2e_env.md). CI runs the pack via `make test-agent-e2e`
in job `agent-e2e` (PYPOST-861); the main fast suite also includes those tests
under `-m "not slow"`. That path is separate from live MCP checks against a
running PyPost (see § Testing via MCP below and
[mcp_integration.md](mcp_integration.md)).

Pass extra pytest arguments via `PYTEST_ARGS` (PYPOST-791). When set, `PYTEST_ARGS`
**replaces** the default path/marker arguments for that target; when unset, behavior is
unchanged. Use it to narrow to the golden scenario (`test_agent_golden_e2e.py`)
or another single module without replacing the broader primary packaging entry:

```bash
make test PYTEST_ARGS="tests/test_mcp_server_manager.py -q"
make test PYTEST_ARGS="-k test_format_mcp_bind_error"
make test-cov PYTEST_ARGS="--cov=pypost.core.qt.mcp_server tests/test_mcp_server_manager.py"
make test-agent-e2e PYTEST_ARGS="tests/test_agent_golden_e2e.py -v"
```

See § Reproducible test environment, § Per-test timeouts, § Parallel Test Execution,
§ CI guardrails, and § Makefile automation tests below.

### Verifying test suite changes (PYPOST-1644)

**PYPOST-1769** — The four smoke modules copy a base environment from
`SharedVenvManager`. The filtering class shares one installation and removes
synthetic test files after each case. The bare test checks that both extra
stamps are absent before `make test` and present afterward. Stamp suites use
Make dry runs to check which recipes would execute.

Run this workload on each revision with equivalent caches and dependency
versions on the same host. Use a fresh temporary directory for each run.

```bash
smoke_dir=$(mktemp -d)
modules="tests/test_makefile_target_filtering.py tests/test_makefile_target_install_test.py"
modules="$modules tests/test_makefile_stamp_test_idempotency.py"
modules="$modules tests/test_makefile_stamp_otel_idempotency.py"
time make test-agent-e2e \
  PYTEST_ARGS="--basetemp=$smoke_dir -q -m \"not slow\" $modules"
```

Confirm all 16 cases passed before comparing user plus system CPU. In one
paired measurement, CPU fell from 18.178 to 7.904 seconds (56.5% reduction,
40% target). If results vary, check for cold downloads and repeated installs.

**PYPOST-1770** — The parser suite now covers PYPOST-1261 validation,
function attribution and hover metrics. The CI artifact suite covers uploads,
retention and proof notes. Run both with the workflow helper import check.

```bash
modules="tests/test_template_expression_parser.py tests/test_agent_e2e_ci_failure_artifacts.py"
make test-agent-e2e \
  PYTEST_ARGS="--basetemp=$(mktemp -d) -q $modules tests/test_ci_workflow_yaml_helper.py"
```

The [migration map](../../ai-tasks/PYPOST-1770/30-development.md) identifies
the new pytest cases, including separate P1 and P2 argument checks.

For each change, verify explicit timeout markers and run `make test`,
`make test-cov` and `make lint`.

### Bounded waits and conditional skips (PYPOST-1771)

Use `tests.helpers.qt_wait.wait_until` on the event-loop thread for observable
progress. Supply a timeout in seconds and a useful `condition_name`. For late
writes or forbidden replies, use `wait_past_timer` with a window in milliseconds
longer than the timer under test. Check the final state after that window.
Keep deliberate latency in slow-worker fixtures and sampling intervals in
event-loop latency measurements. Worker threads should use bounded events
or joins to coordinate independently of Qt.

Run the presenter module in file order to check teardown between cases.
The helper and listener suites exercise delayed success and expiry.

```bash
make test WORKERS=2 PYTEST_ARGS='tests/test_tabs_presenter_response_display.py -m "not slow"'
modules="tests/test_ui_wait.py tests/test_mcp_live_server_port_bind_repro.py"
make test WORKERS=2 PYTEST_ARGS="$modules -m \"not slow\""
```

On `UiWaitTimeoutError`, inspect `condition`, `timeout_s` and `diagnostics`.
For listener failures, check whether the reported host and port reached the
listening state. A successful socket bind alone does not establish readiness.

The six files in the PYPOST-1615 audit contain conditional skips. The gates
apply to individual cases except for the IPv6 wire module.

| File under `tests/` | Skip trigger and how to run |
| --- | --- |
| `integration/test_git_cancel_process_tree.py` | Both cancellation tests require Git on PATH. Use a Linux host with procfs and run the slow tests. |
| `test_collection_import_decode.py` | The oversized integer case skips with a disabled digit cap. Run with `PYTHONINTMAXSTRDIGITS=4300`. |
| `test_jira_mcp_live_smoke.py` | The live case skips by default. In a protected environment set `PYPOST_LIVE_JIRA_SMOKE=1`, provide `JIRA_BASE_URL`, `JIRA_CREDENTIALS` and `JIRA_PROJECT_KEY`, then use `make test-jira-mcp-live`. Invalid enabled configuration fails. |
| `test_lockfile_verification.py` | The lock check skips without executable `uv`. Provide it on PATH or in `.venv/bin/uv`. |
| `test_mcp_standalone_wire_ipv6.py` | The entire module requires working IPv6 loopback. Enable `::1` binding on the runner. |
| `test_server_bind_errno.py` | Three IPv6 cases skip when loopback bind fails. Enable `::1` and allow local socket binding. |

## Reproducible test environment (PYPOST-465)

Use this checklist on a **clean checkout** to match CI regression coverage locally.

| Step | Command / detail |
| --- | --- |
| **Python** | 3.11+ recommended ([README](../../README.md)); CI matrix runs **3.11** and **3.13** |
| **Install** | `make install` — creates `.venv`, runs `pip install -e ".[dev,otel]"` |
| **Fast regression** | `make test` — full suite except `-m slow` |
| **Slow smoke** | `make test-slow` — Makefile install smoke (`tests/test_makefile_slow_smoke.py`) |
| **Coverage** | `make test-cov` — fast suite with `--cov=pypost` |
| **CI parity** | Main job (`.github/workflows/test.yml`) installs `pip install -e ".[dev,otel]"` |

### Install-first vs auto `venv-test` (PYPOST-872 / PYPOST-905)

**Preferred after clone / Python version change:** run `make install` once
(`pip install -e ".[dev,otel]"` in a single editable install). That path also
touches the extra stamp files so later split prerequisites stay no-ops. CI
installs `[dev,otel]` before pytest the same way.

**Safety net:** `make test`, `make test-slow`, `make test-cov`, and
`make test-agent-e2e` depend on `venv-test` and `venv-otel`, so a bare
`.venv` (marker only) still gets `[dev]` + `[otel]` before pytest runs.
`lint`, `lint-tests`, and `typecheck` also depend on `venv-test`, so a bare venv gets
`[dev]` (flake8 / mypy) before those targets run (PYPOST-906). `run`
stays marker-only — run `make install` before `make run` if the base
venv is incomplete. See [setup.md](setup.md).

**Stamp-gated extras (PYPOST-905):** `venv-test` and `venv-otel` are thin
aliases over version-aware stamp files under `.venv/`
(`.venv-test-<major.minor>`, `.venv-otel-<major.minor>`). Each stamp recipe
depends on the base venv marker and `pyproject.toml`. When the stamp is
current, Make skips pip; when the stamp is missing or older than
`pyproject.toml`, the recipe reinstalls the extra and refreshes the stamp.
`make clean` removes `.venv` (and stamps), so the next visit reinstalls.

### Local vs CI test parity troubleshooting (PYPOST-723)

CI (`.github/workflows/test.yml`) runs on **Ubuntu** with a **Python 3.11 / 3.13 matrix**.
Local development on **macOS** commonly uses a newer system Python (e.g. 3.14.x via Homebrew),
which can surface differences that don't reproduce in CI or vice versa.

| Symptom | Cause | Fix |
| --- | --- | --- |
| `test_makefile.py` fails locally but passes in CI (or vice versa) | `make` subprocess spawns with the system `python3`/`PYTHON` default, which may differ from the interpreter running pytest | Tests pass `PYTHON={sys.executable}` explicitly to `make` invocations (PYPOST-718) — if you add a new Makefile integration test, do the same |
| Qt/PySide6 import errors or segfaults on Linux only | CI runner image lacks EGL/XCB/fontconfig shared libraries that are preinstalled on macOS | Jobs `test`, `make-install-smoke`, and `agent-e2e` invoke `.github/actions/install-qt-egl-runtime` (eight-package apt set in `action.yml` including `libegl1`, `libxcb-cursor0`, `libxkbcommon0`; PYPOST-923/924). Contract tests derive the expected set from that file only — no test-module frozenset (PYPOST-925) |
| A test passes locally on Python 3.14 but fails on CI's 3.11/3.13 | Newer Python stdlib/typing behavior not yet exercised by the CI matrix | Install a matching interpreter locally with `pyenv install 3.11` / `3.13` and re-run `make test` under that version before assuming a CI-only bug |
| Coverage differs slightly between local and CI runs | `--cov-fail-under` threshold (70%) is enforced identically, but conditional imports (e.g. platform-specific branches like `sys.platform == "win32"` in `curl_generator.py`) only execute on the OS where the branch is true | Don't chase 100% parity on OS-gated branches; rely on the CI matrix as the source of truth for the threshold gate |
| macOS-only Qt segfault during a specific GUI test | Rare; not reproducible on Linux CI | Run the failing module in isolation (`pytest tests/test_x.py -v`) to confirm it's environment-specific before filing a bug — see `doc/dev/test_audit.md` § Local vs CI |

**Quick parity check before debugging a "works locally, fails in CI" report:**

1. Confirm Python version: `python3 --version` locally vs the matrix entries in
   `.github/workflows/test.yml` (`strategy.matrix.python-version`).
2. Re-run with `QT_QPA_PLATFORM=offscreen` set explicitly (CI always sets this; local shells
   may not).
3. Run `make test` (not a bare `pytest` invocation) so Makefile-driven env setup matches CI's
   `python -m pytest tests/ ...` invocation.

### AI-assisted verification (supplementary)

PyPost can also be exercised by the AI assistant in Cursor using the embedded MCP server and
Prometheus metrics when validating UI flows manually.

## Prerequisites

- **PyPost running** — `make run` or `python -m pypost.main`
- **MCP endpoint started** — in **MCP Servers…**, add a row selecting a collection and
  environment, then start it.
- **Cursor connected** — add that row's MCP URL `http://<host>:<port>/mcp` (Streamable HTTP).
  Legacy SSE clients may still use `http://<host>:1080/sse/`.
- **Host/port** — use the host and port from the selected MCP Servers row (for example,
  `localhost:1080` or `dev.int:1081`).

## Testing via MCP

The AI calls MCP tools (requests with "MCP Tool" checked) and verifies responses.
See [do-testing.md](../../.cursor/lsr/do-testing.md) for the full procedure.

For **in-process agent UI e2e** (offscreen Qt harness, no live MCP server), use
`make test-agent-e2e` and [agent_e2e.md](agent_e2e.md) instead.

## Verification via Prometheus

Metrics: `http://<host>:9080/metrics/` (host from settings, default port 9080).

Key metrics for MCP testing:

| Metric | Labels | Description |
|--------|--------|--------------|
| `mcp_requests_received_total` | `method` | MCP tool invocations |
| `mcp_responses_sent_total` | `method`, `status` | MCP responses (success/error) |
| `requests_sent_total` | `method` | HTTP requests sent |
| `responses_received_total` | `method`, `status_code` | HTTP responses received |
| `request_retry_exhaustions_total` | `endpoint` | Outbound HTTP retries exhausted (PYPOST-443) |

## GUI / Qt widget tests

PyPost runs Qt tests headlessly with `QT_QPA_PLATFORM=offscreen` and a module-scoped `qapp`
fixture (`tests/conftest.py`). Conftest sets the offscreen platform at import time but
**defers the PySide6 import until the `qapp` fixture runs** (PYPOST-926), so narrow
non-GUI collection paths that only load conftest do not require EGL/GL system libraries;
GUI test modules that import PySide6 at module level still do. Contract:
`tests/test_conftest_lazy_qt_import.py`. The project does not use the `pytest-qt` package; tests call
widget methods and assert on labels, models, and mocked dialogs. Plain pytest tests take
`qapp` as a parameter (including gateway / H3 stress modules after PYPOST-885);
`unittest.TestCase` Qt modules use `@pytest.mark.usefixtures("qapp")` instead of
module-local `setUpClass` `QApplication` or a duplicate local `def qapp()`
(PYPOST-830 / PYPOST-884 / PYPOST-886). Suite inventory guard:
`tests/test_suite_qapp_alignment.py`; gateway free-function style guard:
`tests/test_gateway_qapp_free_function_style.py` — see
[gui_testing.md](gui_testing.md) § Shared `qapp`.

For bounded event-loop polling (e.g. waiting for Qt signals while a background server starts),
use `wait_until` from `tests/helpers/qt_wait.py` (re-exports
`pypost.agent.ui_wait.wait_until`; PYPOST-727 / PYPOST-837 / PYPOST-840). Agent
settle helpers
(`wait_for_widget` / `enabled` / `text` / `snapshot`) live in
[ui_wait.md](ui_wait.md). For TCP listen readiness, use
`wait_for_port` from `tests/helpers/mcp_live_server.py`.
Ephemeral ports for live MCP / manager tests come from
`tests/helpers/port_allocation.py` (PYPOST-1178 / PYPOST-1541 / PYPOST-1546):
cross-process `fcntl.flock` + counter file under `PYPOST_TEST_PORT_LOCK`
(default `/tmp/pypost-test-port.lock`), base 35000, span 25000, fallback to
port 0. Prefer `allocate_bound_tcp_socket()` when the next step is an
in-process server listen — it returns an **open bound socket** (default
`SO_REUSEADDR`) so the port stays reserved until the caller closes it or
hands it to uvicorn (`serve(sockets=[sock])`). `LiveMCPServer` uses that
held-socket path plus a bounded bind retry loop.

For **process-mode** suites that pass integer ports into child workers, use
`reserve_ephemeral_ports` / `EphemeralPortReserve` (PYPOST-1546). They allocate
with **exclusive** binds (`reuse_addr=False`) so parallel workers cannot steal
ports during setup. Call `ports.release()` / `reserve.release()`
**immediately before** `registry.start` / runner start so the child can bind;
the context-manager `finally` releases any leftovers. For multi-server setups
(N upserts then N starts), keep holders open through **all** upserts and call
`release()` **once** after the last upsert — do not release inside the upsert
loop (PYPOST-1508; early release reopens TOCTOU for ports still awaiting
start). Contract tests:
`tests/test_ephemeral_port_reserve_hold_repro.py`,
`tests/test_mcp_process_isolation_port_hold_repro.py`.

`free_port()` / `allocate_tcp_port()` remain for call sites that only need an
integer; they close the probe socket before return (allocate-then-release
TOCTOU). Prefer them over ad-hoc `bind(..., 0)` under parallel workers, and
prefer the bound-socket / exclusive-reserve helpers over the integer helpers
when starting a real listener.

To drive pytest **yield fixtures** outside a request (e.g. mocked packaging caplog proofs),
use `tests/helpers/fixture_drive.py` (`unwrap_yield_fixture`, `run_yield_fixture`,
`call_yield_fixture`; PYPOST-900). Private pytest unwrap (`_get_wrapped_function`) is isolated
there so upgrades touch one module. Consumer: `tests/test_agent_e2e_packaging_logs.py`.

Model-backed item views (`QTreeView`, `QListView`, etc.) must call `setModel(None)` before
closing isolated fixtures; otherwise Qt can emit teardown warnings or destabilize later
agent e2e sessions. Use `tests/helpers/qt_item_view.py` (`detach_item_view_model`,
`close_item_view_fixture`; PYPOST-940). Consumers: `tests/test_ui_actions.py` tree and
list-view ui_select fixtures; unit proofs in `tests/test_qt_item_view_teardown.py`.
Collections-tree isolated harnesses use the same detach via
`isolated_tree_actions` in `tests/helpers/collections_tree.py` (PYPOST-973 /
PYPOST-1043). The standard idiomatic testing pattern for collection tree action
suites is the `with isolated_tree_actions(...) as harness:` context manager, which
guarantees model detachment and view teardown on block exit; the earlier manual
pattern of `build_isolated_tree_actions` + `self.addCleanup(close_isolated_tree_actions, harness)`
is superseded by the context manager.

DisplayRole matching for flat item views and trees shares
`pypost/agent/tree_index.py` (PYPOST-941 / PYPOST-971):
`display_role_equals` (exact match predicate),
`find_child_index_by_display_text` (flat direct-child scan for model-backed
list views), and `find_tree_index_by_display_text` (recursive DFS for trees /
`agent_e2e_tree`). Flat and recursive semantics stay distinct. Ownership AST
marker: `tests/test_display_role_scan_ownership.py`. Runtime proofs:
`tests/test_tree_index_walk.py` (deep nested row + error-type boundaries) and
list/tree coverage in `tests/test_ui_actions.py`.

PYPOST-1041 hardened that marker: it now also asserts that
`find_child_index_by_display_text` delegates to `display_role_equals`, never
inlines `ItemDataRole.DisplayRole`, and that `pypost.agent.tree_index.__all__`
exports all three helpers. `tests/test_display_role_scan_ownership_repro.py`
guards those three assertions — and only those three of the suite's fourteen
ownership assertions (three AST presence checks over the ownership suite's own
source, plus two existing synthetic `tree_index` mutants the suite must reject).
The `find_tree_index_by_display_text` and `_select_item_view` assertions are
covered below by PYPOST-1240 source-inspection repros. The assertion wording,
and the `_calls_name` / `_has_display_role_attr` pair that names
`find_child_index_by_display_text`, are load-bearing — and none of the three
pairs may be folded into a loop or a shared helper. Rules and rationale in
[DisplayRole ownership boundary and its
guard](ui_actions.md#displayrole-ownership-boundary-and-its-guard-pypost-1041).

PYPOST-1240 adds focused coverage for the two actionable missing-responsibility
diagnostics in `tests/test_display_role_scan_ownership.py`. The two repro tests
in `tests/test_display_role_scan_ownership_repro.py`,
`test_missing_recursive_lookup_diagnostic_names_owner_and_remedy` and
`test_missing_item_view_selection_diagnostic_names_owner_and_remedy`, reuse
`_parse_file` and AST inspection to read the main ownership test's assertion
messages. Each pins the symbol, correct owner module, actionable remedy, and
one-line message. No new mutant or aggregate harness is required.

After the diagnostic change, this focused validation should pass:

```bash
make test PYTEST_ARGS='tests/test_display_role_scan_ownership_repro.py \
  tests/test_display_role_scan_ownership.py -q'
```

The diagnostic contract is one readable line containing the missing
responsibility, its owner, and the remedy:

- Missing `find_tree_index_by_display_text` identifies the `Tree Index` module and
  says to restore recursive lookup.
- Missing `_select_item_view` identifies the `UI Actions` module and says to
  restore item-view selection.

These are test-side quality-gate diagnostics only. They do not change lookup,
selection, or application behavior and do not add production logging, metrics,
tracing, or telemetry.

The repro module retains its five existing flat-finder/`__all__` tests and adds
two source-inspection tests for the PYPOST-1240 diagnostic messages. The existing
two synthetic `tree_index` mutant tests remain part of the PYPOST-1041 coverage;
PYPOST-1240 adds no mutant. The repro's green result therefore must not be read
as proof of the entire ownership contract. The assertion wording, and the
`_calls_name` / `_has_display_role_attr` pair that names
`find_child_index_by_display_text`, are load-bearing — and none of the three
pairs may be folded into a loop or a shared helper. Rules and rationale in
[DisplayRole ownership boundary and its
guard](ui_actions.md#displayrole-ownership-boundary-and-its-guard-pypost-1041).

List/tree negative `ui_select` paths (missing display text, out-of-range index)
are locked in `tests/test_ui_actions.py`
(`test_select_list_missing_option_raises`,
`test_select_list_index_out_of_range_raises`,
`test_select_tree_missing_option_raises`,
`test_select_tree_index_out_of_range_raises`; PYPOST-942), mirroring combo
`test_select_missing_option_raises`. Live product `COLLECTION_TREE` negatives
use the same error substrings via `seeded_agent_e2e_session`:
`test_live_collection_tree_missing_option_raises` and
`test_live_collection_tree_index_out_of_range_raises` (PYPOST-975).
Parallel-suite flake / Qt–uvicorn race work for
`test_live_collection_tree_missing_option_raises` is ticketed under epic
[PYPOST-1188](https://pypost.atlassian.net/browse/PYPOST-1188):
[PYPOST-1215](https://pypost.atlassian.net/browse/PYPOST-1215) (repro),
[PYPOST-1216](https://pypost.atlassian.net/browse/PYPOST-1216) (diagnosis),
[PYPOST-1217](https://pypost.atlassian.net/browse/PYPOST-1217) (fix).
Baseline empirical evidence is documented in
[`ai-tasks/PYPOST-1215/baseline-evidence.md`](../../ai-tasks/PYPOST-1215/baseline-evidence.md),
establishing Make-only differential execution profiles (isolated node 100% pass vs
multi-worker parallel suite duration inflation +40.3%) for downstream DIAG-1
([PYPOST-1216](https://pypost.atlassian.net/browse/PYPOST-1216)) and FIX-1
([PYPOST-1217](https://pypost.atlassian.net/browse/PYPOST-1217)).
For root-cause findings, failure class taxonomy, and stabilization architecture &
resolution, see
[Collection tree flake root cause](#collection-tree-parallel-flake-root-cause-pypost-1216)
below. See also [GUI testing Troubleshooting](gui_testing.md#troubleshooting).
Model-backed `QListView` with no model is locked by
`test_select_list_view_no_model_raises` (PYPOST-972;
`item view has no model`).

Fill DEBUG `ui_action_applied` scalars for default and opt-in keyClicks modes
are locked by parametrized `test_ui_action_applied_caplog` in the same module
(`via_key_clicks=false|true`; fill text must not appear in caplog; PYPOST-944).
Opt-in keyClicks fill on `QPlainTextEdit` and `QTextEdit` is locked by
`test_ui_fill_via_key_clicks_on_plain_text_fixture` and
`test_ui_fill_via_key_clicks_on_rich_text_fixture` (PYPOST-945).
Per-keystroke `textChanged` emission count on the line-edit keyClicks path is
locked by `test_ui_fill_via_key_clicks_emits_text_changed_per_keystroke`
(PYPOST-946; empty-start `QLineEdit` expects one emit per character).
Opt-in `delay` forwarding on the keyClicks path is locked by
`test_ui_fill_via_key_clicks_forwards_delay_kwarg` (PYPOST-947).
Session agent e2e keyClicks smokes in the same module:
`test_ui_fill_via_key_clicks_session` (URL field; PYPOST-917) and
`test_ui_fill_via_key_clicks_session_request_body` (request body editor;
PYPOST-976).

When a test must nest `QEventLoop.exec()` to deliver `QThread` queued signals, do **not** rely
on a QTimer-only timeout or on `pytest-timeout` SIGALRM alone — SIGALRM does not interrupt a
stuck C++ `exec()` without Python callbacks. Use the shared
`tests.helpers.process_until.process_until` helper (wall-clock deadline plus a module-scoped
deadline scheduler that posts `QTimer.singleShot(0, loop, loop.quit)` onto the GUI thread;
no per-wait `threading.Timer.start` — PYPOST-823 / PYPOST-827 / PYPOST-1320). On timeout, the
message is neutral and can include a lazy `timeout_detail` snapshot (busy/pending / worker —
PYPOST-828). Full contract and troubleshooting: [gui_testing.md](gui_testing.md) § Bounded
nested `QEventLoop` waits.

See [gui_testing.md](gui_testing.md) for patterns, representative modules, focused commands,
and troubleshooting (including ELF core dumps from native Qt crashes —
[PYPOST-429](../../ai-tasks/PYPOST-429/investigation-report.md)).

Unit testability seams for `RequestService`, `HTTPClient`, and `MainWindow` are documented in
[testability.md](testability.md) (PYPOST-382).

ResponseView search bar coverage (PYPOST-365):

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/test_response_view_search.py -v
```

RequestWidget GUI action metrics (PYPOST-170): Send click and Save/Save As/Copy cURL entry
points increment Prometheus counters; tests inject `MetricsManager` and scrape the registry.

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest \
  tests/test_request_editor_gui_metrics.py -v
```

### Collection tree parallel flake root cause (PYPOST-1216)

#### Overview and Target Contract

The test node
`tests/test_ui_actions.py::test_live_collection_tree_missing_option_raises`
exercises the negative interaction contract from
[PYPOST-975](https://pypost.atlassian.net/browse/PYPOST-975): selecting a non-existent
option in `COLLECTION_TREE` (`pypost_collection_tree`) must raise
`UiTargetNotInteractableError` with `"option not found"`.

While the test is 100% deterministic in isolation (~1.37s single-node, ~5.80s file-level),
it exhibited intermittent flakes during multi-worker parallel runs (`make test` via
`scripts/run_parallel_tests.py` with 8 subprocess workers). Initial triage in
[PYPOST-1167](https://pypost.atlassian.net/browse/PYPOST-1167) suspected a race between
Qt `apply_theme` and background `uvicorn` startup. Under
[PYPOST-1216](https://pypost.atlassian.net/browse/PYPOST-1216) (DIAG-1), this hypothesis was
systematically evaluated and formally refuted, confirming the actual root cause as compound
GIL/CPU contention and Qt event loop pump starvation. The canonical diagnosis report is in
[`ai-tasks/PYPOST-1216/30-diagnosis-report.md`](../../ai-tasks/PYPOST-1216/30-diagnosis-report.md).

#### Empirical Refutation of Direct In-Memory Race

Investigation confirmed zero shared mutable state between `apply_theme` and `uvicorn`:

- **Thread affinity**: `StyleManager.apply_appearance()` and `StyleManager.apply_theme()`
  execute strictly on the main Qt GUI thread. In contrast, `MetricsServer._run_uvicorn()`
  runs on an isolated daemon worker thread inside an `asyncio` event loop.
- **Zero shared memory**: `StyleManager` modifies Qt C++ structures (`QApplication`,
  `QPalette`, and QSS stylesheet parsing); `MetricsServer` operates exclusively on
  Starlette routing and HTTP socket connections. There is no concurrent access to shared
  widget pointers, palettes, or mutable Python state.
- **Import locks**: Modules `uvicorn`, `starlette`, and `PySide6` are imported at Python
  module load time, eliminating dynamic runtime import lock contention.

Consequently, the direct in-memory race hypothesis was empirically and architecturally
refuted.

#### Confirmed Root Cause: Compound GIL/CPU Contention & Starvation

The actual failure mechanism is compound resource contention and event loop starvation:

1. **CPU saturation**: When `make test` launches 8 parallel pytest subprocess workers across
   available CPU cores, the host system experiences heavy CPU saturation.
2. **GIL preemption latency**: Python Global Interpreter Lock (GIL) switching under
   multi-threaded worker execution causes scheduling jitter across threads.
3. **Temporal convergence during startup**: In `AgentAppSession.start()`, three heavy
   operations execute nearly simultaneously:
   - `MetricsManager.start_server()` spawns the background uvicorn daemon thread.
   - `CollectionStorageGateway.load_collections_async()` spawns a disk/JSON worker thread.
   - `MainWindow.apply_settings()` parses QSS stylesheets on the main thread.
4. **Qt event pump starvation**: CPU/GIL saturation delays the main thread
   `QCoreApplication.processEvents()` pump inside `ui_wait.wait_until(is_ui_ready)`.
   Deferred events, such as `QTimer.singleShot(0, apply_settings)` queued during
   `MainWindow.showEvent()` and the asynchronous `gateway.load_completed` Qt
   signal, experience significant queue dispatch delays.
5. **Execution duration inflation**: Baseline empirical profiling in
   [`ai-tasks/PYPOST-1215/baseline-evidence.md`](../../ai-tasks/PYPOST-1215/baseline-evidence.md)
   demonstrated a **+40.3% duration inflation** for `tests/test_ui_actions.py` (from 5.80s
   isolated to 8.14s parallel). The intermittent flake occurs when test interaction starts
   while the tree viewport or model layout is in the middle of event pump settling.

#### Failure Class Taxonomy and Differentiation

To prevent scope conflation across active and historical epics, PyPost classifies test
failures into a formal taxonomy:

- **Class 1: Port Allocation & Socket Collision** (PYPOST-1178) -- Addressed by
  cross-process port allocation locking via `allocate_tcp_port()`.
- **Class 2: Compound Resource Contention & Event Loop Starvation** (PYPOST-1216 /
  PYPOST-1188) -- Non-fatal timing jitter and event pump delays under multi-worker CPU load.
- **Class 3: Long-Lived Native C++ State Leak** (PYPOST-1117 / PYPOST-1213) -- Hard native
  `SIGSEGV` (core dump) in `QStyleFactory.create("Fusion")` / Qt styling engine caused by
  accumulated C++ state across ~110 GUI test modules (~1,384 tests) executed sequentially in
  a single long-lived process. Resolved via batch partitioning and process isolation
  (PYPOST-1214).
- **Class 4: Destructor Double-Free during GC** (PYPOST-1115 / PYPOST-1040) -- Post-PASS
  `SIGSEGV` during Python garbage collection (`Shiboken::callCppDestructor`) caused by
  orphaned `QWidgetItem` wrappers in nested `SettingsDialog` layout trees. Resolved via
  layout item deletion and GC suppression (PYPOST-1115).

Explicit differentiation:

- **Differentiation from PYPOST-1117**: PYPOST-1117 is a native C++ crash (`SIGSEGV`) from
  cumulative memory/state leak over hundreds of sequential `apply_theme` calls in a long-lived
  process, completely absent in short isolated runs. PYPOST-1216 is non-fatal timing jitter
  under parallel CPU load, with zero C++ crash or styling engine leak.
- **Differentiation from PYPOST-1115 / PYPOST-1040**: PYPOST-1115/1040 is a post-pass GC
  destructor crash involving `SettingsDialog` layout wrappers. PYPOST-1216 does not involve
  `SettingsDialog`, layout item deletion, or garbage collection double-frees.

**Unclassified, non-reproduced report**: not every filed failure fits one of the four classes
above. A segfault originally filed against `tests/test_ui_wait.py` (isolated subprocess) was
investigated under [PYPOST-1152](https://pypost.atlassian.net/browse/PYPOST-1152) and did not
reproduce: 47/47 clean runs covered five invocation shapes — direct `pytest`,
`make test PYTEST_ARGS=...`, full-suite embedding, genuine concurrent multi-subprocess load, and
a final standalone rerun. Code review found no PyPost-owned defect pattern matching Classes 1-4,
so the report remains deliberately unclassified rather than being force-fit into an existing
class.

The existing `tests/test_ui_wait_stress.py` is a green, slow-marked conditional guard for a future
recurrence. Run it with:

```bash
PYTHONFAULTHANDLER=1 make test-slow PYTEST_ARGS='tests/test_ui_wait_stress.py -m slow'
```

A green result means the follow-up remains dormant and requires no action; no PyPost-owned defect
is assumed. If a future run turns red, first preserve each child's stdout and stderr, including
limited Python `faulthandler` diagnostics, before rerunning or interpreting the result. A red
result starts a focused investigation; it does not establish a segfault, cause, or ownership.
See [GUI testing § Troubleshooting](gui_testing.md#troubleshooting) for the guard's failure
handling and the full historical context.

#### Implemented Stabilization Architecture & Resolution (FIX-1 / PYPOST-1217)

Stabilization of `test_live_collection_tree_missing_option_raises` under multi-worker
parallel execution (`make test` with 8 parallel subprocess workers) was completed in
[PYPOST-1217](https://pypost.atlassian.net/browse/PYPOST-1217) (FIX-1). The fix resolves
the Class 2 compound GIL/CPU contention and Qt event pump starvation identified in
[PYPOST-1216](https://pypost.atlassian.net/browse/PYPOST-1216) without modifying the async
gateway or background metrics server threads.

##### Stabilization Components

1. **Post-ready event loop flush (`pypost/agent/lifecycle.py`)**:
   In `AgentAppSession.start()`, immediately following the resolution of
   `wait_until(lambda: composed.window.is_ui_ready)`, an explicit event flush is
   executed via `QCoreApplication.processEvents()`. This drains all queued deferred
   single-shot timers and queued signals posted during window initialization — most notably
   `MainWindow.showEvent()`'s deferred `QTimer.singleShot(0, self.apply_settings)` QSS
   styling pass and `CollectionStorageGateway` asynchronous `load_completed` signals —
   guaranteeing a quiesced event queue before yielding control to the test harness.

2. **Tree layout realization settlement (`pypost/agent/ui_actions.py`)**:
   In `_select_tree()`, an explicit layout realization pump `_pump()`
   (`QCoreApplication.processEvents()`) is invoked before performing item lookup via
   `find_tree_index_by_display_text(widget, option)` or validating row bounds. Under high
   CPU load across 8 worker processes, model population and viewport layout calculations
   can lag behind widget attachment. Draining pending layout and paint passes ensures that
   widget geometry and tree item indices are fully realized prior to item traversal.

3. **Strict preservation of negative interaction contract**:
   The negative interaction assertion contract established in [PYPOST-975](
   https://pypost.atlassian.net/browse/PYPOST-975) is strictly preserved without softening:
   ```python
   with pytest.raises(UiTargetNotInteractableError) as exc_info:
       session.ui_select(COLLECTION_TREE, "__no_such_collection_tree_option__")
   assert "option not found" in str(exc_info.value)
   ```
   The contract continues to enforce that non-existent options raise
   `UiTargetNotInteractableError` containing `"option not found"`. No arbitrary
   `time.sleep()` calls, timeout loosenings, or fallback catches were introduced.

##### Dedicated Regression Suite

Two targeted regression tests in `tests/test_agent_session_event_settle.py` lock these
invariants and prevent regression under `@pytest.mark.timeout(60)` and
`@pytest.mark.agent_e2e`:

- `test_agent_session_start_drains_post_ready_events`: Verifies that an asynchronous
  single-shot timer queued at the instant `MainWindow.is_ui_ready` becomes `True` is
  fully drained and executed inside `AgentAppSession.start()` before the session is returned.
- `test_ui_select_tree_settles_layout_before_index_lookup`: Verifies that `_select_tree()`
  flushes pending events prior to index traversal, ensuring layout settlement occurs
  even when resolving non-existent tree options.

##### Verification Commands & Multi-Profile Results

The stabilization fix was validated across four distinct execution profiles matching the
empirical baseline from [PYPOST-1215](https://pypost.atlassian.net/browse/PYPOST-1215),
achieving a **100% pass rate** across all profiles:

1. **Profile 1: Isolated Node** (single test target):
   ```bash
   make test PYTEST_ARGS="tests/test_ui_actions.py \
     -k test_live_collection_tree_missing_option_raises"
   ```
   - Result: **100% pass** (1/1 passed in ~1.37s).
2. **Profile 2: Isolated File** (full `test_ui_actions.py` module):
   ```bash
   make test PYTEST_ARGS="tests/test_ui_actions.py"
   ```
   - Result: **100% pass** (14/14 passed in ~5.80s).
3. **Profile 3: Concurrent Subset** (session-heavy modules under 8 workers):
   ```bash
   make test PYTEST_ARGS="tests/test_ui_actions.py \
     tests/test_agent_session_event_settle.py \
     tests/test_agent_lifecycle_smoke.py \
     tests/test_agent_golden_e2e.py"
   ```
   - Result: **100% pass** (all 4 modules passed in ~6.1s).
4. **Profile 4: Full Parallel Quality Gate** (full suite under 8 workers):
   ```bash
   make check
   ```
   - Result: **100% pass** across `lint`, parallel `test` (1,400+ tests across ~110
     modules), and `verify-ai-tasks`, confirming zero regressions and zero flakes.

## Response search flow integration (PYPOST-357)

RequestTab-level wiring tests load a response via `display_response`, then drive search through
widget signals and controls (type, Next button, Enter). Unit-level ResponseView behavior remains in
`tests/test_response_view_search.py`.

| Module | Scope |
| --- | --- |
| `tests/test_response_search_flow_integration.py` | Tab → ResponseView search after response display |

Focused run:

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest \
  tests/test_response_search_flow_integration.py -v
```

## MCP server unit tests

Automated pytest coverage for `MCPServerImpl` and Starlette routing lives in
`tests/test_mcp_server_impl.py` (PYPOST-367). Tests mock `RequestService` and avoid live
transport handshakes; routing cases assert `/mcp` and legacy `Mount("/sse")` structure.

Legacy SSE module tests in `tests/test_mcp_legacy_sse.py` (PYPOST-156, PYPOST-158) cover
`build_legacy_sse_app()` structure, SSE GET closure (`Response()` after mocked transport
teardown), and 405 guards for wrong methods on the inner stream (`GET /`) and messages
(`POST /messages`) paths, including the mounted `/sse` prefix.

ASGI compatibility tests in `tests/test_mcp_asgi_compatibility.py` (PYPOST-161) assert
Starlette registers legacy SSE `MessagesEndpoint`, Streamable HTTP `/mcp`, and metrics
`/metrics` mount as direct ASGI (not `request_response` wrappers), and that POST
`/messages` completes without `TypeError` when the transport is mocked.

| Class | Scope |
| --- | --- |
| `TestMCPServerImpl` | Tool registration, schemas, `call_tool`, metrics, script output |
| `TestMCPServerImplRouting` | `create_app()` route structure and method guards |
| `TestMCPServerImplInjection` | Constructor `TemplateService` injection |
| `TestMcpLegacySseModule` | Module-level endpoint imports and route structure |
| `TestMcpLegacySseHttpGuards` | SSE close contract and 405 method guards (PYPOST-158) |
| `TestLegacySseAsgiCompatibility` | Direct ASGI on `/messages`; POST without TypeError (PYPOST-161) |
| `TestStreamableHttpAsgiCompatibility` | Direct ASGI on `/mcp` for MCP and metrics apps (PYPOST-161) |
| `TestMetricsServerAsgiCompatibility` | `/metrics`, `/mcp`, `/sse` mount structure and scrape (PYPOST-161) |
| `TestMcpServerAsgiCompatibility` | MCP app Streamable HTTP + legacy SSE ASGI routes (PYPOST-161) |

Focused run:

```bash
.venv/bin/python -m pytest tests/test_mcp_server_impl.py tests/test_mcp_legacy_sse.py \
  tests/test_mcp_asgi_compatibility.py -v
```

## MCP server integration tests

Live Streamable HTTP round-trip coverage (tool list + call against a running uvicorn server)
lives in `tests/test_mcp_server_integration.py` (PYPOST-368, PYPOST-551). Tests use the
official MCP Python SDK (`streamable_http_client`, `ClientSession`) with `anyio.run` and start
the server on an ephemeral port. Most scenarios mock `RequestService.execute` for deterministic
output. PYPOST-1034 additionally exercises the real request/template/HTTP path against a local
loopback server: it imports the shipped Jira MCP request shapes and asserts MCP arguments render
into the outbound query parameter and JSON body without contacting Jira.
PYPOST-1038 extends that boundary for all six Jira board/sprint identifier
paths: each accepts both decimal strings and native integers, while invalid
string or float identifiers never dispatch.

| Class | Scope |
| --- | --- |
| `TestMCPServerIntegration` | `list_tools`, `call_tool`, MCP argument forwarding, Jira query/body template-to-wire regressions (PYPOST-1034), six-row numeric identifier schema/template/loopback coverage (PYPOST-1038), and `MCPClientService` sync wrapper (PYPOST-560) |
| `TestMCPServerManagerIntegration` | `MCPServerManager` thread + uvicorn lifecycle |

Focused run:

```bash
.venv/bin/python -m pytest tests/test_mcp_server_integration.py -v
```

Run just the query/body substitution regressions with:

```bash
PYTEST_ARGS="tests/test_mcp_server_integration.py::TestMCPServerIntegration::test_call_tool_substitutes_jira_mcp_query_parameter tests/test_mcp_server_integration.py::TestMCPServerIntegration::test_call_tool_substitutes_jira_mcp_json_body" make test
```

Run the numeric-identifier regressions with:

```bash
PYTEST_ARGS="tests/test_mcp_server_integration.py::TestMCPServerIntegration::test_jira_numeric_path_identifiers_accept_decimal_strings_and_native_integers tests/test_mcp_server_integration.py::TestMCPServerIntegration::test_jira_non_integral_identifier_never_dispatches_to_http" make test
```

### Optional protected Jira MCP smoke (PYPOST-1039)

`make test-jira-mcp-live` is separate from the fast suite, `test-slow`, and
ordinary PR CI. It is a maintainer-only live check, explicitly enabled by
`PYPOST_LIVE_JIRA_SMOKE=1`; it requires protected `JIRA_BASE_URL`,
`JIRA_CREDENTIALS`, and `JIRA_PROJECT_KEY` process-environment configuration.
The base URL must be HTTPS and must not contain credentials.

With no opt-in, the target succeeds with an intentional skip. With opt-in but
invalid protected configuration, it fails rather than skips. An authorized run
uses only four sequential read-only Jira MCP calls: current-user lookup,
bounded JQL search, retrieval of the returned issue, and board listing. Never
put protected values on a command line or in test output. See
[Optional Live Jira MCP Smoke](jira_mcp_live_smoke.md) for the protected CI
dispatch, secrecy rules, and deterministic offline contract tests.

### CI-safe Jira MCP collection e2e (PYPOST-1053)

`make test-mcp-collection-e2e` runs the shipped, credential-free four-tool
Jira collection workflow in `tests/test_mcp_collection_e2e.py`. It is not
marked `slow`, so `make test` and normal CI include it. The pack exercises the
committed collection through the real MCP, request-service, HTTP-client, and
socket path, with a deterministic loopback Jira stand-in instead of live SaaS
access or an agent UI `send_request` patch.

It covers current-user lookup, bounded JQL search, retrieval of the returned
issue, and board listing. See [CI-safe Jira MCP Collection E2E](jira_mcp_collection_e2e.md)
for architecture, configuration, troubleshooting, and the boundary with the
optional protected live smoke.

## MCP test fixture generator (PYPOST-179)

Committed MCP test artifacts are defined in code and written by
`scripts/generate_mcp_test_fixtures.py` (builders in `pypost/fixtures/mcp_test_fixtures.py`).
Regenerate after changing fixture definitions; use `--check` to fail when committed JSON drifts
from the canonical models.

```bash
.venv/bin/python scripts/generate_mcp_test_fixtures.py
.venv/bin/python scripts/generate_mcp_test_fixtures.py --check
```

Focused tests: `tests/test_generate_mcp_test_fixtures.py`.

## MCP test collection groundwork (PYPOST-180)

Committed manual-test artifacts under `examples/collections/mcp.json` and
`config/test/environments.json` are validated in CI without starting a live MCP server.
Shared loaders live in `tests/helpers/mcp_test_collection.py` for reuse by
[PYPOST-181](https://pypost.atlassian.net/browse/PYPOST-181) integration tests.
`mcp.json` is the local MCP/SSE probe fixture; the curated end-user Jira Cloud
pair and its import contract are covered separately under
[Env / auth / MCP params contracts](#env--auth--mcp-params-contracts-pypost-1028)
and the parent example fixtures section (PYPOST-1017 through PYPOST-1028).

| Module | Scope |
| --- | --- |
| `tests/helpers/mcp_test_collection.py` | Repo paths, constants, `load_mcp_test_collection()` |
| `tests/test_mcp_test_collection.py` | Model parse, MCP tool overview, contract previews, env flags |

Assertions include expected exposed tools (`sse_probe_metrics`, `sse_probe_main`), List Tools
not exposed as an MCP tool. The retained `enable_mcp: true` fixture field is legacy migration
input; a manual multi-server run must create an explicit endpoint row. Doc URL consistency
remains in `tests/test_mcp_user_docs.py` (PYPOST-552).

Focused run:

```bash
.venv/bin/python -m pytest tests/test_mcp_test_collection.py -v
```

## Example fixtures contract (PYPOST-1017 / PYPOST-1026 / PYPOST-1047 / PYPOST-1028 / PYPOST-1048 / PYPOST-1050 / PYPOST-1056)

### Overview

Shipped importable fixtures under `examples/` are end-user / probe JSON only —
no application runtime change. PYPOST-1017 shipped the Jira Cloud starter pair;
PYPOST-1026 expanded `jira_mcp.json` to a **practical analog** of the Atlassian
MCP Jira surface used by in-repo agent skills. PYPOST-1047 added sprint delete
and locked move-to-backlog as the remove-from-sprint path. PYPOST-1027 makes
the three established stretch workflows explicit fixture contracts (**23**
MCP-exposed requests; contract floor ≥ 23). PYPOST-1028 hardens the offline
agreements between the curated collection and its companion environment:
shared env keys, Basic auth convention, `mcp.request.*` ↔ `mcp_params`, and
an explicit fixed-input allowlist for empty `mcp_params`.

Offline contract tests load fixtures through the native import parsers and
assert parse success, MCP exposure, required skill capabilities, placeholders,
`hidden_keys`, and the PYPOST-1028 env/auth/MCP-input contracts. Reader-facing
inventory, import order, and the full **Coverage vs gaps** table live in
[`examples/README.md`](../../examples/README.md). Runtime MCP wiring is
unchanged — see [MCP Integration](mcp_integration.md). Soft project guidance
is documented in
[Jira MCP Example Project Default](jira_mcp_project_default.md).

### Architecture

| Artifact | Role |
| -------- | ---- |
| `examples/collections/jira_mcp.json` | Curated Jira Cloud MCP collection |
| `examples/collections/jira_mcp_critical_rest_paths.json` | Locked critical REST path catalog (PYPOST-1030) |
| `examples/environments/jira_cloud.json` | Companion env (placeholders, MCP) |
| `examples/collections/mcp.json` | Local MCP/SSE probe (PYPOST-180) |
| `examples/README.md` | Import order, secrets, coverage map |
| `tests/test_example_fixtures.py` | Offline import + coverage contracts |
| `FIXED_INPUT_JIRA_MCP_REQUEST_IDS` | Sole escape hatch for empty `mcp_params` |
| `make check-jira-mcp-path-freshness` | Offline critical-path ↔ catalog gate (positive & mutation reject) |

Keep roles distinct: Jira pair for end users / agent demos; `mcp.json` for
contributors / local probing.

```text
Skill / workflow Jira needs  →  curated jira_mcp.json (expose_as_mcp)
        ↕ paired
jira_cloud.json (placeholders + legacy migration field)
        →  Import env → fill placeholders → Import collection → Create MCP Servers row
        →  Select its collection/environment → Start → PyPost MCP tools (analog surface)
```

External Atlassian MCP may still be configured for agents; these fixtures do
**not** replace that server. They ship a PyPost-native analog for the in-scope
capability set.

### MCP exposure and environment pairing

- Every request in `jira_mcp.json` has `expose_as_mcp: true` with agent-facing
  `mcp_description` / `mcp_params`. Nested Cloud payloads stay serialized JSON
  string params (`search_payload`, `issue_payload`, …), matching the starter.
- Auth is shared: `Authorization: Basic {{ base64(jira_credentials) }}` and
  host `{{ jira_base_url }}`. MCP inputs use `{{ mcp.request.* }}`.
- Companion env `jira_cloud.json` keeps `jira_base_url`,
  `jira_project_key`, and `jira_credentials` (placeholder), with only
  `jira_credentials` in `hidden_keys`, plus `enable_mcp: true` as legacy
  migration input.
- After import, create an **MCP Servers…** row selecting the Jira collection
  and **Jira Cloud MCP** environment, then start it so tools resolve that
  environment's variables. See [Multiple MCP Servers](mcp_server_registry.md).

### Env / auth / MCP params contracts (PYPOST-1028)

Import success alone does not prove the curated pair stays usable for agents.
`tests/test_example_fixtures.py` owns five offline agreements via shared
checkers (`assert_jira_mcp_*`). Fixture JSON is expected to stay unchanged;
failures name the missing companion key or `request.id`.

1. **Companion env coverage**
   (`assert_jira_mcp_companion_env_coverage`) — Env template names referenced
   by every request must be ⊆ companion `environment.variables`.
2. **Credential convention** (`assert_jira_mcp_auth_convention`) — Every
   request header equals `Basic {{ base64(jira_credentials) }}`.
3. **MCP input declaration** (`assert_jira_mcp_params_declared`) — Every
   `mcp.request.<name>` in URL/headers/params/body (including `to_int(...)`
   wrappers) must be a key in `mcp_params`.
4. **Fixed-input allowlist** (`assert_jira_mcp_fixed_input_allowlist` and
   `assert_jira_mcp_agent_driven_declares_inputs`) — Empty `mcp_params` ids
   must equal `FIXED_INPUT_JIRA_MCP_REQUEST_IDS`. Agent-driven query/body
   requires non-empty `mcp_params` unless the id is that same allowlist.
5. **Discoverability guidance** (`assert_jira_mcp_discoverability_guidance`) —
   Locked `mcp_description` substrings from `JIRA_MCP_DISCOVERABILITY_SUBSTRINGS`
   must survive in the shipped collection (PYPOST-1048 / PYPOST-1050). The check is
   case-insensitive; failures name the `request.id` and every missing
   fragment, sorted. See [Jira MCP discoverability contracts](#jira-mcp-discoverability-contracts-pypost-1048--pypost-1050) below.

`FIXED_INPUT_JIRA_MCP_REQUEST_IDS` currently freezes:

| Request id | Why empty `mcp_params` is intentional |
| ---------- | ------------------------------------- |
| `jira-get-current-user` | Read-only `/myself` smoke; no agent inputs |

`jira-list-boards` left the allowlist in PYPOST-1029 once `maxResults` and
`startAt` became agent-facing `mcp_params` (bound via `to_int(mcp.request.*)`),
while `projectKeyOrId` remains env-bound to `jira_project_key`. The same
pagination pair is declared on `jira-list-board-sprints` and
`jira-get-sprint-issues`. As of PYPOST-1054 both params are `required: false`
with a declared `default` (`50` / `0`) applied at execution time when omitted
— see
[MCP Integration § Optional MCP parameter defaults](mcp_integration.md#optional-mcp-parameter-defaults-pypost-1054).

The allowlist is the **only** escape hatch for empty `mcp_params`. Do not add
ids casually; review any change like a fixture behavior change. With PYPOST-1052,
production `McpSecretsPolicy.extract_mcp_request_variables` is aligned with the
fixture test contract scan for `mcp.request.<name>`, discovering both bare and
function-wrapped forms such as `{{ to_int(mcp.request.board_id) }}`. Explicit
`mcp_params` entries continue to override or enrich parameter metadata (e.g. types,
descriptions) at `list_tools` time.

Positive tests load the shipped pair; mutation tests `deepcopy` a request or
env, break one agreement, and assert the diagnostic. No Jira tenant, network,
MCP listener, or real secrets are required.

### Coverage vs gaps (developer summary)

**In scope (shipped):** issue search/CRUD, transitions, worklog add/get, field
search, comments, assign, assignable-user search, epic/parent link
(`fields.parent`), boards, sprint list/get/create/update/delete, sprint issues,
sprint membership (add + move-to-backlog as remove-from-sprint).

**Contract-locked must-haves** (ids asserted in tests):

- `jira-create-sprint`, `jira-add-issues-to-sprint`, `jira-get-sprint-issues`
- `jira-link-issue-parent`, `jira-add-comment`, `jira-assign-issue`
- `jira-delete-sprint` (PYPOST-1047)
- `jira-get-worklog`, `jira-move-issues-to-backlog`, and
  `jira-search-assignable-users` (PYPOST-1027): each locks its request ID,
  HTTP method, and Jira route markers.

The count floor is only a broad guard. The protected-stretch table is the
source of truth for the three agent workflows, so an unrelated replacement
cannot keep this part of the contract green.

**Explicit gaps** (document only; not fixtures): Service Desk / JSM, ProForma,
watchers, attachments, delete issue, remote/issue-link CRUD beyond parent,
versions/components batch, SLA, development info, cross-project deps,
`jira_batch_create_issues`. Full reader table:
[`examples/README.md` — Coverage vs gaps](../../examples/README.md#coverage-vs-gaps).

### Agent-facing API (PYPOST-1027 protected stretch operations)

MCP tool names come from request **display names** via
`normalize_mcp_tool_name` (not from request ids). After import and selecting
the companion env, agents call:

#### `jira_delete_sprint` (request id `jira-delete-sprint`)

- **Method / path**: `DELETE .../rest/agile/1.0/sprint/{sprintId}`
- **Param**: `sprint_id` (integer, required) — numeric sprint ID
- **Behavior**: irreversible; open issues in the sprint move to the backlog.
  Use for mistaken or unwanted sprints that should not remain.

#### `jira_move_issues_to_backlog` (request id `jira-move-issues-to-backlog`)

- **Method / path**: `POST .../rest/agile/1.0/backlog/issue`
- **Param**: `issues_payload` (string JSON, required) — e.g.
  `{"issues":["DEMO-1"]}`
- **Behavior**: supported remove-from-sprint path (no separate tool). Clears
  active/future sprint membership. Official Agile API caps batches at ≤50
  issues.

#### `jira_get_worklog` (request id `jira-get-worklog`)

- **Method / path**: `GET .../rest/api/3/issue/{issueIdOrKey}/worklog`
- **Purpose**: reads the worklogs for one Jira issue.
- **Contract boundary**: the offline fixture test intentionally checks the
  stable route markers `/rest/api/3/issue/` and `/worklog`, rather than a
  host, credentials, or a live Jira response.

#### `jira_search_assignable_users` (request id `jira-search-assignable-users`)

- **Method / path**: `GET .../rest/api/3/user/assignable/search`
- **Purpose**: finds users eligible for assignment according to Jira.
- **Contract boundary**: the test protects the request identity and route,
  but does not assert live authorization, tenant data, or full API parity.

Reader inventory:
[`examples/README.md` — Coverage vs gaps](../../examples/README.md#coverage-vs-gaps).

### Usage

Focused contract run:

```bash
make test PYTEST_ARGS='tests/test_example_fixtures.py -v'
```

- `test_jira_mcp_collection_imports_via_native_loader` — native load;
  `len(requests) >= 23`; all `expose_as_mcp`; template markers; no credential
  placeholder string in collection JSON.
- `test_jira_mcp_collection_covers_required_skill_capabilities` — locked
  request ids, including the protected-stretch IDs.
- `test_jira_mcp_collection_covers_protected_stretch_operations` — one
  parametrized offline check per protected workflow: ID, HTTP method, and
  Jira route markers.
- `test_jira_cloud_environment_imports_with_placeholders` — env id/name;
  placeholder values; `hidden_keys`; `enable_mcp`.
- `test_mcp_probe_collection_still_imports` — `mcp.json` probe still parses
  (3 requests).
- `test_jira_mcp_companion_env_covers_referenced_template_names` — companion
  env covers every referenced template name (PYPOST-1028).
- `test_jira_mcp_requests_use_basic_auth_convention` — per-request Basic
  `base64(jira_credentials)` header (PYPOST-1028).
- `test_jira_mcp_params_declare_all_mcp_request_names` — broad
  `mcp.request.*` ⊆ `mcp_params` keys, including wrappers (PYPOST-1028).
- `test_jira_mcp_empty_mcp_params_match_fixed_input_allowlist` — empty
  `mcp_params` ids == `FIXED_INPUT_JIRA_MCP_REQUEST_IDS` (PYPOST-1028).
- `test_jira_mcp_agent_driven_query_body_requires_mcp_params` —
  agent-driven query/body ⇒ `mcp_params` or allowlist (PYPOST-1028).
- `test_jira_mcp_list_requests_expose_pagination_mcp_params` —
  board/sprint list tools declare and bind `maxResults` + `startAt`
  (PYPOST-1029); asserts `required is False` and `default == 50` / `default == 0`
  (PYPOST-1054).
- `test_jira_mcp_list_boards_leaves_fixed_input_allowlist` — empty
  `mcp_params` freeze is current-user only after list-boards pagination
  (PYPOST-1029).
- `test_jira_mcp_critical_rest_paths_match_locked_catalog` — collection
  matches `jira_mcp_critical_rest_paths.json` for `/search/jql`, sprint
  create/membership, parent epic link, and assignee (PYPOST-1030).
  Maintainer ritual: `make check-jira-mcp-path-freshness` and
  [Jira MCP path freshness](jira_mcp_path_freshness.md).
- `test_jira_mcp_critical_rest_paths_rejects_url_drift` — in-memory mutation
  test ensuring path drift raises `AssertionError` pinning request id, missing
  locked fragment, and observed URL (PYPOST-1056).
- `test_jira_mcp_shipped_descriptions_carry_discoverability_guidance` —
  parametrized positive lock: each entry in `JIRA_MCP_DISCOVERABILITY_SUBSTRINGS`
  must survive in the shipped `jira_mcp.json` descriptions (PYPOST-1048 / PYPOST-1050).
- Matching `*_rejects_*` mutation tests pin diagnostics for each checker.

Module timeout: `pytestmark = pytest.mark.timeout(30)`.

### Jira MCP critical REST path catalog and mutation diagnostics (PYPOST-1030 / PYPOST-1056)

`examples/collections/jira_mcp_critical_rest_paths.json` locks the critical
REST method and URL path markers for the five highest-risk Jira operations:
`jira-search-issues-jql`, `jira-create-sprint`, `jira-add-issues-to-sprint`,
`jira-link-issue-parent`, and `jira-assign-issue`.

**Checker: `assert_jira_mcp_critical_rest_paths_match_catalog(collection, catalog)`**

- Validates that every locked request ID exists in the collection, matches the
  expected HTTP method, contains all required URL fragments, excludes any
  forbidden fragments, and declares required `mcp_param` keys.
- Raises `AssertionError` with detailed context when drift is detected.

**Mutation Reject Guard: `test_jira_mcp_critical_rest_paths_rejects_url_drift` (PYPOST-1056)**

- Creates an in-memory deep copy of the collection (`Collection.model_copy(deep=True)`),
  mutates `jira-search-issues-jql` by stripping `/rest/api/3/search/jql` to
  `/rest/api/3/search`, and invokes the comparator within `pytest.raises(AssertionError)`.
- Verifies that the resulting exception message explicitly contains:
  1. The request ID (`jira-search-issues-jql`)
  2. The missing locked fragment (`/rest/api/3/search/jql`)
  3. The observed mutated URL (`{{jira_base_url}}/rest/api/3/search`)
- Pins the diagnostic quality so future comparator refactoring cannot silently
  degrade developer troubleshooting information.

**Focused verification command:**

```bash
make check-jira-mcp-path-freshness
```

This target executes both `test_jira_mcp_critical_rest_paths_match_locked_catalog`
and `test_jira_mcp_critical_rest_paths_rejects_url_drift` in under 0.05s offline.
See [Jira MCP path freshness](jira_mcp_path_freshness.md) for maintainer procedures.

### Jira MCP discoverability contracts (PYPOST-1048 / PYPOST-1050)

`JIRA_MCP_DISCOVERABILITY_SUBSTRINGS` locks the agent-facing meaning of two
sprint-management tools (including the PYPOST-1050 Agile ≤50 backlog batch limit
on `jira-move-issues-to-backlog`). The table lives in
`tests/test_example_fixtures.py` and acts as the single source of truth for
which substrings the discoverability checker enforces:

| Request id | Locked lowercase fragments |
| ---------- | -------------------------- |
| `jira-delete-sprint` | `irreversible`, `backlog` |
| `jira-move-issues-to-backlog` | `remove-from-sprint`, `membership`, `50` |

**Checker: `assert_jira_mcp_discoverability_guidance(request, required_substrings)`**

- Lowercases `request.mcp_description` before all comparisons (case-insensitive
  contract).
- Collects every fragment from `required_substrings` absent from the lowercased
  description, sorts the list, and raises `AssertionError` if it is non-empty.
- Failure message format: `Request <id> mcp_description missing locked
  discoverability fragment(s): [<sorted fragments>]`.
- Named in the message: the `request.id` and every missing fragment (sorted),
  so CI logs identify exactly what drifted without requiring a re-run.

**Tests**

- `test_jira_mcp_shipped_descriptions_carry_discoverability_guidance`
  (parametrized over `JIRA_MCP_DISCOVERABILITY_SUBSTRINGS`) — positive lock;
  fails if any shipped description loses a locked fragment.
- `test_jira_mcp_discoverability_rejects_stripped_delete_sprint_warning` —
  full-strip mutation for `jira-delete-sprint`; pins the message contract
  (request id + sorted `['backlog', 'irreversible']`).
- `test_jira_mcp_discoverability_rejects_stripped_backlog_membership_guidance`
  — full-strip mutation for `jira-move-issues-to-backlog`; pins the message
  contract (request id + sorted `['50', 'membership', 'remove-from-sprint']`).
- `test_jira_mcp_discoverability_rejects_each_single_stripped_fragment`
  (parametrized one case per locked fragment) — partial-strip mutation; proves
  every individual fragment is enforced independently, not short-circuited
  after the first miss.

**Maintainer rule**: when editing `mcp_description` for `jira-delete-sprint` or
`jira-move-issues-to-backlog`, keep all locked fragments present (case
insensitive). To add a new discoverability contract, append a new row to
`JIRA_MCP_DISCOVERABILITY_SUBSTRINGS` — all three test families cover the
extended table automatically via parametrization.

### Configuration

No new application settings. Committed fixtures must keep placeholders only
(sample site URL `https://your-team.atlassian.net` and
`you@example.com:your-api-token`); never commit real secrets. After import,
substitute values locally and keep credential keys in `hidden_keys`.

When editing the curated surface:

1. Prefer expanding `jira_mcp.json` in place (same companion env).
2. Keep every curated request MCP-exposed unless intentionally demoted.
3. Update [`examples/README.md`](../../examples/README.md) coverage vs gaps.
4. Extend `PROTECTED_STRETCH_JIRA_MCP_OPERATIONS` in
   `tests/test_example_fixtures.py` only when a newly approved protected
   workflow needs the same ID-and-operation guarantee; do not rely on the
   count floor alone.
5. Keep companion env keys complete for every `{{ … }}` env reference; retain
   `Authorization: Basic {{ base64(jira_credentials) }}` on every request.
6. Declare every `mcp.request.<name>` (including inside `to_int(...)`) in
   `mcp_params`, unless the request id belongs in
   `FIXED_INPUT_JIRA_MCP_REQUEST_IDS` and intentionally has empty
   `mcp_params`.
7. Change `FIXED_INPUT_JIRA_MCP_REQUEST_IDS` only with an explicit review
   (today: `jira-get-current-user` only; PYPOST-1029 removed
   `jira-list-boards` after pagination parameterization).
8. For board/sprint list tools (`jira-list-boards`,
   `jira-list-board-sprints`, `jira-get-sprint-issues`), keep `maxResults`
   and `startAt` declared as optional (`integer_or_string` + `to_int` in
   query params, `required: false`) with their safe defaults
   (`default: 50` / `default: 0`, PYPOST-1054). Agents may omit either
   argument to get the first 50-item page; explicit values still override
   the default.

### Troubleshooting

| Issue | Resolution |
| ----- | ---------- |
| Count / `expose_as_mcp` fail | Keep ≥ 23 MCP-exposed requests |
| Protected stretch operation fails | Restore the named request ID, HTTP method, and route markers in the curated fixture; do not substitute an unrelated request. |
| Required ids / paths fail | Restore the locked Jira capability named by the diagnostic. |
| Placeholder contract fail | Sample URL/creds only; no real tokens |
| Missing companion key | Add the named key to `jira_cloud.json`, or drop the collection reference |
| Auth convention breach | Restore `Authorization: Basic {{ base64(jira_credentials) }}` |
| Missing `mcp_params` key | Add the named agent input to that request's `mcp_params` |
| Empty `mcp_params` outside allowlist | Declare inputs, or review-add the id to the allowlist |
| Agent-driven without inputs | Same as empty-`mcp_params` outside allowlist; see `request.id` |
| List tool missing maxResults/startAt | Restore optional pagination `mcp_params` (`required: false`, `default: 50`/`0`) and `to_int` query bindings (PYPOST-1029 / PYPOST-1054) |
| Discoverability fragment missing | Restore the named locked substring(s) in the `mcp_description` field of the named request; see `JIRA_MCP_DISCOVERABILITY_SUBSTRINGS` (PYPOST-1048 / PYPOST-1050) |
| Agent lacks Jira tools | Select companion env; keep `expose_as_mcp` |
| No remove-from-sprint tool | Call `jira_move_issues_to_backlog` |
| Delete tool name unknown | MCP name is `jira_delete_sprint` |
| Wrong fixture for workflow | Jira pair for users; `mcp.json` for probes |
| Import order unclear | [`examples/README.md`](../../examples/README.md) |
| Expecting full MCP parity | Read coverage vs gaps (skill-scoped analog) |

## MCP test collection integration (PYPOST-181)

Live Streamable HTTP round-trip tests load exposed tools from the committed MCP test
collection (`examples/collections/mcp.json`) via `tests/helpers/mcp_test_collection.py`.
The harness starts `MCPServerImpl` on an ephemeral port and uses the official MCP Python SDK
(`list_tools`, `call_tool`). Upstream HTTP is mocked through `RequestService` for CI
determinism — same pattern as `tests/test_mcp_server_integration.py`.

| Module | Scope |
| --- | --- |
| `tests/helpers/mcp_test_collection.py` | `mcp_exposed_requests()` plus PYPOST-180 loaders |
| `tests/test_mcp_test_collection_integration.py` | Live `list_tools`, per-tool `call_tool`, request forwarding |

Assertions include expected tool names (`sse_probe_metrics`, `sse_probe_main`), structured
JSON envelopes on `call_tool`, and that the correct collection `RequestData` is passed to
`RequestService.execute`.

Focused run:

```bash
.venv/bin/python -m pytest tests/test_mcp_test_collection_integration.py -v
```

## MCP and metrics test coverage

PYPOST-370 closed the PYPOST-38 debt item for automated MCP tools and metrics tests as
duplicate scope: prior tickets already cover the intent.

| Concern | Module | Level | Notes |
| --- | --- | --- | --- |
| MCP tool Streamable HTTP (`list_tools`, `call_tool`) | `tests/test_mcp_server_integration.py` | Integration | PYPOST-368/551; `RequestService` mocked |
| MCP test collection live round-trip | `tests/test_mcp_test_collection_integration.py` | Integration | PYPOST-181; collection tools, `RequestService` mocked |
| `MCPServerImpl` metrics hooks | `tests/test_mcp_server_impl.py` | Unit | PYPOST-367; `MetricsManager` mocked |
| Product MCP catalog excludes ui_* tools | `tests/test_mcp_server_impl.py` | Unit | PYPOST-953; `list_tools` name guard vs agent sidecar |
| Agent-UI attach host/client + CLI | `tests/test_agent_ui_attach.py` | Unit / IPC | ATTACH-3 / PYPOST-1208; see [Proven vs manual](agent_ui_actions_mcp.md#proven-vs-manual-attach-3--pypost-1208) |
| Metrics `read_resource("metrics://all")` | `tests/test_metrics_manager.py` | Unit | Facade; scrapes `mcp_*_total` after `read_resource` |
| `MetricsRegistry` MCP counters | `tests/test_metrics_registry.py` | Unit | PYPOST-177; pure `track_mcp_*` scrape assertions |
| HTTP `/metrics` scrape endpoint | `tests/test_metrics_server_endpoint.py` | Unit | PYPOST-177; `TestClient` on `MetricsServer` ASGI app |
| `MetricsServer` MCP resource counters | `tests/test_metrics_server_endpoint.py` | Unit | PYPOST-177; success, unknown URI, scrape error paths |
| Shared bind error messages | `tests/test_server_bind.py` | Unit | PYPOST-154; `format_bind_error` / MCP wrapper |
| Metrics server bind / startup signaling | `tests/test_metrics_server_startup.py` | Integration | PYPOST-153; port busy, deferred failure |
| Live HTTP `/metrics` scrape after uvicorn start | `tests/test_metrics_server_integration.py` | Integration | PYPOST-169; real socket bind + urllib GET |
| Live metrics MCP resource round-trip | `tests/test_metrics_server_integration.py` | Integration | PYPOST-563; Streamable HTTP and SSE |
| RequestWidget GUI action counters | `tests/test_request_editor_gui_metrics.py` | Integration | PYPOST-170; Send click + Save/Copy cURL scrape |
| MCP server bind / startup signaling | `tests/test_mcp_server_manager.py` | Integration | PYPOST-556 / PYPOST-1178 / PYPOST-1196; port busy, listen readiness, tool-set restart wait (`_wait_until_port_bindable`), join-timeout restart |
| MCP and metrics bind host fidelity | `tests/test_server_bind_host_integration.py` | Integration | PYPOST-150; `127.0.0.1`, `0.0.0.0`, `localhost`, `::1` |

### Agent-UI attach verification (ATTACH-3 / PYPOST-1208)

Attach proofs (host+client `ui_*`, lifecycle, endpoint override, CLI) live in
`tests/test_agent_ui_attach.py` under `make test`. What is CI-proven versus
accepted manual residual gaps is the matrix in
[agent_ui_actions_mcp.md — Proven vs manual](agent_ui_actions_mcp.md#proven-vs-manual-attach-3--pypost-1208).
Do not invent capability from that table — it documents verification only
(capability: ATTACH-2 / PYPOST-1207).

```bash
make test PYTEST_ARGS='tests/test_agent_ui_attach.py -v'
```

PYPOST-154 verified end-to-end port-in-use handling for both MCP and metrics (closes
PYPOST-20 bind-error debt). Implementation is in PYPOST-556 and PYPOST-153; 154 adds shared
helper tests and documentation.

To prevent native thread-termination crashes and segmentation faults on macOS under Python 3.11+
(tracked in PYPOST-429), the port-busy test cases in `test_metrics_server_startup.py` and
`test_mcp_server_manager.py` are stabilized (PYPOST-716) by using `unittest.mock.patch` to mock
`uvicorn.Server.serve` raising `OSError(errno.EADDRINUSE, ...)`. This avoids uvicorn's complex socket
bind and background thread exit cleanup, while still fully exercising the manager's custom
error signaling and status transition logic.

**Errno portability (PYPOST-1088):** `test_format_mcp_bind_error_addr_in_use`
(`test_mcp_server_manager.py`) and `TestFormatBindError::test_metrics_addr_in_use_message`
(`test_metrics_server_startup.py`) construct a synthetic `OSError("Address already in use")` and
set `exc.errno` directly to exercise `format_bind_error` (`pypost/core/server_bind.py`) /
`format_mcp_bind_error` (`pypost/core/qt/mcp_server.py`). Both previously hardcoded
`exc.errno = 48` — the literal value of
`errno.EADDRINUSE` on macOS/BSD, not on Linux (`98`) or Windows (`WSAEADDRINUSE` is `10048`). Both
now set `exc.errno = errno.EADDRINUSE` (the symbolic `errno` module constant) so the synthetic
exception's `errno` matches the value the OS running the test would actually raise, on every
platform, instead of a value pinned to one OS. When writing a new bind-error test case, always
set `exc.errno` from the symbolic `errno.*` constant (e.g. `errno.EADDRINUSE`,
`errno.EADDRNOTAVAIL`) — never a numeric literal.

Not covered by the above (follow-up debt): integration tests with real outbound HTTP via a
local stub server for request execution paths.

Focused metrics HTTP integration run:

```bash
.venv/bin/python -m pytest tests/test_metrics_server_integration.py::TestMetricsServerHttpIntegration -v
```

Focused metrics MCP resource run:

```bash
.venv/bin/python -m pytest tests/test_metrics_manager.py::TestMetricsManagerMcpResource -v
```

PYPOST-177 component-level metrics tests:

```bash
.venv/bin/python -m pytest tests/test_metrics_registry.py tests/test_metrics_server_endpoint.py -v
```

## Per-test timeouts (mandatory)

Every test must declare an explicit timeout so the suite cannot hang indefinitely. In test
modules, keep the complete import block at the top of the file and assign module-level
`pytestmark` only after all imports. This ordering preserves the timeout policy without
triggering flake8 E402.
Agent rules: [.cursor/lsr/do-testing.md](../../.cursor/lsr/do-testing.md).

### Declaration

Use module-level `pytestmark` (preferred), class-level, or per-function markers. For the
module-level form, import everything first, then assign `pytestmark`:

```python
from pathlib import Path

import pytest

from pypost.core.config import Config

pytestmark = pytest.mark.timeout(30)


def test_config_path(tmp_path: Path) -> None:
    config = Config(tmp_path)
    assert config is not None
```

Do not put `pytestmark` between `import pytest` and later imports, and do not add
`# noqa: E402` to suppress the resulting warnings. Reorder the module so all standard-library,
third-party, and project imports precede `pytestmark`; this is the single repository convention.

Qt / event-loop tests use the default signal-based timeout (do not use `method="thread"`):

```python
pytestmark = pytest.mark.timeout(60)
```

### Recommended tiers

| Test kind | Suggested timeout (seconds) |
| --------- | --------------------------- |
| Pure unit (mocked I/O) | 10–30 |
| Qt widget / presenter | 30–60 |
| Integration / e2e / benchmark | 60–120 |

### Enforcement

[`tests/conftest.py`](../../tests/conftest.py) fails setup for any test without a closest
`timeout` marker. [`pyproject.toml`](../../pyproject.toml) `[tool.pytest.ini_options]` registers
the marker; `pytest-timeout` is installed via `make venv-test`. There is no global default in
`pyproject.toml` — each test module,
class, or function must declare its own timeout.

The `pytestmark`-after-imports ordering (above) is additionally enforced repo-wide by
[`tests/test_lint_pytestmark_e402.py`](../../tests/test_lint_pytestmark_e402.py), which runs
`flake8 --select=E402` over `tests/` and fails if any finding is reported. All test modules,
including `test_examples_modernization.py`, `test_examples_modernization_repro.py`,
`test_ui_library_manager.py`, and `test_ui_library_manager_repro.py`, are compliant
(PYPOST-1233).

### Scoped test-module lint maintenance (PYPOST-1253)

**Overview.** PYPOST-1253 removed the known 16 `F401`, 12 `E501`, and 2 `W293` findings from
these existing test modules without changing test behavior:

- `tests/test_examples_modernization.py`
- `tests/test_examples_modernization_repro.py`
- `tests/test_ui_library_manager.py`
- `tests/test_ui_library_manager_repro.py`

**Architecture and scope.** This is a test-source maintenance boundary only. The four modules
must retain explicit module-level `pytest.mark.timeout(30)` markers, while production code,
runtime behavior, test scenarios, and lint configuration remain unchanged.

**Usage and validation.** Run `make test` to verify the existing test behavior and `make lint`
for the repository quality gate. The current gate checks production sources, test-source
regressions against the legacy baseline described below, and configured documentation checks.

**Configuration impact.** None. Do not add timeout defaults, lint suppressions, or Makefile,
`.flake8`, or pytest configuration changes for this maintenance record.

**Troubleshooting and limitations.** If a scoped module loses its timeout marker, restore the
module-level declaration after its imports. Current `make lint-tests` checks the whole test
tree; accepted legacy occurrences do not authorize additional findings in those files.

```bash
make test
```

Troubleshooting import-order lint failures:

- **E402 on imports below `pytestmark`** — move the assignment below the module's final import.
  Do not silence the finding with `# noqa: E402`.
- **Timeout enforcement fails after reordering** — confirm the module still assigns
  `pytestmark = pytest.mark.timeout(...)`; its position after imports does not change pytest's
  module-level marker behavior.

### Registry test E501 comment wrap (PYPOST-1509)

**Overview.** PYPOST-1509 clears a pre-existing test-lint E501 on an overlong comment in
`tests/test_mcp_server_registry.py` (`test_failed_bind_clears_server_thread_after_worker_exits`).
At base `33d5cb1a`, `make lint` failed with
`tests/test_mcp_server_registry.py:308:101: E501 line too long (111 > 100 characters)`.

**Architecture and scope.** Comment formatting only. Split the Desired-state comment across two
lines so each physical line stays within the 100-character limit. Assertions, fixtures, and
MCP registry production code stay unchanged. No `# noqa`, baseline carve-out, or Makefile /
`.flake8` change belongs to this ticket.

**Usage and validation.**

```bash
make lint
```

Success for this finding means `lint-tests` no longer reports that E501. Broader `make lint`
output may still include unrelated gates; this record covers only the registry comment wrap.

**Troubleshooting.** If E501 returns on that comment, re-wrap at a natural break (for example
after `cleared`) rather than silencing the code. Prefer fixing the source over editing
`test-lint-baseline.json` for a trivially wrappable comment.

### Test-source lint gate (PYPOST-1303)

**Overview and architecture.** `make lint` includes `lint-tests` alongside the existing
production flake8 command and documentation checks. `make check` includes it through `lint`.
The standalone [checker](../../scripts/check_test_lint_baseline.py) runs actual flake8 on
`tests/`, then compares findings with the frozen
[test baseline](../../test-lint-baseline.json). Production lint remains outside that baseline.

```bash
make lint
make lint-tests
make check
```

**Legacy adoption.** The initial inventory contains 409 existing occurrences across 375
identities, with a reason for each allowance. New F401, E501, T201, and other selected findings
fail with their current file, row, column, code, and message. Success prints the accepted
legacy count; it does not mean all historical findings have been corrected.

An identity combines relative test path, code, diagnostic message, and stripped physical
source text. Duplicate counts are significant. Row/column are excluded from identity so
preceding edits can move a finding; F811 `from line N` references are normalized. Identical
replacements or moves with unchanged identity/count cannot be distinguished. Changed source
and additional duplicate occurrences fail, even within a file that has accepted legacy debt.

**Fixing existing debt.** After correcting an accepted finding, lint fails with a fixed-count
message until its stale allowance is removed:

```bash
make lint-tests-prune
make lint
```

Pruning removes only resolved allowances after a valid scan. It refuses new findings and
tool/schema/source failures; remaining reasons and counts are preserved, and the replacement
is atomic. Normal lint never writes the baseline. There is no automatic mode to accept new
debt. Review any deliberate baseline edit under its Jira scope, including tool/configuration
upgrades that change diagnostic identities. Run scans/pruning on a stable checkout.

**Configuration and fixtures.** The dev environment must include flake8 and flake8-print;
the scan explicitly requires the print plugin so T201 cannot silently disappear. Repository
`.flake8` remains at 100 columns with T201 selected. The checker and version-1 baseline are
required assets; missing files are errors. Each entry contains path/code, message/source
fragments of at most 60 characters, a positive count, and a nonempty reason. The flake8 scan
has a 60-second subprocess timeout; local filesystem/process creation must remain responsive.

Isolated Make workspaces receive the real checker/configuration and a valid empty baseline
for their miniature test tree. Their minimal dev project includes flake8-print; original
integration tests continue exercising real dependency installation and lint behavior.

**Troubleshooting.** Correct new findings at their reported location. For resolved legacy
findings, use the prune command rather than retaining stale allowances. Missing baseline,
invalid schema/source path, contradictory/unrecognized output, missing plugin, and tool
launch/timeout errors fail with `Test lint failed:` on stderr. Restore the tracked assets or
refresh dev dependencies through `make install`; do not bypass checking or relax selected
codes. Tool diagnostic changes require deliberate review, not an automatic baseline refresh.

Regression coverage: `tests/test_makefile_test_lint_gate.py` verifies actual Make feedback
offline; `tests/test_test_lint_baseline.py` verifies occurrence counts, ratcheting, schema,
source, and tool failure paths. Both retain explicit timeout markers.

### Strict markers (PYPOST-865)

Default pytest `addopts` includes `--strict-markers`. Unknown custom markers fail
collection with a usage error. Local `make test` / `make test-cov` /
`make test-agent-e2e` and CI inherit the same flag from
`pyproject.toml` — do **not** duplicate `--strict-markers` in workflow YAML.

Registered custom markers today:

| Marker | Purpose |
| ------ | ------- |
| `timeout(seconds)` | Per-test timeout (mandatory; see above) |
| `slow` | Network-heavy / slow integration (excluded from default CI) |
| `agent_e2e` | Agent UI e2e / env-pack scenarios (`make test-agent-e2e`) |

When adding a new custom marker, register it under
`[tool.pytest.ini_options] markers` in `pyproject.toml` in the same change.
Built-in markers (`parametrize`, `usefixtures`, …) do not need registration.
Regression guard: `tests/test_pytest_strict_markers.py` (flag in `addopts` +
required markers registered).

```bash
make test PYTEST_ARGS="tests/test_pytest_strict_markers.py -v"
```

#### Troubleshooting

- **Unknown marker / usage error on collection** — typo or unregistered
  custom mark. Fix the name, or register it under `markers` in
  `pyproject.toml`.
- **Guard fails: missing `--strict-markers`** — restore
  `"--strict-markers"` in `[tool.pytest.ini_options]` `addopts`.
- **Guard fails: missing marker name** — re-add `timeout`, `slow`, or
  `agent_e2e` to the `markers` list.

### PYPOST-400 regression surface

Worker/error-handling and related DI regressions (SSE probe, history flush):

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest \
  tests/test_http_client_sse_probe.py \
  tests/test_history_manager.py \
  tests/test_worker.py \
  tests/test_retry.py \
  tests/test_tabs_presenter.py::TestOnRequestError \
  -v --tb=short
```

When using `HistoryManager` with `tempfile.TemporaryDirectory`, call `hm.flush()` before the
context exits. SSE probe tests must inject `TemplateService()` (or rely on the `HTTPClient`
default from PYPOST-403).

### Env persistence temp-dir fence (PYPOST-1311)

Encrypted environment load is asynchronous: `EnvPresenter.load_environments()` dispatches
`EnvironmentStorageGateway.load_async()` and returns without waiting for the worker. Tests that
patch storage into a `tempfile.TemporaryDirectory` must settle and tear down the presenter
**before** the temp directory exits; otherwise `TemporaryDirectory.cleanup()` / `rmtree` can fail
with `OSError: [Errno 39] Directory not empty` under suite load (often green in isolation).

**Pattern** (keep inside the temp-dir context):

```python
presenter = EnvPresenter(...)
try:
    presenter.load_environments()
    assert presenter.wait_storage_idle(timeout_ms=30_000)
    # product asserts after idle when they depend on settled load
finally:
    presenter.teardown(timeout_ms=5_000)
```

Rules of thumb:

- `wait_storage_idle` proves the gateway is idle; it does **not** replace `teardown()`.
- Put `teardown` in `finally` so assert failures still fence before temp-dir exit.
- Prefer asserting product UI state only after idle when encryption is on (avoids asserting the
  pre-load “No Environment” default while the worker is still running).
- Sync encryption-off scenarios do not leave a gateway worker on the tree; still call `teardown`
  when the presenter owned async-capable lifecycle seams.

Coverage homes:

| Module | Role |
| --- | --- |
| `tests/test_env_persistence_e2e.py` | Named missing-key product scenario (`timeout(120)`) |
| `tests/test_env_persistence_tempdir_cleanup_repro.py` | Durable gated race + cleanup contract (`timeout(60)`) |

Focused Make validation:

```bash
make test PYTEST_ARGS='tests/test_env_persistence_e2e.py \
  tests/test_env_persistence_tempdir_cleanup_repro.py'
```

Lifecycle contract detail:
[Uniform Presenter Teardown Contract — Encrypted EnvPresenter + TemporaryDirectory](presenter_teardown.md#encrypted-envpresenter--temporarydirectory-pypost-1311).
Async routing:
[Async Environment Storage](environment_storage_async.md).

## Parallel Test Execution

`make test` and `make test-cov` run test modules concurrently through the parallel file-level
orchestrator (`scripts/run_parallel_tests.py`, PYPOST-1149). Each `tests/test_*.py` module
executes in an isolated subprocess with its own process session (`start_new_session=True` on
POSIX). Full orchestrator CLI flags, worker pooling, and troubleshooting are documented in
[Parallel Test Runner Orchestrator](parallel_test_runner.md).

### Process group termination and worker timeouts (PYPOST-1306)

When testing process group termination and worker timeout handling (specifically
`test_worker_timeout_terminates_grandchild_process_group` in `tests/test_run_parallel_tests.py`),
worker timeouts must be budgeted to absorb interpreter startup and test discovery overhead.

Under high concurrency or parallel CPU load across multiple worker processes, dispatching a
worker subprocess involves:
1. Spawning the Python interpreter (`subprocess.Popen([sys.executable, "-c", ...])`).
2. Initializing the pytest runtime, loading core plugins, and importing configured extensions.
3. Performing test discovery and collection on the generated test file.
4. Executing the test function, which spawns grandchild processes and writes identifier files.

On an unloaded machine, discovery and startup complete in ~0.2s–0.4s. However, under heavy
parallel CPU load or continuous integration (CI) contention, interpreter initialization latency
can rise to 0.8s–1.2s.

#### Worker timeout budget guidelines

- **Sufficient startup headroom**: Tests exercising worker timeout behavior must allocate
  adequate worker timeout headroom (e.g. `--worker-timeout=3.0` or 4.0s) rather than tight
  thresholds (such as 1.0s or lower). An overly tight timeout causes `SubprocessTestExecutor`
  to trigger `TimeoutExpired` prematurely during pytest discovery before the test payload
  spawns grandchild processes and records PID tracking files, producing false-positive failures
  ([PYPOST-1306](https://pypost.atlassian.net/browse/PYPOST-1306)).
- **Hierarchical timeout margin**: The overall test timeout (`@pytest.mark.timeout(15)`) must
  comfortably exceed the worker timeout plus verification and cleanup overhead (3.0s worker
  timeout + 1.0s post-kill verification deadline = ~4.0s total runtime, safely within 15s).
- **Durable filesystem synchronization**: Child processes writing process state (such as
  `grandchild.pid`) must flush and close files immediately upon process spawn so assertions
  in parent runners observe state deterministically prior to timeout evaluation.

## Collections tree test helpers

Shared fixtures for presenter and `CollectionTreeActions` tests live in
`tests/helpers/collections_tree.py` (`make_collection`, `FakeRequestManager`,
`patch_view_context_menu`, `build_isolated_tree_actions`, etc.). See
[collection_tree_actions.md](collection_tree_actions.md) for the isolated harness.

## Core manager unit tests (PYPOST-252, PYPOST-251)

Automated unit coverage for `RequestManager` and `StateManager` (debt follow-up from
[PYPOST-29](https://pypost.atlassian.net/browse/PYPOST-29)).
[PYPOST-251](https://pypost.atlassian.net/browse/PYPOST-251) closed the original blocker
(missing pytest setup); [PYPOST-252](https://pypost.atlassian.net/browse/PYPOST-252) added
manager tests and this section. Pytest infrastructure (`pyproject.toml`, `Makefile`,
`tests/conftest.py` timeout gate) is the standard entry point for local and CI runs.

| Module | Test file | Scope |
| --- | --- | --- |
| `RequestManager` | `tests/test_request_manager.py` | Create, save, find, reload, get, index consistency |
| `RequestManager` | `tests/test_request_manager_delete.py` | Delete, rename, routing, validation edge cases |
| `StateManager` | `tests/test_settings_persistence.py` | Persistence, no-op saves, coalescing, debounce, flush |

Patterns:

- **RequestManager** — `FakeStorageManager` from `tests/helpers/__init__.py` (in-memory
  collections; no filesystem I/O).
- **StateManager** — isolated config directory via
  `patch("pypost.core.config_manager.user_config_dir")`; debounce tests use `QTest.qWait(350)`
  with the module `qapp` fixture.

Focused run:

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest \
  tests/test_request_manager.py \
  tests/test_request_manager_delete.py \
  tests/test_settings_persistence.py::TestStateManagerPersistence \
  tests/test_settings_persistence.py::test_state_manager_debounced_save_persists_after_timer \
  -v --cov=pypost.core.request_manager --cov=pypost.core.qt.state_manager --cov-report=term-missing
```

## Delete metric unit tests

Collection-tree delete telemetry (`gui_collection_delete_actions_total`) has dedicated
automated tests that assert `MetricsManager.track_gui_collection_delete_action` calls
without live Prometheus scraping.

| Layer | File | Status values |
| --- | --- | --- |
| Confirmation boundary | `tests/test_collection_tree_delete_confirmation.py` | `selected`, `cancelled`, `succeeded` |
| `handle_delete` failures | `tests/test_collection_tree_delete_metrics.py` | `error`, `not_found` |

Both modules cover `collection` and `request` item types. See
[collection_item_delete.md](collection_item_delete.md) for scenario details.

Focused run:

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest \
  tests.test_collection_tree_delete_confirmation \
  tests.test_collection_tree_delete_metrics -v
```

## Coverage threshold

PYPOST-88 introduced a minimum line-coverage gate; PYPOST-432 raised it incrementally toward
the 70% project target.

| Setting | Value |
| --- | --- |
| Enforcement | `--cov-fail-under=70` in `pyproject.toml` `[tool.pytest.ini_options]` `addopts` |
| CI summary display | `THRESHOLD=70` in `.github/workflows/test.yml` |
| Project target | 70% (follow-up when ready) |

Audit current coverage:

```bash
make test-cov
```

Look for `TOTAL ... XX%` and `Required test coverage of 60% reached` in the output. To raise
the threshold, update both `pyproject.toml` `[tool.pytest.ini_options]` and the `THRESHOLD`
variable in `test.yml` together.
See `ai-tasks/PYPOST-88/70-dev-docs.md` for the full procedure.

## Makefile automation tests

Root `Makefile` contracts are validated by modular test suites without touching the repository
`.venv`. In PYPOST-1234, the monolithic `tests/test_makefile.py` was decomposed into focused suites.
In PYPOST-1262, under full-suite parallel load, `tests/test_makefile_lifecycle.py` (13 tests) and
`tests/test_makefile_targets.py` (11 tests) exceeded the 120s worker timeout (`WORKER_TIMEOUT=120`)
due to cumulative virtualenv creation and `pip install` subprocess execution under worker
contention. To guarantee deterministic execution well within the 120s worker timeout, they were
further decomposed into 7 focused files (all with `pytestmark = pytest.mark.timeout(60)`):

- `tests/test_makefile_recipes.py`: static recipe syntax, dependency graphs (`make -p`), lock files.
- `tests/test_makefile_markers.py`: virtualenv marker creation, `clean`, and marker idempotency.
- `tests/test_makefile_stamp_test_idempotency.py`: `.venv-test` stamp invalidation and skip-pip.
- `tests/test_makefile_stamp_otel_idempotency.py`: `.venv-otel` stamp invalidation and skip-pip.
- `tests/test_makefile_install_stamp_contract.py`: `make install` double-stamp touch and contracts.
- `tests/test_makefile_exit_behavior.py`: exit codes on clean, unknown targets, bare-venv lint.
- `tests/test_makefile_target_install_test.py`: tool install, minimal pyproject, test execution.
- `tests/test_makefile_target_filtering.py`: marker filtering, PYTEST_ARGS narrowing, lint.
- `tests/test_makefile_slow_smoke.py`: slow editable install smoke with real `pyproject.toml`.

### Shared Make fixture preparation (PYPOST-1262 / PYPOST-1298 / PYPOST-1413 / PYPOST-1419 / PYPOST-1420)

`SharedVenvManager` in `tests/helpers/shared_venv_manager.py` owns shared-base bootstrap, flock +
budget locking, skeleton publication, readiness state, and workspace materialization.
`tests/makefile_test_helpers.py` keeps fixtures and thin facades
(`_get_shared_base_venv`, `_materialize_prewarmed_venv`, `_venv_ready`, `_build_skeleton`) that
delegate to a lazy process-default manager so existing imports stay stable (PYPOST-1419).

The helpers prepare one shared base virtualenv containing `pytest` and `flake8`, construct a
lightweight `.skeleton` directory template with `.pth` linkage, and then materialize separate
class-scoped `make_workspace` fixtures by copying `.skeleton` in-process via
`shutil.copytree(..., symlinks=True)` (injectable `tree_copier`; fallback to base)
(PYPOST-1420). This replaces the legacy full-environment hardlink copy (`cp -al`) and the
residual per-workspace `cp -a` fork/exec to eliminate NFS latency, spawn overhead, and parallel
materialization timeouts under load.
See [Shared Virtual Environment Materialization](shared_venv_materialization.md) for full design,
manager API, and architectural benchmarks. Treat the published shared base as immutable.

For both `make test` and `make test-cov`, `scripts/run_parallel_tests.py` prepares that base
after discovery and coverage validation, before submitting any workers. Preparation runs in a
fresh subprocess using the configured Python interpreter and repository working directory;
it does not import conftest or collect tests. The hook runs when the helper exists and discovery
selects at least one `tests/test_makefile_*.py` file directly inside the repository's `tests/`
directory. Contract-only Makefile selections may therefore warm the base too. Unrelated
selections and copied runners in helper-free workspaces skip preparation. Future fixture
consumers outside this filename family must extend the selection rule.

`_get_shared_base_venv(preparation_budget=20)` retains its helper API and delegates to
`SharedVenvManager.ensure_ready`. Its base is
`<tempfile.gettempdir()>/pypost_shared_base_venv_<major.minor>/.venv` (normally under `/tmp`).
Readiness requires both `.initialized-<major.minor>` and `bin/python`. A new base publishes the
marker only after interpreter creation, package installation, successful `pytest`/`flake8`
imports, and lightweight `.skeleton` template generation via `build_skeleton`. Owned readiness
lives on the manager instance (`resolved_base`); a missing on-disk component clears that state
(`clear_readiness` / failed validation) and triggers bounded recovery. There is no module-level
mutable path cache as the readiness source of truth.

One monotonic deadline covers lock waiting and all bootstrap stages. The manager polls an
exclusive nonblocking `fcntl.flock` in intervals of at most 50 ms, then checks readiness again
under the lock so only one competing caller builds. Incomplete bases are removed before
rebuilding while holding the lock. Failure leaves readiness unpublished and releases the lock;
the next invocation can retry. Workspace materialization removes incomplete destinations before
copying and after a failed copy, allowing a later attempt to start cleanly.

| Operation | Preparation budget | Process cleanup allowance |
| --- | --- | --- |
| Runner cold preparation | 90 seconds across lock, creation, install, validation | 5 seconds |
| Ordinary helper call | 20 seconds across lock and bootstrap | 5 seconds |
| Workspace skeleton copy | 20 seconds soft post-copy deadline (`copy_timeout`) | N/A (in-process; no process group) |

The runner watchdog is 95 seconds. Helper and runner **bootstrap** failures terminate prerequisite
process groups, including descendants, before returning failure. Workspace population is
in-process and fails closed after `rmtree` of a partial target (no SIGKILL path). These
preparation budgets are fixed implementation settings; they do not change `pytest.mark.timeout`,
worker concurrency, or the Make `WORKER_TIMEOUT` default of 120 seconds. Cold preparation
precedes worker execution; workspace materialization still consumes the existing fixture/test
deadline. Network or local filesystem delays can exhaust a preparation budget; successful
completion is not guaranteed.

#### Usage and troubleshooting

Run fixture and runner regressions through the standard Make targets:

```bash
make test PYTEST_ARGS='tests/test_shared_venv_manager.py tests/test_makefile_shared_readiness.py tests/test_shared_venv_extreme_concurrency.py tests/test_run_parallel_tests.py'
make test PYTEST_ARGS='tests/test_makefile_markers.py tests/test_makefile_stamp_test_idempotency.py'
make test-cov PYTEST_ARGS='tests/test_makefile_markers.py'
```

On a preparation failure, the runner returns a nonzero failure summary with
`fixture_preparation`, writes the configured JSON report, and dispatches zero workers. Inspect
the captured stage, shared path, budget, and subprocess stderr before retrying:

- **Lock deadline:** check for another active Make fixture preparation using the reported base;
  let that run finish or stop it through its owning runner, then repeat the Make command.
- **Creation or installation failure:** check temporary-directory permissions, disk space, and
  the package-service/network diagnostic in stderr. Restore the dependency service or local
  resource and retry; the helper rebuilds an incomplete base under the lock.
- **Validation or stale readiness:** check the reported interpreter and marker paths. Missing
  components trigger automatic rebuild on the next call; a marker alone is insufficient. Avoid
  manually publishing a marker or mutating a ready shared base.
- **Materialization failure:** inspect the workspace path and `RuntimeError` diagnostic
  (`source=skeleton|base`, optional `elapsed=` on soft deadline). Check temporary-directory
  permissions, disk space, and whether the skeleton/base path still exists and is readable.
  Correct that condition and repeat the Make command; the failed partial `.venv` is removed
  automatically.

Keep the existing test deadlines and worker settings when investigating prerequisite failures.
`tests/test_shared_venv_manager.py` covers manager ownership and injected-collaborator stages;
`tests/test_makefile_shared_readiness.py` covers contention, stale readiness, cumulative
deadlines, retry, partial copies, descendant cleanup, and parallel load budget.
`tests/test_shared_venv_extreme_concurrency.py` (PYPOST-1422) stresses 16+ concurrent
`materialize` calls under simulated disk latency. Runner regressions cover ordering,
fail-closed dispatch, coverage preparation, and selection exclusions.

### Offline missing-runner checks (PYPOST-1299)

`tests/test_pytest_exit_policy.py` tests the real `make test` and `make test-cov` guards
in temporary workspaces without `scripts/run_parallel_tests.py`. Its
`_prepare_missing_runner_workspace` helper copies the Makefile, writes minimal project
metadata, and links `.venv/bin/python` to the current `sys.executable`. It then writes
`.initialized-<major.minor>` and both `.venv-test-<major.minor>` and
`.venv-otel-<major.minor>` stamps, after the metadata and initialization marker. This
pre-readied negative fixture needs no dependency installation or shared-base preparation;
it exercises early rejection rather than validating a usable installed environment.

Both checks retain the real Make diagnostic (`parallel runner unavailable`) and nonzero
exit assertions. Coverage cleanup must remove root `.coverage.*` fragments while preserving
the root `.coverage` file and nested fragments. The original 75-second test markers and
60-second subprocess bounds remain unchanged. The companion offline repro rejects preparation
subprocesses and missing/stale prerequisites before delegating exactly one real Make target;
its own limits are a 20-second test timeout and a 10-second subprocess bound.

```bash
make test WORKERS=1 PYTEST_ARGS='tests/test_pytest_exit_policy.py -q'
make test WORKERS=1 PYTEST_ARGS='tests/test_pytest_exit_policy_offline_repro.py -q'
```

If a negative check attempts bootstrap or installation, inspect its temporary workspace:
the linked interpreter must exist, and both extra stamps must be at least as new as
`pyproject.toml` and the initialization marker. Write metadata first and readiness stamps last;
do not run a real install to repair this fixture. The offline repro reports the missing or
stale prerequisite before Make can install dependencies. For positive installation coverage,
use the existing Makefile installation suites and `make test-slow` instead.

Shared static parsers for `##` help lines and target recipe bodies live in
`tests/makefile_contract_helpers.py` (`makefile_target_help_comment`,
`makefile_target_recipe_body`) — use them when adding make-entry contract locks (PYPOST-937).
Shared workspace fixtures (`make_workspace`, `make_workspace_full_deps`), pyproject seed
generators, and subprocess execution wrappers live in `tests/makefile_test_helpers.py`
(PYPOST-1234). Unit coverage: `tests/test_makefile_contract_helpers.py`. Scope is split across
tasks to avoid duplicate fixtures:

| Task | Scope |
| ---- | ----- |
| [PYPOST-274] | Makefile marker lifecycle, dependency chains, exit codes |
| [PYPOST-277] | Smoke for `venv`, `install`, `test`, `lint` (closed with PYPOST-274) |
| [PYPOST-307] | Implementation slice: marker lifecycle, `make -p` chains, lint failure |
| [PYPOST-310] | Implementation slice: execution smoke for install/test/lint exit codes |
| [PYPOST-559] | Optional slow `make install` with real `pyproject.toml` in isolated workspace |
| [PYPOST-279] | Pytest exit code `5` (no tests collected) policy in `make test` and CI |
| [PYPOST-800] | Smoke for `make help` non-empty output (PYPOST-794 follow-up) |
| [PYPOST-861] | Smoke for `make test-agent-e2e` (deps, help, recipe, marker selection) |
| [PYPOST-872] | `venv-test` prerequisite on `test` / `test-slow` / `test-agent-e2e` |
| [PYPOST-873] | Deferred CI cost trim; dual-run docs + workflow lock |
| [PYPOST-907] | Evidence revisit; continued DEFER after CI duration evidence |
| [PYPOST-930] | ENABLE threshold revisit; continued DEFER (threshold not met) |
| [PYPOST-908] | Lock discoverable CI duration / overlap timing notes (cite 907) |
| [PYPOST-931] | Actions refresh script + Makefile target for overlap evidence |
| [PYPOST-874] | ENABLE agent-e2e failure artifact upload + doc/workflow lock |
| [PYPOST-909] | ENABLE main test matrix failure artifact upload + lock |
| [PYPOST-910] | Explicit `retention-days: 14` on failure artifact uploads |
| [PYPOST-911] | DEFER live Artifacts UI proof; procedure + doc lock |
| [PYPOST-928] | Shared `workflow_job_block` helper for CI workflow YAML contract tests |
| [PYPOST-905] | Stamp/cache `venv-test` / `venv-otel`; skip pip when extras current |
| [PYPOST-929] | Contract: `make install` touches both extra stamps |
| [PYPOST-906] | `lint` depends on `venv-test` (like `typecheck`); `run` stays marker-only |
| [PYPOST-932] | Contract: `typecheck` depends on marker + `venv-test` (peer lock) |
| [PYPOST-937] | Shared Makefile help/recipe parse helpers for make-entry contract locks |
| [PYPOST-938] | KEEP 873-style packaging doc locks; revisit criteria documented |
| [PYPOST-954] | Shared `packaging_doc_lock` helper; UI-action MCP packaging locks hardened |
| [PYPOST-1234] | Split monolithic test_makefile.py into focused suites and budget timeouts |
| [PYPOST-1262] | Decompose lifecycle/targets into 7 files + pre-warmed venv caching |
| [PYPOST-1363] | PEP 8 E302 formatting compliance in minimal seeded test fixtures |

[PYPOST-274]: https://pypost.atlassian.net/browse/PYPOST-274
[PYPOST-277]: https://pypost.atlassian.net/browse/PYPOST-277
[PYPOST-307]: https://pypost.atlassian.net/browse/PYPOST-307
[PYPOST-310]: https://pypost.atlassian.net/browse/PYPOST-310
[PYPOST-559]: https://pypost.atlassian.net/browse/PYPOST-559
[PYPOST-279]: https://pypost.atlassian.net/browse/PYPOST-279
[PYPOST-800]: https://pypost.atlassian.net/browse/PYPOST-800
[PYPOST-861]: https://pypost.atlassian.net/browse/PYPOST-861
[PYPOST-872]: https://pypost.atlassian.net/browse/PYPOST-872
[PYPOST-873]: https://pypost.atlassian.net/browse/PYPOST-873
[PYPOST-874]: https://pypost.atlassian.net/browse/PYPOST-874
[PYPOST-905]: https://pypost.atlassian.net/browse/PYPOST-905
[PYPOST-929]: https://pypost.atlassian.net/browse/PYPOST-929
[PYPOST-906]: https://pypost.atlassian.net/browse/PYPOST-906
[PYPOST-932]: https://pypost.atlassian.net/browse/PYPOST-932
[PYPOST-937]: https://pypost.atlassian.net/browse/PYPOST-937
[PYPOST-907]: https://pypost.atlassian.net/browse/PYPOST-907
[PYPOST-930]: https://pypost.atlassian.net/browse/PYPOST-930
[PYPOST-908]: https://pypost.atlassian.net/browse/PYPOST-908
[PYPOST-931]: https://pypost.atlassian.net/browse/PYPOST-931
[PYPOST-909]: https://pypost.atlassian.net/browse/PYPOST-909
[PYPOST-910]: https://pypost.atlassian.net/browse/PYPOST-910
[PYPOST-911]: https://pypost.atlassian.net/browse/PYPOST-911
[PYPOST-928]: https://pypost.atlassian.net/browse/PYPOST-928
[PYPOST-938]: https://pypost.atlassian.net/browse/PYPOST-938
[PYPOST-954]: https://pypost.atlassian.net/browse/PYPOST-954
[PYPOST-1234]: https://pypost.atlassian.net/browse/PYPOST-1234
[PYPOST-1262]: https://pypost.atlassian.net/browse/PYPOST-1262
[PYPOST-1363]: https://pypost.atlassian.net/browse/PYPOST-1363

| Area | What is checked |
| ---- | ---------------- |
| Marker lifecycle | `make venv` creates marker; `make clean` removes `.venv`; idempotent `venv` |
| Dependency chain | `install` depends on marker only; pytest targets depend on marker + `venv-test` + `venv-otel`; `lint` and `typecheck` depend on marker + `venv-test` (906/932); `run` marker-only |
| Extra stamps | Skip pip when stamp current; install when missing/stale; alias→stamp; stamp→marker+pyproject (905); `install` touches both stamps (929) |
| Exit behavior | `clean`/`venv` succeed; unknown targets fail; bare venv succeeds `lint` via `venv-test`; `make test` succeeds via `venv-test` |
| Target execution | Tools install; `install` succeeds; `test`/`lint` run; `make test` excludes slow |
| Slow install smoke | `make install` with real `pyproject.toml` succeeds; post-install pydantic + `pypost.version` sanity; marked `@pytest.mark.slow` |
| Slow smoke seed contract | Isolated workspace seed mirrors packaging metadata from committed `pyproject.toml` (dynamic version attr, readme), not only dependency pins (PYPOST-943) |
| Help output | `make help` exits 0 and prints non-empty stdout (PYPOST-800) |
| Agent e2e target | deps (`venv-test` + `venv-otel`), help listing, recipe marker, selection smoke (861/872) |
| Parallel budget & bounds | Modular test bounds, venv cache, timeouts (PYPOST-1234 / PYPOST-1262) |
| Minimal fixture seeding | E302 compliance in seeded tests; empty baseline (PYPOST-1363) |

### Packaging doc lock strategy (PYPOST-922 / PYPOST-938 / PYPOST-954)

Packaging discoverability is guarded by **873-style substring / token locks**
— not structured doc schema or semantic asserts. Shared assertion helpers live
in `tests/helpers/packaging_doc_lock.py` ([PYPOST-954](https://pypost.atlassian.net/browse/PYPOST-954));
contract modules must import from that helper (locked by
`tests/test_packaging_doc_lock_helper.py`).

[PYPOST-938](https://pypost.atlassian.net/browse/PYPOST-938) assessed churn on
broader agent e2e locks since [PYPOST-922](https://pypost.atlassian.net/browse/PYPOST-922)
and chose **KEEP** substring strategy with documented revisit triggers.
[PYPOST-954](https://pypost.atlassian.net/browse/PYPOST-954) assessed UI-action
MCP packaging locks since [PYPOST-918](https://pypost.atlassian.net/browse/PYPOST-918)
(also low churn) and **HARDENED** via the shared helper when a second
doc-lock module made DRY pressure real (938 trigger #3).

| Module | Locked docs | Tokens (examples) |
| --- | --- | --- |
| `tests/test_agent_e2e_broader_packaging_doc.py` | `agent_e2e.md`, `agent_golden_e2e.md`, `testing.md` | `PYPOST-922`, `beyond golden`, `primary packaging`, `make test-agent-e2e`, `PYTEST_ARGS` |
| `tests/test_ui_actions_mcp_packaging_doc.py` | `ui_actions.md`, `mcp_integration.md`, `mcp_trust_model.md` | `PYPOST-918`, `out-of-process`, `packaging path`, `MCPServerImpl`, no-mix tuple (`never mount`, …) |
| `tests/test_makefile_recipes.py` (`TestAgentE2eTargetRecipe`, help cross-check) | Makefile `test-agent-e2e` | `broader`, `beyond golden`, marker default ≠ golden-only |

When editing locked prose, **preserve the tokens** above (case-insensitive
where the test uses `case_insensitive=True`). Rephrasing without tokens will
fail the contract suite — that is intentional for discoverability debt.

**Revisit / semantic HARDEN triggers** (open a new Debt story if **any two**
occur within one sprint):

1. ≥2 lock-test edits required **only** for prose rephrasing (not new
   packaging semantics) within 90 days.
2. ≥1 false failure from substring mismatch on an otherwise correct doc update.
3. A third packaging doc-lock module copies token blocks instead of extending
   `tests/helpers/packaging_doc_lock.py` (consider schema/section asserts only
   after helper DRY is exhausted).

Focused runs:

```bash
make test PYTEST_ARGS='tests/test_agent_e2e_broader_packaging_doc.py \
  tests/test_makefile_recipes.py::TestAgentE2eTargetRecipe \
  tests/test_makefile_recipes.py::TestHelpTarget -v'

make test PYTEST_ARGS='tests/test_ui_actions_mcp_packaging_doc.py tests/test_packaging_doc_lock_helper.py -v'
```

### CI workflow contract helpers (PYPOST-928)

Workflow/doc lock tests slice named jobs from `.github/workflows/test.yml` to assert upload
wiring, composite `uses:`, retention keys, and similar substrings. Use the shared helper instead
of copying local `_job_block` heuristics:

| Module | Role |
| --- | --- |
| `tests/helpers/ci_workflow_yaml.py` | `workflow_job_block(text, job_id, *, workflow_path=None)` |
| `tests/test_ci_workflow_yaml_helper.py` | Unit tests + import contract for consumer modules |

The helper validates the top-level `jobs` mapping with `yaml.safe_load`, confirms the job key
exists, then extracts the raw job text block (scoped to the `jobs:` section) for grep-style
assertions. New CI locks should import:

```python
from tests.helpers.ci_workflow_yaml import workflow_job_block

block = workflow_job_block(
    workflow_text,
    "my-job",
    workflow_path=path_to_test_yml,
)
```

Focused run:

```bash
make test PYTEST_ARGS='tests/test_ci_workflow_yaml_helper.py tests/test_ci_*.py tests/test_agent_e2e_ci_*.py -v'
```

### Python interpreter decoupling (PYPOST-718)

To ensure Makefile integration tests are robust and decoupled from system-level environment
differences, all test-spawns of `make` explicitly override the `PYTHON` variable with the active
interpreter executing the tests (i.e., `PYTHON=sys.executable`). This forces `make` to create
the virtual environment and markers with the exact matching Python version, preventing version
mismatch failures in environments where the system-default `python3` differs from the `pytest`
runner's interpreter.

### Test fixtures and isolated workspaces (PYPOST-1363)

Makefile integration test suites (`tests/test_makefile_*.py`) execute GNU Make targets within
an isolated `tmp_path` with a copied `Makefile`, minimal `tests/test_noop.py`, and
`pypost/__init__.py` to verify build behavior without mutating the repository workspace or its
`.venv`. The shared fixture `make_workspace` in `tests/makefile_test_helpers.py` initializes
these environments via `_seed_minimal_project`, which creates a minimal project containing:
- A copied root `Makefile`
- A package stub `pypost/__init__.py`
- Test linting scripts and configuration (`scripts/check_test_lint_baseline.py`, `.flake8`)
- An empty baseline registry `test-lint-baseline.json` (`{"version": 1, "entries": []}`)
- A minimal test stub `tests/test_noop.py`

#### Fixture seeding conventions and PEP 8 E302 formatting

All seeded test files in isolated workspaces—both the default test stub `tests/test_noop.py`
generated by `_seed_minimal_project` and dynamic test files generated in test methods—must
strictly adhere to PEP 8 formatting rules. Specifically, pycodestyle / flake8 rule E302 requires
two blank lines preceding top-level functions and classes.

In dynamically seeded test files (such as string literals written to test modules in temporary
directories), two blank lines must be provided using three consecutive newlines (`\n\n\n`)
between module-level assignments or imports and top-level definitions:

```python
(tests_dir / "test_noop.py").write_text(
    "import pytest\n\npytestmark = pytest.mark.timeout(10)\n\n\n"
    "def test_noop() -> None:\n    assert True\n",
    encoding="utf-8",
)
```

Because isolated workspaces seed an empty baseline (`{"version": 1, "entries": []}`), any
formatting violation in seeded test files—such as having only a single blank line (`\n\n`) before
a top-level function—triggers an unbaselined finding during `make lint` or `make lint-tests`:

```
tests/test_noop.py:5:1: E302 expected 2 blank lines, found 1
```

The test-source lint baseline gate (`scripts/check_test_lint_baseline.py`) operates fail-closed,
exiting with status 1 upon detecting any unbaselined finding. All seeded test files in isolated
workspaces must provide 2 blank lines (`\n\n\n`) preceding top-level functions and classes to pass
the standard test-source lint baseline gate with zero unbaselined findings.

#### Fast contract guard and verification

To ensure minimal seeded fixtures never regress into emitting lint violations, a fast contract
test in `tests/test_makefile_install_seed_contract.py` validates compliance directly:

```python
def test_seed_minimal_project_conforms_to_flake8(tmp_path: Path) -> None:
    helpers._seed_minimal_project(tmp_path)
    findings = gate.run_flake8(tmp_path)
    assert findings == []
```

Run the contract test and associated Make integration tests via:

```bash
make test PYTEST_ARGS='tests/test_makefile_install_seed_contract.py \
  -k test_seed_minimal_project_conforms_to_flake8'
make test PYTEST_ARGS='tests/test_makefile_exit_behavior.py \
  tests/test_makefile_target_filtering.py'
```

### Slow smoke isolated workspace seed (PYPOST-943)

The slow install smoke (`make_workspace_full_deps` in `tests/makefile_test_helpers.py`, executed
in `tests/test_makefile_slow_smoke.py`) copies the
**committed** `pyproject.toml` into an isolated `tmp_path` and runs `make install` there.
Both the fixture and the fast seed-contract tests assemble that workspace via
`_materialize_slow_smoke_workspace` (Makefile copy, `pyproject.toml` copy, then
`_seed_installable_package`) so assembly steps cannot drift between slow and fast guards.
Dependency pins alone are not enough: setuptools resolves **dynamic metadata** from that
manifest at build time. The seed must therefore mirror install-time packaging artifacts, not
only the dependency list.

| `pyproject.toml` field | Seed requirement |
| --- | --- |
| `[tool.setuptools.dynamic] version.attr` | `pypost/version.py` with `__version__` (copied from repo) |
| `[project] readme` | `README.md` on disk (copied from repo) |
| `[project.scripts]` | Entry-point module files and parent `__init__.py` stubs (PYPOST-964) |
| `[project] license-files` / `[tool.setuptools] license-files` | Listed license files on disk |
| `[tool.setuptools.package-data]` | Files matching declared globs under the package dir |
| `[tool.setuptools.packages.find]` | Minimal `pypost/` package dir (`__init__.py` stub) |

`_seed_installable_package` materializes the version and readme files atop the existing stub
from `_seed_minimal_project`. A **fast contract guard** in
`tests/test_makefile_install_seed_contract.py` parses committed `pyproject.toml` and asserts
the seed includes those paths before any network install — so future dynamic metadata changes
fail in the default `make test` matrix instead of only in the 1–3 minute slow smoke job.

#### Minimum `pypost/` tree policy (PYPOST-963)

Slow smoke uses a **stub package**, not a full mirror of the repository `pypost/` tree.
Editable install metadata resolution only needs package discovery plus the dynamic version
module and readme file — not application subpackages such as `pypost/core/` or `pypost/ui/`.

| Location | Policy |
| --- | --- |
| `pypost/__init__.py` | Empty stub from `_seed_minimal_project` |
| `pypost/version.py` | Copied from repo (PYPOST-808 single version source) |
| `pypost/agent/**` | Stub modules for `[project.scripts]` entry points only (PYPOST-964) |
| `README.md` (workspace root) | Copied from repo |
| Other `pypost/**` paths | **Excluded** unless packaging requires them at install time |

The canonical stub file set is `SLOW_SMOKE_MINIMUM_PYPPOST_FILES` in
`tests/makefile_test_helpers.py` (currently `__init__.py`, `version.py`, and script entry-point
stubs under `pypost/agent/`). `_required_seed_paths_from_pyproject` derives workspace-root and
out-of-tree install artifacts (readme, license files, package-data);
`test_slow_smoke_seed_materializes_minimum_pypost_tree` asserts the `pypost/` stub shape exactly
— catching under-seeding and accidental full-tree copies.

When adding new dynamic or install-time paths to `pyproject.toml`, extend the seed helper,
`SLOW_SMOKE_MINIMUM_PYPPOST_FILES` (if under `pypost/`), and the contract parser together;
see `ai-tasks/PYPOST-943/20-architecture.md` § Packaging fields the seed must satisfy.

#### Pre-warmed dependency linking (PYPOST-1360)

To keep packaging installation testing fast and deterministic, the `make_workspace_full_deps`
fixture in `tests/makefile_test_helpers.py` pre-warms the isolated workspace virtual environment
(`workspace/.venv`) and links the host `.venv` site-packages directory via a `_host_deps.pth` file
when present (`REPO_ROOT / ".venv" / "lib" / f"python{PYTHON_VERSION}" / "site-packages"`).

Because the slow install smoke exercises `make install` (`pip install -e ".[dev,otel]"`), pip
resolves all project dependencies. In an unlinked clean environment, downloading heavyweight
third-party wheels (such as `PySide6` and its binaries, exceeding 700 MB) across public network
connections routinely exceeds the 180-second test timeout budget. By linking the host site-packages
via `_host_deps.pth`, pip recognizes heavyweight dependencies as already satisfied without remote
downloads, ensuring predictable execution under 30 seconds and staying comfortably within the 180s
test timeout budget. Meanwhile, the fixture still verifies the real editable package installation
for `pypost` and post-install import sanity directly within the isolated workspace.

#### Post-install sanity (PYPOST-559, PYPOST-966)

After `make install` succeeds in the slow smoke workspace, `TestSlowInstallSmoke` runs each
snippet in `POST_INSTALL_SANITY_SNIPPETS` (`tests/makefile_test_helpers.py`) via
`_assert_post_install_sanity` against `.venv/bin/python`:

| Snippet purpose | Check |
| --- | --- |
| Core dependency | `import pydantic` (PYPOST-559) |
| Installed package | `import pypost.version as v; assert v.__version__` (PYPOST-966) |

The version-module read verifies the installed `pypost` package without importing Qt/UI
subpackages. A fast contract guard
(`test_post_install_sanity_includes_pypost_version_read` in
`tests/test_makefile_install_seed_contract.py`) asserts the snippet list includes a pypost
check so policy cannot regress without a default-matrix failure.

Focused contract run:

```bash
make test PYTEST_ARGS='tests/test_makefile_install_seed_contract.py -v'
```

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest \
  tests/test_makefile_recipes.py tests/test_makefile_markers.py \
  tests/test_makefile_stamp_test_idempotency.py \
  tests/test_makefile_stamp_otel_idempotency.py \
  tests/test_makefile_install_stamp_contract.py \
  tests/test_makefile_exit_behavior.py \
  tests/test_makefile_target_install_test.py \
  tests/test_makefile_target_filtering.py -v
```

Slow install smoke (network-heavy; excluded from default `make test` and main CI job):

```bash
make test-slow
# or
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/test_makefile_slow_smoke.py -m slow -v
```

CI runs fast tests on every push/PR (Python 3.11 and 3.13). Default pytest
(`pyproject.toml` `[tool.pytest.ini_options]` `addopts`) and `make test` exclude `-m slow`. A
separate `make-install-smoke` job in
`.github/workflows/test.yml` runs `-m slow` Makefile tests on Python 3.11.
That job uses the same composite action `.github/actions/install-qt-egl-runtime` as the
main `test` matrix and `agent-e2e` before pytest collection (GUI test modules and `qapp`
still load PySide6; conftest alone no longer eager-imports — PYPOST-926). Parity is locked by
`tests/test_ci_make_install_smoke_qt_runtime.py`: all three jobs must reference the
composite, inline duplicate apt blocks are forbidden, and `_expected_qt_egl_packages()`
parses `.github/actions/install-qt-egl-runtime/action.yml` as the sole authoritative
package source (PYPOST-925 — no hardcoded frozenset in the test module).
Job `agent-e2e` runs `make install && make test-agent-e2e` on Python 3.11
(PYPOST-861 env-pack make gate; see [agent_e2e.md](agent_e2e.md)).

### Agent e2e CI double-run (PYPOST-873 / PYPOST-907 / PYPOST-930) — DEFER

On Python **3.11**, agent e2e / env-pack tests run in both the main `test`
matrix (`-m "not slow"`) and the dedicated `agent-e2e` job. That
**intentional double-run** is kept: the dedicated job proves
`make test-agent-e2e`; the matrix keeps multi-version coverage (3.11 +
3.13). [PYPOST-873](https://pypost.atlassian.net/browse/PYPOST-873)
**DEFER**red a cost trim; [PYPOST-907](https://pypost.atlassian.net/browse/PYPOST-907)
reviewed **CI duration evidence** and chose **DEFER after evidence** —
overlap is measurable but not wall-clock painful (see below).
[PYPOST-930](https://pypost.atlassian.net/browse/PYPOST-930) re-assessed the
**ENABLE threshold** and chose **continued DEFER** — **ENABLE threshold not
met** (checklist below).

#### CI duration evidence (Actions, 2026-08-01)

Timing notes (job durations / overlap cost) for the intentional double-run —
published under PYPOST-907 and discoverable via
[PYPOST-908](https://pypost.atlassian.net/browse/PYPOST-908). Do not invent
replacement numbers; refresh automation lives under
[PYPOST-931](https://pypost.atlassian.net/browse/PYPOST-931).

#### Refresh procedure (PYPOST-931)

Maintainers update the committed table below with **honest Actions timings**
only — the script prints fresh numbers; a human reviews and pastes into this
section (no auto-commit).

```bash
make refresh-ci-duration-evidence
# optional: GITHUB_TOKEN=... for higher API rate limits
# direct: .venv/bin/python scripts/refresh_ci_duration_evidence.py
```

1. Run `make refresh-ci-duration-evidence` (needs network; queries
   `koctep/pypost` workflow `Tests` for completed runs with job `agent-e2e`).
2. Copy the markdown table from stdout into **CI duration evidence** below;
   adjust the narrative sentence (`n=…`, fetch date) to match the sample.
3. Re-read overlap interpretation (wall clock vs billable 3.11 redundancy).
4. Run `make check-ci-duration-evidence` to verify this procedure stays
   documented; run `make test PYTEST_ARGS='tests/test_refresh_ci_duration_evidence.py -v'`
   for the wiring lock.

From completed `Tests` workflow runs on `koctep/pypost` that include job
`agent-e2e` (n=2 in a 15-run window):

| Run | Main `test` 3.11 | Job `agent-e2e` |
| --- | --- | --- |
| #21 | ~11.8m total; pytest step ~670s | ~3.6m total; `make test-agent-e2e` ~172s |
| #20 | ~7.4m | ~1.6m |

Wall clock is dominated by the main matrix; `agent-e2e` finishes in
parallel (~1.6–3.6m), so a trim would not shorten PR feedback in these
samples. Pack collect size locally: **82** tests (`agent_e2e and not slow`;
was 64 at PYPOST-907). Overlap cost: measurable 3.11 billable redundancy
(~172s dedicated pack step in run #21) while the same marker set also runs
in main pytest — not wall-clock painful at this sample size.

#### ENABLE threshold checklist (PYPOST-930, 2026-08-01)

| Trigger | Bar | Status |
| --- | --- | --- |
| Dedicated pack step | ≥6m across ≥3 recent green runs | **Not met** — n=2; max ~172s (~2.9m) |
| Maintainer pain | Painful double failures / queue cost | **Not met** — no report |
| Pack size + domination | ≥120 tests and main pytest pack-dominated | **Not met** — 82 collected; main pytest ~670s total |

**Decision:** **continued DEFER** — **ENABLE threshold not met**. Do not
exclude `agent_e2e` from the main matrix until a future revisit satisfies
the bar. An ENABLE trim must preserve 3.13 agent e2e coverage (expand
`agent-e2e` to a matrix) and update
`tests/test_agent_e2e_ci_double_run_doc.py`.

**Revisit when** (ENABLE threshold): dedicated `make test-agent-e2e` step
sustained ≥ 6 minutes across ≥3 recent green runs; or maintainers report
painful double failures / queue cost; or pack collect size sustained ≥ 120
**and** main pytest is clearly pack-dominated.

### Agent e2e failure artifact CI upload (PYPOST-874 / PYPOST-909) — ENABLE

When job `agent-e2e` fails, GitHub Actions uploads `artifacts/agent_e2e/`
(PYPOST-860 masked dumps) as artifact `agent-e2e-failure-artifacts`
(`if: failure()`, `if-no-files-found: ignore`). When a main `test` matrix
cell fails, the same path is uploaded as
`agent-e2e-failure-artifacts-${{ matrix.python-version }}` (PYPOST-909).
Both uploads set `retention-days: 14` (PYPOST-910). Download from the
run’s Artifacts UI within that window. Live UI proof of a downloadable
dump is **DEFER**red (PYPOST-911) until a qualifying red run exists —
see [agent_e2e_failure_artifacts.md](agent_e2e_failure_artifacts.md)
§ Live Artifacts UI proof for what to capture and
`ai-tasks/PYPOST-911/live-proof-notes.md`. Details:
[agent_e2e_failure_artifacts.md](agent_e2e_failure_artifacts.md).
`tests/test_agent_e2e_ci_failure_artifacts.py` checks both upload jobs, retention,
proof instructions and recapture notes (PYPOST-874, 909, 910, 911 and 933).

## CI dependency caching (PYPOST-311)

Both CI jobs use `actions/setup-python@v5` with `cache: pip` and an explicit
`cache-dependency-path` listing `pyproject.toml`, `requirements.in`, `requirements.txt`,
`requirements-dev.in`, and `requirements-dev.txt`. The cache stores downloaded pip wheels under
the runner home directory and restores them before dependency installation.

| Aspect | Behavior |
| --- | --- |
| **Cache key** | OS + Python version + SHA-256 hash of `pyproject.toml` and all four requirements files |
| **Invalidation** | Any edit to a lock or source file produces a new key (cold install) |
| **Scope** | Main `test` matrix (3.11, 3.13), `make-install-smoke` (3.11), `agent-e2e` (3.11), `security-audit`, `check-license-inventory`, `check-lock`, and `check-lock-dev` |
| **Local dev** | `make install` uses Makefile `.venv`; GitHub cache applies to CI only |

The slow install smoke runs `make install` in an isolated `tmp_path` workspace; pip still
reuses cached wheels from the restored `~/.cache/pip` on the runner.

Verify cache behavior in the GitHub Actions log for the `setup-python` step (`Cache hit` /
`Cache miss`). First run after a dependency change is expected to miss and download fresh wheels.

## CI lock verification (PYPOST-804, PYPOST-927)

The `check-lock` job in `.github/workflows/test.yml` installs a **pinned**
[uv](https://docs.astral.sh/uv/) version (`version:` input on `astral-sh/setup-uv`, PYPOST-984 —
the sibling `check-lock-dev` job below installs whatever `uv` release is latest at run time) and
runs `make check-lock` once per workflow. `make check-lock` retries a failing `uv pip compile` up
to 3 times before failing with a distinct message, so the job fails only on a genuinely stale
`requirements.txt` or a persistent compile error (never on resolver-version drift alone; same
check as local maintainer workflow in [setup.md](setup.md) § Dependency lock file, PYPOST-984).

The `check-lock-dev` job installs [uv](https://docs.astral.sh/uv/)
and runs `make check-lock-dev` once per workflow. It fails when `requirements-dev.txt` is stale
relative to `requirements-dev.in` (same check as local maintainer workflow in
[setup.md](setup.md) § Development dependency lock file).

| Job | Input | Tool |
| --- | --- | --- |
| `check-lock` | `requirements.in` → `requirements.txt` | `uv pip compile` via Makefile |
| `check-lock-dev` | `requirements-dev.in` → `requirements-dev.txt` | `uv pip compile` via Makefile |

Production and dev lock drift are gated in CI; local parity uses the same Makefile targets
(PYPOST-779, PYPOST-780, PYPOST-804, PYPOST-927).

## CI dependency CVE scan (PYPOST-778, PYPOST-805, PYPOST-806)

The `security-audit` job installs dev tooling via `pip install -e ".[dev]"` (includes pinned
`pip-audit`), then runs `pip-audit -r requirements.txt` once per workflow on Python 3.11. Local
parity: `make security-audit` after `make install` (PYPOST-805 removed inline `pip install
pip-audit` from Makefile and CI).

See [dependencies_audit.md](dependencies_audit.md) § CVE Scanning for ignore-vuln policy.

## CI transitive license inventory (PYPOST-809)

The `check-license-inventory` job installs dev tooling via `pip install -e ".[dev]"` (includes
pinned `pip-licenses`), then runs `python scripts/generate_license_inventory.py --check` once per
workflow on Python 3.11. Local parity: `make check-license-inventory` after `make install`.

Regenerate committed output after production lock changes:

```bash
make generate-license-inventory
```

See [licensing.md](licensing.md) § Transitive license inventory.

## Pytest exit codes (PYPOST-279)

Pytest uses distinct exit codes. PyPost treats them as follows in `make test` and CI (native
propagation — no Makefile wrapper maps codes to success):

| Code | Meaning | CI / `make test` |
| --- | --- | --- |
| `0` | All tests passed | Success |
| `1` | Tests failed | Failure |
| `2` | User interrupt | Failure |
| `3` | Internal error | Failure |
| `4` | pytest usage error | Failure |
| `5` | No tests collected | **Failure** (default) or **Warning** (if configured) |

### Empty Tests Policy (`empty_tests_policy`)

To prevent false-positive CI/CD pipeline failures in empty-test repositories, templates, or newly
initialized projects, PyPost supports configuring the policy for handling pytest exit code `5`
(no tests collected) via the `empty_tests_policy` option in `pyproject.toml`
`[tool.pytest.ini_options]`.

#### Supported Policies

- `fail` (default): Exit code `5` is treated as a hard failure, causing the build or test run to
  fail. This is the recommended setting for mature repositories to prevent accidental deletion
  of tests or silent test suite bypasses due to misconfiguration.
- `warn` / `warning` / `ignore_and_warn`: Exit code `5` is intercepted and rewritten to `0`
  (success), but a highly visible warning message is printed to stderr/stdout and logged via
  Python's logging system to notify developers that no tests were executed. This is the
  recommended setting for empty-test or template repositories.

#### Configuration Example

In `pyproject.toml`:

```toml
[tool.pytest.ini_options]
empty_tests_policy = "warn"
```

Regression coverage: `tests/test_pytest_exit_policy.py`.

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/test_pytest_exit_policy.py -v
```

## Pytest live logging (`log_cli`) (PYPOST-570)

See [observability_audit.md — Test and CI Logging](observability_audit.md#test-and-ci-logging)
for the audit summary table (local vs CI `log_cli`, guardrail baseline 72 + margin 5).

`pyproject.toml` `[tool.pytest.ini_options]` enables live application logs during test runs:

| Setting | Value |
| --- | --- |
| `log_cli` | `true` |
| `log_cli_level` | `WARNING` |
| `log_format` | timestamp, level, logger name, message |

Every `make test` and CI invocation therefore prints application WARNING and ERROR lines to
stdout while tests run. On a green full-suite capture (PYPOST-567 baseline) that produced
**72 ERROR** and **138 WARNING** live-log lines across **126** tests — mostly intentional
error-path output, not test failures.

**Recommendation** (see `ai-tasks/PYPOST-570/log-cli-review.md`):

1. **Keep** `pyproject.toml` defaults for local runs (helps correlate logs with failing tests).
2. **Disable in CI** with `-o log_cli=false` on the workflow pytest command (follow-up PR).
3. **PYPOST-571** — allowlist guardrail so CI still fails on unexpected ERROR lines without
   printing known noise on every green run.

Local overrides:

```bash
# Quiet run (matches recommended CI behavior)
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/ -o log_cli=false

# Extra verbose
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/ -o log_cli_level=DEBUG
```

Inventory capture still requires live logging enabled (default `make test` or explicit
`-o log_cli=true`).

## Test log inventory (PYPOST-567)

A green `make test` run can still emit many ERROR/WARNING lines because `pyproject.toml`
enables live CLI logging at WARNING level. To audit that noise:

```bash
make test > tests.txt 2>&1
.venv/bin/python scripts/parse_test_log_inventory.py tests.txt \
  --markdown ai-tasks/PYPOST-567/inventory.md \
  --csv ai-tasks/PYPOST-567/inventory.csv
```

The script groups lines by logger, links them to the adjacent pytest node id, and tags
groups as **expected** (error-path tests), **suspicious**, or **unknown**. Baseline
capture (2026-06-11): 937 passed, 72 ERROR, 138 WARNING lines. See
`ai-tasks/PYPOST-567/inventory.md` for the full breakdown.

## SOLID audit baseline (PYPOST-376)

PYPOST-40 identified maintainability risks but did not define numeric regression thresholds.
PYPOST-376 records LOC baselines and caps for audit-scoped modules (especially
`main_window.py` and presenters).

```bash
# Regenerate human-readable snapshot via standard Makefile target
make baseline-metrics

# Fail if any cap exceeded via standard Makefile target
make check-baseline-metrics

# Focused regression tests through the standard Makefile target
make test PYTEST_ARGS='tests/test_solid_audit_baseline.py -v'
```

The regression test checks both module caps and exact equality between the committed
snapshot and the canonical generated report. Regenerate the snapshot via `make baseline-metrics`
whenever measured values or caps intentionally change. For cap policy, component ownership,
and drift troubleshooting, see
[solid_audit.md](solid_audit.md#regression-baseline-metrics-pypost-376).

Baseline date: **2026-06-11**. Audit-era vs current vs cap table:
[ai-tasks/PYPOST-376/baseline-metrics.md](../../ai-tasks/PYPOST-376/baseline-metrics.md).

## Dialog audit inventory (PYPOST-374)

PYPOST-374 adds a per-dialog SOLID audit and a regression guard so new files under
`pypost/ui/dialogs/` are not omitted from the audit report.

```bash
# List dialog modules and LOC
.venv/bin/python scripts/audit_dialogs_inventory.py --markdown

# Fail if 30-dialogs-audit-report.md missing a module filename
.venv/bin/python scripts/audit_dialogs_inventory.py --check

# Focused regression tests through the standard Makefile target
make test PYTEST_ARGS='tests/test_dialogs_audit.py -v'
```

Report: [ai-tasks/PYPOST-374/30-dialogs-audit-report.md](../../ai-tasks/PYPOST-374/30-dialogs-audit-report.md).
See also [solid_audit.md](solid_audit.md#individual-dialog-audit-pypost-374).

### Dialog LOC synchronization

When existing dialogs grow or shrink or when new dialog modules are added under
`pypost/ui/dialogs/`, `ai-tasks/PYPOST-374/30-dialogs-audit-report.md` must be synchronized
with live discovery:

1. Discover current dialog module line counts:
   ```bash
   .venv/bin/python scripts/audit_dialogs_inventory.py --markdown
   ```
2. Update `ai-tasks/PYPOST-374/30-dialogs-audit-report.md`:
   - Update the **Scope** header with the current module count and total LOC.
   - Update the module row LOC in the **Module inventory** table.
   - Update the **Total** row at the bottom of the table.
   - Update the final verdict module count.
3. Verify that the refreshed report passes exact inventory, scope total, and contract guards:
   ```bash
   make test PYTEST_ARGS='tests/test_pypost_1077_verification_artifacts.py \
     tests/test_pypost_1287_failing_repro.py tests/test_dialogs_audit.py -v'
   ```

### Audit scripts CLI testing (PYPOST-1258)

Dedicated unit test coverage in `tests/test_audit_scripts_cli.py` exercises CLI argument parsing,
file exports, check modes, and error handling for both `scripts/audit_baseline_metrics.py` and
`scripts/audit_dialogs_inventory.py`.

#### Tested CLI flags and output contracts

- `scripts/audit_baseline_metrics.py`:
  - Default stdout output (no flags): prints canonical Markdown baseline metrics table.
  - `--json PATH`: serializes monitored file LOC and class spans to a JSON file.
  - `--markdown PATH`: renders Markdown baseline metrics report and writes to a file
    (automatically creating parent directories when needed).
  - Combined `--json PATH --markdown PATH`: exports both file formats in a single invocation.
  - `--check`: validates monitored module lines against configured caps in `FILE_CAPS`.
- `scripts/audit_dialogs_inventory.py`:
  - Default stdout output (no flags): prints tab-separated (TSV) dialog inventory data.
  - `--markdown`: formats dialog inventory into a Markdown table printed to stdout.
  - `--json`: serializes dialog inventory modules and line counts to JSON on stdout.
  - `--check`: validates that `ai-tasks/PYPOST-374/30-dialogs-audit-report.md` covers all dialogs.

#### Exit code and stream validation contracts

Tests run `main(argv)` with mocked or temporary file arguments and capture output via `capsys`:

- **Exit code 0 (Success)**: Clean runs (`--check` passing, normal stdout output, or successful
  file export). All normal output routes to stdout (or target files); stderr remains empty
  (`captured.err == ""`).
- **Exit code 1 (Check violation / missing report)**: `--check` failing cap thresholds or finding
  missing dialog modules in the audit report returns exit code 1 and routes actionable error
  diagnostics to stderr (`captured.err`).
- **Exit code 2 (Invalid arguments)**: Unrecognized flags (e.g. `--invalid-flag`), missing
  option arguments (e.g. `--json` without path), or unexpected positional arguments raise
  `SystemExit(2)` from `argparse` with usage diagnostics routed to stderr.

Focused test command:

```bash
make test PYTEST_ARGS='tests/test_audit_scripts_cli.py -v'
```

## Error-path test logging (PYPOST-568)

Many passing tests deliberately exercise failure paths (worker exceptions, retry
exhaustion, delete errors, request error dialogs). Production code correctly logs these at
ERROR; pytest live CLI logging (`log_cli_level = WARNING`) surfaces them during green runs.

PYPOST-568 audited 22 ERROR inventory rows across four modules. All are intentional
error-path tests with strong or moderate behavioral assertions; none rated high false-positive
risk. Full per-test ratings: `ai-tasks/PYPOST-568/error-path-test-audit.md`.

| Module | ERROR tests | Primary logger |
| --- | ---: | --- |
| `tests/test_retry.py` | 12 | `pypost.core.request_service` |
| `tests/test_tabs_presenter.py` | 6 | `pypost.ui.presenters.tabs_presenter` |
| `tests/test_collection_tree_delete_metrics.py` | 3 | `pypost.ui.presenters.collection_tree_actions` |
| `tests/test_worker.py` | 1 | `pypost.core.qt.worker` |

Re-verify after worker/presenter/retry changes:

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest \
  tests/test_worker.py \
  tests/test_tabs_presenter.py::TestOnRequestError \
  tests/test_collection_tree_delete_metrics.py \
  tests/test_retry.py \
  -v --tb=short
```

Optional hardening: add `caplog.at_level(logging.ERROR)` assertions for medium-risk tests
listed in the audit report. Agent rules (C1–C5): `.cursor/lsr/do-testing.md` § Error-path
logging. Example retrofit: `tests/test_worker.py::test_worker_wraps_unexpected_exception_logs_error`.

## CI guardrails (PYPOST-571 / PYPOST-572)

Enforceable CI gates so green runs cannot hide unexpected ERROR storms or timeout-boundary
passes. Full design: `ai-tasks/PYPOST-571/ci-guardrails-proposal.md`.

| Pillar | Summary |
| --- | --- |
| **Log allowlist** | `tests/expected_log_allowlist.yaml` — permit baseline ERROR prefixes from PYPOST-567; fail on unlisted lines |
| **`caplog` contract** | Error-path tests assert logs via `caplog` **or** register prefix in allowlist; behavioral assertions remain primary |
| **Duration budget** | Warn when test duration >80% of `pytest.mark.timeout`; fail at >95% (PYPOST-569) |
| **Post-run script** | `scripts/verify_test_log_guardrails.py` parses captured pytest log after run; wired in CI after pytest |

### Phase 1 — log allowlist + verifier (PYPOST-572, PYPOST-1081)

For full architectural details, embedded uvicorn `log_config=None` mechanics, allowlist
curation, and troubleshooting, see [Test Log Guardrails and Capture](test_log_guardrails.md).

After pytest in `.github/workflows/test.yml`, CI captures logs via `--log-file=pytest.log` and runs:

```bash
python scripts/verify_test_log_guardrails.py pytest.log
```

The verifier reuses `parse_log` from `scripts/parse_test_log_inventory.py`. It:

1. Parses live-log lines (`HH:MM:SS LEVEL logger: message`) from the capture.
2. Matches each **ERROR** against `tests/expected_log_allowlist.yaml` rules:
   - **Logger + prefix:** both must match (e.g. `pypost.core.request_service` +
     `request_execution_failed`).
   - **Prefix only:** `message_prefix` matches any logger (for shared event names).
3. **Fails** when any ERROR line is unlisted.
4. **Fails** when total ERROR count exceeds `baseline_error_count + error_margin`
   (baseline **165**, margin **5** after PYPOST-1332 intentional
   `blank_path_segment_rejected` ERROR tests; was 164 after PYPOST-1346 /
   146 after PYPOST-1081).

Local reproduction:

```bash
pytest tests/ -m "not slow" --log-file=pytest.log --log-file-level=WARNING
.venv/bin/python scripts/verify_test_log_guardrails.py pytest.log
```

When adding an intentional error-path test that emits a new ERROR pattern, add a rule to
`tests/expected_log_allowlist.yaml` in the same PR. Prefer structured event prefixes
(`request_execution_failed`, `mcp_operation_failed`, etc.) over raw message substrings.

### Per-test duration display (PYPOST-790 / PYPOST-1116)

The in-repo plugin `tests/_pytest_plugins/duration_report.py` (loaded via `tests/conftest.py`)
augments verbose pytest output:

- Each completed test line shows **call duration**: `PASSED [1.23s]` or `FAILED [450ms]`.
- Expected failures (`XFAIL [duration]`) and unexpected passes (`XPASS [duration]`) preserve
  their native pytest categories (`xfailed` / `xpassed`) and status letters (`x` / `X`) rather
  than being masked as plain skipped or passed (PYPOST-1116).
- Terminal summary flags (`-ra`, `-rs`, `-rA`) correctly display xfail reasons and do not crash.
- After the session, a **top 5 slowest tests** block is printed (sorted by call duration).

This applies to `make test`, `pyproject.toml` pytest defaults, and CI. The existing `--durations=0`
section in `pytest-output.txt` is unchanged so `scripts/audit_test_durations.py` keeps working.

### Phase 2 — duration budget audit (PYPOST-573)

The main CI pytest run includes `--durations=0 --durations-min=1` (captured in
`pytest-output.txt` after PYPOST-671). After the log verifier:

```bash
python scripts/audit_test_durations.py pytest-output.txt
```

| Utilization | Action |
| --- | --- |
| ≥ 80% of `pytest.mark.timeout` | GitHub Actions `::warning` annotation |
| ≥ 95% | CI step fails (`exit 1`) |

Local reproduction:

```bash
make test 2>&1 | tee tests.txt
python scripts/audit_test_durations.py tests.txt
```

**Operational notes (PYPOST-569 follow-ups):**

- Re-run `scripts/parse_timeout_audit.py` when adding e2e/integration tests that may shift
  duration baselines (PYPOST-669).
- Monolithic `tests/test_makefile.py` was decomposed into modular suites in PYPOST-1234
  and further decomposed into 7 focused suites in PYPOST-1262 (`test_makefile_markers.py`,
  `test_makefile_stamp_test_idempotency.py`, `test_makefile_stamp_otel_idempotency.py`,
  `test_makefile_install_stamp_contract.py`, `test_makefile_exit_behavior.py`,
  `test_makefile_target_install_test.py`, `test_makefile_target_filtering.py`) with
  explicit per-module timeout budgets (<= 60s) and pre-warmed virtualenv caching to
  reduce repeated setup work. PYPOST-1298 adds bounded preparation and materialization;
  caching does not guarantee completion within test or worker deadlines under contention.
- Optional verbose CI job: `--durations=10 --durations-min=5` on manual/workflow_dispatch runs
  (PYPOST-667).

Phase 2 caplog contract: [PYPOST-574](https://pypost.atlassian.net/browse/PYPOST-574).

### MCP controller and presenter unit tests (PYPOST-1080)

Dedicated unit test modules cover the decoupled MCP presentation and lifecycle layer:

- `tests/test_mcp_server_controller.py`: unit tests for `McpServerSettingsController`,
  validating deep-copy configuration returns, status delegation, activity logging under
  normal and `KeyError` conditions, transactional reconfiguration of running servers,
  create/update persist flows, and lifecycle start/stop/remove operations.
- `tests/test_mcp_controls_presenter.py`: unit tests for `McpControlsPresenter`,
  validating widget attachment, warning on missing controller, info log emission
  `mcp_servers_dialog_opened` with server count, the grouped inputs passed to
  `McpServersDialog` (`operations`, `workspace`, `legacy`) and what the workspace and legacy
  providers return, activity dialog lifecycle, and legacy environment selection.

Both modules define module-level 30s timeouts (`pytestmark = pytest.mark.timeout(30)`).

Tests build the server list and the server editor with `make_servers_dialog` and
`make_server_editor` from `tests/helpers/mcp_dialogs.py`. They take flat names such as
`collections` or `legacy_port` and sort them into the input groups. An unknown name raises
`TypeError`. Only supplied names are forwarded, so production defaults stay under test. When you
add a field to an input group, add its flat name to the field table in the helper.

Two modules guard the constructors:

- `tests/test_mcp_dialog_dependencies.py`: allows at most seven inputs per constructor and no
  `*args` or `**kwargs`.
- `tests/test_mcp_dialog_wiring.py`: checks that Add and Edit pass current workspace items, live
  providers, creators and services to the editor, that Start, Stop, Remove and Activity each
  reach only their own callback, and that the legacy button preselects its environment, host
  and port.

### WebSocket test strategy and mock server fixture (PYPOST-1129 / PYPOST-1138)

WebSocket subsystem testing spans pure unit tests (Qt-free), Qt integration tests, and scripted
mock WebSocket server tests:

1. **Pure Unit Tests (Qt-free)**:
   - `tests/test_websocket_stream.py` — ring buffer capacity, byte limit accounting, eviction order, drop counting.
   - `tests/test_websocket_codecs.py` — UTF-8, JSON formatting/validation, and Hex/Base64 binary codec encoding/decoding.
   - `tests/test_websocket_export.py` — JSON, NDJSON, and CSV stream transcript export serialization.
   - `tests/test_websocket_session_slots.py` — concurrent session slot acquisition and release limits.
   - `tests/test_session_slots_stress.py` — high-concurrency (64-worker) SessionSlots stress benchmarks (PYPOST-1147).
   - `tests/test_websocket_templating.py` — template variable resolution and sensitive secret masking.

2. **Qt Integration and UI Tests**:
   - `tests/test_websocket_client.py` — transport seam and `QWebSocketClientTransport` lifecycle.
   - `tests/test_websocket_session.py` — connection state machine, heartbeats, and reconnect backoff.
   - `tests/test_websocket_tab.py`, `tests/test_websocket_stream_view.py`, `tests/test_websocket_composer.py` — UI presenters and widget wiring.

3. **Scripted Mock WebSocket Server Fixture**:
   - `tests/fixtures/websocket_server.py` (`websocket_server` fixture) provides an in-process, deterministic WebSocket server supporting programmed scripted frame sequences, ping/pong validation, error simulation, and subprotocol negotiation.
   - Tests execute headlessly with `QT_QPA_PLATFORM=offscreen`.
   - Every test module declares an explicit timeout (e.g., `pytestmark = pytest.mark.timeout(30)`).

### Documentation sync (PYPOST-371)

Agent timeout, Qt, caplog, and run commands in `.cursor/lsr/do-testing.md` must stay aligned
with the matching sections in this file. When either document changes testing policy, update
both in the same PR or file a Debt follow-up.

## References

- [observability_audit.md](observability_audit.md) — observability audit summary, Test and CI
  Logging (`log_cli` local vs CI, guardrail baseline)
- [gui_testing.md](gui_testing.md) — Qt offscreen setup, `qapp` fixture, GUI test patterns
- [Parallel Test Runner Orchestrator](parallel_test_runner.md) — parallel orchestrator, worker
  pool, process group termination, and timeouts
- [.cursor/lsr/do-testing.md](../../.cursor/lsr/do-testing.md) — AI assistant rules
- [MCP Integration](mcp_integration.md) — MCP setup
- [Collection item delete](collection_item_delete.md) — delete flow and metric matrix
- [pypost/core/metrics_registry.py](../../pypost/core/metrics_registry.py) — counter definitions
- [pypost/core/metrics.py](../../pypost/core/metrics.py) — `MetricsManager` facade
