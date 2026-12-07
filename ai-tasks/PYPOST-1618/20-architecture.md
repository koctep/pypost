# PYPOST-1618: Audit — performance and scalability

## Research

### Audit scope and authoritative baselines

`PYPOST-1618` is a **strictly read-only, evidence-based audit** of PyPost latency, memory,
concurrency, and UI responsiveness under large payloads, large workspaces, and concurrent
operations. It also measures the delta against `PYPOST-689`. Per
[10-requirements.md](10-requirements.md) (`AC-12`, Explicit Non-Goals), no file under `pypost/`,
`tests/`, `scripts/`, build files, lock files, or CI workflows is modified, and `doc/` is edited
only in Step 8.

This document is the "architecture" of the audit. It defines the phases, the measurement
instruments, the bounded runtime measurement harness, the rubrics, and the interfaces between
phases. It follows the structure of the accepted
[PYPOST-1617/20-architecture.md](../PYPOST-1617/20-architecture.md). It keeps that audit's
component rule (`M-1`) so that per-component numbers can be compared across the epic.

| Reference | Role in `PYPOST-1618` |
| --- | --- |
| [doc/dev/performance_audit.md](../../doc/dev/performance_audit.md) | Published `PYPOST-689` summary. Refreshed only in Step 8. It has a self-referential thread-model link at `:36` (`performance_audit.md#thread-model`) |
| [ai-tasks/PYPOST-689/30-audit-report.md](../PYPOST-689/30-audit-report.md) | Historical snapshot (`2026-06-12`): `4` `QThread` worker modules, `3` daemon `threading.Thread` modules, `13` findings `P-003`–`P-015`, blocking I/O table at `:276`–`284`. Rubric at `:36`: P1 = OOM risk or multi-second main-thread block, P2 = noticeable latency or missed optimization, P3 = documented gap or minor hygiene |
| [ai-tasks/PYPOST-689/60-tech-debt.md](../PYPOST-689/60-tech-debt.md) | `12` follow-ups `R-P1-001`–`R-P3-004` (`PYPOST-753`–`PYPOST-764`). The mapping is the one in [10-requirements.md](10-requirements.md), because some `Jira:` lines in this file are misplaced |
| Landed-fix evidence for the `12` follow-ups | Task folders exist for `PYPOST-753`, `754`, `755`, `756`, `761`, `762`. Commits found with `git log --oneline --grep=PYPOST-<n>` for `757` (`b95b80c5`), `758` (`d703d462`), `759` (`d4dc506a`), `760` (`16a1f768`), `763` (`84af519d`), `764` (`cd004ef7`) |
| Intended-behavior docs in `doc/dev/` | `background_folding_scanner.md`, `strict_rendering_performance.md`, `variable_autocomplete_performance.md`, `response_search.md`, `collection_tree_performance.md`, `response-streaming-display.md`, `mcp_concurrent_multiserver.md`, `zombie_thread_registry.md` (all `8` present). Context docs: `collection_import.md`, `git_library_service.md`, `library_manifest_and_overlay.md`, `daemon.md`, `websocket_message_stream.md`, `websocket_stream_inspector.md`, `folding_stress_and_edge_cases.md` |
| `ai-tasks/PYPOST-1613/`–`ai-tasks/PYPOST-1617/` `60-tech-debt.md` | Sibling ticket boundary (next section) |
| `/home/.claude/skills/_shared/failing-tests-triage.md` | Failing-test triage rule used by Phase 0 (`AC-11`) |

### Cross-audit coordination boundaries (`PYPOST-1612`)

Every sibling key below was checked in this step. Each one appears in the named sibling
`60-tech-debt.md` (`grep -c "PYPOST-<key>" ai-tasks/PYPOST-<sibling>/60-tech-debt.md` returned
`1` for all `21` keys).

| Sibling audit | Performance-adjacent keys (cross-reference only) | Owned by `PYPOST-1618` | Phase |
| --- | --- | --- | --- |
| `PYPOST-1613` (architecture) | `PYPOST-1621` (`processEvents()` in `websocket_mcp_tools.py`, Qt coupling in MCP registry and runner), `PYPOST-1622` (three unshared `LibraryManagerService` instances), `PYPOST-1626` (oversized modules) | Runtime cost of those structures (for example startup cost of three service instances), when it is a different resource or trigger | 2, 5, 6, 7 |
| `PYPOST-1614` (security) | `PYPOST-1634` (`ResponseView` large or non-JSON masking safety), `PYPOST-1632` (`hidden_keys` gaps), `PYPOST-1627` (template sandboxing), `PYPOST-1628` (Git argument and environment hardening) | Cost of masking and rendering paths, as long as it is not the security defect itself | 3, 6 |
| `PYPOST-1615` (testing) | `PYPOST-1640` (teardown-latency budget, `--cov` timing failures), `PYPOST-1644` (suite runtime), `PYPOST-1639` (MCP stress port contention), `PYPOST-1636` (native Qt crashes in GUI suites), `PYPOST-1641` (`QThread.run()` coverage blind spot) | Production runtime performance. Test-suite speed is not audited | 0, 1 |
| `PYPOST-1616` (code quality) | `PYPOST-1646` (unsafe `QThread` wrapper disposal), `PYPOST-1647` (lock-held stalls: `McpProcessSupervisor._lock`, `MCPServerRegistry._reconfiguration_lock`, `EnvPresenter._lifecycle_lock`), `PYPOST-1649` (timed-out joins outside `adaptive_thread_join` / `ZombieThreadRegistry`), `PYPOST-1656` (`Signal(object)` payloads, missing `.disconnect()`) | Lifecycle overhead, contention, and responsiveness beyond those defects | 1, 2, 5 |
| `PYPOST-1617` (observability) | `PYPOST-1664` (inbound MCP log volume), `PYPOST-1661` (process-mode MCP worker metrics), `PYPOST-1669` (duration and cause context), `PYPOST-1663` (identifier propagation), `PYPOST-1665` (metric instrument accuracy) | Logging and metrics overhead under load, if found | 3, 5 |
| `PYPOST-1619`, `PYPOST-1620` (open) | Documentation and ADR alignment, dependencies | Cross-reference note only | 10 |

**Dedup rule:** a candidate finding is recorded as `Covered by <key>` and gets no severity of its
own when all three of these match a key above: the file or symbol, the resource (main thread,
memory, lock, thread, process, I/O), and the trigger. If any of the three differs, for example a
different input dimension, trigger, or resource in the same code, the finding is new. Its card
must name the sibling key it is distinct from and say what differs. Worked case from
[10-requirements.md](10-requirements.md): `PYPOST-1647` owns the supervisor lock stall per killed
worker. MCP start-up latency growing with `N` servers is a different trigger and dimension, so it
would be new.

### Verified repository and tooling inventory (Step 2 snapshot, `2026-12-07`)

All numbers below were produced in this step at commit `35db8735` with read-only commands:
`find`, `wc`, `grep`, `git log`, and an in-memory `ast` scanner. The scanner is
`/tmp/claude-501/s/111847176385/scratchpad/p1618/inv_scan.py`, run as
`timeout 60 python3 -I inv_scan.py /home/src/pypost` from the scratch directory. It parses files
and never imports `pypost`. Step 4 re-runs the same instruments (`M-1`–`M-14` under
`Architecture`) and reports its own numbers. Drift between Step 2 and Step 4 is reported, not
hidden.

#### 1. Package footprint by component (`333` modules, `70,191` physical LOC)

The component rule is `M-1`, identical to `PYPOST-1617` (first match wins).

| Component | Rule | Modules | LOC |
| --- | --- | ---: | ---: |
| GUI | `pypost/ui/**`, `pypost/main.py`, `pypost/__main__.py` | 144 | 33,733 |
| Core services | everything not matched below | 132 | 20,638 |
| MCP | file stem contains `mcp` (outside `ui/`, `agent/`) | 28 | 7,622 |
| Git / library | file stem contains `git` or `library` (outside `ui/`, `agent/`) | 14 | 4,587 |
| Agent | `pypost/agent/**` | 11 | 3,015 |
| Daemon | file stem contains `daemon` (outside `ui/`, `agent/`) | 4 | 596 |
| **Total** | | **333** | **70,191** |

#### 2. Concurrency primitives (AST, `M-2`)

| Measure | `PYPOST-689` | Step 2 verified | Method note |
| --- | ---: | ---: | --- |
| `QThread` subclasses | — | 14 in 14 modules | `ClassDef` with a base whose last name is `QThread` |
| Modules naming `QThread` in code | 4 (worker modules) | 15 | `ast.Name` / `ast.Attribute` equal to `QThread` |
| Modules containing the word `QThread` (text) | — | 23 | `grep -rlw QThread pypost \| wc -l`. Includes docstrings and comments. This is the Step 1 indicator `23` |
| `threading.Thread(...)` creation sites | 3 modules | 13 sites in 8 modules | Call to `threading.Thread` or imported `Thread`. `0` `threading.Thread` subclasses |
| `ThreadPoolExecutor(...)` | not configured | 1 (`core/mcp_server_registry.py:446`) | `ProcessPoolExecutor`, `QThreadPool`, `moveToThread`: `0` each |
| `multiprocessing` contexts and processes | — | 1 `get_context` (`core/mcp_process_supervisor.py:118`), 2 `Process` sites (`:265`, `:1118`) | |
| `subprocess` launches | — | 1 `subprocess.Popen` (`core/git_service.py:207`) | Only module that launches a subprocess |
| `asyncio` event loops | — | 6 (`new_event_loop` 4, `asyncio.run` 2) in 4 modules | `agent/ui_actions_mcp.py`, `core/mcp_worker_process.py`, `core/metrics_server.py`, `core/qt/mcp_server.py` |
| Lock constructors (`threading.Lock`, `RLock`, `Condition`, `Semaphore`, `BoundedSemaphore`, `QMutex`) | — | 30 in 20 modules | `asyncio` primitives are excluded: `1` `asyncio.Semaphore` (`core/mcp_server_impl.py:125`, the `call_tool` limit) is reported separately |
| `threading.Event(...)` | — | 13 in 8 modules | |
| `Signal(...)` declarations | — | 161 in 45 modules | Upper bound for signal-flood review (Phase 2) |
| Modules referencing `adaptive_thread_join` | — | 5 | `grep -rlw adaptive_thread_join pypost \| wc -l`. Includes the defining module `core/cancellation.py` |
| Modules referencing `ZombieThreadRegistry` / `zombie_thread_registry` | — | 1 / 4 | `grep -rlw ZombieThreadRegistry pypost \| wc -l` gives `1` (the defining module); `grep -rli zombie_thread_registry pypost \| wc -l` gives `4` (`main.py`, `daemon.py`, `core/cancellation.py`, `core/zombie_thread_registry.py`) |

The `14` `QThread` subclasses are: `CollectionImportParseWorker`, `CollectionStorageWorker`,
`EncryptionMigrationWorker`, `EnvironmentStorageWorker`, `LibraryOperationWorker`,
`WebSocketProbeRunner`, `WebSocketStreamExportWorker`, `RequestWorker` (all under
`pypost/core/qt/`); `McpClientOutboundWorker` (`ui/presenters/`); `FoldScanWorker`
(`ui/widgets/fold/`); `PasteJsonFormatWorker`, `ResponseMaskWorker` (`ui/widgets/`);
`CollectionFetchWorker`, `ManifestDiscoveryWorker` (`ui/workers/`). The `13` thread sites are in
`agent/attach_ipc.py` (2), `agent/ui_actions_mcp.py` (1), `core/history_manager.py` (2),
`core/mcp_process_supervisor.py` (3), `core/mcp_server_registry.py` (1),
`core/mcp_worker_process.py` (1), `core/metrics_server.py` (1), and `core/qt/mcp_server.py` (2).

#### 3. Main-thread risk indicators (AST, `M-2`)

These are lexical candidates. Whether a site runs on the Qt main thread is decided per site by
`M-4` in Step 4.

| Indicator | Calls | Modules | Note |
| --- | ---: | ---: | --- |
| Lock acquisition sites | 168 | 25 | `with`/`async with` on an expression whose last name matches `(?i)lock\|mutex\|cond\|semaphore` (`165` `with`, `1` `async with`), plus `.acquire()` calls (`2`) and `QMutexLocker(...)` (`0`). `21` sites are in `ui/` modules. The `async with` site is the `asyncio.Semaphore` acquisition (`core/mcp_server_impl.py:151`), counted here although its constructor is excluded from table 2. Largest: `core/history_manager.py` `33`, `core/mcp_process_supervisor.py` `23`, `core/mcp_server_registry.py` `18`, `core/metrics_server.py` `17` |
| `processEvents()` | 15 | 11 | `6` calls in `4` Agent modules; `9` calls in `7` other modules (`main_window.py:419`, `collection_import_actions.py` ×3, `library_presenter.py:1068`, `fold_worker.py:64`, `response_mask_worker.py:73`, `environment_storage_gateway.py:89`, `websocket_mcp_tools.py:255`) |
| `time.sleep()` | 9 | 7 | Includes `request_service.py:230` (`PYPOST-689` `P-004` area) and `tabs_presenter_lifecycle.py:245` |
| Thread or process `.join()` | 17 | 6 | `shlex.join` excluded |
| `.wait()` (`QThread`, `Event`, `Condition`, `Popen`) | 25 | 16 | Includes `11` waits in `ui/` modules |
| `QTimer(...)` / `QTimer.singleShot(...)` | 16 / 6 | 14 / 5 | Debounce and coalescing candidates for Phase 4 |
| UPPER_CASE bound constants (numeric) | 45 | 29 | Names matching `MAX\|LIMIT\|CAP\|THRESHOLD\|TIMEOUT\|DEBOUNCE\|INTERVAL\|BUDGET\|_BYTES\|_CHARS\|_LINES`. Examples: `DEFAULT_MAX_RESPONSE_BYTES=52428800` (`http_client.py:42`), `DEFAULT_MAX_CONCURRENT_MCP_CALLS=4` (`mcp_server_impl.py:53`), `LARGE_DOCUMENT_THRESHOLD_BYTES=500*1024` (`fold_controller.py:20`, class attribute), `MATCH_COUNT_CAP=1000` (`response_view.py:44`), `DEFAULT_MAX_ENTRIES=500` (`history_manager.py:26`) |
| `deque(...)` / with `maxlen=` keyword | 2 / 0 | 2 | Retained-message caps are found by manual trace (`M-6`) |

#### 4. Serialization and file I/O (AST, `M-2`)

| Indicator | Calls | Modules |
| --- | ---: | ---: |
| `json.load` / `json.loads` | 50 | 36 |
| `json.dump` / `json.dumps` | 49 | 35 |
| YAML load / dump (`yaml.*load*` / `yaml.*dump*`) | 10 / 4 | 9 / 4 |
| Modules importing `yaml` | — | 12 (`grep -rlE '^\s*(import yaml\|from yaml)'`; `16` with plain word match) |
| `model_validate*` / `model_dump*` | 15 / 36 | 9 / 16 |
| `open()` / `read_text`, `read_bytes` / `write_text`, `write_bytes` | 20 / 20 / 10 | 10 / 13 / 9 |
| `os.replace` / `os.rename` (atomic-write markers) | 6 | 5 |

#### 5. Existing performance evidence in tests

| Measure | Value | Method |
| --- | ---: | --- |
| Test modules (`tests/**/test_*.py`) | 514 | `find tests -name 'test_*.py' \| wc -l` |
| Top-level test modules with `perf`, `benchmark`, `latency`, `stress`, `budget`, `large`, or `scal` in the name | 13 | `ls tests/test_*.py \| grep -ciE ...`. Examples: `test_mcp_multiserver_stress_10x.py`, `test_mcp_process_stress_10x.py`, `test_folding_stress_and_edge_cases.py`, `test_collection_import_teardown_latency.py`, `test_environment_save_selective_reencrypt_benchmark.py` |
| Test modules marked `pytest.mark.slow` | 13 | `grep -rlE 'pytest\.mark\.slow' tests --include='*.py'`. Read only, never run (`test-slow` is excluded by `AC-10`) |

#### 6. Tooling and environment

| Item | Verified state |
| --- | --- |
| Allowlisted `make` targets | `test` (`Makefile:164`), `lint` (`:240`), `typecheck` (`:245`), `verify-ai-tasks` (`:248`), `check-mcp-fixtures` (`:259`, `--check`), `check-ci-duration-evidence` (`:271`, `--check`), `check-baseline-metrics` (`:278`, `--check`) |
| `PYTEST_ARGS` hook | `Makefile:26` default, used by `test` at `:173` |
| Venv stamps vs `pyproject.toml` | Stamp names come from the system `python3` version (`Makefile:13`–`14`, `:19`–`21`), which reports `3.13.5`. `.venv/.initialized-3.13` exists (dated `2026-10-10`) and is older than both stamps. `.venv/.venv-test-3.13` and `.venv/.venv-otel-3.13` are dated `2026-12-04`; `pyproject.toml` is dated `2026-10-15`. The stamp rules (`Makefile:44`, `:48`) depend on the marker and `pyproject.toml`, so `make test` installs nothing |
| Audit machine | Linux `6.8.0-117-generic` `aarch64`, `6` CPUs, about `5` GiB RAM, system Python `3.13.5`, venv PySide6 `6.11.1` |
| Working tree | Clean apart from the untracked `ai-tasks/PYPOST-1618/` and `ai-tasks/sprint-2129/` (`git status --porcelain`) |

#### 7. Step 1 indicator reconciliation

| Step 1 indicator | Step 2 verified | Note |
| --- | --- | --- |
| `333` modules, about `70,191` LOC | `333`, `70,191` | Exact |
| `QThread` referenced in `23` modules | `23` by text word match, `15` by AST code reference | Step 4 reports both and uses the AST figure for the delta |
| `14` `QThread` subclasses | `14` | Exact |
| `threading.Thread(` in `8` modules | `8` modules, `13` sites | Exact |
| YAML handling in `12` modules | `12` import `yaml` | Exact |
| About `99` direct `json` load and dump calls | `99` (`50` + `49`) | Exact |

### External guidance (web research)

- **Response-time limits.** Nielsen's three limits are `0.1 s` (feels instantaneous), `1 s`
  (flow of thought stays seamless), and `10 s` (limit for keeping attention). The rubric uses
  them as the `100 ms` and `1 s` main-thread blocking thresholds that
  [10-requirements.md](10-requirements.md) suggests, and `10 s` as the cancellation-latency
  ceiling. Sources:
  [NN/g: Response Times — The 3 Important Limits](https://www.nngroup.com/alertbox/response-times.html),
  [NN/g: The 3 Response Time Limits in Interaction Design](https://www.nngroup.com/videos/3-response-time-limits-interaction-design/).
- **Memory measurement.** `tracemalloc` traces Python allocations only. Its peak counter can be
  reset with `reset_peak()` to measure one section. Storing more traceback frames adds cost, so
  the harness keeps the default single frame and runs memory passes apart from timing passes.
  Source: [Python docs: tracemalloc](https://docs.python.org/3/library/tracemalloc.html).
- **Timing repetitions.** The `timeit` documentation recommends repeated runs and notes that
  higher values are usually caused by other processes, not by variation in Python's speed, so
  the minimum is a lower bound. The harness reports median, minimum, and maximum of repeated
  runs after a warm-up, and uses the median for bands. Source:
  [Python docs: timeit](https://docs.python.org/3/library/timeit.html).

### Performance audit topology

```mermaid
flowchart TB
    subgraph inputs ["Repository inputs (read-only)"]
        SRC["pypost/ (333 modules, 70,191 LOC)"]
        CONC["14 QThread subclasses, 13 thread sites, 1 executor, 2 Process sites, 1 Popen"]
        MT["processEvents 15, sleep 9, join 17, wait 25, QTimer 22, lock acquisitions 168"]
        SER["json 99, yaml 14, model_* 51, file I/O 50"]
        DOCS["8 doc/dev performance docs"]
        TESTS["13 perf/stress test modules, 13 slow modules"]
        HIST["PYPOST-689 baseline, R-P1-001..R-P3-004, sibling debt 1613..1617"]
    end

    subgraph tools ["Instruments"]
        MK["make test / lint / typecheck / verify-ai-tasks / check-*"]
        AST["Read-only AST and grep scanners (python3 -I, outside repo)"]
        MAN["Manual call-path tracing"]
        MS["Bounded scratch measurements (sandboxed, synthetic inputs)"]
    end

    subgraph phases ["Audit phases"]
        P0["0 Gates"] --> P1["1 Concurrency"] --> P2["2 Main thread"]
        P2 --> P3["3 Payloads"] --> P4["4 Folding/search"] --> P5["5 MCP"]
        P5 --> P6["6 Git"] --> P7["7 Startup"] --> P8["8 Storage/import"]
        P8 --> P9["9 689 delta"] --> P10["10 Synthesis"]
    end

    SRC --> AST
    CONC --> AST
    MT --> AST
    SER --> AST
    DOCS --> MAN
    TESTS --> MK
    tools --> phases
    HIST --> P9
    HIST --> P10
    P10 --> RPT["30-audit-report.md (Step 4)"]
```

---

## Implementation Plan

### Phase-to-requirement traceability matrix

| Audit phase | FRs / ACs | Primary mechanism (read-only) | Evidence produced |
| --- | --- | --- | --- |
| Phase 0: Gates, baseline test run, triage | `AC-10`, `AC-11`, `AC-12` | Allowlisted `make` targets through `td-log`; `git status` checks | Gate result table, failing node IDs, triage verdicts |
| Phase 1: Concurrency and lifecycle inventory | `FR-7`, `AC-6` (lifecycle part) | `M-2` site scan, `M-3` lifecycle attribution | Thread, worker, pool, process inventory with frequency, reuse, join/dispose, shutdown bound |
| Phase 2: Main-thread responsiveness inventory | `FR-4`, `AC-4` | `M-4` thread attribution, `M-5` blocking-time bands | Main-thread blocking table (trigger, dimension, guard, time) |
| Phase 3: Large payload path | `FR-1`, `AC-2` | `M-8` copy count, `M-6` bounds, `MS-2`/`MS-3` | Per-transport copy, bound, main-thread-step, and scaling tables |
| Phase 4: Folding, editor scanners, search | `FR-2`, `FR-3`, `AC-3` | `M-9` flow cards, doc-vs-code check, `MS-1`/`MS-4` | Scanner and search flow tables with doc conformance |
| Phase 5: Concurrent MCP multi-server | `FR-5`, `AC-5` | Call-path trace, `M-10` latency, `M-12` isolation, `MS-8`, existing stress tests | Start/stop scaling, call queueing, supervision cost, IPC size, isolation verdicts |
| Phase 6: Git library sync and cancellation | `FR-6`, `AC-6` (Git part) | `M-10` cancel latency, `M-4`, `MS-9` | Timeout table, cancel-to-stop bounds, main-thread exposure |
| Phase 7: Startup critical path | `FR-8`, `AC-7` (startup part) | `M-11` path map, `MS-10` import timing, `MS-5` workspace load | GUI and daemon critical-path tables with dimensions and timing evidence |
| Phase 8: Storage, serialization, import | `FR-9`, `FR-10`, `AC-7` (storage and import part) | `M-7` I/O inventory, `MS-5`/`MS-6`/`MS-7` | Per-data-type read/write table, write amplification, `10 MB` import profile |
| Phase 9: `PYPOST-689` delta | `FR-11`, `AC-8` | `M-13` growth metrics, four-state rubric, landed-fix evidence | Growth table, `12`-item scorecard, unticketed re-checks, new surfaces |
| Phase 10: Synthesis, dedup, deliverables | `FR-12`, `AC-1`, `AC-9` | `P0`–`P3` rubric, dedup rule, ownership ledger | `30-audit-report.md`, inputs to Steps 5–8 |

### Jira scope coverage

Every row of the Jira scope coverage map in [10-requirements.md](10-requirements.md) maps to a
phase and a report section (section numbers refer to the report outline under `Architecture`).

| Scope item | Requirement | Phase | Report section |
| --- | --- | --- | --- |
| Large response payload handling | `FR-1` | 3 | 5 |
| Code folding and editor scanners | `FR-2` | 4 | 6 |
| Search flows | `FR-3` | 4 | 6 |
| UI main-thread responsiveness | `FR-4` | 2 | 4 |
| Concurrent MCP multi-server operations | `FR-5` | 5 | 7 |
| Git library sync and cancellation | `FR-6` | 6 | 8 |
| Worker and thread lifecycle overhead | `FR-7` | 1 | 3 |
| Startup time | `FR-8` | 7 | 9 |
| Storage and JSON/YAML serialization | `FR-9` | 8 | 10 |
| Collection import scalability | `FR-10` | 8 | 10 |
| Findings in `ai-tasks/PYPOST-1618/` | `FR-11`, `FR-12` | 9, 10 | 11, 12 |
| Follow-up Jira issues | `FR-12` | 10 (Step 7 / Phase D) | 12 |

### Reference flow catalog

The phases trace these user flows. The catalog fixes coverage, so that each phase knows which
paths it must trace. **The catalog is not a severity input.** The rubric never asks whether a
flow is in this list. It asks only about measured or estimated impact and reachability.

| ID | Flow | Primary phase | Reference profile row |
| --- | --- | --- | --- |
| F-1 | Send an HTTP request and display the response (incl. retry, cancel) | 3 | Response payload |
| F-2 | Receive an SSE or chunked stream into the response view | 3 | Streaming |
| F-3 | Run a WebSocket session and inspect its message stream | 3, 4 | Streaming |
| F-4 | Display an MCP tool result | 3 | Response payload |
| F-5 | Open, fold, edit, highlight, and validate a body or response | 4 | Response payload |
| F-6 | Search a response, the collection tree, or a stream | 4 | Response payload, Collections, Streaming |
| F-7 | Start, stop, or reconfigure MCP servers; serve inbound tool calls | 5 | MCP |
| F-8 | Sync, clone, fetch, or discover a Git library; cancel it | 6 | Git library |
| F-9 | Start the desktop GUI to first usable window | 7 | Collections, History |
| F-10 | Start the headless daemon to ready state | 7 | Collections, MCP |
| F-11 | Load, reload, and save collections, environments, history, settings, manifests, overlays | 8 | Collections, History |
| F-12 | Import a collection file or a library collection | 8 | Import file |
| F-13 | Shut down the GUI or daemon while work is in flight | 1 | All |

### Detailed inspection phases

#### Phase 0 — Gates, baseline test run, and triage (`AC-10`, `AC-11`, `AC-12`)

1. **Pre-check:** confirm that (a) the system `python3 -V` reports `3.13`, because the marker
   and stamp names derive from it (`Makefile:13`–`14`, `:19`–`21`); (b) `.venv/.initialized-3.13`
   exists and is older than both stamps; and (c) `.venv/.venv-test-3.13` and
   `.venv/.venv-otel-3.13` are newer than `pyproject.toml` (`Makefile:44`, `:48`). Command:
   `python3 -V && ls -l --time-style=full-iso .venv/.initialized-3.13 .venv/.venv-*-3.13 pyproject.toml`. If
   any check fails, stop and report, because the allowlisted targets would then create the venv
   or reinstall packages.
2. **Baseline:** `td-log run test --task PYPOST-1618 -- make test`, **once**. The tree is the
   unmodified base commit, because the audit changes no code. Record the exit code, the duration,
   the pass/fail/skip counts, and every failing node ID.
3. **Flake check:** for each failing node ID, run
   `td-log run test --task PYPOST-1618 -- make test PYTEST_ARGS="<node id>"` **once**. Classify
   the failure as reproducible (fails again) or flaky (passes), and record the observed pass/fail
   rate.
4. **Triage:** search Jira with JQL `text ~ "<node id>"`. Link only an open issue that names the
   same node ID or file. The sibling keys `PYPOST-1474`, `1552`, `1553`, `1554`, `1566`, `1567`,
   `1636`, `1639`, `1640` are checked first. Every other failure becomes a
   `NON-BLOCKER — pre-existing` row for `60-tech-debt.md`, with the fields `AC-11` requires. No
   failure is fixed, skipped, or marked `xfail`.
5. **Other gates, once each:** `make lint`, `make typecheck`, `make verify-ai-tasks`,
   `make check-baseline-metrics`, `make check-mcp-fixtures`, `make check-ci-duration-evidence`,
   all through `td-log`. Their exit codes go into the report header.
6. **Evidence reuse:** pass/fail of the `13` perf and stress test modules in the baseline run,
   plus the budgets they assert (read from source), is evidence for Phases 1–8. A failing timing
   test is triaged as above and may also be cited by a finding.
7. **Integrity:** `git status --porcelain` shows only `ai-tasks/PYPOST-1618/` and the
   pre-existing untracked `ai-tasks/sprint-2129/`.

#### Phase 1 — Concurrency and lifecycle inventory (`FR-7`, `AC-6`)

1. Re-run `M-2` and list every `QThread` subclass, `threading.Thread` site, executor, `asyncio`
   loop, `multiprocessing.Process` site, and subprocess launch with `file:line`.
2. For each row, apply `M-3`: creation frequency (per application, per server, per operation,
   per item), reuse, start site, stop/cancel mechanism, join or `wait` with its timeout,
   `deleteLater` / dispose path, routing through `adaptive_thread_join` or
   `ZombieThreadRegistry`, and worst-case shutdown latency from the timeout constants.
3. Mark leak or zombie exposure: a thread or process that can outlive its owner without being
   registered, or a join without a timeout. Defects already in `PYPOST-1646` or `PYPOST-1649`
   are `Covered by`.
4. Compare with `PYPOST-689` (`4` `QThread` worker modules, `3` thread modules) and hand the
   thread attribution of each worker to Phases 2–8.

#### Phase 2 — Main-thread responsiveness inventory (`FR-4`, `AC-4`)

1. Start from the main-thread risk indicators (inventory table 3), including the `168` lock
   acquisition sites (lock waits are named by `FR-4`), and the serialization and I/O sites
   (table 4). For each lock acquired on the main thread, record which other threads take the same
   lock and the longest work they do while holding it. Add the slots connected to high-rate signals (from the `161` `Signal`
   declarations, filtered to those emitted from worker threads or stream paths).
2. Apply `M-4` to each candidate: `Main`, `Worker`, `Both`, or `Unknown`, with the call path
   that proves it.
3. For each `Main` or `Both` site, record the trigger, the input dimension (`M-5` vocabulary),
   the guard or background path, and the blocking time per `M-5` (measured or "by code
   analysis").
4. Review each nested `processEvents` loop for reentrancy (which handlers can run inside it) and
   for the continuous blocking interval between event-processing calls.
5. Cross-reference `PYPOST-1621` and `PYPOST-1647` instead of re-ticketing them.

#### Phase 3 — Large payload path (`FR-1`, `AC-2`)

1. Trace `F-1`–`F-4` from network receipt to screen and history storage: HTTP body reader,
   `HTTPClient` cap enforcement, SSE and chunked streaming, WebSocket stream retention, MCP tool
   result path, `ResponseView` display, pretty-print, highlighting, masking (`ResponseMaskWorker`),
   and history save.
2. Count payload copies per transport with `M-8`, split into transient and retained copies.
3. List the bounds that exist and the ones that are missing (`M-6`), for each of: response cap,
   streaming retained-message cap, MCP result size, history body size, highlight block size, and
   large-document thresholds.
4. Mark each processing step `Main` or `Worker` (`M-4`).
5. State memory and latency scaling at `100 KB`, `1 MB`, `10 MB`, `50 MiB`, and above the cap,
   and for streaming at `≥ 100` messages per second and `≥ 10,000` retained messages. Use
   `MS-2`/`MS-3` where the step is Qt-free, otherwise "by code analysis".
6. Masking safety for large payloads is `PYPOST-1634` and is cross-referenced.

#### Phase 4 — Folding, editor scanners, and search (`FR-2`, `FR-3`, `AC-3`)

1. Build an `M-9` flow card for each scanner: JSON, YAML, XML structure scanners (via
   `scan_text`), the background `FoldScanWorker`, applying fold regions, variable autocomplete,
   strict rendering, JSON highlighting, and validation.
2. Build an `M-9` flow card for each search flow: response search and match counting
   (`MATCH_COUNT_CAP`, `SEARCH_DEBOUNCE_MS`), collection tree search and filtering, stream
   inspector search, and any other incremental filter found by trace.
3. Check each card against its `doc/dev/` document and record conformance or drift with
   `file:line` on both sides.
4. Measure scanner cost at the payload sizes with `MS-1` and pure search logic with `MS-4`. Fold
   application, highlighting, and widget updates are "by code analysis" (see the offscreen Qt
   decision).

#### Phase 5 — Concurrent MCP multi-server operations (`FR-5`, `AC-5`)

1. Trace server start, stop, and reconfiguration through `MCPServerRegistry`,
   `McpProcessSupervisor`, the worker process (`mcp_worker_process.py`), and `core/qt/mcp_server.py`.
   For each, state whether the work for `N` servers is serial or parallel, and the per-server
   cost from timeouts and budgets (`DEFAULT_STOP_BUDGET_S`, start waits). Compute the bound at
   `N = 10`.
2. Inbound tool calls: concurrency limit (`DEFAULT_MAX_CONCURRENT_MCP_CALLS`), queueing
   behavior when the limit is reached, executor sizing (`mcp_server_registry.py:446`), and
   timeouts.
3. Supervision: heartbeat interval, monitor thread work per tick, and how cost grows with `N`.
4. IPC and proxy: what crosses the process boundary, how it is serialized, and the size limit if
   any. Measure serialization cost per payload size with `MS-8`.
5. Isolation (`M-12`): whether a slow or failing server can delay other servers or the GUI, and
   by how much in the worst case.
6. Existing evidence: `test_mcp_multiserver_stress_10x.py` and `test_mcp_process_stress_10x.py`
   results from the Phase 0 run, plus their asserted budgets. No MCP server is started by the
   audit outside `make test`.
7. `PYPOST-1647` (registry reconfiguration lock) and `PYPOST-1661` / `PYPOST-1664` are
   cross-referenced.

#### Phase 6 — Git library sync and cancellation (`FR-6`, `AC-6`)

1. Trace sync, clone, fetch, and manifest discovery from `LibraryPresenter` through
   `LibraryOperationWorker` / `ManifestDiscoveryWorker`, `LibraryManagerService`, and
   `GitService` (`subprocess.Popen` at `git_service.py:207`).
2. Record every subprocess timeout, polling interval, terminate grace period, and UI-side cancel
   timeout (`DEFAULT_CANCEL_TIMEOUT_MS`, `CANCEL_STATUS_TIMEOUT_MS`).
3. Compute the cancel-to-stop bound with `M-10` for each operation.
4. Mark any Git work or wait on the main thread (`M-4`), including `processEvents` in
   `library_presenter.py:1068`.
5. Measure manifest discovery over a synthetic `1,000`-file directory with `MS-9`. Git subprocess
   latency itself is not measured (see the measurement plan).
6. Argument and environment hardening (`PYPOST-1628`) and service duplication (`PYPOST-1622`)
   are cross-referenced.

#### Phase 7 — Startup critical path (`FR-8`, `AC-7`)

1. Apply `M-11` to the desktop GUI (`pypost/main.py` → composition → `MainWindow` → event loop)
   and the daemon (`pypost/daemon.py` → `DaemonRuntime`).
2. For each step, record whether it is synchronous on the critical path or deferred, and its
   input dimension (collections, environments, history, libraries, MCP servers, settings,
   styles).
3. Timing evidence: import-time cost of the entry modules with `MS-10`, and synthetic workspace
   load cost at the Collections and History profiles with `MS-5`/`MS-7`. The GUI is not launched.
   End-to-end time to first window is "by code analysis" as the sum of the measured and
   estimated steps.

#### Phase 8 — Storage, serialization, and collection import (`FR-9`, `FR-10`, `AC-7`)

1. With `M-7`, build a table per persisted data type (collections, environments, history,
   settings, library manifests, overlays, UI state): reader, writer, format (JSON or YAML),
   full-file or incremental write, atomic write, pretty-print, model validate and dump, thread.
2. Write amplification per user action (for example "rename one request"): bytes written divided
   by bytes logically changed, by code analysis, with `MS-5` sizes as input.
3. YAML↔JSON conversion cost with `MS-7`.
4. Collection import at the `10 MB` profile: decode, parse (`CollectionImportParseWorker`),
   conflict detection (`import_conflicts.py`), apply, and library collection import. Record the
   off-thread boundaries, cancellation (`M-10`), memory peak (`MS-6`), and any step that is
   quadratic in the number of items (by code analysis, confirmed by `MS-6` at two sizes).

#### Phase 9 — `PYPOST-689` baseline delta (`FR-11`, `AC-8`)

1. Growth table (`M-13`): every numeric row of `PYPOST-689` against the Step 4 value, with
   absolute and per-kLOC change.
2. Score each of `R-P1-001`–`R-P3-004` (`PYPOST-753`–`PYPOST-764`) with the four-state rubric
   under `Architecture`, using current `file:line` evidence and the landed-fix evidence (task
   folder or commit, inspected read-only with `git show --stat`).
3. Re-check `P-004`, `P-005`, `P-015` and the unticketed main-thread items (config load and save,
   style directory scan, synchronous environment load with encryption off, `wait_idle` plus
   `processEvents`) with the same rubric.
4. Name the new surfaces `PYPOST-689` did not cover: folding scanners, WebSocket streams, MCP
   result views, multi-server MCP worker processes, the Git library, collection import, YAML
   serialization, the daemon, and the agent sidecar's threads.

#### Phase 10 — Synthesis, dedup, and deliverables (`FR-12`, `AC-1`, `AC-9`)

1. Classify each confirmed gap with the `P0`–`P3` rubric and fill a finding card.
2. Apply the dedup rule. Fill the ownership ledger so that every finding has exactly one owner:
   a sibling key (`Covered by`), a `PYPOST-689` key (only when Resolved, as context), or a
   proposed new `Debt` item.
3. Write `30-audit-report.md`. Steps 5–8 then produce `40-code-cleanup.md`,
   `50-observability.md`, `60-tech-debt.md`, and the refreshed `doc/dev/performance_audit.md`.
4. Confirm `git diff --stat -- pypost/ tests/ scripts/ doc/ Makefile pyproject.toml .github/`
   and the lock files are empty at the end of Steps 4–7.

### Mandatory — Failing Repro (next Step 3)

**Step 3: N/A — no behavioral change (audit/analysis only).**

`PYPOST-1618` is a read-only performance and scalability audit. Per
[10-requirements.md](10-requirements.md) (`AC-12`, Explicit Non-Goals), it changes no production
code, tests, scripts, build files, lock files, CI workflows, or (before Step 8) `doc/`. There is
no runtime behavior to change, so there is no desired behavior for a red test to assert. Adding a
test under `tests/` would itself break `AC-12`, and adding benchmark code to the repository is an
explicit non-goal. Bounded scratch measurements live outside the repository and are evidence,
not tests. Every actionable finding becomes a follow-up `Debt` issue in Step 7 / Phase D, and
each of those tickets runs its own Top-Down Step 3 and writes its own failing repro (for
example a latency or memory budget test) before changing code.

### Step 4 `make` runs

| Target | Runs | Purpose | Notes |
| --- | --- | --- | --- |
| `test` | 1 | Baseline run on the unmodified base commit (`AC-11`) | Exit code and failing node IDs recorded |
| `test PYTEST_ARGS="<node id>"` | ≤ 1 per failing node ID | Flake classification (`AC-11`) | No other `PYTEST_ARGS` runs, so no extra timing runs of perf tests |
| `lint` | 1 (plus Step 5 re-run) | Gate | Static-analysis result only. The absence of `pypost/` changes is checked by `git diff --stat` (Phase 10 step 4), not by `lint` |
| `typecheck` | 1 | Gate | Baseline gate result recorded |
| `verify-ai-tasks` | 1 per step that edits artifacts | Artifact integrity | |
| `check-baseline-metrics`, `check-mcp-fixtures`, `check-ci-duration-evidence` | 1 each | Read-only consistency checks | `--check` mode only |

All runs use `td-log run test --task PYPOST-1618 -- make <target>`. Targets outside the `AC-10`
allowlist are never run.

### Steps 5–8 expectations

| Step | Artifact | Expected content |
| --- | --- | --- |
| 5 Code Cleanup | `40-code-cleanup.md` | No code to clean. Records `make lint` and `make verify-ai-tasks` results, Markdown hygiene of `ai-tasks/PYPOST-1618/*.md`, and the `git status` integrity check |
| 6 Observability | `50-observability.md` | No production logging or metrics are added. Records the performance-telemetry gaps observed during the audit (for example missing duration metrics on slow paths) as cross-references to `PYPOST-1617` keys or as inputs to Step 7, and confirms that the audit itself left no runtime artifacts |
| 7 Technical Debt | `60-tech-debt.md` | Consolidated `Debt` items with acceptance criteria, each owning one or more findings; the `PYPOST-689` scorecard residuals; failing-test `NON-BLOCKER — pre-existing` rows; the dedup ledger. Jira keys are written back after Phase D |
| 8 Dev Docs | `doc/dev/performance_audit.md`, `70-dev-docs.md` | Refreshed summary with `PYPOST-689` figures relabelled as the historical baseline, current inventory, delta scorecard, and the fixed self-referential thread-model link (`performance_audit.md:36`) |

---

## Architecture

### Audit execution pipeline

```mermaid
flowchart LR
    P0["Phase 0<br/>Gates"] --> P1["Phase 1<br/>Concurrency"]
    P1 --> P2["Phase 2<br/>Main thread"]
    P2 --> P3["Phase 3<br/>Payloads"]
    P2 --> P4["Phase 4<br/>Folding/search"]
    P1 --> P5["Phase 5<br/>MCP"]
    P1 --> P6["Phase 6<br/>Git"]
    P2 --> P7["Phase 7<br/>Startup"]
    P2 --> P8["Phase 8<br/>Storage/import"]
    P3 --> P9["Phase 9<br/>689 delta"]
    P4 --> P9
    P5 --> P9
    P6 --> P9
    P7 --> P9
    P8 --> P9
    P9 --> P10["Phase 10<br/>Synthesis"]
    P10 --> RPT["30-audit-report.md"]
    RPT --> TD["60-tech-debt.md + Jira (Phase D)"]
    RPT --> DOC["doc/dev/performance_audit.md (Step 8)"]
```

Phase 0 runs first, because its test results are evidence for later phases. Phase 1 gives the
thread attribution of every worker. Phase 2 gives the main-thread verdict of every candidate
site. Phases 3–8 are independent of each other once Phases 1 and 2 are done. Phase 9 needs their
numbers, and Phase 10 needs everything.

### Audit modules and interfaces

| Module | Phase | Responsibility | Inputs | Outputs (interface to next phase) |
| --- | --- | --- | --- | --- |
| Gate Runner | 0 | Run allowlisted targets, triage failures | `Makefile`, `td-log`, Jira JQL | Gate table, failing node IDs, triage rows |
| Concurrency Scanner | 1 | AST inventory of primitives (`M-2`) | `pypost/**/*.py` | Site records: `path`, `line`, `kind`, `component`, `enclosing` |
| Lifecycle Attributor | 1 | Frequency, reuse, join/dispose, shutdown bound (`M-3`) | Site records, `cancellation.py`, `zombie_thread_registry.py` | Lifecycle table |
| Main-Thread Classifier | 2 | Thread attribution (`M-4`) and blocking bands (`M-5`) | Indicator records, lifecycle table, slot connections | Main-thread table: site, trigger, dimension, guard, time, band |
| Payload Tracer | 3 | Copy count (`M-8`), bounds (`M-6`), scaling | `F-1`–`F-4` paths, `MS-2`/`MS-3` results | Per-transport tables |
| Scanner and Search Reviewer | 4 | Flow cards (`M-9`), doc conformance | Fold and search modules, `doc/dev/` docs, `MS-1`/`MS-4` | Flow cards, drift list |
| MCP Concurrency Reviewer | 5 | Scaling, queueing, supervision, IPC, isolation (`M-10`, `M-12`) | MCP modules, stress test results, `MS-8` | MCP tables and isolation verdicts |
| Git Cancellation Reviewer | 6 | Timeouts, cancel-to-stop (`M-10`), main-thread exposure | Library and Git modules, `MS-9` | Git tables |
| Startup Mapper | 7 | Critical paths (`M-11`) | `main.py`, `daemon.py`, composition, `MS-10`/`MS-5` | Startup tables |
| Storage and Import Reviewer | 8 | I/O inventory (`M-7`), amplification, import profile | Storage modules, import modules, `MS-5`/`MS-6`/`MS-7` | Storage and import tables |
| Measurement Harness | 3–8 | Bounded sandboxed runs (`M-14`) | Scratch scripts, synthetic inputs | Result records (see contract) |
| Delta Reconciler | 9 | Growth (`M-13`) and four-state scores | `PYPOST-689` artifacts, landed-fix evidence, Phase 1–8 outputs | Growth table, scorecard, new surfaces |
| Synthesis and Dedup Engine | 10 | Rubric, dedup, ownership ledger, report | All outputs, sibling `60-tech-debt.md` | `30-audit-report.md` |

Scanner sources and measurement scripts stay outside the repository (no `scripts/` edits) and
are pasted verbatim into the report appendix, so that every number can be reproduced.

### Deterministic measurement definitions

All static scanners parse files with `ast.parse` (or `grep`), never import `pypost`, and run as
`python3 -I <scanner>.py /home/src/pypost` from
`/tmp/claude-501/s/111847176385/scratchpad/p1618/`, each under `timeout 60`.

- **`M-1` Component:** first match wins: `pypost/agent/**` → Agent; `pypost/ui/**`,
  `pypost/main.py`, `pypost/__main__.py` → GUI; stem contains `daemon` → Daemon; stem contains
  `mcp` → MCP; stem contains `git` or `library` → Git / library; otherwise → Core services.
  Physical LOC is `len(text.splitlines())`.
- **`M-2` Primitive sites:** *Input:* `pypost/**/*.py`. *Output:* one record per site with
  `path`, `line`, `kind`, `component`, enclosing class and function. *Kinds:* `QThread`
  subclass (`ClassDef` base ends with `QThread`); thread creation (call to `threading.Thread` or
  imported `Thread`); executor (`ThreadPoolExecutor`, `ProcessPoolExecutor`, `QThreadPool`);
  process (`multiprocessing.get_context`, `<ctx>.Process`); subprocess (`subprocess.run`,
  `Popen`, `check_output`, `check_call`, `call`); event loop (`asyncio.run`,
  `asyncio.new_event_loop`); lock and event constructors; **lock acquisition** (`with` or
  `async with` on an expression whose last name matches `(?i)lock|mutex|cond|semaphore`,
  `.acquire()` calls, `QMutexLocker(...)`); `processEvents`; `time.sleep`;
  `.join` (excluding `os.path` and `shlex` receivers); `.wait`; `QTimer` and `singleShot`;
  `Signal`; JSON, YAML, `model_validate*`, `model_dump*`, file I/O, `os.replace`/`os.rename`;
  UPPER_CASE numeric constants whose name matches
  `MAX|LIMIT|CAP|THRESHOLD|TIMEOUT|DEBOUNCE|INTERVAL|BUDGET|_BYTES|_CHARS|_LINES`.
  *Bound:* `60 s`, read-only.
- **`M-3` Lifecycle attribution (per `M-2` concurrency record, by manual trace):**
  **frequency** = `per-app` (created once per process), `per-server` (once per MCP server or
  library), `per-operation` (once per user action or request), or `per-item` (once per element of
  an input collection); **reuse** = yes or no; **stop path** = cancellation token, `quit()`,
  `requestInterruption()`, event, terminate/kill, or none; **join** = call site and timeout
  (`none` if unbounded); **dispose** = `deleteLater`, registry hand-off (`ZombieThreadRegistry`),
  `adaptive_thread_join`, or none; **shutdown bound** = sum of the timeouts on the shutdown path,
  or `unbounded` if any wait on that path has no timeout.
- **`M-4` Thread attribution:** a site is `Main` if a call path exists from a Qt GUI-thread
  entry (widget or presenter method, slot connected with automatic or direct connection from a
  GUI-thread object, `QTimer` callback owned by a GUI-thread object, `MainWindow` construction,
  `main()` before or around `app.exec()`) to the site without crossing a worker boundary. Worker
  boundaries are `QThread.run`, the target of `threading.Thread`, an executor submission, a
  child process, and a queued signal emitted from a worker into a worker-owned object. `Worker`
  if every path crosses a boundary. `Both` if paths of both kinds exist. `Unknown` if dynamic
  dispatch hides the caller; `Unknown` sites are listed and are never rated above the level that
  their `Worker` interpretation would get. The proving path is written as a hop list of
  `file:line` entries.
- **`M-5` Blocking time and bands:** **blocking time** = the longest continuous interval in
  which the Qt main thread does not process events for one trigger. Time inside a nested
  `processEvents` call is not blocking, but each sleep or wait between such calls is. A bounded
  wait counts at its timeout value (worst case). The estimate is `measured` (from `M-14`, at the
  stated size) or `by code analysis` (unit cost × reference size, with the unit cost source
  stated). Estimates are a range `[low, high]`. **Bands:** `< 100 ms`, `100 ms – < 1 s`,
  `≥ 1 s`, `unbounded` (a wait with no timeout or a loop with no exit bound). **Input dimension
  vocabulary:** payload bytes, stream messages per second, retained messages, collection count,
  request count, environment count, history entries, history body bytes, import bytes, MCP server
  count, concurrent tool calls, library file count, style count, settings size.
- **`M-6` Bounds and guards:** a **bound** is a cap, threshold, debounce, timeout, concurrency
  limit, or `maxlen` that limits cost along a path. Sources: `M-2` constants, settings model
  defaults, keyword arguments (`maxlen=`, `timeout=`), and manual trace. Each bound is recorded
  with its dimension, value, default, the paths that enforce it, and the paths that do not. A
  **missing bound** is a buffer, list, queue, or loop whose size or iteration count grows with an
  input dimension on a path where no bound applies.
- **`M-7` Storage records:** per persisted data type: reader and writer `file:line`, format,
  **write mode** (`full-file` = the whole file is serialized and rewritten for any change;
  `incremental` = only changed records are written; `append`), atomic (temp file plus
  `os.replace`) or not, `indent` setting, model validate and dump calls on the path, and thread
  (`M-4`). **Write amplification** = bytes written for one user action divided by the bytes of
  the records that action changes, computed from the format and the `MS-5` workspace sizes.
- **`M-8` Payload copy count:** a **copy** is a new object that holds `O(n)` of the payload
  (`n` = payload bytes): a bytes join, a decode to `str`, a parsed JSON tree, a pretty-printed or
  masked string, a `QString` conversion at `setPlainText`/`append`, a history entry, an IPC
  message or pickle. A copy is **transient** if it is released when the operation ends, and
  **retained** if it lives while the response, stream, tab, or history entry exists. The count is
  per transport and per stage, with `file:line` for each stage.
- **`M-9` Flow card (scanner, editor feature, search):** thread (`M-4`), trigger (keystroke,
  text change, response load, explicit action), debounce (ms) or coalescing (generation counter,
  cancel of stale work), result cap, size threshold or guard, scaling class by code analysis
  (`O(n)` per trigger, `O(n·m)`, or worse), measured cost at the payload sizes where `M-14`
  applies, and conformance with the matching `doc/dev/` document (`Conforms`, `Drift`, or
  `Undocumented`).
- **`M-10` Cancellation and shutdown latency:** **cancel-to-stop** = the time from the user's
  cancel action (or a shutdown request) until the work stops consuming CPU, network, or a
  subprocess, and its thread or process has exited or been handed to `ZombieThreadRegistry`.
  Upper bound by code analysis = poll or check interval + the longest step that cannot be
  interrupted (with its own timeout) + terminate grace + join timeout. `unbounded` if any term
  has no timeout. A UI that shows "cancelled" while the work continues is recorded separately as
  *UI-acknowledged* versus *work-stopped*.
- **`M-11` Startup critical path:** an ordered hop list from the entry point to **first usable
  window** (GUI: `MainWindow` is shown and `app.exec()` has started processing events, so the
  user can interact; data that loads in the background after this point is off the critical
  path) or to **daemon ready** (the point after which the daemon's configured services accept
  requests; Step 4 names the exact line in `DaemonRuntime`). Each hop is `sync` (on the critical
  path) or `deferred` (worker, timer, or after the event loop starts), with its input dimension
  (`M-5` vocabulary).
- **`M-12` Isolation verdict (MCP and Git):** for each shared resource on the path (GUI thread,
  registry or supervisor lock, executor slots, call-concurrency slots, monitor thread, IPC
  pipe), state whether one slow or failing operation holds it. Verdict: `Isolated` = no shared
  resource is held for longer than `100 ms` by a slow operation; `Bounded interference` = held,
  with a worst case from timeouts; `Unbounded interference` = held with no timeout. The worst-case
  delay to the other servers and to the GUI is reported separately.
- **`M-13` Growth metrics:** for each `PYPOST-689` numeric row (thread and worker modules,
  `render_string` references, history cap, large-document threshold, MCP activity cap, and any
  other number in its report), the Step 4 value with the same definition where possible. Where
  the definition differs, both definitions are shown. Per-kLOC density uses `M-1` LOC.
- **`M-14` Bounded measurement harness:** see the next section.

### Bounded runtime measurement plan (`M-14`)

#### Decision

Runtime measurement is allowed only for **Qt-free logic**, in a sandbox, on synthetic inputs, with
hard time and size bounds. Everything that needs a Qt application instance, a widget, a running
server, a network socket, or a Git subprocess is assessed **by code analysis** plus the existing
test evidence from the Phase 0 `make test` run, and is labelled that way.

**Offscreen Qt is not used for measurements.** No scratch script creates a `QCoreApplication`,
`QGuiApplication`, or `QApplication`, and no widget or `QTextDocument` is instantiated. Importing
a `pypost` module that imports PySide6 types at module level is allowed (for example the fold
scanners import `QTextDocument` for type use but expose a `str`-based `scan_text`). Reasons:

1. [10-requirements.md](10-requirements.md) (Constraints) limits measurements to "logic that
   does not need a GUI" and assigns GUI responsiveness to code analysis and test evidence.
2. Offscreen rendering times do not represent a real display. Qt rendering and GPU performance
   are out of scope, as they were in `PYPOST-689`.
3. A Qt application in a scratch script pulls in widget lifecycles, `QThread` workers, and the
   native-crash exposure already ticketed for GUI suites (`PYPOST-1636`), which conflicts with
   the bounded, read-only contract.
4. The existing GUI tests already run under `QT_QPA_PLATFORM=offscreen` in `make test`
   (`Makefile:170`–`173`), so their results and asserted budgets are available without a new
   harness.

**No network, no servers, no Git subprocess.** MCP servers are not started outside `make test`
(starting them opens sockets, which counts as network use). Git subprocess latency measures the
`git` binary, not PyPost. The PyPost-controlled terms of Git cancellation (poll interval,
terminate grace, timeouts) are visible in code and are assessed with `M-10`.

#### Sandbox and guards (contract)

| Aspect | Contract |
| --- | --- |
| Location | Scripts in `/tmp/claude-501/s/111847176385/scratchpad/p1618/ms/`, synthetic inputs in `.../p1618/inputs/`, outputs in `.../p1618/out/`, sandbox home in `.../p1618/home/` |
| Interpreter | `/home/src/.venv/bin/python -I -B` (`-I` ignores `PYTHON*` variables and the user site; `-B` writes no `.pyc` into the repository). The script adds `/home/src` to `sys.path` itself |
| Environment | `env -i PATH=/usr/bin:/bin HOME=<sandbox home> XDG_CONFIG_HOME=<home>/.config XDG_DATA_HOME=<home>/.local/share XDG_CACHE_HOME=<home>/.cache XDG_STATE_HOME=<home>/.local/state TMPDIR=<sandbox>/tmp QT_QPA_PLATFORM=offscreen`, wrapped in `timeout -k 5 180`. `TMPDIR` keeps `tempfile` inside the sandbox. `platformdirs` (used by `config_manager.py:9`, `daemon_config.py:9`) then resolves into the sandbox, never into the user's PyPost data directories |
| Write guard | A `sys.addaudithook` installed before any `pypost` import raises when the path is outside `.../p1618/` on: the `open` event with a write, append, create, or update mode string; the `open` event with mode `None` and integer flags that include any of `O_WRONLY`, `O_RDWR`, `O_CREAT`, `O_TRUNC`, `O_APPEND` (this is how `os.open` and `tempfile.mkstemp` appear, used by pypost at `core/local_overlay_manager.py:173` and `core/library_connection_store.py:126`; checked on Python `3.13.5` in this step); and the `os.mkdir`, `os.rmdir`, `os.rename` (also raised by `os.replace`), `os.remove`, `os.truncate`, `os.chmod`, `os.chown`, `os.symlink`, `os.link`, `os.utime`, and `shutil.rmtree` events (`os.chmod` is used at `core/local_overlay_manager.py:132`, `:178`, `:199` and `ui/mcp_persistence_transaction.py:565`–`582`). The audit hook cannot see writes made by native code (for example Qt `QSettings` or `QFile`); those are covered by the sandboxed `HOME`, `XDG_*`, and `TMPDIR`, and by the before/after integrity check |
| Network and process guard | The same audit hook raises on `socket.connect`, `socket.bind`, `socket.getaddrinfo`, `subprocess.Popen`, `os.system`, `os.fork`, `os.forkpty`, `os.posix_spawn`, `os.exec`, and `os.spawn`. It also raises on the `import` event for `multiprocessing.popen_spawn_posix`, `multiprocessing.popen_fork`, `multiprocessing.popen_forkserver`, and `multiprocessing.resource_tracker`: a spawn-context `Process.start()` (used by pypost at `core/mcp_process_supervisor.py:118`, `:265`, `:1118`) raised none of the process events on Python `3.13.5` in a scratch probe in this step, and these lazy imports at `start()` were its only audit events. Importing `multiprocessing` itself stays allowed. Blocking `multiprocessing.resource_tracker` also aborts cases that create spawn-context `Lock`, `Queue`, or `Event` objects or import `multiprocessing.managers` / `shared_memory`; this is acceptable, because such cases are outside the Qt-free logic scope. A guard hit aborts that case, and the case is reported as "not measurable without network or subprocess" |
| Resource bounds | `timeout -k 5 180` per script; `resource.setrlimit(RLIMIT_DATA, 3 GiB)` inside the script as the primary memory limit (the machine has about `5` GiB). `RLIMIT_AS` is not used: it counts all reserved address space, including `PROT_NONE` reservations (such as glibc `malloc` arena reserves) and shared or file-backed library mappings (PySide6 and Qt libraries), so a `MemoryError` under it can appear long before real memory use is high. On Linux since `4.7` (the audit machine runs `6.8`), `RLIMIT_DATA` counts private writable mappings (heap and anonymous `mmap`), which is where Python objects live, and ignores those reservations and library mappings. Thread stacks (`8 MiB` each by default) are private writable mappings and count under both limits (confirmed by a scratch probe in this step: with `RLIMIT_DATA` at baseline plus `20 MiB`, the third thread failed with `RuntimeError: can't start new thread`); for Qt-free scripts with few threads this is negligible at `3 GiB`. Largest single synthetic input `64 MiB` (above the `50 MiB` cap). A case whose single repetition exceeds `30 s` is stopped after that repetition and reported as `> 30 s at <size> (1 rep)` |
| Repetition | 1 warm-up plus 5 timed repetitions with `time.perf_counter_ns`, `gc.collect()` between repetitions; median (used for bands), minimum, and maximum reported. Memory is measured in a separate pass with `tracemalloc` (default 1 frame, `reset_peak()` per case) plus the `ru_maxrss` delta |
| Inputs | Generated deterministically (fixed seed) by a generator script into `inputs/`. No user data, no files copied from `~` or from repository fixtures that may contain secrets. Shapes are documented with each case (depth, array length, string length, number of requests) |
| Environment record | Captured by the session shell before the run (the scripts cannot start processes): commit hash, `uname -srm`, `lscpu` CPU count, RAM, and load average, written to `out/env.json`. The scripts add the Python, PySide6, and pydantic versions and copy the record into every output file |
| Output record | One JSON line per case: `case`, `target` (`module:function`), `size`, `reps`, `median_ms`, `min_ms`, `max_ms`, `peak_tracemalloc_bytes`, `maxrss_delta_kb`, `guard_hits`, `env` |
| Integrity check | Before and after each measurement session: `git -C /home/src status --porcelain` must be unchanged, and `find /home/src/pypost -newer <session marker> -name '*.pyc'` must be empty |
| Labelling | Every figure is "indicative, on the audit machine" with its environment, size, and repetition count. No scaling factor to other hardware is applied |

#### Candidate measurements

Each candidate runs only if its target is a Qt-free function with no network, process, or
user-directory side effects. If Step 4 finds that it is not, the candidate becomes "by code
analysis" and the reason is recorded. Targets are named by function in Step 4, not here.

| ID | Target logic | Sizes | Phase |
| --- | --- | --- | --- |
| MS-1 | JSON, YAML, XML `scan_text` structure scanners | `100 KB`, `1 MB`, `10 MB`; JSON also `50 MiB` | 4 |
| MS-2 | Response formatting path: decode, `json.loads`, pretty-print as called by the response display path | `100 KB`, `1 MB`, `10 MB`, `50 MiB` | 3 |
| MS-3 | Qt-free masking and sanitizing functions used on response and history bodies | `100 KB`, `1 MB`, `10 MB` | 3 |
| MS-4 | Qt-free search and match-counting logic (if any) | `100 KB`, `1 MB`, `10 MB`; `1,000` and `5,000` requests | 4 |
| MS-5 | Collection model validate, dump, and JSON serialize; storage load and save into the sandbox | `100` files × `50` requests; one collection of `1,000` requests | 7, 8 |
| MS-6 | Collection import decode, parse, conflict detection | `10 MB` import file; also `2.5 MB` to check growth order | 8 |
| MS-7 | History save and load at `500` entries with large bodies; YAML↔JSON conversion | `500` entries × `100 KB`; YAML `1 MB`, `10 MB` | 7, 8 |
| MS-8 | Serialization of MCP tool results as they cross the IPC boundary (same codec as the code uses) | `100 KB`, `1 MB`, `10 MB` | 5 |
| MS-9 | Library manifest discovery over a synthetic directory tree (filesystem only) | `1,000` files; `5,000` files | 6 |
| MS-10 | Import time of the entry modules: `/home/src/.venv/bin/python -I -B -X importtime ms/import_probe.py <module>`, run with the same `env -i` / `XDG_*` / `TMPDIR` environment and `timeout -k 5 180` as every other case. The wrapper installs the audit hook and resource limit first and only then imports `<module>`; no `-c` one-liner is used, so the guards apply to the imports being timed | `pypost.main`, `pypost.daemon`, `pypost.ui.main_window` | 7 |

### Severity rubric (`P0`–`P3`)

#### Definitions used by the rubric

- **Reachable:** the trigger is a normal user action or an automatic event, the input is at or
  below the largest reference profile size for its dimension, and no non-default setting is
  needed. The "above the cap" payload row is given the concrete value `64 MiB` (the largest
  harness input), so payloads up to `64 MiB` are within the profile.
- **Evaluation order:** the base level is judged at the size and settings the trigger actually
  needs, which may be larger than the profile or need a non-default setting. The reachability
  adjustment is then applied once to that base level.
- **Main-thread blocking time:** as defined in `M-5`, measured or estimated.
- **Unbounded memory growth:** memory retained by the application grows with an input dimension
  (payload size, stream duration, number of messages, imports, operations) on a path with no
  bound (`M-6`), and is not released until the owning object (tab, stream, session) is closed or
  the application restarts.
- **Memory failure:** either (a) **observed:** a `MemoryError`, an OOM termination, or a crash
  in `M-14` that comes with evidence of real memory use: the `tracemalloc` peak or `ru_maxrss`
  recorded at the failure is at least `2.25 GiB` (`75 %` of the `3 GiB` `RLIMIT_DATA` limit; the
  margin covers interpreter and library memory that `tracemalloc` does not see). A failure
  without that evidence, and any `RuntimeError: can't start new thread` raised under the limit,
  is recorded as a **harness artifact**, not a finding, and the case is
  re-run once in a fresh process; if it repeats without evidence, the case is assessed by code
  analysis. Or (b) **computed:** the per-unit memory cost from `M-8` and `M-14` times the size
  the trigger needs exceeds `3 GiB`.
- **Indefinite hang:** the main thread blocks, or application exit does not complete, with no
  timeout on the wait or loop that causes it (band `unbounded` in `M-5` or `M-10`).
- **Throughput loss:** either (a) `N` independent operations at the reference count (for
  example `10` MCP servers or the concurrency limit of tool calls) take at least `2×` the time of
  the slowest single operation because of a serialization point (lock, single thread, serial
  loop) that the operations do not need; or (b) a stream path whose main-thread occupancy at
  `100` messages per second is at least `50 %`.
- **Memory amplification:** peak memory for one payload operation divided by the payload size,
  from `M-8` and `M-14`.

#### Base criteria

The base level is the **highest** level whose criteria the evidence meets, judged at the size
and settings the trigger needs (see Evaluation order). Examples in the
table are hypothetical illustrations of each level. They are not findings about the current code.
Whether a verified fact (for example the `15` `processEvents` sites in inventory table 3) is a
defect, and at which level, is decided only in Step 4.

| Severity | Criteria (any one; default settings unless the reachability adjustment applies) | Hypothetical examples | Remediation expectation |
| --- | --- | --- | --- |
| **P0 — Critical** | Memory failure; indefinite hang of the main thread or of application exit; a reentrancy or concurrency path shown to crash or deadlock | A payload path that is shown to exceed the memory limit at the `50 MiB` profile; a shutdown wait with no timeout on a thread that can block forever on network input | Immediate blocker ticket |
| **P1 — High** | Main-thread blocking `≥ 1 s`; unbounded memory growth; cancel-to-stop `unbounded` (`M-10`) while the UI stays responsive; a shutdown step `unbounded` while application exit still completes (for example by abandoning a daemon thread); stream main-thread occupancy `≥ 100 %` at `100` messages per second (backlog grows without limit) | A synchronous load that takes several seconds at the Collections profile; a retained message list with no cap on a long-lived stream; a worker that keeps running after cancel until a network read returns | High-priority `Debt` ticket |
| **P2 — Medium** | Main-thread blocking `100 ms – < 1 s`; throughput loss; cancel-to-stop or shutdown bounded but worst case `> 10 s`; `Bounded interference` (`M-12`) whose worst-case delay to other operations or the GUI is `≥ 1 s`; memory amplification `≥ 10×` at the `10 MB` payload profile or above | A pretty-print that takes about half a second at `1 MB`; independent operations that run one after another although nothing requires it, so the total time grows with their number; a cancel that waits up to `30 s` for a timeout | Scheduled `Debt` ticket |
| **P3 — Low** | Main-thread blocking `< 100 ms` at reference sizes but growing with a dimension and with no guard; a missing bound or guard whose effect stays below the `P2` thresholds at the size the trigger needs; per-operation thread or process creation where reuse would avoid repeated cost, with no user-visible effect at reference sizes; drift between a `doc/dev/` performance document and the code | A scan with no size threshold that stays below `100 ms` up to `10 MB`; a performance document that names a debounce value the code no longer uses | Low-priority hygiene ticket or accepted note |

Facts that meet none of the criteria are recorded as **compliant practice** in the report and get
no severity.

#### Tie-break and evidence rules

1. **Highest criterion wins:** when the evidence meets criteria at several levels, the highest
   level applies. One finding has one severity.
2. **Measured over estimated:** a measured value (`M-14`) is used over a code-analysis estimate
   for the same path and size.
3. **Estimate ranges:** when an estimate is a range `[low, high]` that crosses a threshold, the
   level of `low` applies, because severity must be backed by evidence. The card records the
   level of `high` as "upper estimate", and the Step 7 item includes a measurement acceptance
   criterion.
4. **`Unknown` thread attribution:** rated as if the site were `Worker` (`M-4`), with the
   attribution gap noted.
5. **Nested `processEvents`:** the time inside the nested call is not blocking time (`M-5`).
   Reentrancy is rated by its demonstrated consequence (crash or deadlock → `P0` criterion;
   otherwise `P3` hygiene). It is never rated by the presence of the call alone.
6. **Complexity alone:** a super-linear algorithm with no measured or estimated user-visible
   effect at reference sizes is at most `P3` (Non-Functional Requirement "User-perceived impact
   first").
7. **Sibling coverage:** a finding fully covered by a sibling key (dedup rule) gets no severity
   and appears as `Covered by <key>`.
8. **`PYPOST-689` residuals:** a residual of a Partially resolved or Regressed follow-up becomes
   a new finding with its own severity from these criteria, citing the original key.

#### Reachability adjustment (applied once, after the base level)

This is the only adjustment. There is no upward escalation by component or flow.

1. If the trigger needs a **non-default setting**, or an input **larger than every reference
   profile size** for its dimension (for payloads: larger than `64 MiB`), the base level is lowered by exactly one level: `P0` → `P1`,
   `P1` → `P2`, `P2` → `P3`. `P3` stays `P3`.
2. The adjustment is applied once, even if both conditions hold.
3. The card records the base level, the adjustment, and its reason.
4. Worked cases (hypothetical): a `P1` block of `1.5 s` that needs a non-default
   "pretty-print large responses" setting becomes `P2`; for a `100 MB` response with the
   default `50 MiB` cap, an enforced cap stops the input from reaching the display path, so the
   display path is assessed at the cap (`50 MiB`, within the profile, no adjustment), and the cap
   handling itself (what happens to the bytes beyond it) is assessed as its own path; a `P2` block that needs a `20,000`-request collection (above the
   `5,000`-request profile) becomes `P3`.

#### Mapping from the `PYPOST-689` P1–P3 scale

`PYPOST-689` defined its scale in one line (`30-audit-report.md:36`). Its ratings are shown next
to the new ones in the scorecard for comparison only. **They are not converted.** Every
re-checked item is rated from scratch with the criteria above and current evidence.

| `PYPOST-689` level | `PYPOST-689` definition | Comparable `PYPOST-1618` criteria | Notes |
| --- | --- | --- | --- |
| — | No `P0` level | `P0` | A `P0` can come only from the new `P0` criteria |
| P1 | OOM risk or multi-second main-thread block | `P1` (block `≥ 1 s`, unbounded memory) or `P0` (memory failure, indefinite hang) | "OOM risk" splits into unbounded growth (`P1`) and demonstrated or computed failure (`P0`) |
| P2 | Noticeable latency or missed optimization | `P2` (block `100 ms – < 1 s`, throughput loss) or `P3` (missed optimization with no user-visible effect at reference sizes) | The old scale mixed latency with optimization; the new one separates them |
| P3 | Documented gap or minor hygiene | `P3` | |

### Delta-status rubric against `PYPOST-689`

`AC-8` and `FR-11` require **exactly one of four states** for each of the `12` follow-ups. The
same four states are used for the re-checked unticketed items (`P-004`, `P-005`, `P-015`, and
the main-thread items). New surfaces are a separate list, not a fifth state.

**Equivalent paths** of a follow-up are (a) the paths named in its finding and remediation text,
and (b) paths added since `PYPOST-689` that perform the same operation on the same data class
(for example another transport that receives response bodies, for `R-P1-001`).

| State | Definition | Verification rule |
| --- | --- | --- |
| **Resolved** | The defect no longer occurs on any equivalent path, and the fix is effective (defined below) | `file:line` evidence of the fix on every equivalent path; any guard threshold is at or below the size where the original defect became user-visible |
| **Partially resolved** | The fix is present on at least one equivalent path, but at least one equivalent path lacks it, or the fix is not effective (defined below) | Evidence of the fix plus at least one uncovered path or ineffective threshold, each with `file:line` |
| **Regressed** | A fix landed (task folder or commit), the landed commit changed an equivalent path, and the current code is weaker than the landed fix: removed, bypassed, threshold relaxed, or moved back to the main thread | Landed-fix evidence (`git show --stat <commit>` or `ai-tasks/PYPOST-<n>/`) compared with current `file:line` |
| **Not addressed** | No fix is found on any equivalent path, and no landed fix touched an equivalent path | Original site and equivalent paths cited, unchanged in behavior |

**Effective** means: for a follow-up with a size dimension (for example `R-P1-001` payload bytes,
`R-P3-003` body size), the fix works at the reference sizes, and any guard threshold is at or
below the size where the original defect became user-visible. For a follow-up without a size
dimension, the fix covers the current equivalent scope: `R-P3-001` (`PYPOST-761`, template render
duration histogram) is effective when the metric is recorded on every current template render
path; `R-P3-004` (`PYPOST-764`, client thread model docs) is effective when the documented thread
model covers the current thread inventory from Phase 1 (every `QThread` subclass, thread creation
site, executor, and process kind).

**Precedence:** if evidence fits both Regressed and Partially resolved, the state is
**Regressed**. When landed-fix evidence exists and no equivalent path keeps the fix, the state is
**Regressed**, not Not addressed; Not addressed is used only when no landed fix touched that
path. Landed-fix evidence counts for a path only if `git show --stat` of the landed commit (or
the files listed in its `ai-tasks/PYPOST-<n>/` folder) shows that it changed that equivalent path;
a landed commit that never touched the path does not make the state Regressed. Jira status (`Done` for all `12`) is recorded next to the state but never decides
it. For the unticketed items, Regressed means the behavior is worse than `PYPOST-689` recorded
(for example a longer sleep or more data on the same path). A follow-up whose target symbol was
removed or replaced is scored by whether the defect still occurs in the replacement code:
Resolved, Partially resolved, Regressed (when the landed fix had changed the replaced path and
the replacement lacks it), or Not addressed (only when no landed fix touched that path). The
replacement is cited.

### Target `30-audit-report.md` structure (Step 4)

1. **Header and executive summary (`AC-1`):** date, commit, scale, gate results, top risks by
   severity, `PYPOST-689` scorecard summary, verdict.
2. **Scope, non-goals, boundaries, methodology (`AC-1`, `AC-10`):** sibling boundary table,
   reference profiles (with any refinement and its reason), reference flow catalog, `M-1`–`M-14`,
   environment record.
3. **Concurrency and lifecycle inventory (`AC-6`):** `M-2`/`M-3` table, comparison with
   `PYPOST-689` counts, leak and zombie exposure, cross-references to `PYPOST-1646` and
   `PYPOST-1649`.
4. **Main-thread inventory (`AC-4`):** one row per blocking site with trigger, dimension, guard,
   time, band, evidence; `processEvents` reentrancy review; cross-references to `PYPOST-1621` and
   `PYPOST-1647`.
5. **Large payload handling (`AC-2`):** per transport (HTTP, SSE/chunked, WebSocket, MCP result):
   copy count, bounds present and missing, main-thread steps, scaling table at every profile size.
6. **Folding, editor scanners, and search (`AC-3`):** flow cards and doc conformance table.
7. **MCP multi-server (`AC-5`):** start, stop, reconfigure scaling to `10`; call queueing;
   supervision cost; IPC sizes; isolation verdicts.
8. **Git library (`AC-6`):** timeouts, cancel-to-stop bounds, main-thread exposure, discovery
   scaling.
9. **Startup (`AC-7`):** GUI and daemon critical-path tables and timing evidence.
10. **Storage, serialization, import (`AC-7`):** per-data-type table, write amplification,
    YAML↔JSON, `10 MB` import profile.
11. **`PYPOST-689` delta (`AC-8`):** growth table, `12`-item scorecard, unticketed re-checks,
    new surfaces.
12. **Prioritized findings and ownership ledger (`AC-9`):** summary table, finding cards,
    `Covered by` list, failing-test triage table.
13. **Appendix:** scanner sources, measurement harness and generator sources, every case output,
    exact commands.

#### Finding card template

```markdown
#### PERF-NNN — <short title>

- **Severity:** P<n> (base P<n>; reachability adjustment: none | -1, <reason>)
- **Component / flow:** <M-1 component> / <F-id and flow name>
- **Driving input dimension:** <M-5 vocabulary term> (<reference profile row>)
- **User-visible impact:** freeze | memory growth | throughput loss | slow cancel or shutdown
- **Evidence:** `<path>:<line>` (+ hop list for M-4); measurement <MS-id, size, median, reps>
  or "by code analysis" with the estimate range
- **Bound or guard:** <present bound and value | missing>
- **PYPOST-689 delta:** <follow-up key and state | unticketed item and state | New surface>
- **Cross-audit note:** <sibling key it is distinct from and what differs | none>
- **Remediation direction:** <one or two sentences, no implementation code>
- **Owner:** <proposed Debt item ID (Step 7) / Jira key after Phase D>
```

#### `PYPOST-689` scorecard template

| Follow-up | Jira | Finding | `PYPOST-689` level | Jira status | Delta state | Current evidence | Residual finding |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `R-P1-001` | `PYPOST-753` | `P-003` | P1 | Done | Step 4 | Step 4 | Step 4 |

All `12` rows are present, followed by one row each for `P-004`, `P-005`, `P-015` and the four
unticketed main-thread items.

#### Sibling cross-reference rules

- A `Covered by <key>` entry names the key, the sibling audit, and the matching file or symbol,
  resource, and trigger.
- A new finding in code that a sibling key touches names that key in **Cross-audit note** and
  states which of file or symbol, resource, or trigger differs.
- Test-suite speed (`PYPOST-1640`, `PYPOST-1644`) is never a finding, even when a timing test
  fails. A failing timing test may support a production finding only when the production path it
  measures is the one cited.
- A finding in documentation alignment outside performance (`PYPOST-1619`) or dependencies
  (`PYPOST-1620`) is a note, not a finding.

### Non-intrusiveness and audit integrity controls

- **Make-only for repository operations:** gates run as
  `td-log run test --task PYPOST-1618 -- make <target>`, allowlisted targets only. No raw
  `pytest`, `flake8`, `mypy`, or `pip`. Read-only `grep`, `find`, `wc`, `git log`, `git show`,
  `python3 -I` AST scanners, and `M-14` sandboxed scripts outside the repository are inspection,
  not repository operations.
- **No application launch:** the GUI, the daemon, MCP servers, and the agent sidecar are not
  started by the audit. Runtime evidence comes from `make test` and `M-14` only.
- **Working-tree preservation:** Steps 2–7 write only under `ai-tasks/PYPOST-1618/`. Step 8
  writes `doc/dev/performance_audit.md`. `git diff --stat -- pypost/ tests/ scripts/ doc/
  Makefile pyproject.toml requirements*.txt .github/` must be empty at each gate through Step 7.
- **Evidence hygiene:** every number in `30-audit-report.md` comes from a Step 4 run of the
  instruments above. Step 2 numbers are quoted only as the comparison snapshot.

### Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| A scratch import of `pypost` writes `.pyc` files or user data | Breaks `AC-12` or touches user data | `-I -B`, sandboxed `HOME`/`XDG_*`, audit-hook write guard, before/after `git status` and `.pyc` check |
| A measured function opens a socket or starts a process | Network use, side effects | Audit-hook network and process guard; the case is dropped and labelled "by code analysis" |
| A large synthetic input exhausts machine memory | Audit machine instability | `RLIMIT_DATA 3 GiB`, `64 MiB` input ceiling, `timeout -k 5 180`, `30 s` per-repetition stop |
| The memory limit itself causes a `MemoryError` (false memory failure) | False `P0` | `RLIMIT_DATA` instead of `RLIMIT_AS`; observed failures count only with `tracemalloc` or `ru_maxrss` evidence `≥ 2.25 GiB`, otherwise harness artifact and one fresh re-run |
| Timing noise on a shared 6-CPU machine | Wrong band near a threshold | 5 repetitions after warm-up, median reported, min/max shown; estimate-range rule (low end decides) |
| Thread attribution wrong because of dynamic signal wiring | Main-thread verdict wrong | `M-4` proving hop list required; `Unknown` sites rated as `Worker` and listed |
| GUI-only costs (rendering, highlighting, fold application) cannot be measured | Under-rating freezes | Labelled "by code analysis" with unit-cost source; existing offscreen GUI test budgets cited; Step 7 items carry measurement acceptance criteria |
| Rubric pre-judges findings | Review failure (seen in `PYPOST-1617`) | Criteria-only rubric with hypothetical examples, one reachability adjustment, no flow- or component-based escalation |
| Overlap with sibling tickets | Duplicate Jira issues | Three-part dedup rule (file or symbol, resource, trigger), ownership ledger, `Covered by` entries |
| `make test` reinstalls packages if stamps go stale | Network use, breaks `AC-10` | Phase 0 pre-check: system `python3` reports `3.13`, `.venv/.initialized-3.13` exists and is older than both stamps, and both stamps are newer than `pyproject.toml`; stop and report if any check fails |
| Pre-existing failing tests block the audit | Stalled run | `AC-11` triage: record, file, continue |
| `PYPOST-689` follow-up keys misplaced in its `60-tech-debt.md` | Wrong scorecard rows | Mapping table from [10-requirements.md](10-requirements.md) plus commit and task-folder evidence per key |

---

## Q&A

| Question | Answer |
| --- | --- |
| Why is Step 3 `N/A — no behavioral change (audit/analysis only)`? | The task changes no runtime behavior, and `AC-12` forbids edits to `tests/`. A red test would break the audit boundary. Each follow-up ticket created in Step 7 writes its own failing repro. |
| Were the reference workload profiles refined? | They match the current code constants (`100 KB` response-view large-document threshold `LARGE_DOC_CHAR_THRESHOLD` at `response_view.py:43`, `500 KB` fold large-document threshold `LARGE_DOCUMENT_THRESHOLD_BYTES` at `fold_controller.py:20`, `50 MiB` cap, `500`-entry history cap). They also match the stress tests (`10` MCP servers). The `1 MB` and `10 MB` rows lie above both thresholds. The only refinement is a concrete value for the "above the cap" payload row: `64 MiB`. Reason: it is the largest harness input, and a concrete value makes reachability rule 1 decidable (without it, "larger than every reference profile size" has no upper value for payloads). Report section 2 records this refinement and its reason, as [10-requirements.md](10-requirements.md) (Reference Workload Profiles) requires. All other profiles are unchanged. |
| Why `100 ms` and `1 s` as blocking thresholds, and `10 s` for cancellation? | They are the Nielsen response-time limits (instantaneous, flow of thought, attention) and match the anchors in [10-requirements.md](10-requirements.md). See External guidance. |
| Why is there no escalation by component or flow, as in `PYPOST-1617`? | `PYPOST-1617` reviews found its escalation scope and "core operation" term hard to apply. Here the criteria are already user-impact thresholds, and the only adjustment is the reachability rule. The reference flow catalog fixes coverage only and is not a severity input. |
| Why `2×` for throughput loss and `10×` for memory amplification? | `2×` means the operations run no faster than one after another, which is the observable symptom of an unnecessary serialization point. `10×` at `10 MB` means at least `100 MB` for one payload, and at the `50 MiB` cap about `500 MiB`, a significant share of a typical desktop's free memory. Both are Step 2 defaults; Step 4 may not change them without recording why in the report. |
| Why is the `QThread` module count `15` here but `23` in Step 1? | Step 1 used a text word match (`23`), which includes docstrings and comments. The AST count of modules that name `QThread` in code is `15`. Both are reported; the delta uses the AST figure, with the definition stated next to `PYPOST-689`'s `4` worker modules. |
| Why not launch the GUI offscreen to measure freezes? | See the offscreen Qt decision under `M-14`: the requirements limit measurements to logic that does not need a GUI, offscreen timings do not represent a real display, and GUI instantiation adds native-crash exposure. Existing offscreen GUI tests are used as evidence instead. |
| Why `RLIMIT_DATA` instead of `RLIMIT_AS` for the harness memory limit? | `RLIMIT_AS` counts all reserved address space, including `PROT_NONE` reservations (such as glibc `malloc` arena reserves) and shared or file-backed library mappings (PySide6 and Qt), so it can raise a `MemoryError` that says nothing about PyPost. `RLIMIT_DATA` (Linux `≥ 4.7`) counts private writable mappings, where Python objects live, and ignores those. Thread stacks (`8 MiB` default) count under both limits, which is negligible for Qt-free scripts at `3 GiB`. An observed memory failure still counts only with `tracemalloc` or `ru_maxrss` evidence of at least `2.25 GiB`; otherwise it is a harness artifact. |
| Why not run `make test PYTEST_ARGS=...` to time the stress tests? | `AC-11` permits `PYTEST_ARGS` only for one re-run per failing node ID. The baseline run's results and the budgets asserted in the test source are the evidence. |
| Why not measure Git clone or fetch on a local repository? | It would start a `git` subprocess (blocked by the harness guard) and would measure the `git` binary, not PyPost. PyPost's share of Git latency and cancellation (polling, grace, timeouts) is in code and is bounded with `M-10`. |
| Does Jira `Done` count as Resolved? | No. Only current code evidence decides the state. Jira status is shown next to it. |
| What if a follow-up's original code was replaced by a new design? | It is scored by whether the defect still occurs in the replacement: Resolved, Partially resolved, Regressed (when the landed fix had changed the replaced path and the replacement lacks it), or Not addressed (only when no landed fix touched that path). The replacement is cited. There is no fifth state, because `AC-8` requires exactly four. |
| Who creates the follow-up Jira issues? | The orchestrator, in Phase D after Step 7, as consolidated `Debt` issues under epic `PYPOST-1612`. Keys are written back into `60-tech-debt.md` and linked from the finding cards. |
