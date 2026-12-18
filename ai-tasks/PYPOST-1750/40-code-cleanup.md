# PYPOST-1750 — Code cleanup

## Formatting and cleanup

Reviewed every Python file this task changed. The added lines have no unused imports, debug
output, conflict markers or lines over 100 characters, so production code needed no cleanup and
did not change in this step. One unused import and three long lines in the migrated tests predate
this task and were left alone.

Two test additions close gaps found in the Step 4 review:

- `tests/test_mcp_controls_presenter.py` now compares what the collection, environment and legacy
  providers return. The earlier `callable(...)` checks passed even with two providers swapped.
- `tests/test_mcp_dialog_wiring.py` clicks Start, Stop, Remove and Activity with the second server
  selected. Each must call only its own callback, with that server's id.

Each addition was shown to fail by temporarily miswiring production code:

| Miswiring | Result |
| --- | --- |
| Collection and environment providers swapped | Presenter test failed |
| Environments read from collections, not copied, or not a list (three runs) | Failed each time |
| Legacy environment read from another provider | Presenter test failed |
| Start swapped with Stop, and Remove with Activity | All four action cases failed |
| Each action also calls a second callback | All four action cases failed |
| Each action uses the first row instead of the selected one | All four action cases failed |

After restoring the code, the checksums of the production diff and of the new
`pypost/ui/mcp_dialog_inputs.py` matched those taken before.

## Static analysis

`make lint`, `typecheck`, `check-complexity`, `check-baseline-metrics` and `verify-ai-tasks`
passed. Lint retained 408 accepted test occurrences, typecheck retained 175 known errors, and all
115 complexity entries passed.

## Test evidence

All 22 affected test files passed in one `make test` run after the additions. The new action test
inherits the module's 30-second timeout.

The full suite ran twice in Step 4 on the same production code, before these test additions:

| Run | Files | Passed | Failed | Skipped |
| --- | --- | --- | --- | --- |
| 1, before the `tests/test_env_dialog.py` fixture | 539 | 521 | 11 | 7 |
| 2, after the fixture | 539 | 519 | 13 | 7 |

Nine failures in each run are in files known to fail before this task. The others were the exit
crash in `tests/test_env_dialog.py`, since fixed, and time limits exceeded under load. The files
that exceeded a limit passed in the other full run and when rerun outside the full suite.
