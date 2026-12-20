# PYPOST-1676 — Jira verification

Before decomposition, PYPOST-1676 was the only child of PYPOST-1670.
The sprint runner created four Stories with independent estimates and added
them to sprint 2137 in a single request. Jira returned HTTP 204. No assignees changed.

| New Story | Audit scope | Estimated points | Verified points |
| --- | --- | ---: | ---: |
| [PYPOST-1762](https://pypost.atlassian.net/browse/PYPOST-1762) | Transport matrix and CI | 8 | 8 |
| [PYPOST-1763](https://pypost.atlassian.net/browse/PYPOST-1763) | Protocol and state | 8 | 8 |
| [PYPOST-1764](https://pypost.atlassian.net/browse/PYPOST-1764) | Auth and faults | 8 | 8 |
| [PYPOST-1765](https://pypost.atlassian.net/browse/PYPOST-1765) | Load and performance | 8 | 8 |

The runner confirmed that sprint 2137 was active on board 34 and checked
the keys and `customfield_10016` estimates using this query.

```jql
project = PYPOST AND parent = PYPOST-1670 AND Sprint = 2137
```

The query returned all four new keys with matching estimates and the original
PYPOST-1676 at 2 points. The new work totals 32 points, bringing the sprint
to 34 points at verification.
