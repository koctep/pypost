# PYPOST-1674 — Verifying the decomposition

## Runtime observability

The task changes only Jira records and planning documents. Application logging, metrics,
alerts and dashboards remain unchanged. The children own any runtime instrumentation.

## Verification evidence

The [creation record](30-development.md) lists the JQL query, issue keys and estimates.
After Jira indexed the changes, all four children matched parent PYPOST-1652 and sprint
2135. Their estimates totalled 20 SP. The query excludes the 2 SP planning issue.

To investigate a mismatch, compare the individual keys and estimates with that record.
Check the parent and sprint on any missing issue before retrying the query. A delayed
search result alone is insufficient evidence to create another issue.
