# PYPOST-1769 — Smoke workload measurement

Both runs used the same four modules in the same order with separate temporary
workspaces. Keep the host, dependency versions and cache conditions equivalent.
Set `run=base` before the change and `run=after` afterward.

```bash
modules="tests/test_makefile_target_filtering.py tests/test_makefile_target_install_test.py"
modules="$modules tests/test_makefile_stamp_test_idempotency.py"
modules="$modules tests/test_makefile_stamp_otel_idempotency.py"
time make test-agent-e2e \
  PYTEST_ARGS="--basetemp=/tmp/s2138/$run-smoke -q -m \"not slow\" $modules"
```

| Run | Passed | User (s) | System (s) | Total CPU (s) |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 16 | 13.966 | 4.212 | 18.178 |
| Revised | 16 | 6.314 | 1.590 | 7.904 |

The measured reduction was `(18.178 - 7.904) / 18.178 = 56.5%`, exceeding
the 40% target for this workload. The comparison uses one run per revision.
