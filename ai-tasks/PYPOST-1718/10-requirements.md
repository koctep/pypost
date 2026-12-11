# PYPOST-1718: Decompose `LibraryVariableResolver.resolve` into per-layer helpers

## Goals

Epic [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648) (audit PYPOST-1616 finding
`F-P1-003`, P1 — High) requires every product function to stay below `CC 15` and at `ND <= 3`.
`LibraryVariableResolver.resolve` (`pypost/core/variable_resolver.py`, 267 LOC, `CC 79`,
`ND 5`) is the worst hotspot (row 1). It decides which variable value, secret, and provenance a
shared-library request runs with. Its size makes every change to variable resolution risky and
hard to review.

Business value: maintainers can change or review one resolution layer without reading the whole
pipeline, while users and callers see exactly the same resolved variables, diagnostics, and
logs. This is a behaviour-preserving refactor only.

**Implementation language**: Python.

## User Stories

- As a **maintainer**, I want each resolution concern (collection scope, defaults, profile,
  overlay, validation, logging, strict mode) in its own small unit, so that I can change one
  layer safely.
- As a **reviewer**, I want `make check-complexity` to prove the limits, so that I do not have
  to count branches by hand.
- As a **user running shared-library requests or MCP tools**, I want the same variables,
  secrets, errors, and log lines as before, so that the refactor is invisible to me.

## Definition of Done

AC-n map 1:1 to the Jira acceptance criteria.

- **AC-1 — Complexity limits proven.** `resolve` and every helper extracted from it (closures
  included) measure `CC < 15` and `ND <= 3` with `make check-complexity`. In
  `function-complexity-caps.toml` the `resolve` cap is lowered to its new measured value, every
  extracted helper is registered, and the two nested-def keys (`is_other_collection_var`,
  `_apply_entry`) are removed or renamed. The helper list from
  `make complexity-report MODULE=pypost/core/variable_resolver.py` is recorded in the roadmap.
  PYPOST-1717 is merged, so the "unverifiable — no make target" fallback (FR-9) does not apply.
- **AC-2 — Behaviour pinned before and after.** A new characterization suite covers: layer
  precedence default < profile < override < secret with provenance; manifest fallback vs
  collection-authoritative schema; own-prefix vs other-collection dotted keys; profile from the
  argument vs the overlay; validation errors with secret redaction and `missing_required`;
  `strict_required` codes; log event names; result key order. It is added before the refactor,
  passes on the original code, and passes unchanged after it. The 9 covering files named in
  Jira and the caller `LibraryRuntimeResolver._resolve` pass unchanged.
- **AC-3 — No visible change.** Public signatures, signals, log event names, and IPC messages of
  `LibraryVariableResolver` / `variable_resolver` are unchanged.
- **AC-4 — Quality gates.** `make lint`, `make typecheck`, and `make check-baseline-metrics`
  exit 0; `make test` has no new failures; mypy-baseline totals and `FILE_CAPS` values do not
  increase.
- **AC-5 — Test hygiene.** New or changed tests use `@pytest.mark.timeout` and bounded waits
  (`do-testing`).
- **AC-6 — Ordering recorded.** The roadmap records that PYPOST-1717 (DCF-7, soft dependency)
  was met before this child closed.

## Task Description

### Problem

`resolve` runs six sequential phases in one body: collection prefix derivation, manifest stem
partition (own vs other collections), two closures (`is_other_collection_var` `CC 9` / `ND 2`,
`_apply_entry` `CC 7` / `ND 3`), schema collection, three value layers (defaults, profile,
overlay overrides and secrets), and validation / logging / strict raise. The dotted-keys-last
loop appears 4 times (each with a sort-key lambda that adds to the parent's `CC`), and the
`hasattr(collection, "variables")` guard appears 3 times.

### Scope

- `pypost/core/variable_resolver.py`: split `LibraryVariableResolver.resolve` into private
  helpers, one per resolution concern (see Step 2; reference plan in
  `ai-tasks/PYPOST-1672/20-architecture.md` § DCF-1).
- `tests/test_variable_resolver_characterization.py` (new).
- `function-complexity-caps.toml`: parent cap lowered, helpers registered, nested-def keys
  removed or renamed, each change with a ticket / measured value / reason comment
  (`doc/dev/function_complexity_gate.md` § Registry).

### Out of Scope

- Any behaviour change, bug fix, or new feature. A bug found during the refactor becomes a
  separate Jira issue.
- Changes to public `resolve` / `resolve_context` and module-level `resolve_*` signatures.
- `resolve_detailed_variables` (measured `CC 15` / `ND 3`; not a PYPOST-1648 target).
- Other DCF children (PYPOST-1719..PYPOST-1724) and their registry entries.
- New log events or metrics (Step 6 records only gaps it finds).

### Functional Requirements

- **FR-1 — Per-concern helpers.** Each resolution concern listed in § Problem lives in its own
  private helper in the same module, placed after `resolve`. `resolve` keeps its name,
  signature, docstring, and return / raise contract, and only orchestrates the helpers.
- **FR-2 — Limits.** `resolve` and every new helper measure `CC < 15` and `ND <= 3` with
  `make check-complexity`. Branches moved into lambdas still count toward the enclosing
  function (gate lambda rule), so they do not lower `CC`.
- **FR-3 — Registry update.** Per `doc/dev/function_complexity_gate.md`: lower the `resolve`
  cap to its measured value; register each helper at its measured value (`cc <= 14`,
  `nd <= 3`); remove or rename the `is_other_collection_var` and `_apply_entry` keys in the same
  change. Caps are never raised.
- **FR-4 — Resolution order.** Writes to `variables` and `provenance` happen in the same
  sequence: manifest defaults, collection defaults, manifest preset, collection preset, overlay
  overrides, overlay secrets; in each of the 4 mapping layers undotted keys are written before
  dotted keys (stable sort). A dotted key with an own-collection prefix also writes its short
  name; a dotted key with another prefix that is a collection variable name writes only the
  full key.
- **FR-5 — Collection scope.** Own-collection prefixes (name, lowercase, `_` / `-` variants, id
  with `col-` / `col_` stripped, own manifest stems) are kept. When a collection is set, these
  are dropped: dotted keys whose prefix is not an own prefix, unless the full key is a collection
  variable name; and undotted keys equal to, or starting with `<stem>_` / `<stem>-`, a stem of
  another manifest collection. The same filter applies to manifest schemas and defaults. A
  manifest stem is own when it is an own prefix or a substring of the collection name or id.
  Without a collection nothing is filtered. `col_name` / `col_id` are read only when
  `collection` is set; the `hasattr` duck typing for mock collections remains.
- **FR-6 — Validation and strict mode.** Same type errors (values whose schema is marked
  `secret` shown as `[REDACTED]`, whichever layer set them), same `missing_required` list and
  order, and with `strict_required` the same `ManifestDiagnosticError` codes in the same
  priority: `MISSING_REQUIRED_SECRET` before `TYPE_MISMATCH`.
- **FR-7 — Log call sites preserved verbatim.** The 3 call sites keep event name, format
  string, argument order, level, and position: they run after validation, before
  `VariableResolutionResult` is built, and before the strict raise. Sites may move into a
  helper but are not merged, dropped, or reordered:
  - DEBUG `variable_resolution_completed` with `total_resolved`, `default_count`,
    `profile_count`, `override_count`, `secret_count`, `missing_required_count`, `error_count`;
  - WARNING `variable_resolution_missing_required` with `missing_count`, `missing_names`
    (only when something is missing);
  - WARNING `variable_resolution_validation_failed` with `error_count`, `errors` (only when
    there are errors).
- **FR-8 — Equivalence evidence.** The characterization suite (AC-2) passes on the original
  code before any production edit and passes unchanged after it, together with the 9 existing
  covering files and the caller `LibraryRuntimeResolver._resolve`.
- **FR-9 — Fallback.** If `make check-complexity` were unavailable, AC-1 would be recorded as
  "unverifiable — no make target" with the changed functions listed. Not expected: PYPOST-1717
  is merged.

### Non-Functional Requirements

- **NFR-1 — No behaviour change**: same writes in the same order, same collaborator calls in the
  same order and count, same exceptions, same result dict key order.
- **NFR-2 — Make-only**: all checks run through `make` targets (`AGENTS.md`).
- **NFR-3 — No regressions in gates**: mypy-baseline totals and `FILE_CAPS` do not increase;
  module LOC growth stays within its file cap.
- **NFR-4 — Performance**: no extra passes over large inputs beyond the current ones;
  resolution cost stays of the same order.
- **NFR-5 — Security**: secret values never appear in errors or logs (redaction unchanged).

### Main Entities (business view)

- **Library manifest**: declares variables (type, required, default) for a shared library.
- **Collection**: owner of a variable namespace; authoritative schema and defaults when set.
- **Profile**: named preset values selected by argument or by the local overlay.
- **Local overlay**: user overrides and secrets, the highest-precedence layers.
- **Resolution result**: resolved variables, provenance per key, missing required names,
  validation errors.

### Use Cases

1. A library request runs with a collection: own-prefixed keys are applied, other collections'
   keys are ignored, values follow default < profile < override < secret.
2. A required secret is missing: a WARNING is logged; with `strict_required` the call raises
   `MISSING_REQUIRED_SECRET`.
3. A variable declared secret has the wrong type: the error text shows `[REDACTED]`; with
   `strict_required` and nothing missing the call raises `TYPE_MISMATCH`.

### Existing Test Coverage

- Direct users of the resolver: `test_library_manifest_and_overlay_repro.py` (precedence,
  collection defaults, missing required, type errors, context object),
  `test_library_manifest_observability.py` (pins `variable_resolution_completed`,
  `variable_resolution_missing_required`, `[REDACTED]`),
  `test_collection_namespace_resolution.py` (3 namespace tests),
  `test_collection_scoped_variables_repro.py`, `test_collection_scoped_variables_integration.py`.
- Indirect via `LibraryRuntimeResolver`: `test_mcp_persistence_diagnostics.py`,
  `test_mcp_library_lifecycle.py`, `test_mcp_standalone_execution_repro.py`,
  `test_mcp_library_collection_pypost_1280_repro.py`.
- **Gaps** (unpinned or only partly pinned; the characterization suite covers them first):
  `variable_resolution_validation_failed` WARNING; `strict_required` codes and their priority;
  result / provenance key order; the full own-prefix variant matrix and manifest-stem drops;
  profile from argument vs overlay; manifest fallback when the collection has no `variables`.

### Risks

- **Ordering and precedence**: merging the 4 dotted-keys-last loops or the layer writes into a
  shared helper can change dict insertion order or let a lower layer win. Mitigated by FR-4 and
  key-order characterization.
- **Sort-key lambdas**: the 4 `key=lambda k: (1 if "." in k else 0)` sorts must keep a stable
  sort with the same key; replacing them with another ordering changes write order.
- **Short-name double write**: a dotted own key also writes the short name; a helper that drops
  the second write changes the result silently.
- **Duck typing**: replacing `hasattr` guards with type checks breaks mock collections in tests.
- **Log drift**: a moved call site can change position relative to the result build or raise.
- **Concurrent edits**: no open issue overlaps this function (PYPOST-1672 duplicate check);
  PYPOST-1660 / PYPOST-1661 concern `worker_main` (DCF-3), not this module. Re-check
  `git log` on `variable_resolver.py` and the caps file before Step 4; the caps file is shared
  with sibling children, so registry edits must touch only this child's keys.

## Q&A

- **Q:** Why refactor without a behaviour change? **A:** Epic PYPOST-1648 targets
  maintainability debt (`F-P1-003`); behaviour fixes are separate issues (Jira NFR-1).
- **Q:** Is PYPOST-1717 available? **A:** Yes, merged at `024814c4`;
  `make complexity-report` reproduces the seed values 79 / 5, 9 / 2, 7 / 3.
- **Q:** Are characterization tests needed before the refactor? **A:** Yes (Jira AC-2, FR-10 of
  PYPOST-1672): several behaviours listed in § Existing Test Coverage are not pinned today.
- **Q:** Are Jira comments relevant? **A:** The issue has no comments (checked 2026-12-11).
