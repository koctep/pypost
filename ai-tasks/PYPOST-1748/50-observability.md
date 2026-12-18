# PYPOST-1748 — Observability

## Logging

The constructor migration adds no operation or failure path. Existing INFO records
cover tree actions and import waits, WARNING records cover rejected names and wait
timeouts, and ERROR records cover failed edits. The event names, levels and context
fields are unchanged. Dependency objects and their callbacks are never logged.

## Metrics

The presenter still passes its tracker directly to tree actions for tab, rename
and delete events. It supplies the same tracker through `ImportRuntime.metrics` to
import actions. Calling `resolve_metrics` on that field preserves the fallback for
callers without a tracker. No new counters, labels or configuration are needed.

## Validation

The focused Make run passed `test_collection_tree_actions.py`,
`test_collections_import_ui_repro.py` and `test_collection_import_teardown_policy.py`.
These tests exercise tree actions, check wait completion and timeout logs, and verify
that cancellation records one library operation with the cancelled outcome.
