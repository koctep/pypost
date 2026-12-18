# PYPOST-1675 — Technical debt analysis

## Shortcuts Taken

None. Every handler and dialog call from the [requirements](10-requirements.md) has one owning
issue.

## Code Quality Issues

- Until PYPOST-1756 is done, `pypost/` has 205 `except Exception` handlers, one above the epic's
  limit of 204, and no test enforces the limit. PYPOST-1756 brings the count to 202 and adds the
  test.
- The line numbers in the children refer to commit `be6797f4`. They will move as the children are
  delivered, so each issue also names the function.
- The plan and PYPOST-1758 list three types that `_library_collection_description` catches. The code
  also catches `OSError`, which must stay when the two domain errors are added.

## Missing Tests

This task changes no code, so it has no tests and no missing timeout markers. The children define
their own tests.

## Performance Concerns

None. The planning records do not affect the application.

## Risks

- PYPOST-1758 is at the limit of 8 points. If it grows, split it as the
  [delivery plan](20-architecture.md) describes.
- PYPOST-1654, PYPOST-1623, PYPOST-1626 and PYPOST-1735 touch some of the same files. The plan
  describes the order, and a comment on PYPOST-1654 records what that issue must take into account.
- PYPOST-1758 also makes a small change in `mcp_servers_dialog.py`, which PYPOST-1623 and
  PYPOST-1626 will change too. The plan does not mention this overlap. PYPOST-1758 should go first,
  because it is in the active sprint.

## Follow-up Tasks

All work is tracked, and no new issue is needed.

- [PYPOST-1756][a] — persistence transaction.
- [PYPOST-1757][b] — supervisor, WebSocket transport.
- [PYPOST-1758][c] — registry, library presenter, library file readers.
- [PYPOST-1759][d] — library dialogs.

[a]: https://pypost.atlassian.net/browse/PYPOST-1756
[b]: https://pypost.atlassian.net/browse/PYPOST-1757
[c]: https://pypost.atlassian.net/browse/PYPOST-1758
[d]: https://pypost.atlassian.net/browse/PYPOST-1759
