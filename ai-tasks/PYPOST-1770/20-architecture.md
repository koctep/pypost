# PYPOST-1770 — Domain test consolidation

## Research

All 18 original tests passed before migration. The existing parser suite uses
pytest with a 30-second timeout. The five CI documentation files duplicate
paths, imports and document reads. The workflow helper test imports three
of them by module name.

## Architecture

- `test_pypost_1261_failing_repro.py → test_template_expression_parser.py`.
  Move eight methods from three legacy classes into pytest. Exercise argument
  parsing through its resolver and service consumers. Parameterize malformed
  expressions, preserving both standalone inputs, error codes, attribution,
  hover output, metric calls and parsing flags. Keep the 30-second bound.
- `test_agent_e2e_ci*failure*doc.py → test_agent_e2e_ci_failure_artifacts.py`.
  Keep ten checks for upload jobs, retention, UI proof and recapture. Share
  paths and immutable document reads. Preserve the 10-second bound and
  `workflow_job_block` import. Update the import registry in
  `test_ci_workflow_yaml_helper.py`.
- Redirect references in `doc/dev/testing.md` and
  `doc/dev/agent_e2e_failure_artifacts.md`. Preserve historical task records.

## Implementation plan

Step 3 is N/A — no application behavior changes. Use the passing checks as
the regression baseline. Map every original scenario to a destination, run
the destination and workflow helper tests, then verify the quality gates.
Six removals and one new suite reduce standalone files by five.

## Q&A

**Why use the parser suite?** It already covers malformed expressions and
can test parser alignment across consumers without additional legacy classes.
