# PYPOST-1723: Step 3 — Failing Repro

Base: detached HEAD `c7327154`. No production file (`pypost/`) or
`function-complexity-caps.toml` was changed. Scratch mutations were applied to
`pypost/core/mcp_process_supervisor.py` only during the matrix, each restored from a backup.

## Red test: N/A — no behavioral change

This is a test-only task (`10-requirements.md` § Steps 3–8, `20-architecture.md`
§ Implementation Plan). Nothing in `pypost/` changes and no defect is in scope. FR-14
(uncaught tick exception) is pinned as it behaves today, not fixed. So no test can be red on
`c7327154` and green after Step 4.
Instead, the suite's strength is shown by the mutation matrix below (NFR-6): 27 planned rows,
plus M28 from the review fix loop.

## Files

- `tests/test_mcp_monitor_loop_characterization.py` — CH-01..CH-44 (60 test items with
  parametrization), `pytestmark = pytest.mark.timeout(30)` (CH-01 10 s, CH-40..CH-42 20 s).
  Harness follows `20-architecture.md`:
  - Fakes: `FakeProcess`, `FakeConn`, `FakeReaderThread`, a shared `Journal`, `RssScript`,
    `RestartRecorder` (`sup._attempt_restart`) and `Callbacks`.
  - Sync drive: `TickBudget` (an `Event` subclass) is assigned to `_monitor_stop`.
  - `NowProbe` worker gives exact `>=` / `>` boundaries, with an exactness guard.
  - Exact `lines(caplog)` lists are asserted.
  - CH-01 and CH-40..CH-42 use the real thread. Their waits are `Event.wait(5.0)`,
    `join(2.0)` and `Lock.acquire(1.0)`; there is no `sleep`.
  - The suite names no PYPOST-1724 helper and patches no `time`, `uuid` or `_stop_reader`.
  - Review fixes applied:
    - CH-17 and CH-33 use `retry_count=3`.
    - CH-43 runs with heartbeat on (`interval_s=1.0`, `timeout_s=2.0`).
    - CH-42 inserts `w0` / `w1` / `w2` in one `with sup._lock:` hold and asserts the lost `w0`
      restart: deadline is `None` and the recorder is never called.
    - CH-35 runs a 1-tick budget.
    - CH-37 uses `initial_backoff_s=8.0`.
  - CH-42 and CH-43 carry the known-defect docstring "Debt issue filed in Step 7 of
    PYPOST-1723" and no `xfail`.
- `tests/expected_log_allowlist.yaml`:
  - Six new rules for logger `pypost.core.mcp_process_supervisor`: `mcp_worker_unexpected_exit`,
    `mcp_worker_restart_exhausted`, `mcp_worker_memory_exceeded`,
    `mcp_worker_heartbeat_timeout`, `mcp_supervisor_restarting_callback_error` and
    `mcp_supervisor_unexpected_exit_callback_error`.
  - `baseline_error_count` goes from 195 to 231, with a `# PYPOST-1723: +36` header comment.

## Log contract (C1 + C2) and guardrail state

- Measured with `make test PYTEST_ARGS="tests/test_mcp_monitor_loop_characterization.py -q
  -o log_cli=false --log-file=<scratch>/pytest.log --log-file-level=WARNING"`: 36 ERROR lines,
  all from the supervisor logger:

  | Prefix | Count |
  | --- | --- |
  | `restart_exhausted` | 12 |
  | `unexpected_exit` | 10 |
  | `memory_exceeded` | 6 |
  | `heartbeat_timeout` | 3 |
  | `unexpected_exit_callback_error` | 3 |
  | `restarting_callback_error` | 2 |

  So the baseline grows by 36 (35 before CH-44; CH-44 adds one `memory_exceeded`). FR-14
  adds no module-logger line; its traceback goes through `threading.excepthook`, which CH-42
  captures.
- Guardrail state: the CI step `verify_test_log_guardrails.py pytest.log` runs only after the
  test step succeeds (`if: success()`). There is no make target for it, so it was not run here.
- Gap found in review: before this change, the covering files already emitted unlisted
  supervisor ERROR lines. The autorestart `:533` test emits `restart_exhausted`, the heartbeat
  `:254` test emits `heartbeat_timeout`, and the resource-limits `:456` test emits
  `memory_exceeded`. Under a full CI run the guardrail would already flag them as unlisted.
  This is inferred, not run: no supervisor rule existed, and those tests reach the ERROR sites
  (`10-requirements.md` § Existing Test Coverage).
- Effect of the six rules: they cover those existing lines as well as the new suite's. The
  guardrail can only become less red.
- Not covered: the baseline bump counts only the new suite (+36). The ERROR count of the
  existing covering files was not measured and is not in the baseline. It is left for Step 7 to
  record as a follow-up.

## Commands and results

1. `td-log run test --task PYPOST-1723 -- make test
   PYTEST_ARGS="tests/test_mcp_monitor_loop_characterization.py -q"` (first run) → passed
   (1.6 s).
2. Same, with `--junitxml` and `-W error::pytest.PytestUnhandledThreadExceptionWarning` →
   59 tests, 0 failures / errors / skips; ERROR count 35. After CH-44: 60 tests, ERROR count 36.
3. Mutation matrix (below): 28 runs (27 rows; M25 has two variants), each with
   `make test PYTEST_ARGS="<suite> -q -p no:cacheprovider --junitxml=<scratch>/M.xml"`.
4. Stability: 20 consecutive suite runs and the 9 covering files once (§ Stability).
5. `make lint` → OK (test lint baseline, flake8 `pypost/`, Markdown, links). The new module has
   no line over 100 chars.
6. `make verify-ai-tasks` → OK.

## Mutation matrix (NFR-6)

- Procedure:
  1. Back up `pypost/core/mcp_process_supervisor.py` to the scratchpad (`mps-orig.py`).
  2. Apply the mutation with a sed / awk edit addressed to a `c7327154` line.
  3. Check that the file differs, then run the suite.
  4. Restore with `cp` and `cmp`; every row printed `restored`.
- Result: **29 / 29 killed, 0 survivors** (28 planned runs plus M28). Each planned killing CH is
  among the failing tests.
- Review fix loop: an independent review found that swapping check 4 (memory, `:873`-`:938`)
  with check 5 (heartbeat, `:940`-`:1044`) survived all 59 tests. `10-requirements.md:89`
  binds the check order 1→5, so CH-44 was added (one record that is both over the hard limit
  and past its heartbeat timeout). M28 is now killed by CH-44 only. After the M28 run,
  `cmp` reported identical.
- Full kill lists are in the scratch junit files. The "Killed by" column shows the planned CH
  first, then a count of other failing tests.

| M | Mutation (line at `c7327154`) | Planned | Result | Killed by |
| --- | --- | --- | --- | --- |
| 01 | `:745` `wait(0.05)` → `wait(0.1)` | 02 | killed | CH-02 |
| 02 | `:759` reset window `>=` → `>` | 07 | killed | CH-07 |
| 03 | `:760` drop `retry_count > 0` | 05 | killed | CH-05[retry_zero] |
| 04 | `:780` drop `not cancel_event.is_set()` | 09 | killed | CH-09 |
| 05 | `:782` drop `next_retry_deadline = None` | 08 | killed | CH-08 + 8 (10, 11, 37, 42, 43×4) |
| 06 | `:779` due-restart `>=` → `>` | 10 | killed | CH-10 |
| 07 | `:799` FR-4 drop `started_event.set()` | 12 | killed | CH-12 |
| 08 | `:799` FR-4 append to `unexpected` | 12 | killed | CH-12 |
| 09 | `:846` `backoff_for_attempt(retry_count - 1)` | 14 | killed | CH-14 |
| 10 | `:852` FR-5 drop `started_event.clear()` | 14 | killed | CH-14 |
| 11 | `:812` fail guard `>=` → `>` | 15 | killed | CH-15 + 9 (16, 35-39) |
| 12 | `:819` exhausted log guard drops `enabled and` | 17 | killed | CH-17[1], CH-17[None] |
| 13 | `:886` drop `last_rss_sample_at = now` | 18 | killed | CH-18 + 3 (02, 07, 34: probe) |
| 14 | `:884` sample interval `>=` → `>` | 20 | killed | CH-20 |
| 15 | `:903` drop `soft_limit_warned = True` | 21 | killed | CH-21 |
| 16 | `:908` drop the soft re-arm | 21 | killed | CH-21 |
| 17 | `:933` FR-8 drop `kill()` | 24 | killed | CH-24 |
| 18 | `:927`/`:938` FR-8 exitcode read before escalation | 23 | killed | CH-23[250, 200], CH-24 |
| 19 | `:925` FR-8 drop `cancel_event.set()` | 23 | killed | CH-23[250, 200] |
| 20 | `:1043` drop `ValueError` from the send catch | 29 | killed | CH-29[ValueError] |
| 21 | `:1032` heartbeat interval `>=` → `>` | 28 | killed | CH-28 |
| 22 | `:951` heartbeat timeout `>` → `>=` | 34 | killed | CH-34 |
| 23 | `:992` drop `reason=heartbeat_timeout` | 31 | killed | CH-31 |
| 24 | swap restarting / unexpected callback loops | 35 | killed | CH-35, CH-37 |
| 25a | reader stop `:1047`-`:1048` after callbacks | 35 | killed | CH-35 + 18 (a) |
| 25b | `:1057` `except Exception` → `except ValueError` (b) | 37 | killed | CH-37 |
| 26 | per-record `try` / `logger.exception` (c) | 42, 43 | killed | CH-42, CH-43×4 |
| 27 | `:753` `reversed(list(self._workers.items()))` | 35, 07 | killed | CH-35, CH-07 + 10 (d) |
| 28 | swap check 4 `:873`-`:938` with check 5 `:940`-`:1044` | 44 | killed | CH-44 |

Notes:

- (a) M25a also killed CH-14, 15, 17, 23-26, 31-33, 37-39.
- (b) M25b: the restarting callback no longer catches `RuntimeError`, so it behaves as if the
  `try` were dropped.
- (c) M26 is the FR-14 fix, wrapping `:754`-`:1044`. It killed CH-43 for all four sources
  (sampler, `is_alive`, `pid`, `send`).
- (d) M27 also killed CH-10, 20, 28, 36, 37, 42 and CH-43×4.

`cmp <scratch>/mps-orig.py pypost/core/mcp_process_supervisor.py` after the matrix:
**identical** (exit 0). `git status --short pypost/` was empty.

## Stability

- **20 consecutive suite runs** (`td-log run test --task PYPOST-1723 -- make test
  PYTEST_ARGS="<suite> -q -p no:cacheprovider --junitxml=…"`): 20 / 20 rc 0. Every run had
  59 tests and 0 failures / errors; wall-clock was 1.37 – 1.52 s (before CH-44; see below).
- **9 covering files once**, in one `make test` invocation with 8 parallel workers: 7 / 9
  files passed, 2 failed (rc 2):
  - Autorestart `test_initial_start_failure_does_not_trigger_auto_restart` failed with
    `OSError: [Errno 98] Address already in use` (`:939`, test def `:896`). This is the known
    `FT-6` baseline (PYPOST-1620, owner PYPOST-1553).
  - Autorestart `test_operator_stop_and_shutdown_cancel_pending_backoff_immediately` (test def
    `:766`, assertion `:838`) failed with `assert 'running' == 'starting'`. The worker
    restarted before the test read the state.
  - Stress `test_mcp_process_10x_parallel_startup_barrier_synchronization` (`:159`) timed out
    in `wait_for_state(..., 'running', timeout=15.0)`.
- **Re-run of each of the two failing files alone:**
  - `test_mcp_process_autorestart_repro.py`: only `FT-6` failed; the `:766` test passed.
  - `test_mcp_process_stress_10x.py`: passed 5 / 5.
- **Conclusion on the two extra failures:** they are load / timing flakes of spawned-worker
  repro tests that ran next to the spawn-heavy files. They are not caused by this change. The
  change adds a new module that runs no real process, plus a YAML file that only the CI
  guardrail script reads. No file under `pypost/` or among the 9 covering files was edited.
  AC-2 holds: there is no new failure versus the baseline when each file runs alone. Step 4
  re-runs the covering files in its gates.
- **After CH-44 (fix loop):** 5 consecutive suite runs → 5 / 5 green, 60 tests each
  (rc 0, 0 failures / errors, wall-clock 1.41 – 1.49 s).
