# PYPOST-1675 — Created child issues

The orchestrator created four Debt issues under PYPOST-1655 from the texts in the
[delivery plan](20-architecture.md), each with an independent estimate, and added them to active
sprint 2136.

| Plan | Issue | Scope | Broad catches after | SP |
| --- | --- | --- | ---: | ---: |
| A | [PYPOST-1756][a] | Safe traceback helper, persistence transaction (13 handlers) | 202 | 5 |
| B | [PYPOST-1757][b] | Process supervisor, WebSocket transport (20 + 3) | 192 | 5 |
| C | [PYPOST-1758][c] | Server registry, library presenter, file readers (12 + 17) | 187 | 8 |
| D | [PYPOST-1759][d] | 24 message boxes in the library dialogs | 187 | 3 |

The children total 21 SP, or 23 SP with PYPOST-1675. No estimate is above 8, so none was split.

## Order

PYPOST-1756 comes first, because PYPOST-1757 and PYPOST-1758 use its helper and its counting test.
Jira has a "blocks" link from PYPOST-1756 to each of them. PYPOST-1759 is independent. If
PYPOST-1758 grows during the work, the plan describes how to split it.

## Differences from the plan

- The text of PYPOST-1756 names the two issues it blocks by topic, not by key, because they did not
  exist yet. PYPOST-1757 and PYPOST-1758 name PYPOST-1756 as their blocker.
- In Jira, each title starts with `[PYPOST-1655]`, and the shared criteria have their own heading.

## Verification in Jira

Both queries ran after the issues were added to the sprint:

```jql
parent = PYPOST-1655 AND sprint = 2136 AND key != PYPOST-1675
parent = PYPOST-1655 AND (sprint is EMPTY OR sprint != 2136)
```

The first returned exactly the four keys above, with the estimates shown. The second returned no
issues. The independent review of this step read all four issues in Jira. Type, parent, labels,
sprint and descriptions match the plan, apart from the differences above. The estimates match the
table and are within the plan's limit of 8 points. The priority of all four is Medium.

A comment on PYPOST-1654 records the three coordination points from the plan.

[a]: https://pypost.atlassian.net/browse/PYPOST-1756
[b]: https://pypost.atlassian.net/browse/PYPOST-1757
[c]: https://pypost.atlassian.net/browse/PYPOST-1758
[d]: https://pypost.atlassian.net/browse/PYPOST-1759
