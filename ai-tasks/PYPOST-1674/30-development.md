# PYPOST-1674 — Verified child issues

The orchestrator created four Debt issues under PYPOST-1652, set their independent estimates
in `customfield_10016` and added them to active sprint 2135. The 15 outcomes from the
[delivery plan](20-architecture.md) map to these issues in sprint priority and rank order.

| Draft | Issue | Acceptance scope | SP |
| --- | --- | --- | ---: |
| B | [PYPOST-1748][b] | Two collection action constructors | 5 |
| A | [PYPOST-1749][a] | Extraction for 10% headroom in six modules | 8 |
| C | [PYPOST-1750][c] | Two MCP dialog and editor constructors | 5 |
| D | [PYPOST-1751][d] | Five mid-size module limits | 2 |

After indexing caught up, the following query returned exactly these four keys with the
estimates shown above. The children total 20 SP. Including PYPOST-1674 gives 22 SP.

```jql
project = PYPOST AND parent = PYPOST-1652 AND Sprint = 2135 AND key != PYPOST-1674
```

The sprint query placed PYPOST-1674 first, then B, A, C and D. This order lets B update
the presenter and import actions before A and D measure them. The children own the
implementation and regression checks.

[a]: https://pypost.atlassian.net/browse/PYPOST-1749
[b]: https://pypost.atlassian.net/browse/PYPOST-1748
[c]: https://pypost.atlassian.net/browse/PYPOST-1750
[d]: https://pypost.atlassian.net/browse/PYPOST-1751
