# PYPOST-1750 — Group MCP dialog and editor dependencies

## Goals

Reduce the risk of breaking MCP server management when maintainers change its dialogs.
The server list takes 18 separate inputs and the server editor takes 16. Many are optional
or look alike, so a missing or swapped input can go unnoticed until a user saves a server
to the wrong place or finds an action missing. Users should see no difference after this change.

## User Stories

- As an MCP user, I can add or edit a server using my current collections and environments.
- As a user with a legacy MCP setting, I can create a server from it and keep the old setting.
- As a library user, I can save a server based on a library collection with its own values.
- As a maintainer, I can tell which inputs each dialog needs, which belong together and
  which are optional.

## Task Description

The server list shows the configured MCP servers with their status and actions. The editor
opens from that list to add a server, edit one or convert the legacy setting. Both work with
servers, collections, environments, the legacy setting and optional shared libraries.

The scope covers the inputs of both dialogs, in Python, and every caller and test that
opens them. Responsiveness, logging and the handling of secrets must not change.

Excluded:

- Changes to how servers start, stop or run.
- Splitting the dialog file or registering a size limit for it, which belongs to
  [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626).
- New features, visual changes and changes to stored data.

## Definition of Done

- Each dialog needs at most seven direct inputs, excluding `self`. Related inputs are grouped
  and typed, and all callers and tests use the revised setup.
- **Add and edit:** each time the editor opens, it shows the current collections and
  environments. Items created while it is open can still be picked up.
- **Ports:** the editor checks ports against the servers configured when it opens. It suggests
  a free port for a new server. It rejects a port that another server already uses, shows
  the error and stays open. An edited server can keep its own port.
- **Legacy conversion:** it is offered only when the current legacy environment has MCP
  enabled. It preselects that environment and leaves the legacy setting unchanged.
- **Saving:** a server based on a library uses the library save when that is available. All
  others use the ordinary save. A successful save refreshes the list, and a rejected one
  shows the error.
- **Defaults:** new servers start with the same host and port suggestions as before. Both
  dialogs still open when optional inputs are absent.
- **Ownership:** each dialog keeps its intended parent window.
- Existing tests keep the strength of their assertions. New or changed tests have an explicit
  `@pytest.mark.timeout` and bounded waits.
- `make lint`, `make typecheck`, `make check-baseline-metrics` and `make check-complexity`
  pass. `make test` shows no new failures. Mypy baseline totals and existing size and
  complexity limits do not increase.

## Q&A

**Why now?** The [audit plan](../PYPOST-1674/20-architecture.md) lists these dialogs in
section C, among four setups with 16 to 19 inputs.
[PYPOST-1748](../PYPOST-1748/10-requirements.md) covered the other two.

**Why change both dialogs together?** The server list opens the editor and passes most of its
inputs on. One change avoids migrating the same callers twice.

**How does this relate to TD-3 and PYPOST-1626?** TD-3
([PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648)) is done and already
simplified how the editor is built, so its complexity limits must still hold. PYPOST-1626 has
not started. It can split the file later using the revised inputs.
