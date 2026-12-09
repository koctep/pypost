# PYPOST-1672: Final decomposition of epic PYPOST-1648 into child issues

## Research

### Inputs

- Approved requirements: `ai-tasks/PYPOST-1672/10-requirements.md` (FR-1..FR-13, AC-1..AC-9,
  NFR-1..NFR-4, Child Acceptance Criteria Template, candidates `DCF-1`..`DCF-7`).
- Jira (read-only, 2026-12-09):
  - PYPOST-1648: Epic, `High`, 13 SP, To Do, labels `audit`, `code-quality`, `tech-debt`,
    no issue links. Its description uses the headings `Origin & Context`, `Problem & Scope`, and
    `Acceptance Criteria`. Children copy that layout.
  - PYPOST-1672: Story, sprint field `customfield_10020` = sprint `2133` (`active`, board `34`).
  - Neighbours (all To Do, no sprint): PYPOST-1647 (Debt, High, 8 SP, `TD-2`), PYPOST-1626
    (Debt, Medium, 8 SP), PYPOST-1652 (**Epic**, Medium, `TD-7`), PYPOST-1569 (Debt, Low, 2 SP),
    PYPOST-1655 (**Epic**, Medium, `TD-10`), PYPOST-1654 (Debt, Medium, `TD-9`), PYPOST-1660
    (Debt, High), PYPOST-1661 (Debt, High), PYPOST-1637 / PYPOST-1643 (coverage Debts),
    PYPOST-1621 (Debt, High).
- Code read at detached HEAD `ef032ce3`. All six spans match the requirements inventory.
- Precedent: commit `91a1c3db` (`ai-tasks/PYPOST-1408/20-architecture.md`,
  `ai-tasks/PYPOST-1407/decomposition-notes.md`).

### Complexity formulas (what the children must satisfy)

The formulas are in `ai-tasks/PYPOST-1616/20-architecture.md` § Architecture (lines 393–407).
Three points shape the design:

- The `CC` of a function **excludes nested `def` / `class` bodies**. The closures in `resolve`
  (`is_other_collection_var`, `_apply_entry`) are measured as separate functions, and they must
  also meet the target.
- `CC` adds `+1` per `If`, `For`, `While`, `ExceptHandler`, `IfExp`, `Assert`, and comprehension
  `if`, plus `len(values) - 1` per `BoolOp`. Conditional expressions (`x if c else y`) and
  multi-clause `and` / `or` guards therefore cost as much as statements. This drives
  `_McpServerEditor.__init__` (many `... if configuration else ...`) and `_monitor_loop` (5-way
  `and` guards).
- `ND` counts `If`, `For`, `While`, `Try`, `With`, and `Match`, with `elif` chains flat. A `with`
  lock block and a `try` therefore add depth without adding `CC`.

### Tooling options for a complexity gate (decides `DCF-7`)

- `flake8 --max-complexity` (PyCQA `mccabe`) is already installed. It does not measure nesting
  depth, and its counting is statement-based: sources say it does not add boolean operators the
  way the audit formula does ([mccabe on PyPI][mccabe], [radon intro][radon-intro],
  [complexity checker comparison][penify]). It cannot prove `ND <= 3` and would disagree with
  the audit `CC` values.
- `radon cc` counts boolean operators, but it would add a new dependency (lock churn under
  `make lock` / `check-lock-dev` / license inventory). It also has no `ND` metric and treats
  inner blocks differently ([radon README][radon-readme]).
- **Chosen:** a stdlib-`ast` script that implements the PYPOST-1616 formulas exactly. It adds no
  dependency and runs in milliseconds. The six audit values give it a fixed calibration set
  (`79/5`, `65/10`, `45/5`, `43/4`, `40/4`, `19/6`). `scripts/audit_baseline_metrics.py` with
  `FILE_CAPS` and `MAIN_WINDOW_CLASS_CAP` is the in-repo precedent for a script-backed ratchet
  behind a make target.

[mccabe]: https://pypi.python.org/pypi/mccabe/0.5.3
[radon-intro]: https://radon.readthedocs.io/en/latest/intro.html
[radon-readme]: https://raw.githubusercontent.com/rubik/radon/master/README.rst
[penify]: https://penify-blogs.netlify.app/docs/python-code-complexity-checkers-comparison

### Per-function findings at HEAD (basis for the helper design)

1. **`LibraryVariableResolver.resolve`** (`variable_resolver.py:43–309`) has six sequential
   phases in one body:
   - collection name and prefix derivation (name and id variants, `col-` / `col_` stripping);
   - manifest-stem partition into own vs other-collection prefixes;
   - two closures (`is_other_collection_var`, `_apply_entry`);
   - schema collection;
   - three layers (defaults, profile presets, overlay overrides and secrets);
   - validation, logging, and strict raising.

   The dotted-keys-last sorted application loop appears **4 times**, and the
   `hasattr(collection, "variables")` guard **3 times** (HEAD `:72`, `:159`, `:174`), plus one
   `hasattr(collection, "presets")` guard (`:199`).
2. **`McpProcessSupervisor._monitor_loop`** (`mcp_process_supervisor.py:743–1082`) is a
   `while`, then `with self._lock`, then `for record`, then five numbered checks. The checks are
   (1) retry-counter reset, (2) restart deadline due, (3) unexpected-exit reaping (starting
   failure, restart exhausted, or restart scheduled), (4) RSS sampling with soft warning and
   hard-limit kill, and (5) the heartbeat watchdog (timeout kill with restart or fail, or a
   heartbeat send). Four post-lock fan-outs follow: stop readers, restarting callbacks,
   unexpected-exit callbacks, and restart threads.

   The terminate → join → kill escalation is duplicated (checks 4 and 5) and runs **inside**
   `_lock`, which is exactly what PYPOST-1647 (`TD-2`) moves out. The restart-scheduling block is
   duplicated (checks 3 and 5) with **different log formats** (check 5 appends
   `reason=heartbeat_timeout`). Later checks read state that earlier checks write in the same
   tick (for example, check 3 sets `restarting=True`, so checks 4 and 5 skip that record).
3. **`worker_main`** (`mcp_worker_process.py:149–357`) has local mutable state (`store`, `impl`,
   `hang_mode`, `stop_flag`, `serve_thread`), a `_send_ipc` closure, a poll/recv loop, a version
   gate with two outcomes (`START_FAILED` + break before START, `WORKER_ERROR` + continue after),
   and an `if/elif` chain over 7 message types. `START` alone builds the snapshot store, proxy
   settings, activity log, implementation, and serve thread. `DEBUG_ABORT` calls `os._exit(1)`.
   Hang mode sleeps forever. The function must stay a picklable top-level spawn target with no
   Qt import.
4. **`_McpServerEditor.__init__`** (`mcp_servers_dialog.py:458–686`, 16 keyword parameters)
   builds the following, in order:
   - state;
   - name, host, and port (with the suggested-port debug log);
   - server-type and collection-source combos;
   - the built-in entries combo (`list_entries` failure becomes a warning);
   - library state (`_target_collection_identity`);
   - workspace collection and environment combos;
   - proxy fields and the headers table;
   - preselection from `configuration`;
   - the environment signal plus its initial call;
   - 15 labelled form rows, the configure button row (`""` label), the copy-environment row,
     the error label, and the button box (19 `addRow` calls in total, HEAD `:629–672`);
   - signal wiring;
   - initial sync (`_on_server_type_changed`, `_initializing = False`, then
     `_on_collection_source_changed`, an optional `_begin_library_listing`, and the
     configure-button state).

   `_initializing` is set `True` in the library-state block (HEAD `:572`) and stays `True`
   through preselection, the environment handler call, the rows, and the wiring. It is cleared
   after `_on_server_type_changed` (`:682`).

   Order matters: signals are connected **after** preselection so that handlers do not fire
   during construction.
5. **`MCPServerRegistry.reconcile_references`** (`mcp_server_registry.py:720–888`) runs one
   loop over four server kinds: proxy, bundled built-in, library, and workspace. The
   "optional environment" check (empty, or in `valid_environment_ids`, or found by lookup) is
   duplicated **3 times**. The workspace kind uses a "required" variant. Each failing kind ends
   in the same `stop` + `_set_status(..., "failed", "<id> cannot run: missing <what> for port
   <port>")` + `changed = True`. The missing labels are `environment`, `built-in collection`,
   `library`, `library collection`, and `collection`. Evaluation order has observable call
   effects: the environment lookup runs before the library connection check, and
   `list_entries()` is called once per bundled row.
6. **`QtWebSocketTransport._on_ssl_errors`** (`websocket_transport.py:88–150`) runs a listener
   guard, then a per-error loop. The loop passes `TlsCertificateError` through, classifies the
   code (enum `error()` name, else message heuristics `self_signed` / `host_mismatch` /
   `expired`, else `ssl_error`), and extracts certificate details (subject, issuer, SHA256
   fingerprint, expiry), with two silent `except Exception: pass` blocks. A warning log and
   `listener.on_tls_errors(tuple(...))` follow. The "transport decision" itself lives in the
   listener (session engine). This function only parses and forwards.

## Implementation Plan

### This task (PYPOST-1672)

1. **Step 2 (this step):** fix the final child list, the helper-extraction design per function,
   the ordering edges, the Jira field values, and the Step 4 procedure. Run `make lint` and
   `make verify-ai-tasks`.
2. **Step 3:** `N/A — no behavioral change` (see below).
3. **Step 4 (orchestrator):** create the 8 children per § Step 4 Jira Procedure, add them to
   sprint 2133, verify each one, run the AC-6 JQL, write
   `ai-tasks/PYPOST-1648/decomposition-notes.md`, and record the keys in `00-roadmap.md`.
4. **Steps 5–8:** cleanup, observability (N/A rationale expected), tech debt (record the
   neighbour-ticket coordination), and dev docs (decomposition notes, no `doc/dev/` change
   unless the reviewer asks).

**Mandatory — Failing Repro (next Step 3):** `N/A — no behavioral change`. PYPOST-1672 changes
no file under `pypost/` or `tests/` (AC-9). It produces planning artifacts and Jira issues only.
Red tests belong to the children: each child writes its characterization tests first (they pass
on the unrefactored code, FR-10). `DCF-7` writes a red test for the new complexity script before
implementing it. The same N/A ruling applied to precedent PYPOST-1408.

### Key Decisions

| # | Decision | Rationale |
| - | -------- | --------- |
| D-1 | **Keep `DCF-7`** and **sequence it first** | Without a make target, child AC-1 (`CC < 15`, `ND <= 3`) cannot be verified under the make-only rule (`AGENTS.md`). FR-9's fallback would leave the epic's AC-1 unproven in all 6 children. |
| D-2 | `DCF-7` is a stdlib-`ast` script with a per-function ratchet, not `flake8 --max-complexity` or `radon` | Only an exact implementation of the PYPOST-1616 formulas reproduces the audit numbers and measures `ND`. It adds no dependency (§ Research). |
| D-3 | **Keep `DCF-6` separate** (do not merge it into `DCF-1`) | FR-1 allows a pair only when the two functions share tests and callers. `_on_ssl_errors` shares neither with `resolve` (different module, a Qt slot, a disjoint test suite). 2 SP is a valid Fibonacci size, and a separate child keeps rollback per function. |
| D-4 | **Split `DCF-2`** into `DCF-2a` (characterization tests, unblocked) and `DCF-2b` (decomposition, blocked by PYPOST-1647). Both are created in sprint 2133 | The PYPOST-1672 description requires all children in the active sprint (AC-5). PYPOST-1648 AC-3 forbids decomposing before `TD-2`. `DCF-2a` delivers the AC-2 transition tests now, and those tests also protect PYPOST-1647's lock-scope refactor. `DCF-2b` states the blocker (NFR-3) so the sprint runner skips or escalates it. This option is listed in the requirements alternatives. |
| D-5 | All children are `Debt`, `High`, labels `audit`, `code-quality`, `tech-debt` | FR-7 and FR-8. `DCF-7` (tooling) keeps `High` instead of the optional `Medium`, because it gates the verification of six `High` children and must run first. |
| D-6 | Children go **before** PYPOST-1626 and keep helpers inside the owner class or module, next to the target | 1626 is To Do with no sprint. Co-located helpers move as one unit when 1626 splits the host, and children never split modules themselves. If 1626 lands first, the child follows the new layout and fits within any cap 1626 registered (FR-11: caps never raised). |
| D-7 | Decomposition notes live in `ai-tasks/PYPOST-1648/decomposition-notes.md`, created in Step 4 | Mirrors precedent (`ai-tasks/PYPOST-1407/`). The folder has no roadmap, so `verify-ai-tasks` treats it as an open folder (precedent folder holds only that file). |
| D-8 | Hard dependencies become Jira `Blocks` links (best effort). Soft coordination stays in the description only | The description is the authoritative record (FR-13, NFR-3). The MCP has no dedicated link tool. Links go through `jira_update_issue` `update.issuelinks`, and a rejected link never blocks AC-6. |

Mapping check (AC-1): rows 1, 3, 4, 5, and 6 map to `DCF-1`, `DCF-3`, `DCF-4`, `DCF-5`, and
`DCF-6`. Row 2's decomposition is owned by `DCF-2b` alone. `DCF-2a` owns only the
characterization tests that FR-10 requires before that refactor, and it changes no production
code. `DCF-7` owns no function. There are no gaps and no double ownership of a refactor.

### Final Child Table

| ID | Function (row) | Summary (exact, Jira) | Type | Priority | Indicative SP | Depends on |
| -- | -------------- | --------------------- | ---- | -------- | ------------: | ---------- |
| `DCF-7` | — (tooling) | `[PYPOST-1648] Add make check-complexity gate measuring McCabe CC and nesting depth ND per function` | Debt | High | 3 | — |
| `DCF-1` | 1 `resolve` | `[PYPOST-1648] Decompose LibraryVariableResolver.resolve into per-layer resolution helpers (CC<15, ND<=3)` | Debt | High | 5 | `DCF-7` |
| `DCF-6` | 6 `_on_ssl_errors` | `[PYPOST-1648] Decompose QtWebSocketTransport._on_ssl_errors into TLS error parsing helpers (CC<15, ND<=3)` | Debt | High | 2 | `DCF-7` |
| `DCF-3` | 3 `worker_main` | `[PYPOST-1648] Decompose worker_main into per-message IPC dispatch handlers (CC<15, ND<=3)` | Debt | High | 3 | `DCF-7` |
| `DCF-5` | 5 `reconcile_references` | `[PYPOST-1648] Decompose MCPServerRegistry.reconcile_references into per-server-kind reference checks (CC<15, ND<=3)` | Debt | High | 3 | `DCF-7`; order with PYPOST-1626 |
| `DCF-4` | 4 `_McpServerEditor.__init__` | `[PYPOST-1648] Decompose _McpServerEditor.__init__ into section builders (CC<15, ND<=3)` | Debt | High | 5 | `DCF-7`; order with PYPOST-1626, PYPOST-1652, PYPOST-1569 |
| `DCF-2a` | 2 `_monitor_loop` (tests) | `[PYPOST-1648] Add characterization tests for McpProcessSupervisor._monitor_loop transitions` | Debt | High | 3 | — |
| `DCF-2b` | 2 `_monitor_loop` | `[PYPOST-1648] Decompose McpProcessSupervisor._monitor_loop into per-check monitor helpers (CC<15, ND<=3)` | Debt | High | 5 | PYPOST-1647, `DCF-2a`, `DCF-7`; order with PYPOST-1626 |

The table order is the intended execution order (the sprint rank order in Step 4). The indicative
total is **29 SP** against the epic's 13 SP (NFR-2). The difference comes from FR-10
characterization suites written before each refactor (about 1–2 SP per child), the `DCF-7`
tooling child (3 SP), and splitting `DCF-2` into two runnable halves. Final SP come from the
estimation subagent in Step 4. `DCF-1`, `DCF-4`, and `DCF-2b` are the largest. None may exceed 8
without a written reason (AC-2).

Each child's `Depends on DCF-7` is a **soft** edge. A child may run Steps 1–3 before `DCF-7`
merges, but it closes AC-1 only with `make check-complexity`. If `DCF-7` is not merged when the
child closes, FR-9's fallback ("unverifiable — no make target", with a link to `DCF-7`) applies.
The only **hard** edges are PYPOST-1647 → `DCF-2b` and `DCF-2a` → `DCF-2b`.

## Architecture

### Dependency Graph

```mermaid
flowchart LR
    T2["PYPOST-1647 TD-2<br/>lock discipline<br/>(outside sprint)"]
    D7["DCF-7<br/>check-complexity gate"]
    D1["DCF-1 resolve"]
    D6["DCF-6 _on_ssl_errors"]
    D3["DCF-3 worker_main"]
    D5["DCF-5 reconcile_references"]
    D4["DCF-4 _McpServerEditor.__init__"]
    D2a["DCF-2a monitor characterization"]
    D2b["DCF-2b _monitor_loop"]
    P1626["PYPOST-1626 host splits<br/>(outside sprint)"]
    P1652["PYPOST-1652 param objects<br/>(epic, outside sprint)"]
    D7 -.soft.-> D1 & D6 & D3 & D5 & D4 & D2b
    T2 ==blocks==> D2b
    D2a ==blocks==> D2b
    D2a -.protects.-> T2
    D5 -.before.-> P1626
    D4 -.before.-> P1626
    D2b -.before.-> P1626
    D4 -.before.-> P1652
```

### Shared Refactoring Pattern (all function children)

- **Extract Method into private helpers** in the same class or module, placed directly after
  the target (D-6). The orchestrating function keeps its name, signature, docstring, and
  return/raise contract.
- **Guard clauses and early returns** replace nested `if` blocks to reach `ND <= 3`. A loop body
  becomes a per-item helper call, and a `with` / `try` body becomes a helper when it would
  otherwise push depth past 3.
- **Deduplicate only exact clones.** Where clones differ (log format strings, call order), the
  helper takes a parameter or the clones stay separate. Log event names, format strings, and
  argument order stay byte-identical.
- **No behaviour change** (NFR-1): the same writes in the same order, the same calls to injected
  collaborators in the same order and count, and the same exceptions. A bug found during the
  refactor becomes a separate issue.
- **Characterization first** (FR-10): a new test module pins observable behaviour through the
  public surface (return values, state, callbacks, emitted IPC, log event names). It passes on
  HEAD before any production edit and passes unchanged after.
- **Complexity ratchet:** the child lowers its target's entry in the `DCF-7` registry to
  `CC < 15`, `ND <= 3` and registers every extracted helper (closures included). The complete
  helper list is shown by `make complexity-report MODULE=<path>` output recorded in the child's
  roadmap.

### DCF-7 — Complexity Gate (tooling)

**Responsibility:** a make-only, repeatable measurement of the PYPOST-1616 `CC` / `ND` formulas
per function, with a ratchet registry. It is the "make `<complexity-target>`" of the Child
Acceptance Criteria Template.

**Interfaces (contract for the other children):**

- `make check-complexity` checks every entry in a registry `FUNCTION_COMPLEXITY_CAPS:
  dict[str, tuple[int, int]]`, keyed `"<repo path>::<qualname>"` (closures as
  `resolve.<locals>.name`), against the measured `(CC, ND)`. It exits 1 when a value exceeds its
  cap or when a registered function no longer exists, so renamed or removed functions are
  caught.
- `make complexity-report MODULE=<path>` prints `qualname, LOC, CC, ND` for every function in
  the module, nested defs included. Children use it to find and register their helpers.
- Initial registry: the six targets at their measured values (normally the audit values).
  Children only ever **lower** caps or **add** helper entries (`<= 14`, `<= 3`).
- **Audit-mismatch policy:** if a measured value differs from the audit, `DCF-7` does not tune
  the rules to match. It records measured vs audit values in its roadmap, checks the node rule
  against PYPOST-1616 § Architecture, seeds the registry with the measured values, and comments
  the difference on PYPOST-1648. Child targets stay `CC < 15` / `ND <= 3` as measured.
- `check-complexity` is added to the `make check` prerequisites **and** to CI. CI never runs
  `make check`: the lint step of `.github/workflows/test.yml` (`:132–135`) calls `flake8` and
  the doc scripts directly. `DCF-7` adds a `make check-complexity` step to that lint job
  (make-only per `AGENTS.md`; the job provides the Makefile venv the way the `make install` /
  `make test-agent-e2e` job does). The target is documented in the `AGENTS.md` command table
  and `doc/dev/`. Whether the registry lives in a new
  `scripts/check_function_complexity.py` or next to `FILE_CAPS` in
  `scripts/audit_baseline_metrics.py` is decided in `DCF-7`'s own Step 2.

**Tests:** a new `tests/test_check_function_complexity.py` with synthetic functions per counted
node type (`BoolOp`, `IfExp`, comprehension `if`, `match` arms, `elif` flatness, nested-def
exclusion). It also includes a calibration test over **frozen fixture copies** of the six
function bodies at HEAD `ef032ce3` (for example `tests/fixtures/complexity/`). That test is
independent of the live registry check, so it does not break when children refactor the live
functions.

**Risks:** formula drift from the audit. This is mitigated by the frozen calibration fixtures,
the audit-mismatch policy above, and by not supporting configuration of counting rules.

### DCF-1 — `LibraryVariableResolver.resolve` (CC 79, ND 5)

| Cluster at HEAD | Helper responsibility | Expected shape |
| --------------- | --------------------- | -------------- |
| Name / id prefix variants | `_collection_prefixes(collection) -> set[str]` | CC ≈ 6, ND 2 |
| Manifest stems: own vs other | `_partition_manifest_stems(manifest, collection, prefixes) -> other` (adds own stems to `prefixes`) | CC ≈ 9, ND 3 |
| `is_other_collection_var` closure | method of a private `_CollectionScope` (var names, own prefixes, other prefixes) | CC ≈ 8, ND 2 |
| `_apply_entry` closure | `_LayerAccumulator.apply(key, value, provenance)` holding `variables` / `provenance` | CC ≈ 6, ND 3 |
| 4× dotted-keys-last loop | `_LayerAccumulator.apply_mapping(mapping, provenance)` | CC ≈ 2, ND 1 |
| Schema collection | `_collect_schemas(manifest, collection, scope)` | CC ≈ 7, ND 2 |
| Layer 1 defaults | `_apply_defaults(acc, manifest, collection, scope)` | CC ≈ 9, ND 3 |
| Profile name + Layer 2 | `_select_profile(active_profile, overlay)`, `_apply_profile_layer(...)` | CC ≈ 3 / 9, ND 2 |
| Layer 3 overlay | `_apply_overlay_layer(acc, overlay)` | CC ≈ 3, ND 1 |
| Type + required checks | `_validate(schemas, variables) -> (errors, missing)` | CC ≈ 7, ND 3 |
| Provenance counts + 3 logs | `_log_resolution(variables, provenance, missing, errors)` | CC ≈ 3, ND 1 |
| Strict raise | `_raise_if_strict(missing, errors)` | CC ≈ 2, ND 1 |

`resolve` ends with CC ≈ 2 and ND ≤ 1. Public `resolve` / `resolve_context` and the module-level
`resolve_*` functions keep their signatures.

**Risks:**

- Dict insertion order of `variables` / `provenance` must stay the same: the same write sequence
  (defaults, then presets with dotted keys last, then overrides, then secrets), and dotted keys
  must also write the short name.
- The `hasattr` duck typing for mock collections must remain.
- `col_name` / `col_id` are only read when `collection` is set.
- The secret value is redacted (`[REDACTED]`) in type errors.

**Characterization (new `tests/test_variable_resolver_characterization.py`):**

- precedence matrix default < profile < override < secret, with provenance per key;
- manifest fallback vs collection-authoritative schema and defaults;
- dotted own-prefix keys (name, lowercase, `_` / `-`, id with `col-` / `col_` stripped,
  manifest stems) vs other-collection keys being dropped;
- profile from argument vs overlay;
- validation errors with redaction and `missing_required`;
- `strict_required` codes `MISSING_REQUIRED_SECRET` then `TYPE_MISMATCH`;
- log event names;
- result key order.

**Existing suites:** the 9 files in requirements § Existing Tests row 1.

### DCF-6 — `QtWebSocketTransport._on_ssl_errors` (CC 19, ND 6)

| Cluster at HEAD | Helper responsibility | Expected shape |
| --------------- | --------------------- | -------------- |
| Code classification | module function `_classify_tls_error_code(error, message) -> str` | CC ≈ 7, ND 1 |
| Certificate subject / issuer | `_certificate_details(error) -> (subject, issuer, fingerprint, expiry)` | CC ≈ 6, ND 2 |
| Digest try/except | `_certificate_fingerprint(cert) -> str` (keeps broad `except Exception: pass`) | CC ≈ 4, ND 2 |
| Expiry try/except | `_certificate_expiry(cert)` (keeps broad catch) | CC ≈ 4, ND 2 |
| Per-error build / passthrough | `_to_tls_certificate_error(error) -> TlsCertificateError` | CC ≈ 2, ND 1 |

`_on_ssl_errors` ends with a listener guard (early return), a list build, the log, and the
forward: CC ≈ 3, ND 1. The helpers are Qt-free duck-typed functions, so plain fakes can drive
them.

**Risks:**

- Precedence between `hasattr(e, "error")` and the message heuristics.
- The `isNull() is False` identity check (not truthiness).
- The two silent catches must stay broad. Narrowing them is PYPOST-1655 (`TD-10`) work, and its
  `websocket_transport.py:124,131` references move to the new helpers, which the child records
  for 1655.

**Characterization (extend `tests/test_websocket_tls_policy.py`, which already calls the slot
directly, or add `tests/test_websocket_ssl_errors_characterization.py`):**

- the passthrough;
- the enum name, and an enum without `name`;
- each message heuristic and the default;
- null vs non-null certificates;
- a raising digest or expiry;
- an expiry without `toPython`;
- no listener → no call;
- the log event.

**Existing suites:** the 4 files in requirements row 6.

### DCF-3 — `worker_main` (CC 45, ND 5)

| Cluster at HEAD | Helper responsibility | Expected shape |
| --------------- | --------------------- | -------------- |
| Local state + `_send_ipc` | private `_WorkerSession` (store, impl, hang_mode, stop_flag, serve_thread, locked `send`) | CC ≈ 2, ND 2 |
| Poll / recv / non-dict skip | `_WorkerSession.receive() -> message or sentinel` | CC ≈ 4, ND 2 |
| Version gate | `_WorkerSession.check_version(message) -> outcome` | CC ≈ 3, ND 2 |
| `if/elif` over types | dispatch table `{type: handler}` returning `CONTINUE` / `STOP` | CC ≈ 3, ND 1 |
| `START` | `handle_start` → `_proxy_settings(message)`, `_make_activity_log(send)`, `_build_impl(...)`, `_start_serving(...)` | CC ≈ 3–6 each, ND ≤ 2 |
| `UPDATE_TOOLS` / `UPDATE_VARIABLES` / `HEARTBEAT` | one handler each | CC ≈ 4 / 2 / 1 |
| `STOP` / `DEBUG_ABORT` / `DEBUG_HANG` | one handler each (STOP returns `STOP`) | CC ≈ 4 / 2 / 2 |

`worker_main(conn)` keeps the `logging.basicConfig` call, the `try / except / finally` (fatal
`WORKER_ERROR`, re-raise, `conn.close()`), and a loop over `session.step()`: CC ≈ 5, ND ≤ 3.

**Risks:**

- The spawn target must stay a picklable top-level function, and the module must stay Qt-free.
- `variable_supplier` lambdas must read the **current** `store` (late binding after
  `UPDATE_VARIABLES`).
- `START` is ignored once started.
- Hang mode ignores STOP and sleeps.
- `DEBUG_*` is gated by `PYPOST_MCP_ALLOW_DEBUG_IPC`.
- The `ACK` `correlating` values must stay the same.

**Characterization (new `tests/test_mcp_worker_main_characterization.py`):**

- a fake connection with scripted `poll` / `recv` and recorded `send`, with the implementation
  classes and `threading.Thread` patched;
- per-type replies (`START` → thread started once; `UPDATE_*` → `ACK`; `HEARTBEAT` →
  `HEARTBEAT_PONG` with nonce; `STOP` → `EXITED`, loop exit, `close`);
- version rejection before and after `START`;
- `UPDATE_TOOLS` failure → `WORKER_ERROR`;
- `DEBUG_*` gated vs allowed (with `os._exit` monkeypatched);
- EOF → exit.

**Existing suites:** requirements row 3 (`test_mcp_ipc_protocol_version_repro.py`,
`test_pypost_1563_failing_repro.py`).

**Coordination:**

- PYPOST-1660 (shared logging setup replaces `basicConfig`) and PYPOST-1661 (metrics over IPC
  adds a message handler) are not blockers. Whichever lands second rebases, and the dispatch
  table makes 1661 a one-handler addition.
- PYPOST-1654 / PYPOST-1655 may adjust catches in this module later. `DCF-3` keeps them as is.

### DCF-5 — `MCPServerRegistry.reconcile_references` (CC 40, ND 4)

| Cluster at HEAD | Helper responsibility | Expected shape |
| --------------- | --------------------- | -------------- |
| 3× optional-env check | `_optional_environment_valid(configuration, valid_environment_ids)` | CC ≈ 4, ND 1 |
| Workspace required checks | `_required_environment_valid(...)`, `_workspace_collection_valid(...)` | CC ≈ 3 each, ND 1 |
| Proxy branch | `_proxy_missing_reference(...) -> label or None` | CC ≈ 2, ND 1 |
| Bundled branch (+ debug log) | `_bundled_missing_reference(...)` | CC ≈ 5, ND 1 |
| Library branch (+ 2 debug logs) | `_library_missing_reference(...)` | CC ≈ 9, ND 2 |
| Workspace branch | `_workspace_missing_reference(...)` | CC ≈ 3, ND 1 |
| Kind dispatch | `_missing_reference(instance_id, configuration, ids...)` | CC ≈ 4, ND 1 |
| Stop + failed status | `_fail_missing_reference(instance_id, configuration, missing)` | CC 1 |

`reconcile_references` ends as one loop, `missing = ...`, `if missing: fail; changed = True`:
CC ≈ 3, ND 2.

**Risks:**

- Collaborator call order and count must not change: the environment lookup before
  `get_connection`, `get_connection` only when `library_service` is set and the attribute is
  callable, `_ordinary_library_collection_resolves` only when the library is valid, and one
  `list_entries()` per bundled row (do not hoist).
- The status text must stay identical.
- Iteration still runs over `self._configurations.items()` while `stop` runs.

**Characterization (new `tests/test_mcp_registry_reconcile_characterization.py`):** a matrix of
kind × environment (none / valid / invalid) × ids-given vs lookup × collection / library
validity → return value, `stop` calls, status text, and the lookup call log.

**Existing suites:** the 7 files in requirements row 5.

**Coordination:**

- PYPOST-1626 may split `mcp_server_registry.py`; D-6 applies.
- PYPOST-1647 (`TD-2`) also covers registry lock discipline. `reconcile_references` holds no
  lock itself, so there is no blocker, but the child records the overlap.
- PYPOST-1621 moves registry signals and does not touch this method.

### DCF-4 — `_McpServerEditor.__init__` (CC 43, ND 4, 16 params)

| Cluster at HEAD | Helper responsibility | Expected shape |
| --------------- | --------------------- | -------------- |
| Id, flags, callbacks | `_init_state(configuration, existing_configurations, create_environment, get_environments, environments)` | CC ≈ 5, ND 1 |
| Name / host / port + suggest log | `_build_identity_fields(configuration, default_host, default_port)` | CC ≈ 7, ND 1 |
| Server type / source combos | `_build_source_selectors()` | CC 1 |
| Built-in entries | `_build_builtin_collection_combo()` (warning on failure) | CC ≈ 3, ND 1 |
| Library widgets + targets | `_init_library_state(configuration, library_selections, library_service, library_worker_factory)` | CC ≈ 8, ND 1 |
| Workspace combos | `_build_workspace_combos(collections, environments)` | CC ≈ 3, ND 1 |
| Proxy fields + headers | `_build_proxy_fields(configuration)` | CC ≈ 4, ND 1 |
| Preselection | `_preselect_from_configuration(configuration, default_environment)` → `_preselect_collection_source(configuration)`, `_preselect_builtin_entry(path)` | CC ≈ 5–6 each, ND ≤ 2 |
| Rows, buttons, copy actions | `_add_form_rows()`, `_build_action_rows(collections, create_collection, get_collections)` | CC ≈ 2, ND 1 |
| Signal wiring + initial sync | `_connect_signals()`, `_apply_initial_state()` | CC ≈ 2, ND 1 |

`__init__` keeps its 16-parameter keyword signature (PYPOST-1652 owns parameter objects) and
calls the builders in HEAD order: CC ≈ 2, ND 0.

**Risks:**

- Construction order is observable: the environment handler is connected and called before the
  rows are added, and the other signals connect only after preselection. `_initializing` is set
  `True` in the library-state block (HEAD `:572`) and stays `True` through preselection, the
  environment handler call, the rows, and the wiring. It is cleared after
  `_on_server_type_changed` (`:682`). Keep both positions.
- The attribute names other methods read must not change.
- The QFormLayout row order must not change.
- `_conflicting_server_for_port` stays untouched (PYPOST-1569).

**Characterization (new `tests/test_mcp_server_editor_construction_characterization.py`,
offscreen Qt):**

- construct for new, workspace-local, proxy with headers, built-in (matching and non-matching
  path), library (fake service), and `list_entries` raising;
- snapshot window title, field values, combo current data, row labels in order, mode
  visibility, the suggested port, and the absence of handler side effects during construction.

**Existing suites:** the 13 files in requirements row 4.

**Coordination:**

- PYPOST-1652 (`TD-7`, an epic with no children yet) later replaces the signature only.
  Builders take narrow arguments, so that change touches just the `__init__` head.
- PYPOST-1626 may move the class out of the 1,520-LOC module; D-6 applies.

### DCF-2a — `_monitor_loop` characterization (no production change)

**Responsibility:** pin the monitor transitions named in PYPOST-1648 AC-2 at the observable level
so that both PYPOST-1647 and `DCF-2b` refactor under the same tests.

**Seam:** construct `McpProcessSupervisor` with the injectable `restart_policy`,
`resource_limits`, `heartbeat_policy`, `rss_sampler`, `on_unexpected_exit`, and
`on_worker_restarting`. Insert fake `_WorkerRecord`s whose fake process exposes `is_alive`,
`exitcode`, `pid`, `terminate`, `join`, and `kill`, plus a fake `parent_conn`. Let the real
monitor thread tick (50 ms) and wait on `threading.Event`s set by the callbacks, using bounded
timeouts.

**Cases:**

- retry-counter reset after the healthy window;
- due restart → `_attempt_restart` thread (patched);
- exit while starting → `failed` + `started_event`;
- exit while running → restart scheduled (delay, attempt, callback) or exhausted / disabled
  → `failed` + unexpected callback;
- soft RSS warn and re-arm;
- hard RSS → kill escalation, `failed`, `memory_limit_exceeded`;
- heartbeat send on interval;
- heartbeat timeout → kill + restart or fail;
- broken heartbeat pipe ignored;
- callback exceptions logged, not raised;
- log event names.

Tests assert states, callbacks, and kill calls, **not** whether the lock is held, so they stay
valid across PYPOST-1647. They go in a new `tests/test_mcp_monitor_loop_characterization.py`.

**Gates:** `make lint`, `make test`, `make typecheck`, `make check-baseline-metrics`. Child AC-1
is `N/A — no production code change`.

### DCF-2b — `McpProcessSupervisor._monitor_loop` (CC 65, ND 10)

**Precondition:** PYPOST-1647 is Done. After 1647, the escalation runs outside `_lock`. The
design below assumes the 1647 "snapshot-then-act" shape. If 1647 leaves a different shape, the
child's Step 2 adapts the per-check helpers and keeps the same responsibilities.

| Cluster at HEAD | Helper responsibility | Expected shape |
| --------------- | --------------------- | -------------- |
| Per-tick lists | private `_MonitorTick` dataclass (unexpected, restarting events, restart attempts, readers to stop, processes to terminate) | — |
| Tick orchestration | `_monitor_tick(now)`: under lock `for record: _inspect_worker(...)`; then `_dispatch_tick(tick)` | CC ≈ 2, ND 2 |
| Per-record ordering | `_inspect_worker(instance_id, record, now, tick)` calls checks 1–5 in HEAD order | CC 1 |
| Check 1 | `_maybe_reset_retry_counter(...)` | CC ≈ 6, ND 1 |
| Check 2 | `_collect_due_restart(...)` | CC ≈ 5, ND 1 |
| Check 3 | `_reap_unexpected_exit(...)` → `_fail_start_exit(...)`, `_handle_running_exit(...)` | CC ≈ 6–8, ND ≤ 2 |
| Restart scheduling (2×) | `_schedule_restart(record, now, exitcode, tick, log_reason)` (keeps both log formats) | CC ≈ 2, ND 1 |
| Restart exhausted / fail | `_mark_worker_failed(...)` | CC ≈ 4, ND 1 |
| Check 4 | `_check_memory(...)` → `_update_soft_limit_warning(...)`, `_enforce_hard_limit(...)` | CC ≈ 6 each, ND ≤ 2 |
| Kill escalation (2×) | `_terminate_process(proc)` (post-1647 runs from `_dispatch_tick`) | CC ≈ 4, ND 3 |
| Check 5 | `_check_heartbeat(...)` → `_handle_heartbeat_timeout(...)`, `_maybe_send_heartbeat(...)` | CC ≈ 6–8, ND ≤ 2 |
| Post-lock fan-out | `_dispatch_tick(tick)` → `_stop_readers`, `_notify_restarting`, `_notify_unexpected`, `_launch_restarts` | CC ≈ 3 each, ND 3 |

`_monitor_loop` becomes `while not self._monitor_stop.wait(0.05): self._monitor_tick(
time.monotonic())`: CC 2, ND 1.

**Risks:**

- Checks run in sequence on the same record, and later checks see earlier writes.
- Fan-out order (readers, restarting callbacks, unexpected callbacks, restart threads) must not
  change.
- Restart thread names (`mcp-restart-<id>`) must not change.
- The two `mcp_worker_restart_scheduled` formats must stay distinct.
- The broad `except Exception: pass` around the kill must stay (narrowing is PYPOST-1655).

**Characterization:** the `DCF-2a` suite passes unchanged. Add cases only for paths that 1647
introduced.

**Existing suites:** the 9 files in requirements row 2.

**Coordination:** PYPOST-1626 may split `mcp_process_supervisor.py` (D-6). PYPOST-1637 adds
supervisor coverage and is complementary.

### Child Issue Content (Jira descriptions)

Each description uses ADF level-3 headings in this order, matching the epic: **Origin & Context**,
**Problem & Scope**, **Affected files**, **Acceptance Criteria**, **Dependencies &
Coordination**.

#### Common text (all children)

- **Origin & Context:** "Child of PYPOST-1648 (`TD-3` from PYPOST-1616, finding `F-P1-003`,
  P1 — High). Decomposition defined in PYPOST-1672
  (`ai-tasks/PYPOST-1672/20-architecture.md`, notes in
  `ai-tasks/PYPOST-1648/decomposition-notes.md`). Audit values are quoted from
  `doc/dev/maintainability_audit.md` § Complexity Hotspots and
  `ai-tasks/PYPOST-1616/30-audit-report.md` `F-P1-003`. Formulas are in
  `ai-tasks/PYPOST-1616/20-architecture.md` § Architecture."
- **Acceptance Criteria:** the Child Acceptance Criteria Template (requirements), items 1–6,
  filled in. For item 1, `<complexity-target>` = `check-complexity` (`DCF-7` key), plus
  registration of every extracted helper. For item 4, the reference gate list from FR-11.

#### Per-child specifics

| ID | Problem & Scope (one line + helper plan) | Affected files | AC fill-ins (behaviours; covering tests; ordering) |
| -- | ---------------------------------------- | -------------- | ------------------------------------------------- |
| `DCF-7` | No make target measures `CC` / `ND`; add `check-complexity` + `complexity-report` implementing the PYPOST-1616 formulas, ratchet registry seeded with the 6 targets at measured values (mismatch policy in § DCF-7), wired into `make check` and the CI lint job. Tooling only, no product function changed. | `scripts/` (new or `audit_baseline_metrics.py`), `Makefile`, `.github/workflows/test.yml`, `AGENTS.md`, `doc/dev/`, `tests/test_check_function_complexity.py`, `tests/fixtures/complexity/` | AC-1 replaced by: frozen-fixture calibration reproduces `79/5, 65/10, 45/5, 43/4, 40/4, 19/6` (or records measured vs audit per the mismatch policy); exit 1 on exceeded cap or missing qualname; nested defs measured separately. AC-2: red test for the script first. Ordering: none; run first. |
| `DCF-1` | `variable_resolver.py:43` `resolve` 267 LOC / CC 79 / ND 5 → `_CollectionScope`, `_LayerAccumulator`, per-layer, validation, logging, strict helpers (§ DCF-1). | `pypost/core/variable_resolver.py`, `tests/test_variable_resolver_characterization.py` | Layer precedence and provenance, namespace prefixes, validation / strict codes, key order; 9 files of requirements row 1; caller `LibraryRuntimeResolver._resolve`. Ordering: `DCF-7` (soft). |
| `DCF-6` | `qt/websocket_transport.py:88` `_on_ssl_errors` 63 LOC / CC 19 / ND 6 → classification and certificate helpers (§ DCF-6); keep broad catches. | `pypost/core/qt/websocket_transport.py`, `tests/test_websocket_tls_policy.py` or new characterization file | SSL-error classification and certificate details forwarded to `on_tls_errors`; 4 files of row 6; caller: Qt slot on `QWebSocket.sslErrors` (`websocket_transport.py:46`). Ordering: `DCF-7` (soft); note moved catch lines for PYPOST-1655. |
| `DCF-3` | `mcp_worker_process.py:149` `worker_main` 209 LOC / CC 45 / ND 5 → `_WorkerSession` + dispatch table + per-message handlers (§ DCF-3). | `pypost/core/mcp_worker_process.py`, `tests/test_mcp_worker_main_characterization.py` | Per-message IPC replies, start / stop / exit handshake, version gate, debug gating; 2 files of row 3; callers `spawn_worker`, `_attempt_restart`. Ordering: `DCF-7` (soft); coordinate PYPOST-1660, PYPOST-1661. |
| `DCF-5` | `mcp_server_registry.py:720` `reconcile_references` 169 LOC / CC 40 / ND 4 → per-kind missing-reference checks + shared fail helper (§ DCF-5). | `pypost/core/mcp_server_registry.py`, `tests/test_mcp_registry_reconcile_characterization.py` | Kept vs failed per kind, status text, return value, lookup call order; 7 files of row 5; callers in `McpControlsPresenter`. Ordering: `DCF-7` (soft); before PYPOST-1626 or follow its layout; overlap note PYPOST-1647. |
| `DCF-4` | `mcp_servers_dialog.py:458` `_McpServerEditor.__init__` 229 LOC / CC 43 / ND 4 → section builders in HEAD order (§ DCF-4). Out of scope: parameter count (PYPOST-1652), `_conflicting_server_for_port` (PYPOST-1569). | `pypost/ui/dialogs/mcp_servers_dialog.py`, `tests/test_mcp_server_editor_construction_characterization.py` | Construction per server mode (widgets, defaults, row order, bindings); 13 files of row 4; callers `McpServersDialog._add` / `_edit`. Ordering: `DCF-7` (soft); before PYPOST-1626 / PYPOST-1652 or follow their layout. |
| `DCF-2a` | Pin `_monitor_loop` transitions (OOM, heartbeat timeout, restart scheduling, exit reaping, counter reset, callbacks) with fake workers before PYPOST-1647 and `DCF-2b`. Tests only. | `tests/test_mcp_monitor_loop_characterization.py` | AC-1: N/A, no production change. AC-2: tests pass on HEAD; 9 files of row 2 unchanged; caller: monitor thread target started in `McpProcessSupervisor.__init__` (`:146`). Ordering: none; should land before PYPOST-1647 starts. |
| `DCF-2b` | `mcp_process_supervisor.py:743` `_monitor_loop` 340 LOC / CC 65 / ND 10 → `_MonitorTick` + per-check helpers + post-lock dispatch (§ DCF-2b). **Blocked by PYPOST-1647: if it is not Done when picked, skip or escalate — do not start.** | `pypost/core/mcp_process_supervisor.py`, `tests/test_mcp_monitor_loop_characterization.py` (cases added only) | `DCF-2a` suite passes unchanged; 9 files of row 2; caller: monitor thread target started in `McpProcessSupervisor.__init__` (`:146`). Ordering: PYPOST-1647 Done and `DCF-2a` Done (hard); `DCF-7` (soft); before PYPOST-1626 or follow its layout. |

#### Issue links (Step 4, best effort per D-8)

| From child | Link | Target |
| ---------- | ---- | ------ |
| `DCF-2b` | is blocked by (`Blocks`) | PYPOST-1647 |
| `DCF-2b` | is blocked by (`Blocks`) | `DCF-2a` |
| `DCF-1`, `DCF-3`, `DCF-4`, `DCF-5`, `DCF-6`, `DCF-2b` | relates to | `DCF-7` |
| `DCF-4` | relates to | PYPOST-1652, PYPOST-1569 |
| `DCF-2b`, `DCF-4`, `DCF-5` | relates to | PYPOST-1626 |
| `DCF-6`, `DCF-2b` | relates to | PYPOST-1655 |
| `DCF-3` | relates to | PYPOST-1660, PYPOST-1661 |

### Step 4 Jira Procedure (orchestrator)

Follow the `jira-create-issue` skill flow. All writes happen in Step 4 only, by the orchestrator.
The MCP hardstop of `AGENTS.md` applies: if the Jira MCP is down or fails authentication, stop
and report. Do not bypass.

1. **Estimate:** launch read-only estimation subagents in parallel (draft mode,
   `_shared/story-points.md`), one per child, in the table order. Pass the summary, the composed
   description, type `Debt`, priority `High`, labels, parent `PYPOST-1648`, repo `/home/src`, and
   the related artifacts (`10-requirements.md`, this file, and the target module). Accept only
   1, 2, 3, 5, or 8. An 8 requires the rationale to be copied into the description (AC-2). A 13
   means re-splitting here before creating anything.
2. **Create (per child, as each estimate returns, in table order):** call `jira_create_issue`
   with `issue_payload` carrying `fields`:
   - `project.key = PYPOST`;
   - `issuetype.name = Debt`;
   - the exact summary;
   - an ADF `description` (headings per § Child Issue Content);
   - `priority.name = High`;
   - `labels = ["audit", "code-quality", "tech-debt"]`;
   - `parent.key = PYPOST-1648`;
   - `customfield_10016 = <SP>`.

   Never use `jira_batch_create_issues`. Add an estimation worklog on the new key
   (`role: estimation`) when `tokens_used > 0`.
3. **Verify each create** with `jira_get_issue` immediately: `parent.key == PYPOST-1648`,
   `customfield_10016` set, the type, the labels, and the priority. If `parent` is missing, call
   `jira_link_issue_parent` once and re-verify. If verification still fails, stop. Do not write
   unverified keys anywhere.
4. **Substitute keys:** after `DCF-7` and `DCF-2a` exist, their real keys replace the `DCF-7` /
   `DCF-2a` placeholders in later descriptions. Creating in table order makes this possible.
   Earlier descriptions that name `DCF-7` already have the key, because `DCF-7` is created
   first. The one forward reference is `DCF-2a`, whose description names `DCF-2b`, created after
   it. After `DCF-2b` exists, call `jira_update_issue` on `DCF-2a` to replace the `DCF-2b`
   placeholder, then re-verify `DCF-2a` with `jira_get_issue`.
5. **Sprint:** call `jira_add_issues_to_sprint` with `sprint_id = 2133` and
   `{"issues": [<keys in table order>]}`. Verify that `customfield_10020` of each key contains
   id `2133`.
6. **Links (best effort):** `jira_update_issue` on `DCF-2b` with this payload:

   ```json
   {"update": {"issuelinks": [{"add": {
     "type": {"name": "Blocks"},
     "inwardIssue": {"key": "<blocker>"}}}]}}
   ```

   Verify through `jira_get_issue` that the link shows `inwardIssue.key` equal to
   the blocker with type `Blocks`. Use `Relates` for the soft rows. On rejection, record it in
   the roadmap and do not retry with alternative payloads. The descriptions remain authoritative.
7. **Final JQL (AC-6),** run and recorded in `00-roadmap.md` with counts:
   - `project = PYPOST AND parent = PYPOST-1648 AND key != PYPOST-1672 AND sprint = 2133`
     must return exactly the 8 created keys;
   - `project = PYPOST AND parent = PYPOST-1648 AND key != PYPOST-1672 AND (sprint != 2133 OR
     sprint is EMPTY OR cf[10016] is EMPTY)` must return 0.
8. **Notes:** write `ai-tasks/PYPOST-1648/decomposition-notes.md` (precedent layout: epic
   overview, slicing strategy, child table with real keys, SP, and dependencies, per-child scope
   and AC, the coordination list, and the execution order). Then update the Step 4 sub-items in
   `ai-tasks/PYPOST-1672/00-roadmap.md` with the keys, SP, sprint verification, and JQL results.
9. **Gates:** `make lint` and `make verify-ai-tasks` (`make check` at commit).

## Q&A

**Q: Why not drop `DCF-7` and accept FR-9's "unverifiable" fallback?**
A: Then none of the six children could prove the epic's AC-1, and the epic could never close on
evidence. A 3 SP stdlib script with a calibration set is cheaper than six unverifiable closures.
Because `DCF-7` runs first, the fallback becomes an exception rather than the norm.

**Q: Does splitting `DCF-2` break "one function, one child" (FR-1)?**
A: No. Only `DCF-2b` changes `_monitor_loop`. `DCF-2a` contains no production change. It is the
FR-10 pre-refactor test slice, pulled forward because the refactor is blocked outside the sprint
and the same tests de-risk PYPOST-1647.

**Q: What if PYPOST-1647 is still open when sprint 2133 closes?**
A: `DCF-2b` stays open and blocked, and its description tells the sprint runner to skip or
escalate it (NFR-3). Carrying it over is a sprint-close decision, not this task's. AC-5 is met
because the child is created in sprint 2133.

**Q: Why are children ordered before PYPOST-1626 rather than after?**
A: 1626 is unscheduled. Co-located helpers make its split a move of a contiguous block, and
decomposing first shrinks the functions 1626 has to relocate. Either order works under D-6.

**Q: Why `High` for the test-only `DCF-2a` and the tooling-only `DCF-7`?**
A: FR-8 allows `Medium` for tooling only. Both children are prerequisites on the critical path of
`High` refactors, and `DCF-2a` also protects the `High` PYPOST-1647. Lowering their priority
would let the sprint runner order them after the work they enable.

**Q: Is any `doc/dev/` change needed for this task?**
A: No. `DCF-7` documents its own make target. This task's durable record is
`ai-tasks/PYPOST-1648/decomposition-notes.md`.
