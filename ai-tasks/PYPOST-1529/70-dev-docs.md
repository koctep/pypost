# PYPOST-1529: Developer Documentation (Step 8)

## Updated Developer Documentation

1. [`doc/dev/git_library_service.md`](../../doc/dev/git_library_service.md)
   - Added **Clone Cancellation & Process-Group Termination (PYPOST-1529)** covering:
     - `CancellationToken` propagation across `LibraryPresenter._clone_worker()`, `LibraryManagerService.clone()`, `GitLibraryService.clone()`, and `GitLibraryService._run_git()`.
     - Process-group isolation (`start_new_session=True` on POSIX; `CREATE_NEW_PROCESS_GROUP` on Windows).
     - Bounded process-tree termination in `GitLibraryService._terminate_process_tree(proc, grace_s=0.5)` (`SIGTERM` -> `0.5s` grace -> `SIGKILL`).
     - Partial clone directory cleanup and `OperationCancelledError` contract.
     - Slow integration test instructions for `tests/integration/test_git_cancel_process_tree.py` (`make test PYTEST_ARGS="tests/integration/test_git_cancel_process_tree.py -m slow"`).
   - Added cancellation and process-tree structured log events (`git_process_tree_kill_escalated`, `git_command_cancelled`, `git_clone_cancelled`, `git_process_tree_terminated`) to the **Observability & Structured Logging Catalog**.
2. [`doc/dev/README.md`](../../doc/dev/README.md)
   - Updated the Table of Contents entry for `git_library_service.md` to reference clone cancellation and `PYPOST-1529`.

## Verification

- `td-log run test --task PYPOST-1529 -- make lint`
- `td-log run test --task PYPOST-1529 -- make verify-ai-tasks`
