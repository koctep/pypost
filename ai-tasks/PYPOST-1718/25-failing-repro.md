# Failing Repro: PYPOST-1718

Step 3 for [PYPOST-1718](https://pypost.atlassian.net/browse/PYPOST-1718): split
`LibraryVariableResolver.resolve` into per-layer helpers without a behaviour change. The plan
comes from `20-architecture.md` § "Mandatory — Failing Repro (next Step 3)" and § Test plan.
No change was made to production code (`pypost/`), `function-complexity-caps.toml`, or
`scripts/` in this step.

## Files

- `tests/test_variable_resolver_characterization.py`: green characterization suite, CH-1..CH-15
  (38 collected items). It pins today's behaviour so Step 4 can prove equivalence (FR-8).
- `tests/test_variable_resolver_complexity.py`: the red test (3 collected items). It loads
  `scripts/check_function_complexity.py` in-process, using the same `importlib` loader as
  `tests/test_check_function_complexity.py`, and asserts the AC-1 shape.

Both files set `pytestmark = pytest.mark.timeout(30)`. They do no I/O beyond reading the module
and the registry, and they have no waits.

## Commands and Results (detached HEAD `024814c4`)

```bash
td-log run test --task PYPOST-1718 -- \
  make test PYTEST_ARGS="tests/test_variable_resolver_characterization.py"
```

Result: **38 passed**, 0 failed, 0 errors (`outcome=passed`).

```bash
td-log run test --task PYPOST-1718 -- \
  make test PYTEST_ARGS="tests/test_variable_resolver_complexity.py"
```

Result: **3 FAILED**, 0 passed, 0 ERROR, 0 collection errors. The assertion messages:

```text
E   AssertionError: functions over the PYPOST-1648 caps: LibraryVariableResolver.resolve: CC 79 (need < 15), ND 5 (need <= 3)
E   AssertionError: nested defs still inside LibraryVariableResolver.resolve: ['LibraryVariableResolver.resolve.<locals>._apply_entry', 'LibraryVariableResolver.resolve.<locals>.is_other_collection_var']
E   AssertionError: registry not updated for PYPOST-1718: LibraryVariableResolver.resolve: registry cap 79 / 5; stale closure key: LibraryVariableResolver.resolve.<locals>._apply_entry; stale closure key: LibraryVariableResolver.resolve.<locals>.is_other_collection_var
```

## Test to Requirement Map

| Test | Case | FR / AC |
| --- | --- | --- |
| `test_ch1_layer_precedence[*]` (6) | CH-1: precedence secret > override > collection preset > manifest preset > collection default > manifest default | FR-4 |
| `test_ch2_write_order_and_provenance_key_order` | CH-2: exact `variables` / `provenance` key order across all 6 layers | FR-4, NFR-1 |
| `test_ch3_dotted_keys_last_stable_short_name_follows_full_key` | CH-3: order `b, col.a, a, col.c, c` | FR-4 |
| `test_ch4_own_prefix_matrix_writes_full_key_and_short_name[*]` (10) | CH-4: name / id / `col-` / `col_` / own manifest stem prefixes, full key plus short name | FR-4, FR-5 |
| `test_ch5_other_prefix_dropped_unless_collection_variable_name` | CH-5: `other.x` dropped; kept as full key only when it is a collection variable name | FR-4, FR-5 |
| `test_ch6_other_manifest_stem_filters_layers_schemas_and_defaults` | CH-6: `other_svc` stem variants dropped from layers, schemas, defaults, required; `other_svcx` kept | FR-5 |
| `test_ch7_no_collection_filters_nothing` | CH-7: no collection means no filter; dotted key written as full key only | FR-5 |
| `test_ch8_collection_schema_authoritative_manifest_fallback` | CH-8: collection schema decides; manifest schema and default used as fallback | FR-5, FR-6 |
| `test_ch9_duck_typed_collection_without_variables_or_presets` | CH-9: `SimpleNamespace` without `variables` / `presets` / `name` (`hasattr` / `getattr`) | FR-5 |
| `test_ch10_profile_argument_vs_overlay[*]` (4), `test_ch10_no_overlay_and_non_dict_collection_preset` | CH-10: argument wins when not `None`; `""`, unknown profile, no overlay, non-dict preset | FR-4 |
| `test_ch11_type_errors_redact_secret_schemas_and_skip_none` | CH-11: exact error strings and order, `[REDACTED]` from override and secret layers, `None` skipped | FR-6, NFR-5 |
| `test_ch12_missing_required_in_schema_order` | CH-12: `missing_required` content and schema order, `""` counts as missing | FR-6 |
| `test_ch13_strict_raises_with_code_and_precedence[*]` (3), `test_ch13_strict_clean_and_non_strict_do_not_raise` | CH-13: `MISSING_REQUIRED_SECRET` before `TYPE_MISMATCH`; `message` and `details`; no raise when clean or off | FR-6 |
| `test_ch14_*` (3) | CH-14: exact DEBUG `variable_resolution_completed` counts, WARNING `..._missing_required` and `..._validation_failed` messages, order, `funcName == "resolve"`, secret value absent, logs before strict raise, clean case logs only DEBUG | FR-7, NFR-5 |
| `test_ch15_resolve_context_equals_resolve` | CH-15: `resolve_context` result equals `resolve`, same key order | AC-3 |
| `test_live_module_functions_within_epic_caps` | Every live function except `resolve_detailed_variables` has `CC < 15`, `ND <= 3` | AC-1, FR-2 |
| `test_live_module_has_no_resolve_closures` | No `LibraryVariableResolver.resolve.<locals>.*` qualname | AC-1, FR-1 |
| `test_registry_lowered_and_registers_extracted_helpers` | Registry `resolve` cap below 15 / 3, no `<locals>` keys, every measured helper registered | AC-1, FR-3 |

The log tests use `caplog.at_level(logging.DEBUG, logger="pypost.core.variable_resolver")` and
assert the WARNING records explicitly (`do-testing` C1, C5). No ERROR record is emitted, so the
expected-log allowlist is unchanged.

## Why the Red Is Right

- The red file fails on `AssertionError` from measured data, not on an import, fixture, or
  loader error: the gate script exists (PYPOST-1717) and loads.
- The three messages name exactly the defect from the audit: `resolve` measures `CC 79 / ND 5`
  (registry seed 79 / 5), and the two closures `is_other_collection_var` / `_apply_entry` are
  still nested inside `resolve` and still registered as `<locals>` keys.
- The other measured functions pass the caps today (`<locals>` 9 / 2 and 7 / 3,
  `resolve_context` and `resolve_effective_variables` 1 / 0), so the only failing value is
  `resolve`. `resolve_detailed_variables` (15 / 3) is excluded by name because it is out of scope.
- The characterization suite is green on the original code, as FR-8 requires. A red
  characterization test would pin a behaviour the code does not have.

## What Turns It Green (Step 4)

1. Extract `_CollectionScope`, `_LayerAccumulator`, and the 13 module helpers per
   `20-architecture.md` § Helpers, so `resolve` and every helper measure `CC < 15`, `ND <= 3`
   and no `resolve.<locals>` def remains (tests 1 and 2).
2. Update `function-complexity-caps.toml` per § Registry diff plan: lower `resolve` to its
   measured value, replace the two `<locals>` keys with
   `_CollectionScope.is_other_collection_var` / `_LayerAccumulator.apply`, and register every
   new helper at its measured value (test 3).
3. Keep `tests/test_variable_resolver_characterization.py` unchanged and green throughout.
