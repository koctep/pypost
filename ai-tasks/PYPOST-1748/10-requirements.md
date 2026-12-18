# PYPOST-1748 — Group collection action dependencies

## Goals

Reduce the risk of misdirected collection actions as maintainers add support for new item
types. Users should see the same results when managing or importing collections.

## User Stories

- As a collection owner, I can open, rename or delete a saved item and see the right
  collection and tabs update.
- As an importer, I can complete or cancel an import without losing my place in the tree.
- As a maintainer, I can identify which inputs each action needs and which are optional.

## Task Description

A collection contains named folders, requests, WebSocket connections and MCP clients.
The selected item's identity and type determine which actions and notifications apply.
An import takes a source file and can include library choices when available.

The scope covers tree and import actions and all their callers in Python. Preserve
existing defaults, window ownership, responsiveness and data handling. File size
reductions, new caps and changes to the MCP server dialogs belong to separate issues.

## Definition of Done

- Each action group needs at most seven direct inputs. All existing callers use the
  revised setup.
- Opening, renaming and deleting items produce the same type-specific events as before.
- Successful imports refresh the tree, restore its state and notify listeners.
  Cancellation preserves the existing cancellation behavior without reporting success.
- Imports still work without optional services. Dialogs retain their intended owner.
- Existing quality and file size limits hold. Regression checks introduce no new failures.

## Q&A

**Why now?** The [audit plan](../PYPOST-1674/20-architecture.md) identified 19 inputs
for tree actions and 16 for imports. Simplifying both together lets maintainers update
the shared caller before other tasks measure file sizes.
