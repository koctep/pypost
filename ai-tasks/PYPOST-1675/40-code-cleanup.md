# PYPOST-1675 — Cleanup of the planning records

- The plan, the [creation record](30-development.md) and Jira name the same four scopes. The
  creation record and Jira show the same estimates.
- All lines are at most 100 characters. Long links are references at the end of each file.
- `make lint` and `make verify-ai-tasks` pass. The Markdown check in `make lint` covers the user
  documentation, so the task records were also checked in the step reviews.
- This task changes no Python code or tests. Type checks, test runs and test timeouts do not apply.
