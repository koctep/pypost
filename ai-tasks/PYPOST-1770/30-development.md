# PYPOST-1770 — Regression migration map

## Template expressions

Three legacy classes in `tests/test_pypost_1261_failing_repro.py` moved to
pytest functions in `tests/test_template_expression_parser.py`. Each
`test_resolver_argument_error` case checks invalidity, code and function.

| Original method after `test_` | Case | Expected attribution |
| --- | --- | --- |
| `malformed_nested_unclosed_parenthesis_reports_invalid_argument` | M1 | invalid_argument, md5 |
| `malformed_nested_extra_closing_parenthesis_attributes_inner_call` | M2 | invalid_argument, urlencode |
| `malformed_deeply_nested_unclosed_parenthesis_reports_invalid_argument` | M4 | invalid_argument, base64 |
| `standalone_extra_closing_parenthesis_reports_invalid_argument` | P1, P2 | invalid_argument, urlencode and md5 respectively |
| `legitimate_multi_argument_reports_invalid_arity` | arity | invalid_arity, urlencode |

Three methods retain their names as functions. Service validation checks
invalidity, code and function. Hover rendering checks unchanged output and
all failure metric arguments. Direct import and invocation require the parser
interface, and the test checks both flags for malformed and multi-argument input.

## CI artifact contracts

Each source below expands to `tests/test_agent_e2e_ci_<suffix>_doc.py`.
All ten checks now live in `tests/test_agent_e2e_ci_failure_artifacts.py`.
Only the two workflow upload tests changed names.

| Original suffix | Documentation check | Companion check |
| --- | --- | --- |
| failure_upload | 874, enable and name | `test_failure_upload[agent-e2e]` |
| matrix_failure_upload | 909, enable, matrix and prefix | `test_failure_upload[matrix]` |
| failure_retention | 910, retention and 14 | 14 days after each upload path |
| failure_artifacts_ui_proof | 911, defer, name, checklist and notes | Notes exist with status and checklist |
| failure_artifacts_ui_proof_recapture | 933 in notes with re-scan and status | 933 in failure guide |

Both upload variants retain job-specific action, path, failure gate and name
checks. Shared fixtures read the same documents, proof notes and workflow.

## Verification

Six removed modules and one added module reduce the file count by five.
The 18 original passes map to 19 migrated cases because P1 and P2 now collect
separately. Running both destination suites and `tests/test_ci_workflow_yaml_helper.py`
via `make test-agent-e2e` passed all 25 cases including three existing parser
checks and three workflow helper checks. Parser and CI bounds remain 30 and
10 seconds respectively.
