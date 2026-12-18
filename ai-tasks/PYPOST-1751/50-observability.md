# PYPOST-1751 — Observability

Everything below was read in the code. Nothing was run in this step.

## Logging and metrics

None was added. The change is five entries in the limit registry of a developer tool, five
generated snapshot rows and one test. No application code changed, so there is no new runtime
operation or failure to log or measure.

## A module over its limit

`make check-baseline-metrics` runs `scripts/audit_baseline_metrics.py --check`. For each violation
the script prints one line to stderr and then exits with status 1, which fails the target:

```text
<path>: <lines> lines exceeds cap <limit>
```

For example, `pypost/ui/widgets/request_editor.py: 809 lines exceeds cap 808`. A module exactly at
its limit passes. With no violations, `--check` prints nothing and exits with status 0.

`make check` does not include this target, but it runs the test suite, where
`test_audit_module_inventory_within_caps` fails with the same lines in its message.

## An outdated snapshot

When the line count or limit of a listed module no longer matches
`ai-tasks/PYPOST-376/baseline-metrics.md`, `test_markdown_snapshot_matches_current_metrics` in
`tests/test_solid_audit_baseline.py` fails. `make baseline-metrics` rewrites the snapshot.

- `make check-baseline-metrics` does not read the snapshot, so it does not notice an outdated one.
- `make baseline-metrics` runs without `--check`, so it does not report a module over its limit.
