# PYPOST-1675 — Delivery plan for PYPOST-1655

The epic becomes four children. Together they own the 62 handlers, three `websocket_transport.py`
sites and 24 dialog calls from the [requirements](10-requirements.md), and bring the codebase count
from 205 to 187 (limit 204). All line numbers refer to commit `be6797f4`.

## Research

- **What can be narrowed.** 15 of the 62 handlers have a small, known set of exceptions. The other
  47 protect a rollback, a cleanup, a worker thread or a callback, or they record and re-raise.
  Letting an unexpected error escape there would leave half-saved settings or a lost process, so
  they stay broad as documented boundaries.
- **Tracebacks and secrets.** `logger.exception` and `exc_info=True` print the exception message.
  Even `traceback.format_tb`, which omits the message, prints source lines. Several tests raise an
  error with the secret written on the `raise` line, so they would fail. Python's
  [`walk_tb`][walk_tb] gives the frames without either.
- **Existing sanitizers do not solve this.** `sanitize_text` masks known patterns and known values
  only; an unknown secret in an exception message would pass through.
- **PySide6, checked in the project environment.** `CloseCode(x)` accepts any integer and raises
  `ValueError` for other values. `toPython()` on an empty date raises `ValueError`.
- **Malformed YAML, checked with the project's PyYAML.** Some bad tags raise errors that are not
  `yaml.YAMLError`: `!!bool maybe` gives `KeyError`, `!!int ""` `IndexError`, `!!timestamp foo`
  `AttributeError`, `!!int abc` `ValueError`, and very deep nesting `RecursionError`. Library files
  can come from cloned repositories, so child C must handle these as expected failures.

## Implementation Plan

1. Step 4: the orchestrator has the drafts estimated, then creates the issues and verifies them.
2. Delivery: A first. B and C follow in either order. D is independent and can run at any time.

**Step 3 failing repro:** N/A — no behavioral change. This task writes planning records and Jira
issues only. Each child writes its own failing tests.

| Child | Scope | Handlers | Narrowed | Count after |
| --- | --- | ---: | ---: | ---: |
| A | Safe traceback helper, persistence transaction | 13 | 3 | 202 |
| B | Process supervisor, WebSocket transport | 20 + 3 | 7 + 3 | 192 |
| C | Server registry, library presenter, file readers | 12 + 17 | 2 + 3 | 187 |
| D | Library dialogs (24 calls) | 0 | 0 | 187 |
| **Total** | | **62 + 3** | **15 + 3** | **187** |

The counts assume the order A, B, C, D. If D is delivered before A, the count stays at 205 until A
brings it below the limit, so the limit is a criterion of A, B and C only.

## Architecture

```text
A: pypost/core/safe_traceback.py <- persistence transaction
        ^                  ^
B: supervisor, websocket   C: registry, library presenter
D: library_dialogs.py -> collection_item_dialogs.py (shared helpers)
```

### How a broad handler logs a traceback without the message

Child A adds `safe_traceback(exc: BaseException) -> str` in `pypost/core/safe_traceback.py`. It
returns one line with the error type and its frames, followed by up to two causes:

```text
ValueError at pypost.core.a:12 in load; caused by OSError at pypost.core.b:40 in read > ...
```

It uses only type names, module names, line numbers and function names. It never reads `str(exc)`,
`repr(exc)`, `args`, notes, source lines or local variables, and it keeps at most the last 20 frames
per error. Draft A defines the rules for causes and special cases. Handlers that log only a type or
category today add the result as a `traceback=` field.

This is how the plan reads "logs with a traceback" in the epic: the call stack is required, the
message is not. No user decision is needed. `maintainability_audit.md` currently names only
`logger.exception` and `exc_info=True`, so child A adds this variant to the rule.

Handlers that already log the message (supervisor 1412 and 1510) use `exc_info=True` instead.

### Ownership of every handler

"Keep" means that the handler already re-raises or logs a traceback and only gets its comment.
"Log" means that it stays broad and also gets a new or extended log record.

| Child, file | Decision | Lines | Number |
| --- | --- | --- | ---: |
| A, `mcp_persistence_transaction.py` | Narrow | 339, 606, 664 | 3 |
| | Log | 377, 412, 420, 435, 456, 466, 478, 516, 757, 831 | 10 |
| B, `mcp_process_supervisor.py` | Narrow | 131, 404, 615, 629, 749, 818, 1534 | 7 |
| | Log | 830, 1412, 1510 | 3 |
| | Keep | 192, 428, 679, 770, 1337, 1350, 1383, 1475, 1594, 1602 | 10 |
| B, `websocket_transport.py` | Narrow | 164, 263, 275 | 3 |
| C, `mcp_server_registry.py` | Narrow | 1270, 1281 | 2 |
| | Log | 698, 1517, 1526, 1594, 1621 | 5 |
| | Keep | 337, 351, 362, 467, 501 | 5 |
| C, `library_presenter.py` | Narrow | 531, 1465, 1650 | 3 |
| | Log | 496 | 1 |
| | Keep | 583, 623, 665, 707, 742, 774, 800, 844, 1494, 1512, 1580, 1629, 1665 | 13 |
| **Total** | | 13 + 20 + 3 + 12 + 17 | **65** |

Child D owns all 24 calls in `library_dialogs.py`: 174, 181, 286, 551, 556, 558, 562, 566, 568,
570, 576, 578, 580, 588, 600, 612, 632, 650, 658, 665, 711, 727, 732 and 739.

`websocket_transport.py:164` goes to B. It is the same kind of silent fallback as the two listed
sites, in the same file, and leaving it would keep one undocumented broad catch there.

### Coordination with open issues

- **[PYPOST-1654][td9]** lists supervisor 1412 and 1510 and registry 698. B and C finish them.
  Registry 698 uses `safe_traceback`, which the wording of PYPOST-1654 ("`logger.exception` or
  `exc_info=True`") does not cover. PYPOST-1654 also adds logging to the four broad handlers in
  `library_dialogs.py`; D leaves that to it. Its scan for handlers that show a dialog without a log
  must recognize the new helpers, or it will pass without checking anything. The orchestrator
  should record these three points in a comment on PYPOST-1654.
- **[PYPOST-1623][mvp]** changes how `LibraryManagerDialog` gets its presenter. D does not touch the
  constructor, so either order works. D should go first because it is in the active sprint.
- **[PYPOST-1735][monitor]** adds a guard to the supervisor's monitor thread. B only makes sure that
  a second close of the same pipe cannot end that thread. The guard may add one broad handler; with
  the final count of 187 the limit of 204 leaves room for it.
- **[PYPOST-1626][split]** splits the supervisor, registry and presenter. B and C should go first.
  If it lands earlier, find the handlers by function name and do not raise any new limit.

## Draft issues

All four are Debt issues with parent PYPOST-1655 and labels `audit`, `code-quality` and
`tech-debt`. The letters A, B, C and D are placeholders: the orchestrator replaces each one, in
titles and dependencies too, with the real Jira key when the issues are created. Append these shared
criteria to each draft:

> - Source: TD-10 (`F-P2-004`) in `ai-tasks/PYPOST-1616/60-tech-debt.md`.
> - `make lint`, `make typecheck`, `make check-complexity` and `make check-baseline-metrics` pass
>   with no raised limit, and `make test` has no new failures.
> - New tests have explicit timeouts and bounded waits. Expected ERROR logs are asserted with
>   `caplog` or added to `tests/expected_log_allowlist.yaml`.
> - Existing tests that check for secrets in logs pass without changes.
> - This issue adds no `except Exception` handler to `pypost/`.
> - Line numbers refer to commit `be6797f4`; the function name decides if they have moved.

Append these as well to A, B and C:

> - `pypost/` has at most 204 `except Exception` handlers.
> - Every remaining `except Exception` in the owned modules has a comment that starts with
>   `Last-resort boundary:` and gives the reason. It logs with a traceback or re-raises.
> - Each narrowed catch has one test that an expected type is still handled and one test that an
>   unexpected type is no longer swallowed.
> - Each handler with a new or changed traceback log has a test that the failing function appears in
>   the log. Where the message is withheld, the test also checks that a secret in it is absent.

### A — Log safe tracebacks in the MCP persistence transaction

**Problem.** When saving MCP settings fails, the log shows the error type but not where it
happened. The message is left out on purpose because it can contain secrets. `logger.exception`
would print it, so the code needs a traceback without the message.

**Scope**

- Add `pypost/core/safe_traceback.py` with `safe_traceback(exc) -> str`: error type, then
  `module:line in function` for at most the last 20 frames, for the error and up to two causes, on
  one line. It must not use the message, `repr`, `args`, notes, source lines or local variables.
  - Cause: `__cause__` if it is set, otherwise `__context__`. After `raise ... from None` the
    context is left out, as in a normal Python traceback. A cycle ends the chain.
  - An exception without frames, for example one that was never raised, gives
    `ValueError at <no frames>`.
  - For an exception group, only the group itself is shown. Its members are left out on purpose, to
    keep the record to one short line.
- In `pypost/ui/mcp_persistence_transaction.py`, add a `traceback` field to `PersistenceDiagnostic`,
  fill it in `classify_persistence_exception`, and log it in the stage, rollback and journal
  recovery warnings. Do not copy it to `SaveResult`, `RollbackResult` or user messages.
- Keep these broad, because a failed save must always roll back: `_rollback_on_commit_failure`
  (377), `ConfigManagerSettingsStore.commit` (412, 420, 435, 456, 466, 478), `restore` (516),
  `LibraryMcpSaveTransaction.commit` (757) and `rollback` (831).
- Narrow `_settings_match_expected` (339) to `StrictConfigError` and `OSError`; `_recover_pending`
  (606) to `OSError`, `ValueError`, `KeyError` and `TypeError`; `_clear_journal_best_effort` (664)
  to `OSError`.
- Add the safe traceback to the rule in `doc/dev/maintainability_audit.md`, and to
  `doc/dev/logging.md` and `doc/dev/mcp_persistence_diagnostics.md`.
- Add a test that counts `except Exception` from the syntax tree: at most 204 in `pypost/`, at most
  10 in this module, each with its boundary comment. Later issues add their own modules.

**Acceptance criteria**

- The helper is tested with a secret in the message, `args`, a note, a cause, a local variable and
  the source line of the `raise`. None appears in the result, and `str(exc)` is never called.
- Further tests cover an explicit cause, an implicit context, `from None`, a cycle, an exception
  without frames and an exception group.
- `tests/test_mcp_persistence_diagnostics.py` and `tests/test_mcp_persistence_diagnostics_repro.py`
  pass unchanged.
- The module has 10 broad handlers and stays within 943 lines. `make baseline-metrics` has been run.

**Dependencies.** None. Blocks B and C.

### B — Narrow broad catches in the MCP supervisor and WebSocket transport

**Problem.** Six cleanup steps in the MCP process supervisor and three fallbacks in the WebSocket
transport hide every error, including programming mistakes.

**Scope in `pypost/core/mcp_process_supervisor.py` (20 handlers)**

- Narrow the process calls in `_escalate_kill` (131) and `stop_worker` (615, 629) to `OSError` and
  `ValueError` (process already closed). Other errors from `_escalate_kill` then reach the logging
  boundary in `_reap_condemned`.
- Narrow the pipe closing in `spawn_worker` (404) and `_spawn_restart_process` (1534) to `OSError`.
- Narrow the pipe closing in `_stop_reader` (749) to `OSError` and `TypeError`, and give the reason
  in a comment: `stop_worker` (657) and the monitor thread (`_fan_out_tick`, 1314) can close the
  same pipe at once, outside the lock. `Connection.close` then passes `None` to `os.close`, which
  raises `TypeError`. An error that escaped at 1314 would end the monitor thread for all workers.
- Narrow the entry decoding in `_apply_ipc_message` (818) to `TypeError`, `ValueError` and
  `OverflowError`. Move it inside the callback boundary (830), so that an unexpected error is logged
  and does not end the reader thread. Boundary 830 then uses `safe_traceback`, because a decoding
  error can quote the payload.
- Add `exc_info=True` in `_attempt_restart` (1412) and `_spawn_restart_process` (1510). Keep them
  broad, because an escaping error would leave the worker in "restarting" forever. A test checks
  the exact text of 1510, so the message text does not change.
- Only add comments in `_reap_condemned` (192), `spawn_worker` (428), `shutdown` (679),
  `_reader_loop` (770), `_notify_restarting` (1337), `_notify_unexpected` (1350), `_attempt_restart`
  (1383, 1475) and `_handle_restart_failure` (1594, 1602).

**Scope in `pypost/core/qt/websocket_transport.py` (3 handlers)**

- Narrow `close` (164) to `ValueError`, and `_certificate_fingerprint` (263) and
  `_certificate_expiry` (275) to `RuntimeError` (deleted Qt object) and `ValueError`.

**Confirm during the work**

- Cases in `tests/test_websocket_ssl_errors_characterization.py` raise a custom `_Boom` error from
  the certificate calls and expect it to be hidden. Change the expected cases to `RuntimeError` and
  let `_Boom` prove that unexpected errors escape.

**Acceptance criteria**

- The supervisor has 13 broad handlers and the WebSocket transport has none. Both are in the
  counting test.

**Dependencies.** Blocked by A (`safe_traceback`, counting test). Finishes two sites listed in
PYPOST-1654. Should land before PYPOST-1626. PYPOST-1735 is open and keeps the monitor thread alive
when one check fails. That is not part of this issue.

### C — Narrow broad catches in the MCP registry and library presenter

**Problem.** A library with an unexpected fault is shown as missing or blocked, and some failed
server starts leave no traceback. Both files read library manifests and hide the same errors.

**Scope in `pypost/core/mcp_server_registry.py` (12 handlers)**

- In `_ordinary_library_collection_resolves`, narrow the manifest read (1270) to
  `ManifestDiagnosticError`, `OSError` and `ValueError`, and the collection read (1281) to
  `CollectionSerializationError` and `ValueError`. `ValueError` covers files that are not UTF-8.
  `reconcile_references` has no guard per server, so an error that escaped here would stop the check
  for all remaining servers. The reader change below prevents that for malformed files.
- Keep broad and log `safe_traceback`: `refresh_collection` (698), so that one failed server does
  not stop the others; `_reconfigure_process` (1517, 1526) and `_reclaim_process_candidate` (1594),
  which must finish restoring the old server; `_start_process_runner` (1621). New records are
  warnings and leave the message out. Status texts do not change.
- Only add comments in `stop` (337, 351, 362), `stop_all` and its worker (467, 501).

**Scope in the library file readers (no owned handlers)**

- PyYAML raises more than `yaml.YAMLError` for malformed files: `KeyError` for `!!bool maybe`,
  `IndexError` for `!!int ""`, `AttributeError` for `!!timestamp foo`, `ValueError` for `!!int abc`,
  `RecursionError` for very deep nesting and `OverflowError` for a `!!float` with 200 `:` parts.
- Around `yaml.safe_load` only, catch `yaml.YAMLError`, `ValueError`, `LookupError`,
  `AttributeError`, `OverflowError` and `RecursionError`. `deserialize_manifest_from_yaml` in
  `pypost/core/library_manifest.py` converts them to `ManifestDiagnosticError` with the code
  `MANIFEST_SYNTAX_ERROR`; `deserialize_collection_from_yaml` in
  `pypost/core/collection_serializer.py` converts them to `CollectionSerializationError`.
- `json.loads` also raises `RecursionError`, so `deserialize_manifest_from_json` and
  `deserialize_collection_from_json` convert that one as well.
- One caller depends on the old types: `_library_collection_description` in
  `pypost/ui/dialogs/mcp_servers_dialog.py` (251) catches `KeyError`, `ValueError` and
  `AttributeError`, but neither domain error. Add both, or one bad library would break the server
  table. This also fixes the same failure for a missing manifest today.
- The other callers were checked and need no change. They catch `Exception`
  (`library_runtime_resolver.py`, `library_collection_import.py`), already handle the manifest error
  (`LibraryManagerService.inspect`, `predefined_library.py`), or pass any error on (other
  `LibraryManagerService` methods, `BuiltinCollectionView.load_collection`, the presenter's
  `_connect_local_library_record`).

**Scope in `pypost/ui/presenters/library_presenter.py` (17 handlers)**

- Narrow `refresh_manifest` (531) to the same three types as 1270. The manifest reader already logs
  the details. An error that escaped here would make `pull_library` and `switch_branch` report a
  completed operation as failed, and would hide the success message after a clone. Narrow
  `guard_operation` (1465) to `GitDiagnosticError`, `OSError` and `ValueError`.
- Narrow the overlay removal in `delete_library` (1650) to `OSError`.
- Keep `refresh_status` (496) broad, because the row must show an error state. Log `safe_traceback`.
- Only add comments in the 13 handlers that record the failure and re-raise: `check_dirty` (583),
  `pull_library` (623), `commit_library` (665), `push_library` (707), `commit_and_push` (742),
  `clone_library` (774), `switch_branch` (800), `list_branches` (844),
  `connect_local_library` (1494), `copy_predefined_library` (1512), `disconnect_library` (1580)
  and `delete_library` (1629, 1665).

**Confirm during the work**

- An unexpected error in `guard_operation` stops the pull or branch switch, and the worker reports
  it as failed. The operation must never continue.
- After an unexpected overlay error, `delete_library` re-raises although the clone is already gone.
  Check that the library row can still be removed.

**Acceptance criteria**

- The registry has 10 broad handlers and the presenter has 14. Both are in the counting test.
- For both YAML readers, one test per malformed input (`!!bool maybe`, `!!int ""`,
  `!!timestamp foo`, `!!int abc`, the long `!!float`, very deep nesting) checks the domain error.
  Deep nesting is also tested for both JSON readers.
- `reconcile_references` with a malformed library for the first server marks that server as
  unresolved and still checks the next one. This is tested with a bad manifest and a bad collection.
- With a malformed manifest, `refresh_manifest` emits `None` and raises nothing, a completed pull
  and branch switch are still reported as successful, and the server table still opens.
- `tests/test_mcp_process_reconfigure_repro.py` passes unchanged; it checks that a secret in a
  failed start is not logged.

**Dependencies.** Blocked by A (`safe_traceback`, counting test). Finishes one site listed in
PYPOST-1654. Should land before PYPOST-1626.

### D — Move library message boxes to the shared dialog helpers

**Problem.** `pypost/ui/dialogs/library_dialogs.py` calls `QMessageBox` directly 24 times. Its texts
and defaults can drift away from the rest of the application.

**Scope**

- Add library helpers to `pypost/ui/collection_item_dialogs.py`, which own titles, texts and
  buttons: validation warning (3 calls), completed operation (10), operation failure (5), path
  copied (1), library or deletion unavailable (3), and the disconnect and delete confirmations (2).
- Replace the calls in `LibraryCommitPushDialog` (174, 181), `LibraryCloneDialog` (286) and
  `LibraryManagerDialog`: `_on_operation_completed` (551, 556, 558, 562, 566, 568, 570, 576, 578,
  580), `_on_operation_failed` (588), `_on_clone_clicked` (600), `_on_connect_clicked` (612),
  `_on_copy_path_clicked` (632), `_on_copy_to_editable_clicked` (650), `_on_disconnect_clicked`
  (658, 665), `_open_commit_push_dialog` (711) and `_on_delete_clicked` (727, 732, 739).
- Do not change the four `except Exception` handlers or their logging; PYPOST-1654 owns that.
- Update the `QMessageBox` figures in `doc/dev/maintainability_audit.md`.

**Acceptance criteria**

- `library_dialogs.py` has no `QMessageBox` call or import. A test checks this from the syntax tree.
- Tests written before the change record the type, title, text, buttons and default of all 24
  messages, and pass unchanged after it. Both confirmations still default to "No".

**Dependencies.** None. Either order works with PYPOST-1654 and PYPOST-1623; whichever lands second
keeps the other's change.

## Verification in Jira

The orchestrator sets the independent estimate in `customfield_10016`, adds the issues to sprint
2136, links A as blocking B and C, and then runs both queries:

```jql
parent = PYPOST-1655 AND sprint = 2136 AND key != PYPOST-1675
parent = PYPOST-1655 AND (sprint is EMPTY OR sprint != 2136)
```

The first must return exactly the four created keys, each with more than 0 and at most 8 points. The
second must return none of them. If a child is estimated above 8 points, split it by module: the two
main modules in B and in C can be delivered separately. The reader change in C goes with the
registry, and the presenter part is then blocked by it, because `refresh_manifest` relies on it.

## Q&A

**Why not narrow all 62 handlers?** The epic allows documented boundaries. A rollback that runs only
for expected errors would leave inconsistent settings after an unexpected one.

**Why a separate issue for the dialogs?** They need different tests and share no code with the
handlers. The epic suggests the same split.

[monitor]: https://pypost.atlassian.net/browse/PYPOST-1735
[mvp]: https://pypost.atlassian.net/browse/PYPOST-1623
[split]: https://pypost.atlassian.net/browse/PYPOST-1626
[td9]: https://pypost.atlassian.net/browse/PYPOST-1654
[walk_tb]: https://docs.python.org/3/library/traceback.html#traceback.walk_tb
