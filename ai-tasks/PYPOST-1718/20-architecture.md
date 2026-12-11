# PYPOST-1718: Decompose `LibraryVariableResolver.resolve` into per-layer helpers

## Research

- Input: `ai-tasks/PYPOST-1718/10-requirements.md` (FR-1..FR-9, NFR-1..NFR-5, AC-1..AC-6),
  approved at Step 1.
- Code read at detached HEAD `024814c4`: `pypost/core/variable_resolver.py` lines 40–321
  (`LibraryVariableResolver`), module functions `resolve_effective_variables` /
  `resolve_detailed_variables` (lines 324–386, out of scope, untouched).
- Reference plan: `ai-tasks/PYPOST-1672/20-architecture.md` § DCF-1 (`_CollectionScope`,
  `_LayerAccumulator`, per-layer, validation, logging, strict helpers) and
  `ai-tasks/PYPOST-1648/decomposition-notes.md` (DCF-1 row, 5 SP, soft dependency on
  PYPOST-1717, which is merged).
- Gate rules (`doc/dev/function_complexity_gate.md`): nested-def bodies are measured on their own;
  lambda bodies count toward the enclosing `def` (the 4 sort-key lambdas add `+4` to `resolve`);
  comprehension `if` filters add `+1` each; `ND` counts `if` / `for` / `while` / `try` / `with`
  / `match` with flat `elif`. Registry procedure § Refactoring a Registered Function, steps 1–6.
- Registry at HEAD (`function-complexity-caps.toml`): `resolve` 79 / 5,
  `resolve.<locals>.is_other_collection_var` 9 / 2, `resolve.<locals>._apply_entry` 7 / 3.
- `scripts/audit_baseline_metrics.py`: `variable_resolver.py` has no `FILE_CAPS` entry, so LOC
  growth from the split is not capped (NFR-3 still asks to keep it modest).
- Log format (`pypost/main.py`): `%(asctime)s %(name)s %(levelname)s %(message)s`; no
  `funcName` / `lineno`. Keeping the 3 log calls inside `resolve` still avoids any record
  attribute change (see § Invariants).
- `tests/test_check_function_complexity.py` measures a frozen fixture copy
  (`tests/fixtures/complexity/variable_resolver_resolve.py.txt`), not the live module, so the
  refactor does not break its calibration tests.
- Patterns: Extract Function / Introduce Parameter Object (Fowler, *Refactoring*), characterization
  tests before a legacy refactor (Feathers, *Working Effectively with Legacy Code*). No external
  research is needed beyond these well-known references; the measuring tool is in-repo.

## Implementation Plan

1. **Step 3** — add the characterization suite (green on current code) and the red complexity
   assertion (§ Failing Repro). No production edit.
2. **Step 4** — re-check `git log` on `pypost/core/variable_resolver.py` and
   `function-complexity-caps.toml`; run `make complexity-report MODULE=...` (before); extract the
   helpers in § Architecture one concern at a time, running the characterization suite after each
   extraction; run the report again (after); update the registry (§ Registry diff plan); run
   `make check-complexity`, `make lint`, `make typecheck`, `make check-baseline-metrics`,
   `make test`. Record the measured helper list in the roadmap (AC-1).
3. Steps 5–8 as usual; Step 8 updates `doc/dev/function_complexity_gate.md` only if its
   `resolve` examples need the new keys (the illustrative example may stay).

**Mandatory — Failing Repro (next Step 3):** this is a behaviour-preserving refactor, but it is
not `N/A`: production code changes and AC-1 is a checkable acceptance behaviour. `td-25` requires
a red test and forbids `xfail` / `skip`, so Step 3 delivers two parts:

- **Characterization suite (green)** — `tests/test_variable_resolver_characterization.py`. It
  must PASS on the current code (FR-8, Jira AC-2): its purpose is to pin today's behaviour so
  Step 4 can prove equivalence. A red characterization test would mean it pins a behaviour the
  code does not have, which contradicts "no behaviour change". Case list in § Test Plan.
- **Red element** — `tests/test_variable_resolver_complexity.py` (separate file so the
  characterization suite stays green as FR-8 requires). It loads
  `scripts/check_function_complexity.py` the same way `tests/test_check_function_complexity.py`
  does (`importlib`, no subprocess, no external deps) and asserts the desired AC-1 state:
  1. every function measured in the live `pypost/core/variable_resolver.py`, except
     `resolve_detailed_variables` (15 / 3, out of scope, named in the test with the reason),
     has `cc < 15` and `nd <= 3`;
  2. no measured qualname starts with `LibraryVariableResolver.resolve.<locals>.`;
  3. in `function-complexity-caps.toml`, the `resolve` entry has `cc < 15` and `nd <= 3`, no
     `resolve.<locals>` key remains, and every measured function of the module other than
     `resolve_detailed_variables` / `resolve_effective_variables` / `resolve_context` has a key
     (registered helpers).

  It fails now for the intended reason (`resolve` measures 79 / 5; registry caps 79 / 5; the
  two `<locals>` keys exist) and passes after Step 4. Module-level
  `pytestmark = pytest.mark.timeout(30)`.

Sequencing: research (this step) → characterization green + gate test red (Step 3) → helpers
and registry (Step 4) until both are green and the characterization file is unchanged.

## Architecture

### Module diagram

```mermaid
flowchart TD
    R["LibraryVariableResolver.resolve (orchestrator, logs, result)"]
    R --> BS["_build_scope"]
    BS --> CV["_collection_variables"]
    BS --> OP["_own_prefixes"]
    BS --> PMS["_partition_manifest_stems"]
    PMS --> SIO["_stem_is_own"]
    BS --> CS["_CollectionScope (frozen dataclass)"]
    R --> LA["_LayerAccumulator (dataclass: scope, variables, provenance)"]
    R --> SC["_collect_schemas"]
    R --> AD["_apply_defaults"]
    R --> SP["_select_profile"]
    R --> APL["_apply_profile_layer"]
    R --> AOL["_apply_overlay_layer"]
    APL --> AM["_LayerAccumulator.apply_mapping"]
    AOL --> AM
    AM --> AP["_LayerAccumulator.apply"]
    AP --> IOC["_CollectionScope.is_other_collection_var"]
    SC --> IOC
    AD --> IOC
    SC --> CV
    AD --> CV
    R --> V["_validate"]
    R --> PC["_provenance_counts"]
    R --> RS["_raise_if_strict"]
```

All new names are private to `pypost/core/variable_resolver.py`, defined after the
`LibraryVariableResolver` class (after `resolve_context`) and before `resolve_effective_variables`
(FR-1). `__all__`, public signatures, and imports used by callers stay the same (AC-3). New
imports: `dataclasses.dataclass`, `dataclasses.field`, `typing.Mapping`, `typing.Tuple` only.

### Data carriers

```python
@dataclass(frozen=True)
class _CollectionScope:
    """Namespace filter of one resolution (lines 71-129)."""

    has_collection: bool          # bool(collection), the closure's `if not collection`
    var_names: set[str]           # collection_var_names (lines 71-74)
    prefixes: set[str]            # own prefixes incl. own manifest stems (76-91, 106-108)
    other_prefixes: set[str]      # other-collection stem variants (93, 109-112)

    def is_other_collection_var(self, key: str) -> bool: ...   # lines 114-129 verbatim


@dataclass
class _LayerAccumulator:
    """Ordered `variables` / `provenance` writes of the mapping layers (lines 64-65, 131-147)."""

    scope: _CollectionScope
    variables: Dict[str, Any] = field(default_factory=dict)
    provenance: Dict[str, VariableProvenance] = field(default_factory=dict)

    def apply(self, k: str, v: Any, prov: VariableProvenance) -> None: ...  # 131-147 verbatim
    def apply_mapping(self, mapping: Mapping[str, Any], prov: VariableProvenance) -> None: ...
```

`frozen=True` freezes only the attribute bindings; the sets are built once in `_build_scope`
and never mutated afterwards. `has_collection` is evaluated once instead of per call; the
`Collection` model and test mocks (`MagicMock`, `SimpleNamespace`) have no side-effecting
`__bool__`, so the value is the same at every call.

### Helpers

Line numbers refer to `variable_resolver.py` at `024814c4`. CC / ND are estimates under the
gate rules; Step 4 measures them.

| Helper (signature) | Responsibility | Original lines | Est. CC / ND |
| --- | --- | --- | --- |
| `resolve(self, manifest=None, overlay=None, active_profile=None, collection=None, strict_required=False) -> VariableResolutionResult` | Unchanged signature and docstring; calls helpers in original phase order; keeps the 3 log calls, the result build, and the `if strict_required:` guard | 43-63, 261-293, 295, 309 | 4 / 1 |
| `_collection_variables(collection: Optional[Collection]) -> list[CollectionVariable]` | The `collection and hasattr(collection, "variables") and collection.variables` guard; returns `collection.variables` or `[]`. Called at each of the 3 original guard sites, so the guard runs 3 times as today | 72, 159, 174 | 3 / 1 |
| `_own_prefixes(col_name: Optional[str], col_id: Optional[str]) -> set[str]` | Name / lowercase / `_` / `-` variants; id, lowercase id, `col-` / `col_` stripped | 80-91 | 5 / 2 |
| `_stem_is_own(stem: str, prefixes: set[str], col_name: Optional[str], col_id: Optional[str]) -> bool` | The `if stem in prefixes / elif col_name and ... / elif col_id and ...` chain | 98-104 | 6 / 1 |
| `_partition_manifest_stems(manifest: Optional[LibraryManifest], has_collection: bool, col_name, col_id, prefixes: set[str]) -> set[str]` | Adds own stem variants to `prefixes` (in place, as today); returns other-collection stem variants. Early return when `not (manifest and manifest.collections)` keeps ND at 2; `matches_current = has_collection and _stem_is_own(...)` keeps "only read when collection is set" | 93-112 | 6 / 2 |
| `_build_scope(manifest: Optional[LibraryManifest], collection: Optional[Collection]) -> _CollectionScope` | Var names, then `getattr` name / id only when `collection` is truthy, then prefixes, then stems; returns the scope | 71-79, 93 | 3 / 1 |
| `_CollectionScope.is_other_collection_var(self, key: str) -> bool` | Closure body verbatim; `collection` → `self.has_collection`, names → fields | 114-129 | 9 / 2 |
| `_LayerAccumulator.apply(self, k: str, v: Any, prov: VariableProvenance) -> None` | Closure body verbatim, including the short-name double write and the full-key-only branch | 131-147 | 7 / 3 |
| `_LayerAccumulator.apply_mapping(self, mapping: Mapping[str, Any], prov: VariableProvenance) -> None` | The one dotted-keys-last loop: `for k in sorted(mapping.keys(), key=lambda k: (1 if "." in k else 0)): self.apply(k, mapping[k], prov)`; replaces the 4 copies | 193-197, 203-207, 214-218, 221-225 | 3 / 1 |
| `_collect_schemas(manifest: Optional[LibraryManifest], collection: Optional[Collection], scope: _CollectionScope) -> Dict[str, CollectionVariable]` | Manifest schemas minus other-collection names, then collection schemas (authoritative) | 66, 152-161 | 6 / 3 |
| `_apply_defaults(acc: _LayerAccumulator, manifest: Optional[LibraryManifest], collection: Optional[Collection]) -> None` | Layer 1: manifest defaults (filtered), then collection defaults; direct writes, not `apply` | 163-178 | 8 / 3 |
| `_select_profile(active_profile: Optional[str], overlay: Optional[LocalLibraryOverlay]) -> Optional[str]` | Nested conditional expression verbatim (`is not None` test kept) | 183-187 | 3 / 0 |
| `_apply_profile_layer(acc: _LayerAccumulator, manifest: Optional[LibraryManifest], collection: Optional[Collection], profile_name: Optional[str]) -> None` | Layer 2: `if not profile_name: return`, then manifest preset, then collection preset (`hasattr(collection, "presets")` kept, `isinstance(..., dict)` kept) | 189-207 | 11 / 3 |
| `_apply_overlay_layer(acc: _LayerAccumulator, overlay: Optional[LocalLibraryOverlay]) -> None` | Layer 3: overrides, then secrets, each behind its original truthiness guard | 212-225 | 4 / 2 |
| `_validate(schemas: Dict[str, CollectionVariable], variables: Dict[str, Any]) -> Tuple[list[str], list[str]]` | Type errors with `[REDACTED]` for `schema.secret`, required check; returns `(errors, missing_required)` | 230-246 | 9 / 3 |
| `_provenance_counts(provenance: Dict[str, VariableProvenance]) -> Tuple[int, int, int, int]` | The 4 `sum(... if p == ...)` counts (default, profile, override, secret) | 248-259 | 5 / 0 |
| `_raise_if_strict(missing_required: list[str], errors: list[str]) -> None` | `MISSING_REQUIRED_SECRET` first, then `TYPE_MISMATCH`, same code / message / details | 296-307 | 3 / 1 |

### Data flow inside `resolve`

```python
scope = _build_scope(manifest, collection)
acc = _LayerAccumulator(scope)
schemas = _collect_schemas(manifest, collection, scope)
_apply_defaults(acc, manifest, collection)
profile_name = _select_profile(active_profile, overlay)
_apply_profile_layer(acc, manifest, collection, profile_name)
_apply_overlay_layer(acc, overlay)
errors, missing_required = _validate(schemas, acc.variables)
default_count, profile_count, override_count, secret_count = _provenance_counts(acc.provenance)
logger.debug(...)            # verbatim, lines 261-272
if missing_required:
    logger.warning(...)      # verbatim, lines 275-279
if errors:
    logger.warning(...)      # verbatim, lines 282-286
result = VariableResolutionResult(variables=acc.variables, provenance=acc.provenance, ...)
if strict_required:
    _raise_if_strict(missing_required, errors)
return result
```

Local names `variables` / `provenance` may be bound to `acc.variables` / `acc.provenance` so the
log arguments and the result build stay textually identical.

### Where the nested defs and lambdas go

- `is_other_collection_var` closure → `_CollectionScope.is_other_collection_var` (method).
- `_apply_entry` closure → `_LayerAccumulator.apply` (method).
- The 4 sort-key lambdas → one lambda in `_LayerAccumulator.apply_mapping`, same expression
  `key=lambda k: (1 if "." in k else 0)`; its `+1` now counts toward `apply_mapping`, not
  `resolve` (lambda rule). `sorted` stays stable, so order is identical.

### Invariants preserved

| Invariant | How it is kept |
| --- | --- |
| Write order (FR-4, NFR-1) | `resolve` calls the phases in the original order: schemas, manifest defaults, collection defaults, manifest preset, collection preset, overrides, secrets. One accumulator holds the two dicts, so insertion order is the write order |
| Dotted keys last | Single `apply_mapping` with the same stable `sorted` key, used for all 4 mapping layers; Layer 1 keeps its direct writes |
| Filter rule (FR-5) | `is_other_collection_var` and `_apply_entry` bodies moved verbatim; schemas and manifest defaults still call the filter; no filter without a collection (`has_collection` false) |
| Short-name double write | `apply` keeps `variables[var_name] = v` / `provenance[var_name] = prov` after the full key; other-prefix collection var names write only the full key |
| `hasattr` duck typing | `_collection_variables` keeps the `hasattr(collection, "variables")` guard (3 call sites); `_apply_profile_layer` keeps `hasattr(collection, "presets")`; `getattr(..., "name"/"id", "")` kept; no `isinstance(collection, Collection)` |
| `col_name` / `col_id` read only with a collection | `_build_scope` reads them inside `if collection:`; `_stem_is_own` runs only when `has_collection` is true |
| Redaction (FR-6, NFR-5) | `_validate` body verbatim: `"[REDACTED]" if schema.secret else repr(val)`; secrets never reach log arguments other than via `errors` (already redacted) |
| `missing_required` order | `_validate` iterates `schemas.items()` in the same insertion order |
| Strict precedence (FR-6) | `_raise_if_strict` checks `missing_required` before `errors`; called after the result build, as today |
| 3 log call sites (FR-7) | **Stay in `resolve` verbatim**: same logger, level, event name, format string, argument order; after validation, before the result build and the strict raise. Not moved, so `LogRecord.funcName` stays `resolve` too |
| Public contract (AC-3) | `resolve` / `resolve_context` signatures, docstrings, return and raise types unchanged; no new signals, events, or IPC |

### Registry diff plan (`function-complexity-caps.toml`)

Only this child's keys change (the file is shared with PYPOST-1719..1724). Values below are the
estimates; Step 4 writes the **measured** values from `make complexity-report`.

- Lower `...::LibraryVariableResolver.resolve` from `79 / 5` to the measured value (est. 4 / 1),
  comment: `# PYPOST-1718: lowered 79 / 5 -> <cc> / <nd> after per-layer helper split.`
- Remove `...::LibraryVariableResolver.resolve.<locals>.is_other_collection_var` and add
  `..._CollectionScope.is_other_collection_var` (est. 9 / 2), comment: renamed from the closure.
- Remove `...::LibraryVariableResolver.resolve.<locals>._apply_entry` and add
  `..._LayerAccumulator.apply` (est. 7 / 3), comment: renamed from the closure.
- Add one entry per new helper at its measured value (all `cc <= 14`, `nd <= 3`):
  `_LayerAccumulator.apply_mapping`, `_collection_variables`, `_own_prefixes`, `_stem_is_own`,
  `_partition_manifest_stems`, `_build_scope`, `_collect_schemas`, `_apply_defaults`,
  `_select_profile`, `_apply_profile_layer`, `_apply_overlay_layer`, `_validate`,
  `_provenance_counts`, `_raise_if_strict`; comment `# PYPOST-1718: extracted from resolve;
  measured <cc> / <nd> at <commit>.`
- Not touched: `resolve_context`, `resolve_effective_variables`, `resolve_detailed_variables`
  (not registered today, not extracted).

### Test plan

Step 3 file `tests/test_variable_resolver_characterization.py`: real `LibraryManifest`,
`Collection`, `LocalLibraryOverlay`, `CollectionVariable` models; `SimpleNamespace` only for
duck-typed cases. Module-level `pytestmark = pytest.mark.timeout(30)`; no waits, no I/O. Log
cases use `caplog.at_level(logging.DEBUG, logger="pypost.core.variable_resolver")` and assert
WARNING records explicitly (`do-testing` C1); no ERROR is emitted.

| ID | Case | Asserts | FR |
| --- | --- | --- | --- |
| CH-1 | One key set in all 6 layers, then removed layer by layer | value and provenance: secret > override > collection preset > manifest preset > collection default > manifest default | FR-4 |
| CH-2 | Mixed undotted / dotted own-prefix keys in every layer | exact `list(result.variables)` and `list(result.provenance)` (insertion order) | FR-4, NFR-1 |
| CH-3 | Preset `{"col.a": 1, "b": 2, "col.c": 3}` | order `b, col.a, a, col.c, c` (dotted last, stable, short-name follows full key) | FR-4 |
| CH-4 | Parametrized own-prefix matrix: name `My Coll` → `My Coll.x`, `my coll.x`, `my_coll.x`, `my-coll.x`; id `col-abc` / `col_abc` → `col-abc.x`, `abc.x`; own manifest stem `my_coll` (and `my-coll`) | full key and short name `x` written with the layer provenance | FR-4, FR-5 |
| CH-5 | Other prefix `other.x` | dropped; same key kept (full key only, no short name) when `other.x` is a collection variable name | FR-4, FR-5 |
| CH-6 | Other manifest stem `other_svc` | undotted `other_svc`, `other_svc_token`, `other-svc-token` dropped from layers, manifest schemas and defaults (a required one is not in `missing_required`); `other_svcx` kept | FR-5 |
| CH-7 | No collection | nothing filtered; dotted `any.x` written as full key only; manifest stems ignored | FR-5 |
| CH-8 | Same name in manifest (`string`) and collection (`integer`) schema; collection with empty `variables` | collection schema decides validation; manifest schema / default used as fallback | FR-5, FR-6 |
| CH-9 | `SimpleNamespace` collection without `variables` / `presets` (and one without `name`) | no `AttributeError`; prefixes from `name` / `id` still applied | FR-5 |
| CH-10 | Profile selection: argument vs `overlay.active_profile`; argument `""`; no overlay; unknown profile; non-dict preset on a duck-typed collection | argument wins when not `None`; `""` applies no profile; others apply nothing | FR-4 |
| CH-11 | Wrong types: plain var, secret-schema var set by override and by secret, `None` value | exact error strings, `[REDACTED]` for secret schemas from any layer, `None` skipped, error order | FR-6, NFR-5 |
| CH-12 | Required vars missing, empty string, present | `missing_required` content and schema order | FR-6 |
| CH-13 | `strict_required`: missing only, errors only, both, neither; `strict_required=False` with both | codes `MISSING_REQUIRED_SECRET` / `TYPE_MISMATCH`, priority, `message`, `details`; no raise when off | FR-6 |
| CH-14 | Logs on a case with defaults, profile, override, secret, missing and errors; a clean case | exact messages of `variable_resolution_completed` (counts), `variable_resolution_missing_required`, `variable_resolution_validation_failed`, their order and levels; warnings absent when empty; secret value absent from all messages; logs emitted before a strict raise | FR-7, NFR-5 |
| CH-15 | `resolve_context` with the same inputs | equal result to `resolve` | AC-3 |

Red element (Step 3, separate file `tests/test_variable_resolver_complexity.py`): § Failing Repro
above. Existing suites run unchanged in Step 4: the 9 covering files of requirements § Existing
Test Coverage and the caller `LibraryRuntimeResolver._resolve` (via the MCP suites).

### Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Insertion order drifts when the 4 loops share one helper | CH-2 / CH-3 pin exact key lists; `apply_mapping` keeps the same key function and stable `sorted` |
| A layer helper called in the wrong order | `resolve` keeps phase order; CH-1 pins precedence per layer |
| `has_collection` evaluated once instead of per call | Equal for all real and mock collections (no side-effecting `__bool__`); CH-7 / CH-9 cover both paths |
| `_partition_manifest_stems` mutates `prefixes` in place | Kept as today and documented in its docstring; scope frozen after `_build_scope` |
| ND creeps to 4 in stems / profile helpers | Early returns and `_stem_is_own`; red gate test and `make check-complexity` catch it |
| Registry edits collide with sibling children | Touch only the 3 PYPOST-1718 keys plus new helper keys; re-check `git log` before Step 4 |
| mypy baseline grows (new annotations) | Full annotations on every helper; `make typecheck` in Step 4 |

### Alternatives considered

- **Keep closures, extract only phases** — closures stay as `resolve.<locals>` keys and keep
  capturing mutable state; harder to test. Rejected.
- **One `_Resolution` class with all phases as methods** — workable, but mixes scope, writes,
  validation, and logging state; the two small dataclasses plus pure functions keep each
  concern separate as FR-1 asks. Rejected.
- **Data-driven layer list (`for mapping, prov in layers`)** — fewer lines, but Layer 1 uses
  direct writes and the profile layer has distinct guards; a generic loop risks precedence and
  order drift. Rejected.
- **`isinstance(collection, Collection)` instead of `hasattr`** — breaks duck-typed mocks
  (FR-5). Rejected.
- **Move the 3 log calls into `_log_resolution`** — allowed by FR-7 and saves `CC 2` in
  `resolve`, but `resolve` is already well under 15; keeping them in place gives zero log
  drift. Rejected.

## Q&A

- **Q:** Does `td-25` accept a green-only Step 3 for a refactor? **A:** No. Only "no runtime
  behavioural change" docs/process tasks may be `N/A`, and `xfail` / `skip` are forbidden. The
  characterization suite stays green (FR-8); the red part is the complexity assertion, which
  encodes AC-1 and fails on `024814c4`.
- **Q:** Why a separate file for the red element? **A:** FR-8 says the characterization suite
  passes on the original code; putting a red test in it would break that statement.
- **Q:** Is `resolve_detailed_variables` changed? **A:** No (out of scope); the red test excludes
  it by name because it measures `CC 15`.
- **Q:** Do the gate calibration tests break? **A:** No; they measure a frozen fixture copy.
