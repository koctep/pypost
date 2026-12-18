# PYPOST-1675 — Observability

This task changes planning records and Jira issues only, so it adds no logs or metrics.

The children own the logging changes. PYPOST-1756 adds tracebacks that leave out the exception
message, and PYPOST-1757 and PYPOST-1758 use them. These three issues also test that secrets stay
out of the log.

To check the split again, run the two queries in the [creation record](30-development.md). If a key
is missing, open the issue and check its parent and sprint before creating anything.
