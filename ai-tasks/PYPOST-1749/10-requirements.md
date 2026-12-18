# PYPOST-1749 — Restore room for changes in six modules

## Goals

Give maintainers space for routine fixes without relaxing size limits. Users must
retain the same collection, background work, template, tool and connection behavior.

## User Stories

- As a collection owner, I can select, rename or delete items and see the same tree
  state, notifications and updates after refreshing.
- As a user, I can cancel background work and rely on completion or error reporting.
- As a request author, I can reuse templates and get consistent results and errors.
- As a tool operator, I can trace an operation without exposing sensitive data.
- As a WebSocket user, I can find, rename or delete a saved connection by its identity.

## Task Description

The scope covers six Python modules. A collection holds named items, including saved
connections. A worker runs a cancellable operation with an execution identity.
Templates turn values into request content. MCP tools validate inputs and mask
sensitive output. Keep all existing public entry points, signatures, state and
side effects. No feature or configuration changes are required.

## Definition of Done

Each file uses at most 90% of its existing cap, rounded down to whole physical lines.

| Module | Cap | Maximum | Regression checks |
| --- | ---: | ---: | --- |
| `collection_item_dispatch.py` | 83 | 74 | Rename and delete routing |
| `core/qt/worker.py` | 180 | 162 | Cancellation, signals and execution identity |
| `collections_presenter.py` | 535 | 481 | Selection, refresh and action wiring |
| `template_service.py` | 265 | 238 | Parsing, strict conversion and cache behavior |
| `mcp_server_impl.py` | 407 | 366 | Validation, masking and execution identity |
| `websocket_registry.py` | 131 | 117 | Lookup, rename, delete and indexing |

Preserve all caps and typing error allowances. Require regression evidence for each
row, passing style, type and size checks, bounded tests and no new suite failures.

## Q&A

**Why measure each file?** The [audit plan](../PYPOST-1674/20-architecture.md)
requires room for changes in every affected area. An aggregate reduction could leave
an individual file at its limit.
