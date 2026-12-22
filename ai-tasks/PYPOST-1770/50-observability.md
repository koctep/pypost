# PYPOST-1770 — Failure diagnostics

- For `test_resolver_argument_error`, use the [case map](30-development.md)
  to distinguish nested syntax (M1, M2, M4), standalone syntax (P1, P2)
  and valid multi-argument syntax (arity). Compare the reported validation
  code and attributed function. The hover test checks the metric call directly.
- For `test_failure_upload`, the `agent-e2e` and `matrix` IDs identify the
  workflow jobs `agent-e2e` and `test`. The retention check reports the job
  with the missing path or policy.
- If a fixture fails during setup, inspect the reported document, notes or
  workflow path before debugging individual contract assertions.

Pytest supplies these diagnostics. Application logging and metrics are unchanged.
