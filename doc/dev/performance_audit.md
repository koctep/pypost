# Performance and Scalability Audit

This document summarizes the PyPost performance and scalability audits: the current
**PYPOST-1618** re-audit (2026-12-07) and the prior **PYPOST-689** baseline (2026-06-12). It
complements [request_execution.md](request_execution.md) (pipeline),
[template_service.md](template_service.md) (compile cache),
[environment_storage_async.md](environment_storage_async.md) (async I/O precedent), and
[observability_audit.md](observability_audit.md) (metrics/logs).

## Audit Reports

- **Current audit (PYPOST-1618):**
  [ai-tasks/PYPOST-1618/30-audit-report.md](../../ai-tasks/PYPOST-1618/30-audit-report.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-1618/60-tech-debt.md](../../ai-tasks/PYPOST-1618/60-tech-debt.md)
  | **Signals:**
  [ai-tasks/PYPOST-1618/50-observability.md](../../ai-tasks/PYPOST-1618/50-observability.md)
- **Historical baseline (PYPOST-689):**
  [ai-tasks/PYPOST-689/30-audit-report.md](../../ai-tasks/PYPOST-689/30-audit-report.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-689/60-tech-debt.md](../../ai-tasks/PYPOST-689/60-tech-debt.md)

**Current Date:** 2026-12-07 | **Base commit:** `35db8735` | **Scope:** Main-thread
responsiveness, large payloads, folding and search, MCP multi-server operation, Git library
operations, startup, storage and import, and the PYPOST-689 follow-up delta

## Executive Summary (PYPOST-1618)

PyPost bounds its biggest data paths well: HTTP bodies stop at a `50 MiB` cap, WebSocket retention
stops at `5,000` entries or `64 MiB`, history at `500` entries, and the startup collection and
history loads run off the main thread. The freezes now come from code that PYPOST-689 did not
cover. They share one shape: a full-payload parse or scan on the Qt main thread with no size
guard, or with a guard set above the size where the cost becomes visible.

The audit recorded **18 findings (1 P0, 6 P1, 4 P2, 7 P3)** plus **5 candidates covered by
sibling keys** (no severity). Overall verdict: **HIGH RISK for large payloads and MCP lifecycle
actions, LOW RISK at small sizes.** At the `100 KB` profile almost every payload path stays below
`100 ms` (the exception is the XML fold scan, `164 ms`). At `500 KB` and above, four
default-settings payload paths freeze the GUI for a second or more.

| Severity | Count | Findings |
| --- | ---: | --- |
| P0 — Critical | 1 | Unguarded full-parse format detection on the main thread; computed memory failure at `50 MiB` YAML (`F-P0-001`) |
| P1 — High | 6 | Quadratic fold scan, synchronous below `500 KiB` (`F-P1-001`); collection import applied on the main thread (`F-P1-002`); uncapped MCP result display (`F-P1-003`); MCP server Stop and tool-set restart on the main thread (`F-P1-004`); Library dialog close joins Git workers (`F-P1-005`); History Clear/Delete join the deferred load (`F-P1-006`) |
| P2 — Medium | 4 | Serial process-mode spawn (`F-P2-001`); post-request script without timeout (`F-P2-002`); YAML conversion in Copy as cURL (`F-P2-003`); uncapped response search scans (`F-P2-004`) |
| P3 — Low | 7 | Streaming flush semantics (`F-P3-001`); full-file persistence rewrites (`F-P3-002`); tree full rebuild (`F-P3-003`); synchronous environment load (`F-P3-004`); performance doc drift (`F-P3-005`); nested `processEvents` (`F-P3-006`); per-operation thread creation (`F-P3-007`) |
| Covered by sibling keys | 5 | `PYPOST-1647`, `PYPOST-1649` (2 entries), `PYPOST-1646`, `PYPOST-1621` |

### Headline Measurements

Medians of `5` timed runs from the sandboxed measurement harness (§§ 4, 5.2, 6.1, 10 of the
report). Bounded waits on the main thread count at their timeout value, which is their worst case.

| Path (thread) | Input | Measured |
| --- | --- | ---: |
| `detect_body_format`, YAML body (main) | `1 MB` / `10 MB` | `1,042 ms` / `11,773 ms` |
| `detect_body_format`, YAML peak memory (main) | `10 MB` | `767.0 MB` = `73.1×` input; computed `3.57 GiB` at `50 MiB` |
| `detect_body_format`, text log (main; then misdetected as YAML) | `10 MB` | `3,895 ms` |
| Fold scan, synchronous below `512,000` chars (main) | XML `500 KB` / compact JSON `505 KB` | `3,695 ms` / `1,016 ms` |
| Fold scan on the worker (above the threshold) | XML `1 MB` / pretty JSON `10 MB` | `16,067 ms` / `> 180 s` (bound hit) |
| Collection import plan + apply + persist (main) | `10 MB` profile into `5,000` requests | `3,805 ms` |
| MCP result, Qt-free steps before `setPlainText` (main) | `50 MiB` | `≥ 4.6 s` (`3,401` + `1,206 ms`) |
| MCP server Stop / tool-set restart (main, `M-5` timeout) | one server, SSE client connected | `2 s` / `12 s` per server |
| Library dialog close during a Git operation (main, `M-5` timeout) | any | `1,000 ms` |
| History Clear/Delete during the deferred load (main, `M-5` timeout) | any | `5,000 ms` |
| Process-mode `start_enabled` (main, `M-5` timeout, non-default mode) | per worker, serial | `15 s` (floor `N × 0.37 s`) |
| Copy as cURL YAML → JSON (main) | `1 MB` | `1,008 ms` |
| Response search, no-match query (main; proxy) | `50 MiB` | `[370 ms, unknown]` |
| HTTP body cap (worker) | `64 MiB` stream | stops at `50 MiB`: `30.5 ms`, peak `2.0×` |
| Startup collection load (worker) / GUI apply (main) | `100` files, `5,000` requests | `32.1 ms` / `0.31 ms` |

| Inventory (2026-12-07, AST) | Value |
| --- | --- |
| `pypost/` modules / physical LOC | 333 / 70,191 |
| `QThread` subclasses | 14 in 14 modules (`23` files mention `QThread`; was `4` modules) |
| `threading.Thread` creation sites | 13 in 8 modules (was `3` modules) |
| `ThreadPoolExecutor` / `spawn` processes / `Popen` | 1 / process-mode MCP workers / 1 (all new since PYPOST-689) |
| asyncio loops | 6 in 4 modules |
| `processEvents` calls | 15 in 11 modules |
| Lock acquisition sites | 168 in 25 modules |

**Gates (Phase 0, base commit):** `make lint`, `make typecheck`, `make verify-ai-tasks`,
`make check-baseline-metrics`, `make check-mcp-fixtures`, and `make check-ci-duration-evidence`
exited `0`. `make test` exited `2` with `12` pre-existing failing test files (`494` passed, `7`
skipped of `513`). Each file maps to an open key in § 12.4 of the report
(`PYPOST-1474`, `PYPOST-1567`, `PYPOST-1554`, `PYPOST-1636`, `PYPOST-1566`, `PYPOST-1553`,
`PYPOST-1552`); none is related to this audit.

**PYPOST-689 reconciliation:** of the 12 follow-ups (`R-P1-001`–`R-P3-004`,
PYPOST-753–PYPOST-764, all Done in Jira), **6 are Resolved**, **6 are Partially resolved**,
**0 are Regressed**, and **0 are Not addressed**. Of the 7 unticketed items, 6 are Not addressed
and 1 is Regressed (config save fsync, still compliant at `2.9 ms`). See
[PYPOST-689 Follow-up Scorecard](#pypost-689-follow-up-scorecard).

### Verified Positive Controls

From § 12.5 of the report:

- HTTP body cap `50 MiB` with a truncation notice; a `64 MiB` stream stops at the cap with `2.0×`
  peak memory. The SSE probe stops at `5` events and `10 s`.
- WebSocket incoming cap `8 MiB`, retention `5,000` / `64 MiB`, display truncation `256 KiB`, a
  real `33 ms` throttle (`websocket_presenter.py`), and entry build `1.6 ms` at `8 MiB`.
- ResponseView pretty-print guard `100 KB`, mask worker from `50 KB` to `100 KB`, and a
  `JsonHighlighter` per-block cap of `32,768` characters.
- Paste formatting on a worker above `100 KB`; background fold worker with generation coalescing
  above `500 KiB`.
- Startup collection load and history load (`58.3 ms` at the `500`-entry cap) off the main thread.
- MCP call concurrency `Semaphore(4)` per server, parallel `stop_all` in thread mode, tool results
  kept out of IPC (IPC payload encoding `3.6 ms` at `10.35 MB`).
- Git: timeouts on every subprocess call, process-tree termination with a `0.5 s` grace, isolated
  workers, `O(1)` manifest discovery.
- Import parse on a worker with cancellable checkpoints.
- Atomic writes for environments and settings; `ZombieThreadRegistry` final shutdown bounded at
  `2.0 s`.

## Key Findings & Follow-up Debt (PYPOST-1618)

All items below are open. Nothing in this section has been remediated yet. Each of the `18`
findings is owned by exactly one `TD-*` Debt issue; the cross-referenced keys own an adjacent or
excluded part and are coordination notes, not a second owner.

### Finding to Issue Map

| Finding | Severity | Topic | Debt | Jira | PYPOST-689 key |
| --- | --- | --- | --- | --- | --- |
| `F-P0-001` | P0 | `detect_body_format` fully parses unlabelled bodies on the main thread | `TD-1` | [PYPOST-1678](https://pypost.atlassian.net/browse/PYPOST-1678) | — (New surface) |
| `F-P1-001` | P1 | Quadratic fold scan; documents below `500 KiB` scanned on the main thread | `TD-2` (+ `PYPOST-1402` for the line lookup) | [PYPOST-1679](https://pypost.atlassian.net/browse/PYPOST-1679) | — (New surface) |
| `F-P1-002` | P1 | Collection import plan, apply, and persist on the main thread | `TD-3` | [PYPOST-1680](https://pypost.atlassian.net/browse/PYPOST-1680) | — (New surface) |
| `F-P1-003` | P1 | MCP result: no size cap, full-payload passes on the main thread | `TD-4` | [PYPOST-1681](https://pypost.atlassian.net/browse/PYPOST-1681) | `PYPOST-753`, `PYPOST-755` |
| `F-P1-004` | P1 | MCP server Stop and tool-set restart block the main thread | `TD-5` | [PYPOST-1682](https://pypost.atlassian.net/browse/PYPOST-1682) | — (New surface) |
| `F-P1-005` | P1 | Library dialog close joins Git workers on the main thread | `TD-6` | [PYPOST-1683](https://pypost.atlassian.net/browse/PYPOST-1683) | — (New surface) |
| `F-P1-006` | P1 | History Clear and Delete join the deferred load on the main thread | `TD-6` | [PYPOST-1683](https://pypost.atlassian.net/browse/PYPOST-1683) | related `PYPOST-762` (new trigger) |
| `F-P2-001` | P2 | Process-mode `start_enabled` spawns workers serially on the main thread | `TD-7` | [PYPOST-1684](https://pypost.atlassian.net/browse/PYPOST-1684) | — (New surface) |
| `F-P2-002` | P2 | Post-request script has no timeout; cancel-to-stop unbounded | `TD-8` | [PYPOST-1685](https://pypost.atlassian.net/browse/PYPOST-1685) | `P-005` (unticketed) |
| `F-P2-003` | P2 | Copy as cURL converts YAML bodies on the main thread | `TD-9` | [PYPOST-1686](https://pypost.atlassian.net/browse/PYPOST-1686) | — (New surface) |
| `F-P2-004` | P2 | Response search runs uncapped full-document scans on the main thread | `TD-10` | [PYPOST-1687](https://pypost.atlassian.net/browse/PYPOST-1687) | — |
| `F-P3-001` | P3 | Streaming flush debounce never flushes continuous streams; full copy per flush | `TD-10` | [PYPOST-1687](https://pypost.atlassian.net/browse/PYPOST-1687) | `PYPOST-760` |
| `F-P3-002` | P3 | Full-file, non-atomic rewrites for collections (main thread) and history | `TD-11` | [PYPOST-1688](https://pypost.atlassian.net/browse/PYPOST-1688) | `P-015` (unticketed) |
| `F-P3-003` | P3 | Collection tree full rebuild on structural changes | `TD-12` | [PYPOST-1689](https://pypost.atlassian.net/browse/PYPOST-1689) | `PYPOST-758` |
| `F-P3-004` | P3 | Synchronous environment load on the main thread (encryption off) | `TD-12` | [PYPOST-1689](https://pypost.atlassian.net/browse/PYPOST-1689) | unticketed |
| `F-P3-005` | P3 | Performance doc drift (this page: refreshed here; `collection_tree_performance.md`) | `TD-12` (tree doc) | [PYPOST-1689](https://pypost.atlassian.net/browse/PYPOST-1689) | `PYPOST-764` |
| `F-P3-006` | P3 | Nested `processEvents` spin-waits and flushes | `TD-13` | [PYPOST-1690](https://pypost.atlassian.net/browse/PYPOST-1690) | unticketed |
| `F-P3-007` | P3 | Per-operation thread creation | `TD-14` (+ `PYPOST-1400` for `FoldScanWorker`) | [PYPOST-1691](https://pypost.atlassian.net/browse/PYPOST-1691) | — (New surface) |

### Debt Items

| Debt | Jira | Priority | Findings | Scope |
| --- | --- | --- | --- | --- |
| `TD-1` | [PYPOST-1678](https://pypost.atlassian.net/browse/PYPOST-1678) | Highest | `F-P0-001` | Detect format from a bounded prefix and suffix with no full parse on the main thread; defer a confirming parse to the fold worker; `CSafeLoader`; treat log-like `text/plain` as plain text |
| `TD-2` | [PYPOST-1679](https://pypost.atlassian.net/browse/PYPOST-1679) | High | `F-P1-001` | Lower the synchronous fold-scan threshold to a measured budget or always scan off the main thread; YAML `CSafeLoader` and per-event interrupt; budget tests (the `O(n)` line lookup is `PYPOST-1402`) |
| `TD-3` | [PYPOST-1680](https://pypost.atlassian.net/browse/PYPOST-1680) | High | `F-P1-002` | Run import plan, apply, and persist on a storage worker; swap the result into `RequestManager` on the GUI thread |
| `TD-4` | [PYPOST-1681](https://pypost.atlassian.net/browse/PYPOST-1681) | High | `F-P1-003` | Byte cap on MCP client results with a truncation notice; sanitize once; reuse the `100 KB` display guard |
| `TD-5` | [PYPOST-1682](https://pypost.atlassian.net/browse/PYPOST-1682) | High | `F-P1-004` | Hot-swap tools without a restart; stop and restart on a registry worker; set `timeout_graceful_shutdown` or `force_exit`; end SSE streams on stop |
| `TD-6` | [PYPOST-1683](https://pypost.atlassian.net/browse/PYPOST-1683) | High | `F-P1-005`, `F-P1-006` | Library close: cancel without a join and finish teardown from `finished` signals; History Clear/Delete: queue the write instead of joining the pending load |
| `TD-7` | [PYPOST-1684](https://pypost.atlassian.net/browse/PYPOST-1684) | Medium | `F-P2-001` | Start process-mode workers in parallel off the GUI thread, readiness by signal (after `PYPOST-1647`) |
| `TD-8` | [PYPOST-1685](https://pypost.atlassian.net/browse/PYPOST-1685) | Medium | `F-P2-002` | Post-request script deadline (subprocess with kill, or a trace hook on the stop flag); document `RequestWorker` occupancy |
| `TD-9` | [PYPOST-1686](https://pypost.atlassian.net/browse/PYPOST-1686) | Medium | `F-P2-003` | `CSafeLoader` in the YAML converter; Copy as cURL on a worker or skipped above a size threshold |
| `TD-10` | [PYPOST-1687](https://pypost.atlassian.net/browse/PYPOST-1687) | Medium | `F-P2-004`, `F-P3-001` | One text snapshot per search, cap counting at every size, worker for large scans; streaming throttle (start the timer only if inactive) and a running byte count |
| `TD-11` | [PYPOST-1688](https://pypost.atlassian.net/browse/PYPOST-1688) | Low | `F-P3-002` | Atomic temp-file + `os.replace` writes for collections and history; compact or append-only history; persist collections from a worker |
| `TD-12` | [PYPOST-1689](https://pypost.atlassian.net/browse/PYPOST-1689) | Low | `F-P3-003`, `F-P3-004`, `F-P3-005` | Incremental tree inserts and removals; all environment loads through the storage gateway; update `collection_tree_performance.md` |
| `TD-13` | [PYPOST-1690](https://pypost.atlassian.net/browse/PYPOST-1690) | Low | `F-P3-006` | Replace `processEvents` spin-waits and flushes with signal-driven completion and reentrancy guards |
| `TD-14` | [PYPOST-1691](https://pypost.atlassian.net/browse/PYPOST-1691) | Low | `F-P3-007` | Bounded pool or long-lived workers for short GUI tasks; bound agent attach-client threads (`FoldScanWorker` is `PYPOST-1400`) |
| `TD-15` | [PYPOST-1692](https://pypost.atlassian.net/browse/PYPOST-1692) | High | — (signal for `F-P0-001`–`F-P3-004`) | Shared `gui_operation_duration_seconds{operation,thread,size_class}` histogram and `gui_main_thread_budget_exceeded` log; see [Observability Hooks](#observability-hooks) |
| `TD-16` | [PYPOST-1693](https://pypost.atlassian.net/browse/PYPOST-1693) | Low | — (`R-P3-001` residual) | Record `template_expression_render_duration_seconds` on the strict-conversion diagnostic render |

**Suggested order:** `TD-1` first (P0, independent). `PYPOST-1402` and `TD-2` next; they share
`CSafeLoader` adoption with `TD-1` and `TD-9`. `TD-15` early, so each consumer item records its
operation as it lands. `TD-4`, `TD-5`, and `TD-6` are independent of each other; `TD-5` and `TD-7`
follow `PYPOST-1647`. `TD-3` before `TD-11` and `TD-12`. `TD-10` after `TD-1` (same
`response_view.py`). `TD-13` after `TD-6`; `TD-14` after `PYPOST-1646`. `TD-5`, `TD-8`, `TD-12`,
and `TD-16` touch modules at their `FILE_CAPS` limit: extract code in the same change or land
after [PYPOST-1652](https://pypost.atlassian.net/browse/PYPOST-1652). Full acceptance criteria
are in [ai-tasks/PYPOST-1618/60-tech-debt.md](../../ai-tasks/PYPOST-1618/60-tech-debt.md).

### Cross-referenced Existing Tickets

- **Fully cover the § 12.3 candidates (no new ticket):**
  [PYPOST-1647](https://pypost.atlassian.net/browse/PYPOST-1647) (process-mode `stop_all` and
  start/stop under `_reconfiguration_lock`, and the lock held across `_wait_started`),
  [PYPOST-1649](https://pypost.atlassian.net/browse/PYPOST-1649) (`100 ms` post-`finished` joins
  and the fold teardown `wait(500)`),
  [PYPOST-1646](https://pypost.atlassian.net/browse/PYPOST-1646) (`QThread` disposal, history
  load-callback fencing), [PYPOST-1621](https://pypost.atlassian.net/browse/PYPOST-1621)
  (`processEvents` pump in MCP WebSocket tools).
- **Partially cover a finding:**
  [PYPOST-1402](https://pypost.atlassian.net/browse/PYPOST-1402) (precomputed newline index for
  `line_at_offset`, the quadratic part of `F-P1-001`; priority raise from Low to High
  recommended), [PYPOST-1400](https://pypost.atlassian.net/browse/PYPOST-1400) (`FoldScanWorker`
  pool, part of `F-P3-007`), [PYPOST-1319](https://pypost.atlassian.net/browse/PYPOST-1319)
  (import planning-duration signal, part of `F-P1-002`).
- **Sequencing:** [PYPOST-1652](https://pypost.atlassian.net/browse/PYPOST-1652) (`FILE_CAPS`
  headroom for `TD-5`, `TD-8`, `TD-12`, `TD-16`).
- **Coordination only (same files or adjacent scope):** `PYPOST-1401`, `PYPOST-1653` (fold
  scanners), `PYPOST-1627` (post-script trust gate, `template_service.py`), `PYPOST-1633` (file
  permissions on the storage writers), `PYPOST-1632` (redaction in shared files), `PYPOST-1634`
  (masking of large bodies), `PYPOST-1623`, `PYPOST-1622` (presentation boundaries, composition).
- **Signals owned by PYPOST-1617 follow-ups:** `PYPOST-1659` (severity policy, literal renames),
  `PYPOST-1660` (daemon log timestamps), `PYPOST-1661` (process-mode worker metrics),
  `PYPOST-1662` (failure reasons), `PYPOST-1663` (execution identifier), `PYPOST-1667`
  (operator metrics doc and drift check), `PYPOST-1668` (legacy event shapes), `PYPOST-1669`
  (failure-event fields). See [observability_audit.md](observability_audit.md).

**Known doc drift:** treat the code as authoritative until the owning ticket lands:

- [collection_tree_performance.md](collection_tree_performance.md) describes Save as a full
  rebuild; `collections_presenter.py` tries the PYPOST-758 incremental path first (`F-P3-005`,
  [PYPOST-1689](https://pypost.atlassian.net/browse/PYPOST-1689)).
- [response-streaming-display.md](response-streaming-display.md) documents the `33 ms` debounce
  that `F-P3-001` questions; it is updated with the throttle change
  ([PYPOST-1687](https://pypost.atlassian.net/browse/PYPOST-1687)).

## Performance Guidance for Developers

Distilled from the finding cards and positive controls of the report. The rules are
**recommended**; the Debt issue named in each bullet applies them to existing code. Follow them in
new code now.

- **Budget `100 ms` per main-thread operation.** `100 ms` is the lowest blocking band of the audit
  rubric. Measure new main-thread work at the § 2.2 reference sizes (`100 KB`, `1 MB`, `10 MB`,
  `50 MiB`) and move it to a worker if it crosses the budget (`TD-15` adds the production signal).
- **No full parse or scan of unbounded payloads on the main thread.** Inspect a bounded prefix and
  suffix, and defer any confirming parse to a worker (`TD-1`). Set size guards at the size where
  the cost passes the budget, not above it: the `512,000`-character fold threshold is above the
  point where XML already costs `164 ms` at `100 KB` (`TD-2`).
- **Every payload source needs a byte cap.** Reuse the HTTP pattern (`max_response_bytes`, a
  truncation notice, `response_body_truncated_total`). MCP client results have no cap today
  (`TD-4`).
- **Avoid quadratic helpers on text.** `line_at_offset` slices and counts the whole prefix per
  bracket or tag; use one precomputed newline index (`PYPOST-1402`).
- **Use `CSafeLoader` for YAML.** PyYAML ships it, but `pypost` never uses it today; the
  pure-Python `SafeLoader` costs about `1 s/MB` and the YAML detection heuristic needs about `73×`
  the input in heap. Keep a fallback for a missing C extension (`TD-1`, `TD-2`, `TD-9`).
- **Keep joins and waits off the GUI thread.** A bounded wait counts at its timeout: a `2 s` join
  is a `2 s` freeze. Cancel, hand running workers to `ZombieThreadRegistry`, and finish the
  teardown from `finished` signals (`TD-5`, `TD-6`, `TD-7`). When a write arrives before a deferred
  load completes, queue it instead of joining the load (`TD-6`).
- **Throttle, do not debounce, continuous streams.** Start the flush timer only if it is inactive,
  as `websocket_presenter.py` does, and keep running counters instead of copying the whole
  document per flush (`TD-10`).
- **Do not pump the event loop to wait.** Replace `processEvents` spin-waits with signal-driven
  completion and a reentrancy guard (`TD-13`).
- **Write files atomically and off the GUI thread.** Use temp file + `os.replace`, as environments
  and settings do (`TD-11`).
- **Give user code a deadline.** Post-request scripts run with no timeout; the cancel is
  acknowledged while the worker keeps running (`TD-8`).
- **Reuse threads for short tasks.** Prefer a bounded pool or a long-lived worker; keep
  per-operation threads only where cancellation needs isolation (`TD-14`).

## Thread Model

PyPost uses the **Qt main thread** for all widgets and presenters, **`QThread` workers** for
request, storage, import, fold, mask, paste, MCP client, WebSocket, and Git work, and **daemon
threads** for servers, supervision, and history I/O. The full inventory (primitive counts,
lifecycle attribution of every `QThread` subclass, and every `threading.Thread` site) is in
[§ 3 of the PYPOST-1618 report](../../ai-tasks/PYPOST-1618/30-audit-report.md#3-concurrency-and-lifecycle-inventory-ac-6).

```text
Main thread (Qt)
├── Widgets, presenters, signal handlers
├── Response display: detect_body_format, fold scan < 512,000 chars,
│   pretty-print < 100 KB, response search                  (F-P0-001, F-P1-001, F-P2-004)
├── Streaming: per-tab chunk buffer, 33 ms single-shot flush timer   (F-P3-001)
├── Collection import plan / apply / persist, save_collection        (F-P1-002, F-P3-002)
├── Environment load when encryption is off                          (F-P3-004)
├── MCP thread-mode Stop and tool-set restart joins                  (F-P1-004)
└── StateManager debounced config save (300 ms)

QThread subclasses (14; one instance per operation)
├── RequestWorker                → RequestService.execute (send, post-script)
├── CollectionStorageWorker      → startup / reload collection load (PYPOST-754/757)
├── EnvironmentStorageWorker     → encrypted environment load/save (PYPOST-486)
├── EncryptionMigrationWorker    → settings migration
├── CollectionImportParseWorker  → import file parse (cancellable checkpoints)
├── PasteJsonFormatWorker        → paste formatting above 100 KB
├── ResponseMaskWorker           → masked JSON 50–100 KB
├── FoldScanWorker               → fold scan at or above 500 KiB
├── McpClientOutboundWorker      → outbound MCP client call
├── WebSocketProbeRunner         → MCP WebSocket tool call
├── WebSocketStreamExportWorker  → stream export
├── LibraryOperationWorker       → Git operation (process-tree cancel)
├── CollectionFetchWorker        → library collection fetch
└── ManifestDiscoveryWorker      → manifest discovery

threading.Thread sites (13 in 8 modules)
├── HistoryManager       → deferred startup load (PYPOST-762), coalesced save
├── MetricsServer        → /metrics uvicorn
├── qt/mcp_server        → MCP server uvicorn and MCP proxy uvicorn (per start)
├── MCPServerRegistry    → reconfiguration watcher
├── McpProcessSupervisor → monitor (0.05 s tick), pipe demux per worker, auto-restart
├── mcp_worker_process   → uvicorn inside each worker process
└── agent                → attach accept loop, one thread per attach client, UI uvicorn

Other primitives
├── ThreadPoolExecutor(min(N, 16)) → MCPServerRegistry.stop_all (thread mode)
├── multiprocessing "spawn"        → process-mode MCP workers (non-default)
├── subprocess.Popen               → GitService (timeouts, process-tree terminate)
└── asyncio loops (6 in 4 modules) → uvicorn servers; call_tool Semaphore(4) per server
```

Timed-out joins are handed to `ZombieThreadRegistry`. Apart from `RequestWorker` running a
post-request script (`F-P2-002`), the audit found no thread that can outlive its owner without a
bounded join or a registry hand-off.

## Request Hot Path

```text
TabsPresenter → RequestWorker → RequestService.execute
  → HTTPClient.send_request (stream=True, read_streamed_body, 50 MiB cap)
  → ScriptExecutor (post-script, same worker, no timeout)
  → HistoryManager.append (coalesced async save)
  → ResponseView.display_response (main thread)
      → detect_body_format → pretty-print (< 100 KB) → setText → fold scan (< 512,000 chars sync)
```

- The worker joins chunks into one string and makes `2` transient `encode` copies. The cap is
  `DEFAULT_MAX_RESPONSE_BYTES = 52_428_800` (`http_client.py`), configurable through
  `max_response_bytes`.
- The main-thread display steps are the expensive part at large sizes (`F-P0-001`, `F-P1-001`).

## Template Rendering

- One shared `jinja2.Environment` per injected `TemplateService`.
- `@lru_cache(maxsize=256)` on template compile (PYPOST-628).
- DEBUG logs: `template_compile_cache hits/misses`.
- Prometheus histogram `template_expression_render_duration_seconds` labeled by `render_path`
  (`runtime`, `hover`, `curl`) — PYPOST-761. The strict-conversion diagnostic render in
  `template_service.py` compiles and renders without the metric
  ([PYPOST-1693](https://pypost.atlassian.net/browse/PYPOST-1693), `TD-16`).
- The PYPOST-689 render estimate (`~0.7 ms` per request) was not re-measured by PYPOST-1618.

## UI Responsiveness

| Protection | Threshold |
| --- | --- |
| Response search debounce | `250 ms`, only above a `100 KB` document |
| Match count / index cap | `1,000` / `10,000` (large documents only) |
| ResponseView pretty-print guard | `100 KB` |
| Masked JSON | sync below `50 KB`, worker to `100 KB` |
| Paste JSON format worker | above `100 KB` |
| Fold scan | sync below `512,000` characters, worker above; `200 ms` debounce, skipped by `ensure_scanned` |
| `JsonHighlighter` per-block cap | `32,768` characters |
| Streaming chunk flush | `33 ms` single-shot timer, restarted per chunk (`F-P3-001`) |
| WebSocket stream flush | `33 ms` throttle (start only if inactive) |
| State save debounce | `300 ms` |

Main-thread sites at or above the `100 ms` band (§ 4 of the report, `22` rows in total; the other
`12` rows are below `100 ms`: `4` carry P3 findings `F-P3-001`–`F-P3-004`, `8` are compliant):

| Site | Time | Finding |
| --- | --- | --- |
| `detect_body_format` | YAML `10 MB` `11,773 ms` | `F-P0-001` |
| Synchronous fold scan | XML `500 KB` `3,695 ms` | `F-P1-001` |
| Import plan + apply + persist | `10 MB` `3,805 ms` | `F-P1-002` |
| MCP result display | `50 MiB` `≥ 4.6 s` | `F-P1-003` |
| MCP Stop / tool-set restart | `2 s` / `12 s` per server | `F-P1-004` |
| Library dialog close | `1,000 ms` | `F-P1-005` |
| History Clear / Delete during load | `5,000 ms` | `F-P1-006` |
| Process-mode `start_enabled` | `15 s` per worker | `F-P2-001` |
| Copy as cURL YAML → JSON | `1 MB` `1,008 ms` | `F-P2-003` |
| Response search | `50 MiB` `[370 ms, unknown]` | `F-P2-004` |

## Large Payload Handling

| Transport | Bound | Verdict |
| --- | --- | --- |
| HTTP | `50 MiB` (`max_response_bytes`) | Cap effective; display steps → `F-P0-001`, `F-P1-001` |
| SSE / chunked | Same cap; SSE probe `5` events / `10 s` | Per-flush full-document copy → `F-P3-001` |
| WebSocket | Incoming `8 MiB`, retention `5,000` / `64 MiB`, display truncation `256 KiB`, `8` sessions | Retention compliant; the detail pane inherits `F-P0-001` / `F-P1-001` up to `256 KiB` |
| MCP client result | **None** (timeouts only) | `F-P1-003` |

Memory amplification (`tracemalloc` peak over input) reaches `10×` or more on three detection
steps, all transient and on the main thread: YAML `73.1×`, text log `20.0×` (it runs the YAML
parser), XML `13.4×`. The YAML fold scan peaks at `61×`. The full scaling table is § 5.2 of the
report.

## MCP Multi-Server

| Operation (`10` servers) | Thread mode (default) | Process mode (non-default) |
| --- | --- | --- |
| Start | Serial but non-blocking (each start launches a uvicorn thread) | Serial spawn with `≤ 15 s` wait each on the GUI thread → `F-P2-001` |
| Stop all | `ThreadPoolExecutor(min(N, 16))`, `10 s` timeout | Serialized by `_reconfiguration_lock` → `PYPOST-1647` |
| Stop one | Join `2.0 s` on the GUI thread → `F-P1-004` | `registry.stop` under `_reconfiguration_lock` → `PYPOST-1647` |
| Tool-set change | Join `2.0 s` + port wait `10 s` (`12 s` per server) on the GUI thread → `F-P1-004` | `runner.update_tools` over IPC |
| Inbound calls | `asyncio.Semaphore(4)` per server, `run_in_threadpool` | Same, inside each worker |

uvicorn runs without `timeout_graceful_shutdown`, and the legacy SSE transport is always mounted,
so a connected SSE client holds shutdown until the join times out (§ 7 and the `F-P1-004` card).
Tool results do not cross the process-mode IPC pipe. The `10`-server stress tests pass.

## Git Library

Network operations time out at `30 s`, local ones at `5 s`. Cancel terminates the process tree
(SIGTERM, `0.5 s` grace, SIGKILL). GUI status refreshes are asynchronous. Operations are isolated
from each other; the only GUI-thread wait is the `1,000 ms` join at Library dialog close
(`F-P1-005`). Status on a worker costs `100.2 ms` for `1,000` content plus `1,000` `.git` files
(§ 8).

## Startup

- **GUI:** importing `pypost.main` takes `729.5 ms` (median). The collection load runs on
  `CollectionStorageWorker` and the history load on a daemon thread. The environment load is
  synchronous when encryption is off (`F-P3-004`). `start_enabled` runs after the event loop
  starts, on the GUI thread: non-blocking in thread mode, serial in process mode (`F-P2-001`).
- **Daemon:** importing `pypost.daemon` takes `598.9 ms`; each process-mode worker imports
  `pypost.core.mcp_worker_process` in about `370.5 ms`, serially. `daemon_ready` is logged once
  metrics listen and all enabled servers run (§ 9).

## Collection, History, and Storage I/O

| Data | Reader (thread) | Writer (thread) | Atomic | Measured |
| --- | --- | --- | --- | --- |
| Collections | Worker at startup | `save_collection` on **main** (full file per collection) | **No** | Load `100` files `32.1 ms`; save `1,000`-request file median `42 ms`; `≈ 1,116×` write amplification per one-request edit (`F-P3-002`) |
| Environments | Main when encryption is off; worker when on | Storage | Yes (`.json.tmp` + `os.replace`) | `13.6 ms` for `1,000` environments × `50` variables (`F-P3-004`) |
| History | Daemon thread (deferred, PYPOST-762) | Daemon thread, coalesced, full snapshot | **No** | Load `58.3 ms` at the cap; save `3,401 ms` for `51.4 MB`, `≈ 500×` per appended entry (`F-P3-002`) |
| Settings | Main (startup) | Main, debounced `300 ms` | Yes + file and directory fsync | Save median `2.9 ms` |

Collection import (`10 MB`, `217` collections, `10,850` requests): the parse runs on the worker
(`474.2 ms`); plan + apply + persist runs on the main thread (`3,805.4 ms`) before the tree
rebuild (`F-P1-002`). Incremental tree updates cover Save only; structural changes rebuild the
whole model (`F-P3-003`).

## Memory Bounds

| Surface | Bound |
| --- | --- |
| HTTP response body | `50 MiB` (`max_response_bytes`) |
| MCP client result | **None** (`F-P1-003`) |
| WebSocket | `8 MiB` per message; `5,000` entries or `64 MiB` retained; `256 KiB` display |
| History | `500` entries |
| MCP activity | `100` entries |
| Format detection | **None**: transient `73.1×` input for YAML (`F-P0-001`) |
| Tab copies | `model_copy(deep=True)` per isolated tab (`copy_request_for_isolated_tab`) |

## Reference Workload Profiles and Measurement Method

**Profiles** (§ 2.2 of the report): payload `100 KB`, `1 MB`, `10 MB`, `50 MiB`, and `64 MiB`
(above the cap); streaming `≥ 100 msg/s` and `≥ 10,000` retained messages (measured at the
`5,000`-entry retention cap); collections `100` files with `5,000` requests plus one collection
with `1,000` requests; import `10 MB`; history `500` entries; MCP `10` servers; Git library
`≥ 1,000` files. A `500 KB` boundary input was added for the `512,000`-character fold threshold.

**Method** (§ 2.4): AST inventory scanners; main-thread attribution by hop lists from signal
wiring to the site; a criteria-only `P0`–`P3` rubric (`100 ms` / `1 s` blocking bands, unbounded
memory or cancel, a `10 s` cancel ceiling) with one reachability adjustment for non-default
settings; and a sandboxed measurement harness (`M-14`, cases `MS-1`–`MS-10`): Qt-free logic only,
`1` warm-up plus `5` timed runs reporting the median, memory in a separate `tracemalloc` pass,
`RLIMIT_DATA` `3 GiB`, write, process, and network guards, and no Qt application, server, Git
subprocess, or app launch. Qt-side costs (`setPlainText`, `QTextDocument.find`, tree rebuild)
carry proxies or measurement acceptance criteria in the Debt issues.

**Reproducibility:** the harness and scanners are scratch tools, not repository code. Their full
sources (`inv_scan.py`, `ms/harness.py`, `ms/gen_inputs.py` with seed `1618`, `ms/cases.py`,
`ms/import_probe.py`, launchers, and the plans) are in § 13 of the report, with every case output
in § 13.3 and the exact commands in § 13.4. Repository checks run only through `make` targets
(see [AGENTS.md](../../AGENTS.md)).

## Observability Hooks

Existing signals that make the measured costs visible (from
[50-observability.md](../../ai-tasks/PYPOST-1618/50-observability.md)):

- **Duration histograms:** `template_expression_render_duration_seconds{render_path}`,
  `mcp_tool_call_duration_seconds{method,status}`,
  `lifecycle_teardown_duration_seconds{owner,outcome}`, `websocket_probe_duration_seconds`,
  `mcp_library_discovery_duration_seconds`, and `mcp_library_save_duration_seconds`.
- **Cap and guard signals:** `response_body_truncated_total{method}` (HTTP cap),
  `display_response_skip_pretty_print` (`100 KB` guard), `refresh_tree_incremental` /
  `refresh_tree_completed` (incremental vs full rebuild).
- **Timing and size logs:** `fold_scan_worker_* duration=` (worker path only),
  `history_manager_saved elapsed_ms=`, `*_wait_idle_* elapsed_ms=`,
  `synchronous_fold_scan_dispatched` / `background_fold_scan_dispatched size_bytes=`,
  `detect_body_format` at `DEBUG`.

**Gap:** there is no main-thread stall signal, so none of the main-thread durations above is
measured in production. Process-mode MCP metrics read zero
([PYPOST-1661](https://pypost.atlassian.net/browse/PYPOST-1661)), and the daemon log has no
timestamp ([PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660)).

**Proposed shared signal**
([PYPOST-1692](https://pypost.atlassian.net/browse/PYPOST-1692), `TD-15`; names indicative until
the ticket lands):

- `gui_operation_duration_seconds{operation,thread,size_class}`: `operation` from a fixed set of
  `14` values normalized to `other` (`format_detect`, `fold_scan`, `import_apply`,
  `mcp_result_display`, `mcp_server_stop`, `mcp_tools_restart`, `history_load_wait`, `copy_curl`,
  `response_search`, `chunk_flush`, `collection_save`, `history_save`, `tree_rebuild`, `env_load`),
  `thread` in `main|worker`, `size_class` in `lt_100k|lt_1m|lt_10m|ge_10m|none`; at most `150`
  label combinations, no identity labels. After a fix moves work off the main thread, the
  `thread="main"` series verifies the move.
- `gui_main_thread_budget_exceeded operation= elapsed_ms= size_bytes=` when a main-thread
  operation takes `100 ms` or more; sizes only, never payload content.
- Every new instrument goes into `MetricsTrackerProtocol`, `NullMetrics`, `MetricsRegistry`, and
  `OtelMetricsTracker`, and into [prometheus_monitoring.md](../prometheus_monitoring.md).

The consumer issues `TD-1`–`TD-6` and `TD-9`–`TD-12` record their operations (`14` in total)
through the shared helper and add `elapsed_ms=` to their existing events; the per-finding signal
and acceptance hook are in the signal index of `50-observability.md`.

## Historical Baseline (PYPOST-689, 2026-06-12)

**Scope then:** hot paths, threading, memory, and main-thread I/O. Figures below are the
2026-06-12 values with the PYPOST-1618 values for comparison (§ 11.1 of the report).

| Metric | PYPOST-689 | PYPOST-1618 |
| --- | ---: | ---: |
| `QThread` modules (`rg -l 'QThread'`) | 4 | 23 files (`14` subclasses) |
| `threading.Thread` modules | 3 | 9 files (`13` sites in `8` modules) |
| `render_string` references | 28 | 43 in 12 files |
| History cap | 500 | 500 |
| Large-document threshold | 100 KB | 100 KB, plus `50 KB` mask, `500 KiB` fold sync, `100 KB` paste |
| MCP activity cap | 100 | 100 |
| Template render (typical HTTP) | ~0.7 ms (estimate, PYPOST-455) | not re-measured |
| HTTP response body bound | None (P1) | 50 MiB |

PYPOST-689 found network sends and encrypted environment I/O offloaded to workers and
sub-millisecond template rendering with a compile LRU. Its gaps were unbounded HTTP response
buffering, the synchronous collection load at startup, and JSON pretty-print on the main thread
for large bodies. All three are fixed on the HTTP path; the MCP result path still has the first
and third (`F-P1-003`).

### PYPOST-689 Follow-up Scorecard

States were decided by current code, not by ticket status (§ 11.2 of the report).

| Item | Jira | Topic | State | Residual owned by |
| --- | --- | --- | --- | --- |
| `R-P1-001` | [PYPOST-753](https://pypost.atlassian.net/browse/PYPOST-753) | HTTP response size cap | Partially resolved | `TD-4` ([PYPOST-1681](https://pypost.atlassian.net/browse/PYPOST-1681)): MCP client results uncapped |
| `R-P1-002` | [PYPOST-754](https://pypost.atlassian.net/browse/PYPOST-754) | Async startup collection load | Resolved | — |
| `R-P2-001` | [PYPOST-755](https://pypost.atlassian.net/browse/PYPOST-755) | Pretty-print size guard | Partially resolved | `TD-4` ([PYPOST-1681](https://pypost.atlassian.net/browse/PYPOST-1681)): `mcp_result_view.py` pretty-prints at any size |
| `R-P2-002` | [PYPOST-756](https://pypost.atlassian.net/browse/PYPOST-756) | Mask resolved fields in history without re-rendering | Resolved | — |
| `R-P2-003` | [PYPOST-757](https://pypost.atlassian.net/browse/PYPOST-757) | Background collection reload | Resolved | — |
| `R-P2-004` | [PYPOST-758](https://pypost.atlassian.net/browse/PYPOST-758) | Incremental tree refresh | Partially resolved (Save only) | `TD-12` ([PYPOST-1689](https://pypost.atlassian.net/browse/PYPOST-1689)) |
| `R-P2-005` | [PYPOST-759](https://pypost.atlassian.net/browse/PYPOST-759) | Document or limit MCP `call_tool` concurrency | Resolved | — |
| `R-P2-006` | [PYPOST-760](https://pypost.atlassian.net/browse/PYPOST-760) | Streaming chunk throttle | Partially resolved (not effective: landed as a debounce) | `TD-10` ([PYPOST-1687](https://pypost.atlassian.net/browse/PYPOST-1687)) |
| `R-P3-001` | [PYPOST-761](https://pypost.atlassian.net/browse/PYPOST-761) | Render-duration metric | Partially resolved | `TD-16` ([PYPOST-1693](https://pypost.atlassian.net/browse/PYPOST-1693)) |
| `R-P3-002` | [PYPOST-762](https://pypost.atlassian.net/browse/PYPOST-762) | Deferred history load | Resolved | — |
| `R-P3-003` | [PYPOST-763](https://pypost.atlassian.net/browse/PYPOST-763) | Large-document guard on `set_indent_size` refresh | Resolved | — |
| `R-P3-004` | [PYPOST-764](https://pypost.atlassian.net/browse/PYPOST-764) | Document the client thread model | Partially resolved (not effective) | This page (refreshed in PYPOST-1618 Step 8); `collection_tree_performance.md` → `TD-12` |

**Unticketed PYPOST-689 items (`7`):**

| Item | State | Residual owned by |
| --- | --- | --- |
| `P-004` retry sleep | Not addressed (re-rated compliant) | No ticket; `TD-8` documents worker occupancy |
| `P-005` post-script | Not addressed | `TD-8` ([PYPOST-1685](https://pypost.atlassian.net/browse/PYPOST-1685)) |
| `P-015` history save | Not addressed | `TD-11` ([PYPOST-1688](https://pypost.atlassian.net/browse/PYPOST-1688)) |
| Config load and save | Regressed (fsync added; median `2.9 ms`, compliant) | No ticket |
| `StyleManager` scan | Not addressed (compliant) | No ticket |
| `load_environments` sync | Not addressed | `TD-12` ([PYPOST-1689](https://pypost.atlassian.net/browse/PYPOST-1689)) |
| `wait_idle` + `processEvents` | Not addressed | `TD-13` ([PYPOST-1690](https://pypost.atlassian.net/browse/PYPOST-1690)) |

The audit found new risks on surfaces PYPOST-689 did not cover: folding scanners and format
detection, the WebSocket stream view, the MCP client result view, the multi-server MCP registry
and process mode, the Git library, collection import, YAML serialization, the daemon, and agent
sidecar threads (§ 11.3 of the report).

## Follow-up Work

- **PYPOST-1618 (current):** `16` Debt issues
  [PYPOST-1678](https://pypost.atlassian.net/browse/PYPOST-1678)–[PYPOST-1693](https://pypost.atlassian.net/browse/PYPOST-1693)
  (`1` Highest, `6` High, `4` Medium, `5` Low), listed in
  [Key Findings & Follow-up Debt](#key-findings--follow-up-debt-pypost-1618) and in
  [ai-tasks/PYPOST-1618/60-tech-debt.md](../../ai-tasks/PYPOST-1618/60-tech-debt.md).
- **PYPOST-689 (baseline):** twelve items in
  [ai-tasks/PYPOST-689/60-tech-debt.md](../../ai-tasks/PYPOST-689/60-tech-debt.md) — P1: 2, P2: 6,
  P3: 4 — tracked as PYPOST-753–PYPOST-764. PYPOST-1618 found 6 resolved and 6 partially resolved.

## Related Audits

Sibling Code Audit summaries — hub:
[documentation_audit.md § Code Audit Hub](documentation_audit.md#code-audit-hub).

- [Architecture and Package Boundary Audit (PYPOST-684 / PYPOST-1613)](architecture_audit.md)
- [Security and Secrets Handling Audit (PYPOST-685 / PYPOST-1614)](security_audit.md)
- [Test Coverage and Quality Audit (PYPOST-686 / PYPOST-1615)](test_audit.md)
- [Code Quality and Maintainability Audit (PYPOST-687 / PYPOST-1616)](maintainability_audit.md)
- [Observability and Logging Audit (PYPOST-688 / PYPOST-1617)](observability_audit.md)
- [Documentation and ADR Alignment Audit (PYPOST-690)](documentation_audit.md)
- [Dependencies and Supply Chain Audit (PYPOST-691)](dependencies_audit.md)

## Related Commands

```bash
# Worker inventory (approximate; the audit used the AST scanner in § 13.1 of the report)
rg -n 'class \w+\(QThread\)' pypost/
rg -n 'threading\.Thread\(' pypost/

# Render call sites
rg -c 'render_string' pypost/

# Size thresholds and caps
rg -n 'LARGE_DOC|LARGE_DOCUMENT_THRESHOLD|DEFAULT_MAX_RESPONSE_BYTES|DEFAULT_MAX_ENTRIES|_CHAR_THRESHOLD' pypost/

# Performance and stress tests run as part of the fast suite
make test
```
