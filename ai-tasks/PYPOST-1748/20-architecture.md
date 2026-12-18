# PYPOST-1748 — Collection action dependencies

## Research

`CollectionsPresenter` constructs both action handlers. The tree test harness and
import lifecycle tests also instantiate them directly. The current 19 and 16 inputs
include callbacks with similar signatures. [Keyword-only dataclass fields][dc] let
callers name the destination of each event and retain optional defaults.

## Implementation Plan

1. Step 3 will add a timeout-bounded signature test in
   `tests/test_collection_action_dependencies.py`. Count all constructor parameters
   except `self`, including keyword-only inputs. Assert at most seven for each class.
   Run via `make test` before editing production code. Both counts should fail offline.
2. Introduce typed dependency groups, migrate presenter wiring, factories, mocks and
   direct tests, then rerun the signature test. Keep the presenter within 535 lines
   by sharing refresh callbacks and moving cohesive wiring into helpers as needed.
3. Exercise rename, delete, isolated tabs, import success and cancellation, absent
   services and Qt ownership. Use explicit pytest timeouts and bounded waits.
4. Run `make lint`, `make typecheck`, `make check-baseline-metrics` and `make test`.
   Preserve existing caps and type baseline totals. Allow no new test failures.

## Architecture

```text
CollectionsPresenter -> CollectionTreeActions -> tree model and item events
                     -> CollectionImportActions -> import worker and library selection
Both handlers -> refresh, restore selection, notify collections changed
```

- The presenter binds services and signals once. Typed parameter objects keep these
  bindings explicit without passing the entire presenter into either handler.
- Tree actions retain the view, model, request manager and metrics. Group tree operations
  (lookup, removal, refresh and export) and typed event callbacks. Preserve optional
  WebSocket and MCP events and existing rename delegate behavior.
- Import actions retain the dialog widget, request manager and explicit QObject parent.
  Group file reading, refresh and status callbacks, optional library services and
  lifecycle settings. Retain the current clock, policy and metrics defaults.
- Keep action methods and signal payloads stable. Test callers can supply doubles for
  the same groups without initializing the presenter.

## Q&A

**Why keep parent inputs separate?** The widget anchors dialogs while the presenter
owns the import handler. Swapping them could change shutdown behavior.

[dc]: https://docs.python.org/3/library/dataclasses.html
