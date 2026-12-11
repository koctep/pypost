# PYPOST-1717: Observability Implementation

**Task type:** developer / CI tooling. The task adds `scripts/check_function_complexity.py`
(stdlib CLI), `function-complexity-caps.toml`, the `check-complexity` and `complexity-report`
Make targets, and a CI step. No file under `pypost/` changed, so no runtime execution path is
new or different.

## Decision

No runtime logging and no metrics are added (`N/A`). The gate runs once per `make` or CI
invocation and exits; it is not a long-lived component. Its output contract
([20-architecture.md](20-architecture.md) § Output formats, § Exit contract) is the whole
observability surface, and the Step 3 / Step 4 tests pin it. Adding `logging` would put a second,
unpinned channel next to that contract and break the deterministic output (NFR-2).

## Logging Implementation

### Added Logs

None (`N/A`): no runtime code changed. The script writes only these lines:

| Channel | When | Form |
| --- | --- | --- |
| stdout | Check, one per violation | `<path>::<qualname>: CC <measured> exceeds cap <cap>` (also `ND`), or `<path>::<qualname>: not found` |
| stdout | Check, always on exit 0 / 1 | `check-complexity: <N> entries checked, <M> violations` |
| stderr | Check, malformed input | `check-complexity: error: <message>` (exit 2, stdout empty) |
| stdout | Report | Header plus one `qualname LOC CC ND` row per function |
| stderr | Report, `MODULE` or input error | `complexity-report: error: <message>` (exit 2) |
| stderr | Either mode, argparse usage error | `usage: …` + `check_function_complexity.py: error: <message>` (exit 2, argparse) |

### Log Structure

- Structured logs: no. Fixed one-line text forms, one fact per line, greppable by prefix.
- Includes context: yes. Every error message names the registry file (basename), the registry
  key, or the `MODULE` argument as given; duplicate qualnames list every matching line number;
  parse failures give the line number and the parser message.
- Log levels: `N/A`. The exit code is the severity: `0` pass, `1` regression (caps exceeded or
  function missing), `2` the gate cannot run (registry, key, source, or usage error).

## Metrics Implementation

### Performance Metrics

`N/A`: the gate measures nine registered functions in milliseconds; no timing is recorded.

### Business Metrics

`N/A` as telemetry. The gate's own outputs are the business signal of epic PYPOST-1648 AC-1:
the summary count of violations, and `make complexity-report MODULE=<path>` for `LOC` / `CC` /
`ND` per function when a child issue lowers a cap.

### System Health Metrics

`N/A`: no runtime component.

## Monitoring Integration

- [ ] Prometheus metrics (`N/A`: one-shot CLI)
- [ ] Grafana dashboards (`N/A`)
- [ ] Alerting rules (`N/A`; CI step failure is the alert)
- [ ] Log aggregation (`N/A`; CI job log holds the output)

### What Developers and CI See

- **Local:** `make check-complexity` prints the summary line; `make check` runs it after `lint`
  and before `test`, so a regression fails fast.
- **CI:** job `test`, step "Check function complexity caps" (`make check-complexity`, after
  "Run lint"). A red step shows the violation lines and the summary, or one `error:` line; the
  step name says which gate failed.
- **Next action is in the message:** a violation gives key, metric, value, and cap, so the fix
  is either to simplify the function or (per the ratchet policy in the registry header) to
  re-measure with `make complexity-report`. An error names the file or key to correct.

## Validation Results

- [x] Output forms match § Output formats; pinned by `tests/test_check_function_complexity.py`
  (violation lines, summary count, exit 0 / 1 / 2, `error:` prefix on stderr with empty stdout,
  file or key named in the message) and `tests/test_makefile_complexity_gate.py` (Make wiring)
- [x] No absolute paths: by reading every `GateError` site, messages use `path.name`, the
  registry-relative key, or `MODULE` as given; `_failure_reason` drops `OSError.filename` and
  keeps `strerror` only
- [x] No secrets: the script reads only Python sources and the registry; it reads no
  environment variable and prints no file content beyond qualnames and numbers
- [x] Large data structures are not logged: one line per violation; values are integers
- [x] Gates (wrapped with `td-log run test --task PYPOST-1717`): `make check-complexity` exit `0`
  (`9 entries checked, 0 violations`), `make lint` exit `0`, `make verify-ai-tasks` exit `0`
- [ ] Logs are correctly formatted (`N/A`: no runtime logs)
- [ ] Metrics are collected correctly (`N/A`: no metrics)

## Notes

- **No code change in Step 6.** No diagnosability gap was found that the contract does not
  already cover.
- **Residual for Step 7:** an unexpected exception (not a `GateError`, for example
  `RecursionError` on pathologically nested source) exits `1` with a Python traceback, the same
  code as "violations". It is still distinguishable, because the summary line is missing and the
  traceback is on stderr, but the exit contract does not reserve a code for it, and the traceback
  contains absolute paths (outside NFR-2). Step 7 decides
  whether a catch-all mapping to exit `2` is worth a Debt item.
- No test asserts that `tmp_path` is absent from output; the property holds by construction
  (see above). Step 7 may add one assertion if the reviewer wants it pinned.
