# PYPOST-1620: Audit Report — Dependencies and Supply Chain

| Field | Value |
| --- | --- |
| Audit commit | `87155c138409e6ba91dc8ed1d91db48dd1d456e7` (detached `HEAD`, unmodified tree) |
| Run date | `2026-12-09`, `make` runs `08:57`–`09:07` UTC (per-run times in `E-7`) |
| Requirements / design | [10-requirements.md](10-requirements.md) (`FR-1`–`FR-14`, `AC-1`–`AC-15`), [20-architecture.md](20-architecture.md) (Phases 0–15, `M-1`–`M-23`, `S-1`–`S-8`) |
| Evidence tables | [31-audit-evidence.md](31-audit-evidence.md) (`E-1`–`E-7`) |
| Baseline | `PYPOST-691` ([30-audit-report.md](../PYPOST-691/30-audit-report.md), `2026-06-12`) |
| Scope | Declarations, locks, pinning, outdated and unused packages, advisories, optional groups, licenses, CI and Dependabot, packaging and wheel content, build reproducibility, supply-chain documents, `PYPOST-691` delta |
| Method | `make` targets on the `AC-12` allowlist through `td-log`; guarded read-only stdlib scanners outside the repository; full reading; read-only `git` |

## 1. Executive Summary

**Verdict: the supply chain is not under control at `87155c13`.** The `PYPOST-691` follow-ups added
the right artifacts: pins, three locks, a CVE gate, a license inventory, Dependabot, SHA-pinned
actions, and `pyproject.toml`. But several of them no longer govern what is installed, tested, or
shipped. Every supply-chain gate that `make` offers failed in this run, except `check-lock-otel`.

**Gate results** (one run each, UTC times in `E-7`):

| Gate | Exit | Result |
| --- | ---: | --- |
| `make security-audit` | `2` | **`31` advisory rows (`27` distinct IDs) in `5` production-lock packages**: `certifi`, `cryptography`, `mcp`, `pyjwt`, `urllib3` |
| `make check-lock` | `2` | Production lock stale: the fresh resolution has `53` packages vs `52` committed, `24` pins changed, `lazy-importer` added |
| `make check-lock-dev` | `2` | Dev lock stale, `14` pins changed (`PYPOST-1567`) |
| `make check-lock-otel` | `0` | Pass |
| `make check-package-data` | `2` | Wheel lacks `pypost/ui/{models,views,workers}/__init__.py` (`PYPOST-1474`) |
| `make check-license-inventory` | `2` | The generator raised: `3` locked packages (`backports-tarfile`, `importlib-metadata`, `zipp`) are not installed on the local Python `3.13` |
| `make test` (baseline) | `2` | `513` files: `495` passed, `11` failed, `7` skipped; all `11` in the expected `PYPOST-1619` set, all reproduced on re-run; **`0` new failures** |
| `make lint`, `make typecheck`, `make verify-ai-tasks`, `make help` | `0` | Pass |

**Top findings** (`34` active findings: **`6` P0, `7` P1, `16` P2, `5` P3**, plus `F-P1-002`
withdrawn in review round 1; § 16):

1. **Known vulnerabilities with published fixes in shipped runtime packages**
   (`F-P0-001`–`F-P0-005`).
   `cryptography==48.0.1` is an exact direct pin, so every install gets it. The `make` target prints
   no advisory text, so plausible use is `unknown` and is graded as plausible (design refinement 4).
2. **The installed GUI cannot start from a wheel** (`F-P0-006`). `pypost/ui/styles/` and
   `pypost/ui/theme/` have no `__init__.py`, and the explicit setuptools package list (since
   `eddb7198`, `PYPOST-1348`) leaves them out. `main_window.py:31` imports
   `pypost.ui.styles.style_manager` at module level, so `pypost` and `pypost-agent-ui-mcp` fail at
   import. This is in addition to `PYPOST-1474`. Editable installs, the only documented path, are
   not affected.
3. **No install path uses a lock** (`F-P1-003`). `make install`, `venv-test`, `venv-otel`, all `7`
   CI install steps, and an end-user `pip install` resolve `pyproject.toml` ranges. The Phase 2
   install kept `16` runtime versions that differ from `requirements.txt` (for example `mcp`
   `1.30.0` vs `1.29.0`). So the advisory scan and the license inventory describe a lock that
   nothing installs.
4. **The lock gates check upstream state, not the repository** (`F-P1-004`). `check-lock*` compare
   the committed lock with a fresh resolution, so they turn red on any upstream release. The
   production lock is red now, not only the dev lock (`PYPOST-1567`). `make lock` (no `--upgrade`)
   cannot clear the drift.
5. **The license gate measures the local environment** (`F-P1-005`). It is red on Python `3.13`,
   and the committed CSV already disagrees with the lock (`uvicorn` `0.52.3` vs `0.52.4`).
6. **A CI job with a secret runs unpinned inputs** (`F-P1-008`). `jira-mcp-live-smoke` exposes
   `JIRA_CREDENTIALS` in the job environment to a range-based `pip install` and unversioned
   `apt-get` packages.
7. **Supply-chain documents drift.** `43` of `156` checked claims (`28%`) are Inaccurate (§ 14).

**`PYPOST-691` scorecard** (§ 15): of `12` follow-ups, **`6` Resolved, `3` Partially resolved,
`3` Regressed, `0` Not addressed**. Regressed:

- `R-P2-001` (`PYPOST-779`) and `R-P2-002` (`PYPOST-780`): the installs that used the locks were
  switched to ranges by `021ae9a9` (`PYPOST-806`).
- `R-P3-001` (`PYPOST-785`): namespace package discovery was replaced by an incomplete explicit
  list in `eddb7198`.

Every `PYPOST-691` Jira status is `Done`; Jira status never decides a delta state.

**Capability gaps** (no `make` target; results `Unverifiable — no make target`): `CG-1`–`CG-6` as
seeded, plus `CG-7` (advisory detail for plausible use) and `CG-8` (tool version report) (§ 17.2).

### 1.1 Jira scope coverage map

| Jira item | Jira phrase | Requirement | Report section |
| --- | --- | --- | --- |
| Scope (1) | `pyproject.toml`, `requirements*.txt` / lockfiles | `FR-1` | § 5, `E-1` |
| Scope (1) | lockfiles (`make check-lock`), version pinning | `FR-2` | § 6, `E-2` |
| Scope (1) | outdated or unused packages | `FR-3` | § 7 |
| Scope (2) | Security advisories (`pip-audit`) | `FR-4` | § 8 |
| Scope (2) | optional dependency groups (OpenTelemetry, dev) | `FR-5` | § 9 |
| Scope (2) | license compliance (including PySide6 LGPL) | `FR-6` | § 10, `E-4` |
| Scope (3) | GitHub Actions / CI pinning | `FR-7` | § 11, `E-3` |
| Scope (3) | packaging metadata (`check-package-data` wheel inventory) | `FR-8` | § 12, `E-5` |
| Scope (3) | build reproducibility | `FR-9` | § 13 |
| Context | Supply-chain documentation accuracy | `FR-10` | § 14, `E-6` |
| Context | `PYPOST-691` baseline delta | `FR-11` | § 15 |
| Deliverable 1 | Findings in `ai-tasks/PYPOST-1620/` | `FR-13`, `FR-14` | § 1–16, § 19 |
| Deliverable 2 | Follow-up Jira issues for remediation | `FR-12` | § 17, § 18 |

## 2. Scope, Non-Goals, and Boundaries

**In scope** (from [10-requirements.md](10-requirements.md) "In Scope"):

- Declarations: `pyproject.toml` and the three `requirements*.in` files.
- Locks: `requirements.txt`, `requirements-dev.txt`, `requirements-otel.txt`.
- Usage: imports in `pypost/`, `scripts/`, and `tests/`, plus tool invocations.
- Advisories, licenses (`LICENSE`, `LICENSES/transitive.csv`, `doc/dev/licensing.md`), and CI:
  `.github/workflows/test.yml`, the composite action, `dependabot.yml`.
- Packaging (`check-package-data`, wheel content model) and build reproducibility.
- The supply-chain documents and the `PYPOST-691` delta.

**Non-goals:**

- No edits to code, tests, scripts, build files, locks, inventory, CI, or `doc/`; no regeneration
  targets.
- No legal opinion (questions go to `PYPOST-810`), no exploit research, no GitHub-side settings,
  no binary distribution work.

**Read-only rules held** (§ 3.4):

- Every `git status --porcelain` capture equals the Phase 0 baseline.
- `git diff --stat` is empty.
- The `sha256sum` of `requirements*.txt`, `requirements*.in`, `pyproject.toml`,
  `LICENSES/transitive.csv`, and `ai-tasks-artifacts-baseline.json` is unchanged.

**Coordination boundaries** (keys are cross-referenced, not re-ticketed; open status is confirmed
by the orchestrator through the § 17.3 ledger):

| Source | Keys | Owned here | Handling in this report |
| --- | --- | --- | --- |
| `PYPOST-1613` | `PYPOST-1621`–`1626` (`1621`: decouple core from PySide6) | Dependency footprint only | Coordination only |
| `PYPOST-1614` | `PYPOST-1627`–`1634`; excluded CVE and license scanning | All advisory and license scanning | § 8, § 10 |
| `PYPOST-1615` | `PYPOST-1635` (`make-install-smoke`, local vs CI gaps), `1640` (`uv` in fast suite), `1644` | Supply-chain gate parity not named in `1635` | § 11.3 |
| `PYPOST-1616` | `PYPOST-1646`–`1657` | Nothing deferred | — |
| `PYPOST-1617` | `PYPOST-1658`–`1669`; `1667` wire or retire OTel | OTel extra lock, advisory, license coverage | § 9 |
| `PYPOST-1618` | `PYPOST-1678`–`1693` | Nothing deferred | — |
| `PYPOST-1619` | `PYPOST-1694`–`1704`; `1699` Markdown gates | Content accuracy of supply-chain docs | § 14 |
| Open issues | `PYPOST-1474`, `1385`, `1567`, `1270`–`1274`, `1276`, `1277`, `1307` (`1275` is Done and unrelated; Step 7, ledger `J-14`) | Different defects only | § 6, § 10, § 12 |

## 3. Gate Results, Network, Triage, and Integrity

### 3.1 Preflight

| Check | Result |
| --- | --- |
| Audit commit | `git rev-parse HEAD` = `87155c13…`; equals the Step 1 and Step 2 commit (no drift to explain) |
| Integrity baseline `G-0` (`08:57:07Z`) | Porcelain `?? ai-tasks/PYPOST-1620/`, `?? ai-tasks/sprint-2129/`; `git diff --stat` empty; `9` `sha256sum` values recorded (appendix `H.2`) |
| Git-ignored build state at `G-0` | `build/` exists, **pre-populated**: `build/lib/pypost/ui/styles/` (`custom_style.py`, `style_manager.py`, `ui_tokens.py`) and `build/lib/pypost/ui/theme/json_syntax_theme.py`, directories dated `2026-10-09 23:13`, file contents dated `2026-08-02` to `2026-09-02`; `pypost.egg-info/` from `2026-12-06` |
| Stamp guard (`M-2`), before `test`, `lint`, `typecheck`, `verify-ai-tasks`, and `check-package-data` | Python `3.13.5`; `.venv/.initialized-3.13` `2026-10-10 13:28`; `.venv/.venv-test-3.13` `2026-12-04 14:39:13`, `.venv/.venv-otel-3.13` `2026-12-04 14:39:19`; `pyproject.toml` `2026-10-15 13:13` → **PASS** each time (appendix `H.3`) |
| `make help` | Exit `0`; target oracle for § 17.2 (no target for outdated, dev or OTel advisories, unused imports, wheel listing, SBOM, install-vs-lock, advisory detail, tool versions) |

### 3.2 `make` runs

All `22` runs went through `td-log run test --task PYPOST-1620 -- make <target>` in the design
order:
`help`; `test`; `11` `test PYTEST_ARGS=…` re-runs; `lint`, `typecheck`, `verify-ai-tasks`;
`check-lock`, `check-lock-dev`, `check-lock-otel`; `check-package-data`; `security-audit`;
`check-license-inventory`. The end-of-step `lint` and `verify-ai-tasks` are recorded in § 3.5.
Full digest with start and end times: `E-7`.

| Target | Start (UTC) | Exit | Class (`M-5` / Pass-Fail) | Network |
| --- | --- | ---: | --- | --- |
| `help` | `08:57:23` | `0` | Pass | Not needed |
| `test` | `08:57:31` | `2` | Fail: `11` files | Available (`Resolved 49 packages` inside the lock test) |
| `test PYTEST_ARGS=…` ×`11` | `09:03:54`–`09:04:33` | `2` each | Each failing file failed again | Available for the lock-test re-run |
| `lint` | `09:04:54` | `0` | Pass (`408` accepted legacy test-lint occurrences; flake8 clean; `17` Markdown files, `19` link files) | Not needed |
| `typecheck` | `09:05:04` | `0` | Pass (`175` known errors baseline); not graded | Not needed |
| `verify-ai-tasks` | `09:05:05` | `0` | Pass (`561` completed tasks, `2` grandfathered gaps) | Not needed |
| `check-lock` | `09:05:11` | `2` | **Drift**: `check-lock: requirements.txt is stale relative to requirements.in` | Available (`Resolved 53 packages in 3.05s`) |
| `check-lock-dev` | `09:05:16` | `2` | **Drift**: stale message | Available (`Resolved 49 packages`) |
| `check-lock-otel` | `09:05:18` | `0` | Pass | Available (`Resolved 4 packages`) |
| `check-package-data` | `09:05:28` | `2` | Fail: `wheel missing required members: pypost/ui/models/__init__.py, …views…, …workers…` | Available (isolated build dependencies installed) |
| `security-audit` | `09:05:43` | `2` | Fail: `Found 31 known vulnerabilities in 5 packages` | Available (install + advisory service) |
| `check-license-inventory` | `09:06:50` | `2` | Fail: `ValueError: requirements.txt lists 52 packages but inventory matched 49; missing: backports-tarfile, importlib-metadata, zipp` | Available (install) |

**Exit-code note:** `make` itself exits `2` whenever a recipe fails, so the `Makefile` contract
"exit `1` = stale, exit `2` = compile failed after `3` attempts" (`Makefile:70`, `:84`) can be
read only from the message. In both the baseline lock test and run 18, the inner
`make check-lock-dev` printed the **stale** message (`E-7.5`), so it was drift. `PYPOST-1619`
recorded the same exit `2` as "compile failed"; that classification does not hold for this run.
This is part of `F-P1-004`.

**Network:** every network-dependent target reached its upstream, so no result is
`Not run — network unavailable`.

### 3.3 Failing-test triage (`AC-13`, `M-1`)

Baseline: `make test` exit `2`; `513` files, `495` passed, `11` failed, `7` skipped; wall
`319.6 s`; on the unmodified base commit `87155c13`. Each failing file was re-run once with its
failing node IDs (or the file, for native crashes without a node line). Every re-run failed again
with the same error. **Flaky in this run: `0`. New failures: `0`.**

| Test file | Failing node IDs | Failure excerpt (baseline) | Re-run | Expected set (`PYPOST-1619`) | Key |
| --- | --- | --- | --- | --- | --- |
| `tests/test_bundled_examples_packaging.py` | `tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples` | `AssertionError: package set differs: {'pypost.ui.workers', 'pypost.ui.models', 'pypost.ui.views'}` | Failed | Yes | `PYPOST-1474` |
| `tests/test_makefile_install_seed_contract.py` | `tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory` | `incomplete committed install seed: ['pypost/ui/models/__init__.py', …views…, …workers…]` | Failed | Yes | `PYPOST-1474` |
| `tests/test_lockfile_verification.py` | `tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift` | `make check-lock-dev` exit `2`; stderr `check-lock-dev: requirements-dev.txt is stale …` (drift) | Failed (stale again) | Yes | `PYPOST-1567` |
| `tests/test_solid_audit_baseline.py` | `tests/test_solid_audit_baseline.py::TestSolidAuditBaseline::test_markdown_snapshot_matches_current_metrics` | Snapshot row `395` vs measured `399` | Failed | Yes | `PYPOST-1554` |
| `tests/test_pypost_1077_verification_artifacts.py` | `tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates` | `recorded LOC 1300 != discovered LOC 822` | Failed | Yes | `PYPOST-1554` |
| `tests/test_pypost_1287_failing_repro.py` | `tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery` | Inventory LOC `1300` vs `822` | Failed | Yes | `PYPOST-1475` (closer owner, ledger `J-6`), `PYPOST-1554` |
| `tests/test_env_dialog.py` | File-level native crash (no node line) | Exit `-11` (segmentation fault) | Failed, exit `-11` | Yes | `PYPOST-1636` |
| `tests/test_tabs_presenter_response_display.py` | File-level native crash (no node line) | Exit `-6` (`Fatal Python error: Aborted`) | Failed, exit `-7` (`Bus error`) | Yes | `PYPOST-1636` |
| `tests/test_response_search_flow_integration.py` | `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_enter_key_finds_next_match`; `…::test_new_response_clears_search_via_display_response`; `…::test_type_and_next_button_updates_match_counter`; `…::test_typed_query_with_no_matches` | `RuntimeError: libshiboken: Internal C++ object … already deleted` | Failed | Yes | `PYPOST-1636` |
| `tests/test_hidden_fields_syntax_validation_repro.py` | `tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles`; `tests/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip` | `ToolTipRole lacks errorish wording plus a supported-form example` | Failed | Yes | `PYPOST-1566` |
| `tests/test_mcp_process_autorestart_repro.py` | `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart` | `OSError: [Errno 98] Address already in use` | Failed | Yes | `PYPOST-1553` |

**Comparison with the expected set.** All `11` observed files are among the `14` recorded by
`PYPOST-1619`. The other `3` passed in this baseline run:

- `tests/test_mcp_process_reconfigure_repro.py` (`PYPOST-1552`)
- `tests/test_mcp_process_resource_limits_repro.py` (`PYPOST-1639`)
- `tests/test_collection_import_profile.py` (`PYPOST-1338`, `PYPOST-1318`)

All three were recorded as flaky (`1/2`) by `PYPOST-1619`, so their passing is consistent with
that record. No failure needs a new `Debt` issue. Every row is `NON-BLOCKER — pre-existing`, linked
by node ID or file to its key. The orchestrator confirmed every key open (To Do) in Step 7 through
ledger rows `J-1`–`J-12`; `J-6` also found `PYPOST-1475` (dialog audit LOC inventory), a closer
owner for that file. Supply-chain evidence from these failures:

- The lock test is evidence for § 6.
- The two `PYPOST-1474` tests are evidence for § 12.

The native crashes overwrote the git-ignored core dump `/home/src/core` (modified `09:04:37`).
It was not read, deleted, or committed.

### 3.4 Integrity captures

| Capture point | Result |
| --- | --- |
| Before and after each of the `22` `make` runs (`git status --porcelain`) | Equal to `G-0` every time (`E-7`, column `G0 after`) |
| Leftover `requirements*.txt.check` / `.body` / `.check.body` | None before or after any run; nothing removed |
| `build/`, `pypost.egg-info/` around `check-package-data` | `build/lib/pypost/ui/styles` and `theme` unchanged (still `2026-10-09`); `build/bdist.linux-aarch64` and all `pypost.egg-info/*` rewritten at `09:05:33` (`E-7.6`) → the run built on a **pre-populated `build/`, not a clean build** |
| `.venv` after Phase 2 | Only `pypost-0.1.0` re-installed (editable); stamps touched `09:06:55` (newer than `pyproject.toml`; later runs install nothing) |
| Scanner sessions | `git status --porcelain` before and after each equals `G-0`; guard probe blocked repository writes, sockets, and non-`git` subprocesses (appendix `H.4`) |
| End of Phase 15 | `git diff --stat` empty; `sha256sum` values equal `G-0`; only `ai-tasks/PYPOST-1620/` changed (§ 3.5) |

### 3.5 End-of-step gates

Recorded after the report was written (runs 23–24) and after review fix round 1 (runs 25–26), each
after a passing stamp guard:

| Run | Target | Start (UTC) | End (UTC) | Exit | `G0` after |
| ---: | --- | --- | --- | ---: | --- |
| 23 | `lint` | `09:27:42` | `09:27:51` | `0` | yes |
| 24 | `verify-ai-tasks` | `09:27:52` | `09:27:53` | `0` | yes |
| 25 | `lint` (review round 1) | `09:42:48` | `09:42:56` | `0` | yes |
| 26 | `verify-ai-tasks` (review round 1) | `09:42:58` | `09:42:58` | `0` | yes |

`lint`: test lint `408` accepted legacy occurrences, flake8 clean, `17` Markdown files, `19` link
files. `verify-ai-tasks`: `561` completed tasks, `2` grandfathered gaps.

## 4. Methodology and Coverage Honesty

### 4.1 Methods and scanners

Methods `M-1`–`M-23` are applied as defined in [20-architecture.md](20-architecture.md). Scanners:

- **Source and runtime:** sources under `/tmp/claude-501/s/111847176385/scratchpad/p1620/scan/`,
  run with `python3 -I -B` (stdlib only).
- **Guard:** an audit-hook guard blocks writes outside `…/p1620/out/`, sockets, and every
  subprocess except read-only `git --no-optional-locks`.
- **Reproducibility:** sources are verbatim in appendix `G` and command lines in appendix `H`.

`S-3` (reserved in the design for the install-log parser) also parses the fresh-resolution output
of the `check-lock*` logs. That output is printed by the allowed targets, so this is a parse of
`make` output, not a new check.

| Scanner | Purpose | Self-check | Result |
| --- | --- | --- | --- |
| `S-1` | Declarations, locks, `# via` chains, pin style | `SC-1` pins `52`/`49`/`4` and hashes `0`/`0`/`0` vs `grep` | **Pass** (equal) |
| `S-1` | — | `SC-2` verbatim `_production_package_names` | **Pass** (`52` = `52`, identical set) |
| `S-2` | Third-party imports per tree; tool invocations; import-name → distribution map | `SC-3` fixture (`import a.b`, `from c import d`, relative, `TYPE_CHECKING`, guarded, lazy, `importlib.import_module`) | **Pass** (exactly `a`, `c` module; `tconly` type-checking; `maybe` guarded; `lazymod` lazy; `e` dynamic) |
| `S-3` | Gate logs: fresh resolutions, install versions, advisory rows | Cross-check: advisory rows `31` = pip-audit summary `31`; install logs of both Phase 2 runs identical | **Pass** |
| `S-4` | CI jobs and steps | `SC-4` jobs `10`, `uses:` `28` vs `grep` | **Pass** |
| `S-5` | License rows | `SC-5` rows `52` = `wc -l` − 1; CSV round-trip identical | **Pass** |
| `S-6` | Packaging model, resource loads, excluded modules, entry-point import closure | `SC-6` verbatim `required_members` (`33` members) ⊆ model + `PYPOST-1474` packages | **Pass** (difference = exactly the `3` `PYPOST-1474` `__init__.py`) |
| `S-6` | — | `SC-7` fixture (`Path(__file__)`, `glob("*.qss")`, `open()`, `QIcon(":/…")`) | **Pass** (`4` records, right kinds) |
| `S-7` | Documentation claim candidates | — (candidates only; every in-scope line read) | `198` candidates |
| `S-8` | Landed-fix history | `SC-8` `git log --grep` counts vs the Step 2 table | **Pass** (equal) |

Two scanners needed fixes before their numbers were used. `S-2` first treated sibling modules as
first-party for `pypost/`: `keyring.py` shadowed the third-party `keyring`. `S-4` first missed a
single-line `run: pip-audit`. Both were corrected and re-run before use (appendix `H.5`).

### 4.2 Coverage table

Counts are checks (rows), not findings. "`make`" = from an allowed target's output; "Inspection" =
read-only repository inspection or scanner; "`Unverifiable — no make target`" points to a
`CG-n`; "Network" = `Not run — network unavailable`.

| Check | Via `make` | Via inspection | `Unverifiable — no make target` | `Not run — network unavailable` |
| --- | ---: | ---: | ---: | ---: |
| `FR-1` inventory (`24` declared, `105` pins) | `105` fresh-resolution and `94` install-log versions (`94` names; both Phase 2 logs identical) | `24` declarations, `105` pins, `0` mismatches | `0` | `0` |
| `FR-2` lock gates, install sources, hashes, Python, Dependabot | `3` lock gates, `1` install log | `11` install paths, `3` hash counts, `7` Python rows, Dependabot config | `1` (install = lock gate, `CG-6`) | `0` |
| `FR-3` outdated, unused, undeclared | `24` within-range "fresh" versions (`E-1`) | `24` unused checks, `17` imported modules | `24` latest-release and end-of-support rows (`CG-1`); gate-level unused check (`CG-3`) | `0` |
| `FR-4` advisories | `52` production pins scanned, `31` rows | CI job comparison, suppression search | `3` sets: dev, OTel, build system (`CG-2`); plausible use of `27` IDs (`CG-7`) | `0` |
| `FR-5` optional groups | `check-lock-otel`, `check-lock-dev` | `2` extras × `6` checks | advisory status of both extras (`CG-2`) | `0` |
| `FR-6` licenses | `check-license-inventory` | `52` rows, `4` uninventoried, obligations | built `METADATA` (`CG-4`); SBOM (`CG-5`) | `0` |
| `FR-7` CI | — | `10` jobs, `65` steps, `28` `uses:` (`24` third-party SHA-pinned, `4` local composite), `8` apt packages | `0` | `0` |
| `FR-8` packaging | `check-package-data` | `24` dirs, `345` files, `65` load sites, `3` entry points | wheel member list and built `METADATA` (`CG-4`) | `0` |
| `FR-9` reproducibility | Phase 1–2 logs | `10` input rows, `6` path verdicts | wheel-to-wheel comparison (`CG-4`); local `uv` version (`CG-8`) | `0` |
| `FR-10` documentation | — | `156` claims | `0` (`13` claims Unverifiable for other reasons) | `0` |
| `FR-11` delta | gate outputs as evidence | `12` + `10` rows, growth, git history | `0` | `0` |

### 4.3 Exhaustive coverage contract

| Set | Size | Covered |
| --- | ---: | --- |
| Declared dependencies (runtime, `dev`, `otel`, build system) | `24` | `24` of `24` (`E-1`) |
| Lock pins / names | `105` / `97` | `105` of `105` (`E-2`) |
| Install paths | `3` `make` + `7` CI + `1` end-user | `11` of `11` (§ 6.3) |
| CI jobs | `10` | `10` of `10` (`E-3.1`) |
| CI steps (workflow + composite) | `64` + `1` | `65` of `65` (`E-3.2`) |
| Action references (`uses:` lines) | `28` (`24` third-party + `4` local composite at `test.yml:27`, `:110`, `:260`, `:295`) | `28` of `28` |
| Apt packages | `8` | `8` of `8` |
| License inventory rows | `52` | `52` of `52` (`E-4`) |
| Shipped packages not inventoried | `4` (`3` OTel + `lazy-importer` in the fresh resolution) | `4` of `4` (`E-4.1`) |
| `pypost/` directories with tracked files / non-`.py` files | `24` / `12` | `24` of `24`, `12` of `12` (`E-5.1`, `E-5.2`) |
| Runtime resource-load sites | `65` | `65` of `65` (`E-5.3`) |
| `package-data` patterns / `[project.scripts]` | `5` / `3` | `5` of `5`, `3` of `3` (§ 12) |
| Third-party top-level imports in `pypost/` | `17` | `17` of `17` (§ 7) |
| Supply-chain claims (`FR-10` documents) | `156` (from `198` candidates plus full reading) | `156` of `156` (`E-6`) |
| `PYPOST-691` follow-ups / re-checked findings | `12` + `10` | `22` of `22` (§ 15) |
| Failing test node IDs (Phase 0) | `13` node IDs + `2` file-level crashes in `11` files | `11` of `11` files re-run (§ 3.3) |
| Capability gaps | `8` | `8` of `8` owned (§ 17.2) |

### 4.4 Deviations from the design

| ID | Deviation | Justification | Effect on results |
| --- | --- | --- | --- |
| `DV-1` | `S-3` also parses the `check-lock*` fresh-resolution output and the `pip-audit` table, not only the install log | Both are printed by allowed targets; parsing them avoids hand transcription | None; adds the `Fresh` columns in `E-1`/`E-2` |
| `DV-2` | `SC-6` loads the verbatim `required_members` function with a minimal stdlib `yaml` shim | `scripts/check_package_data.py` imports `yaml` at module level and the scanners are stdlib-only (`python3 -I`); the function body itself does not use `yaml` | None; the function text is unchanged (appendix `G`) |
| `DV-3` | Re-runs grouped per file: one `make test PYTEST_ARGS=…` per failing file with all its failing node IDs, or the file for native crashes | Native crashes print no node ID; grouping keeps one capture pair per file | `11` re-runs instead of `13` node-level runs plus `2` file runs; every node re-ran |
| `DV-4` | Extra guard probe (`scan/guard_probe.py`) before the scanners | Shows the audit hook blocks writes, sockets, and non-`git` subprocesses | None (appendix `H.4`) |
| `DV-5` | No separate `guard.sh` call directly before the three `check-lock*` runs | Not required by `M-2`, which names `test`, `lint`, `typecheck`, `verify-ai-tasks`, and `check-package-data`; the guard 6 s earlier passed and nothing in between touches `.venv` (appendix `H.3`) | None; stamps unchanged until `09:06:55` |
| `DV-6` | Capability gaps `CG-7`, `CG-8` added | Found during execution (§ 17.2) | Two more `Unverifiable — no make target` rows |
| `DV-7` | Report generators `gen/claims.py`, `gen/findings.py`, `gen/gen_evidence.py`, `gen/gen_tail.py` (scratchpad) rendered `E-1`–`E-7` and § 16–19; in the first render `gen_tail.py` also re-read the `9` integrity files for the `sha256` re-check (appendix `H.2`) without the audit-hook guard | Rendering tables from scanner output avoids hand transcription; the reads were read-only hashing of tracked files | None; sources added to appendix `G`; both renderers now start with the guard block and were re-run under it in review round 1. Step 5 then rewrapped prose and rounded two `E-6` shares by hand (`40-code-cleanup.md`), so these regions no longer equal a fresh render. Step 7 applied the Jira ledger results by hand (§ 2, § 3.3, § 10.2, § 11.3, § 16, § 17, appendix `I`; `60-tech-debt.md`) |

## 5. Dependency Inventory (`FR-1`)

Full per-package rows: `E-1` (`24` declared packages and every transitive lock entry, with
declaration in both files, pin style, locked, fresh, and installed versions, purpose or `# via`
ancestors, and license).

| Set | Source | Direct | Exact `==` | Compatible range | Unbounded | Lock | Locked pins | Hashes |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| runtime | `pyproject.toml:15`–`27`, `requirements.in` | `11` | `9` | `2` (`pydantic>=2.11,<3`, `mcp>=1.27,<2`) | `0` | `requirements.txt` | `52` | `0` |
| `dev` | `pyproject.toml:30`–`41`, `requirements-dev.in` | `10` | `0` | `10` (for example `pip-audit>=2,<4`, `pip-licenses>=5,<6`) | `0` | `requirements-dev.txt` | `49` | `0` |
| `otel` | `pyproject.toml:42`–`45`, `requirements-otel.in` | `2` | `2` | `0` | `0` | `requirements-otel.txt` | `4` | `0` |
| build system | `pyproject.toml:2` | `1` (`setuptools>=64`) | `0` | `0` | `1` (no upper bound) | none | — | — |

- **Declarations agree.** `pyproject.toml` and the three `.in` files match name for name,
  constraint for constraint, and in order (`0` mismatches; `tests/test_pyproject.py` enforces it).
- **Distinct locked names:** `97` across `105` pins. `7` names appear in more than one lock
  (`typing-extensions` in all three); `5` of them disagree (§ 6.4).
- **Shipped surface:** runtime `52` locked packages plus the optional `otel` overlay (`4`). The
  `dev` set is contributor-only. Every runtime package is shipped to users by `pip install`.
- **Undeclared direct use:** `5` third-party top-level modules are imported by `pypost/` code but
  only arrive transitively (§ 7.3).

## 6. Pinning and Lock Files (`FR-2`)

### 6.1 Lock gates

| Target | Exit | Committed / fresh count | Changed pins (fresh vs committed) | Classification |
| --- | ---: | --- | ---: | --- |
| `check-lock` | `2` | `52` / `53` | `24`, plus `lazy-importer 0.1.0` added | **Drift** (stale message) |
| `check-lock-dev` | `2` | `49` / `49` | `14` | **Drift** (stale message), `PYPOST-1567` |
| `check-lock-otel` | `0` | `4` / `4` | `0` | Pass |

Every `check-lock*` target writes a new `.check` file and resolves `*.in` **from scratch** against
the live index (`Makefile:59`–`151`). So "stale" means "upstream published something", not "the
repository changed". The input files have not changed since the last lock refresh (`git log`,
`S-8`). Consequences:

- **The gates go red with no repository change.** The production gate is red now
  (`E-7.5`); `PYPOST-1567` records only the dev gate. The pinned `uv` 0.11.31 removes
  resolver-version drift, not index drift.
- **The documented fix cannot clear it.** `make lock` and `make lock-otel` run without
  `--upgrade` (`Makefile:57`, `:122`) and keep existing transitive pins. A fresh resolution moves
  them. `make lock-dev` already has `--upgrade` (`Makefile:90`), for exactly this reason
  (`setup.md:111`–`115`).
- **Exit codes collapse.** GNU `make` returns `2` for both "stale" (recipe `exit 1`) and
  "compile failed" (recipe `exit 2`), so callers must parse the message (§ 3.2).
- **The fast test suite depends on the network.** `tests/test_lockfile_verification.py:46`–`53`
  runs `make check-lock-dev`, so `make test`/`make check` go red whenever upstream moves (also
  `PYPOST-1640`, `uv` in the fast suite).

### 6.2 Fresh resolution versus committed lock (production)

`24` of `52` pins changed in the fresh resolution (`E-2`). Among them, packages with advisories in
§ 8: `certifi` `2026.7.22` → `2026.11.20`, `mcp` `1.29.0` → `1.30.0`, `pyjwt` `2.13.0` → `2.15.1`,
`urllib3` `2.7.0` → `2.8.0`. Also `uvicorn` `0.52.4` → `0.56.0`, `starlette` `1.6.0` → `1.10.0`,
`httpx` `0.28.1` → `0.29.0`, and `pydantic` `2.13.4` → `2.14.4`. `cryptography` stays at
`48.0.1` because it is an exact direct pin. The fresh resolution also adds a **new package**,
`lazy-importer 0.1.0`, that no lock, inventory, or scan knows about (`E-4.1`).

### 6.3 Install paths

| # | Path | Command | Source | Reads a lock |
| ---: | --- | --- | --- | --- |
| 1 | `make install` | `pip install -e ".[dev,otel]"` (`Makefile:53`) | `pyproject.toml` | no |
| 2 | `make venv-test` | `pip install -e ".[dev]"` (`Makefile:45`) | `pyproject.toml` | no |
| 3 | `make venv-otel` | `pip install -e ".[otel]"` (`Makefile:49`) | `pyproject.toml` | no |
| 4 | CI `jira-mcp-live-smoke` | `pip install -e ".[dev,otel]"` (`test.yml:43`) | `pyproject.toml` | no |
| 5 | CI `test` (3.11, 3.13) | `pip install -e ".[dev,otel]"` (`test.yml:130`) | `pyproject.toml` | no |
| 6 | CI `make-install-smoke` | `pip install -e ".[dev]"` (`test.yml:280`) | `pyproject.toml` | no |
| 7 | CI `agent-e2e` | `make install` (`test.yml:315`) | `pyproject.toml` | no |
| 8 | CI `security-audit` | `pip install -e ".[dev]"` (`test.yml:366`) | `pyproject.toml` | no (scan reads `requirements.txt`) |
| 9 | CI `check-license-inventory` | `pip install -e ".[dev]"` (`test.yml:401`) | `pyproject.toml` | no (filter reads `requirements.txt`) |
| 10 | CI `windows-process-stop` | `pip install -e ".[dev,otel]"` (`test.yml:507`) | `pyproject.toml` | no |
| 11 | End user | `pip install -e ".[dev,otel]"` (`README.md:84`, `setup.md:32`) or `pip install pypost` from a wheel | `pyproject.toml` / wheel `METADATA` | no |

**`0` of `11` install paths read a lock.** The three locks are consumed only by:

- the `check-lock*` gates;
- `pip-audit -r requirements.txt`;
- the license inventory name filter.

Effect measured in this run (Phase 2 install log, `E-2.1`):

- `16` installed runtime versions differ from `requirements.txt`, and `13` installed dev versions
  differ from `requirements-dev.txt`.
- The `.venv` holds versions that were current when its stamps were last refreshed. CI resolves
  the ranges on each run.
- So the **tested**, **scanned**, and **shipped** versions are three different sets. No `make`
  target compares installed versions with a lock (`CG-6`).

### 6.4 Cross-lock consistency, hashes, Python version

- **Cross-lock disagreements:** `5` of `7` shared names (`E-2`).
  - `platformdirs`: runtime `4.10.0` (exact direct pin) vs dev `4.14.5`. The dev lock **excludes**
    the runtime pin, so the two locks cannot be installed together.
  - `certifi`, `charset-normalizer`, `idna`, and `urllib3` also differ.
  - `requests` and `typing-extensions` agree.
- **Hashes:** `0` of `105` pins carry `--hash` (no `--generate-hashes`). Even an install from a
  lock would not detect a substituted artifact.
- **Python version:** all three locks are compiled with `--python-version 3.11`
  (`Makefile:15`).
  - CI runs `3.11` everywhere and `3.13` only in the `test` matrix (`test.yml:101`).
  - The local `.venv` is `3.13.5`.
  - `3` lock entries are needed only on older Pythons (`backports-tarfile`, `importlib-metadata`,
    `zipp`, via `keyring`) and carry no environment marker. That breaks the license gate on
    `3.13` (§ 10).
  - `requires-python = ">=3.11"` has no upper bound, so `3.14+` installs are untested.

### 6.5 Dependabot and the locks

`dependabot.yml` declares `pip` and `github-actions`, directory `/`, weekly, `5` open PRs, label
`dependencies`, and no `groups`. History shows `0` Dependabot-authored commits. The production lock
was refreshed `3` times after `PYPOST-691`, all manually (`20661a71` `PYPOST-923`, `6caf4912`
`PYPOST-1051`, `2f713d72` `PYPOST-1057`); the dev lock was also refreshed manually, last in
`801d2803` (`PYPOST-1397`, `2026-11-09`). The last refresh of `requirements.txt` is `2f713d72`
(`2026-08-19`); the
fixed versions named in § 8 are all inside the declared ranges, yet the lock still pins the
vulnerable ones.

A Dependabot bump of a `requirements*.in` or `requirements*.txt` line without the matching
`pyproject.toml` line fails `tests/test_pyproject.py`, and one that touches only `pyproject.toml`
leaves the locks stale (`check-lock`). Neither half can merge alone. PR history and Dependabot
alert settings are GitHub-side and out of scope.

## 7. Outdated, Unused, and Undeclared Packages (`FR-3`)

### 7.1 Outdated

There is no `make` target for "latest release" or end-of-support data. All `24` declared packages
are therefore `Unverifiable — no make target` for the latest release (`CG-1`). Allowed targets do
show **newer in-range versions**:

- The Phase 1 fresh resolutions (`E-1` column `Fresh`, `E-2`) show that `24` runtime and `14` dev
  pins have newer releases inside their declared ranges.
- The `pip` notice in run 20 shows `pip` `26.2.1` → `26.3`.
- `cryptography==48.0.1` is behind the fix versions `49.0.0`/`50.0.0` named by
  `make security-audit`. Exact pins never move with the index.

### 7.2 Unused

`0` of `24` declared packages are unused (`S-2`):

| Package | Used by |
| --- | --- |
| `11` runtime packages | Imported by `pypost/` (`keyring` lazily, `pypost/core/key_sources/keyring.py:22`) |
| `pytest`, `pytest-cov`, `pytest-timeout`, `flake8`, `mypy` | Invoked by `Makefile` targets |
| `flake8-print` | `T201` plugin (`.flake8`) |
| `types-PyYAML`, `types-PySide6` | Stub packages for `mypy` |
| `pip-audit`, `pip-licenses` | Invoked by the security and license targets |
| `opentelemetry-api`, `opentelemetry-sdk` | Imported behind a guard (`pypost/core/metrics_otel.py:9`–`11`) |
| `setuptools` | Build backend |

There is no unused-import gate in `make` (`CG-3`).

### 7.3 Undeclared direct imports

`17` third-party top-level modules are imported in `pypost/`. `12` map to declared packages
(`PySide6` modules map to `PySide6_Essentials` and `PySide6_Addons`; see § 10.2). `5` are imported
at module level but declared nowhere:

| Module | `pypost/` files | Arrives via | Locked | Installed locally |
| --- | ---: | --- | --- | --- |
| `starlette` | `6` | `mcp`, `sse-starlette` | `1.6.0` | `1.7.0` |
| `shiboken6` | `5` | `pyside6` | `6.11.1` | `6.11.1` |
| `uvicorn` | `4` | `mcp` | `0.52.4` | `0.54.0` |
| `httpx` | `3` | `mcp` | `0.28.1` | `0.28.1` |
| `anyio` | `1` (`mcp_client_service.py`) | `httpx`, `mcp`, `sse-starlette`, `starlette` | `4.14.2` | `4.15.1` |

`PYPOST-691` `M-001` recommended removing the redundant `starlette` and `uvicorn` declarations
(done, `R-P2-005`). The code still uses both directly (`requirements.in:12` says so). Their
versions are now chosen by whatever `mcp` allows, so an `mcp` release can change the inbound HTTP
server under `pypost` without any line in this repository changing (`F-P2-002`).

## 8. Security Advisories (`FR-4`)

`make security-audit` (run 21) scanned the `52` production-lock pins: **`31` rows, `27` distinct
advisory IDs, `5` packages, `0` suppressions** (no `--ignore-vuln` anywhere). Verbatim output:
`E-7.2`.

| Package | Locked | Installed locally | Advisory IDs | Fix | Exposure by path |
| --- | --- | --- | --- | --- | --- |
| `certifi` | `2026.7.22` | `2026.7.22` | `PYSEC-2026-4320` | `2026.10.18` | Lock, local `.venv`; fresh installs get `2026.11.20` |
| `cryptography` (direct `==`) | `48.0.1` | `48.0.1` | `PYSEC-2026-3552` (fix `50.0.0`), `PYSEC-2026-3553`, `PYSEC-2026-3554` (fix `49.0.0`) | `49.0.0` / `50.0.0` | **Every** install path (exact pin) |
| `mcp` | `1.29.0` | `1.30.0` | `CVE-2026-59951`, `CVE-2026-115563`, `CVE-2026-116684`, `CVE-2026-116685`, `CVE-2026-116686` | `1.30.0`, `2.2.0` | Lock and any install from it; fresh range installs get `1.30.0` |
| `pyjwt` (via `mcp`) | `2.13.0` | `2.15.1` | `GHSA-pxh4-856f-4h89`; `PYSEC-2026-4140`, `-4142`–`-4145`, `-4147`–`-4152` (fix `2.14.0`); `PYSEC-2026-4141`, `-4183` (fix `2.15.0`); **`PYSEC-2026-4146` (no fix)** | `2.14.0` / `2.15.0` / none | Lock; `4146` every path |
| `urllib3` (via `requests`, `requirements.txt:146`–`147`) | `2.7.0` | `2.8.0` | `PYSEC-2026-4175`, `-4176`, `-4177` | `2.8.0` | Lock and any install from it |

Notes:

- **Duplicates.** `certifi` and each `cryptography` ID appear twice in the output (`4` duplicate
  rows); IDs are counted once.
- **Plausible use.** The `make` target prints no description or affected-function text, so
  plausible use in PyPost is `unknown` for all `27` IDs (`CG-7`). By design refinement 4 they are
  graded as plausible. Every affected package is on a shipped runtime path:
  - `cryptography`: encryption at rest.
  - `pyjwt`: MCP authentication.
  - `mcp`: inbound and outbound MCP.
  - `urllib3`, `certifi`: all outbound HTTP and TLS trust.
- **Scope of the scan.** Only the production lock is scanned. These are `Unverifiable — no make
  target` (`CG-2`):
  - the installed set (which differs, § 6.3);
  - the shipped `otel` overlay (`4` pins);
  - the `dev` set (`49`);
  - the build system.
- **Scanner version.** The scanner is `pip-audit>=2,<4` (`2.10.1` installed locally), a range that
  spans two majors. CI and local can run different scanner majors (`F-P2-010`).
- **Exception process.** The documented process adds `--ignore-vuln` to the CI step only
  (`dependencies_audit.md:52`). `make security-audit` takes no arguments, so a CI suppression
  makes local and CI disagree (`F-P3-005`).

Each package with a fixable advisory is one finding: `F-P0-001`–`F-P0-005`. The ID with no fix is
`F-P1-001`.

## 9. Optional Dependency Groups (`FR-5`)

| Check | `otel` (shipped, user-installable) | `dev` (contributors and CI) |
| --- | --- | --- |
| Declared in `pyproject.toml` and `.in` | Yes, `2` exact (`opentelemetry-api`, `-sdk`) | Yes, `10` ranges |
| Lock and gate | `requirements-otel.txt` (`4`), `check-lock-otel` exit `0`, CI job `:458` | `requirements-dev.txt` (`49`), `check-lock-dev` exit `2` (`PYPOST-1567`), CI job `:436` |
| Installed from the lock | No (`Makefile:49`, `:53`) | No (`Makefile:45`, `:53`) |
| Advisory scan | **None** (`CG-2`) → `F-P1-006` | **None** (`CG-2`) → `F-P2-008` |
| License inventory | **Not inventoried** (`3` packages, `E-4.1`) → `F-P2-009` | Not inventoried (`42` packages; contributor-only, recorded) |
| Code use | Guarded import only (`metrics_otel.py:9`–`11`); wiring is `PYPOST-1667` | Tool invocations (§ 7.2) |
| Cross-lock consistency | Consistent with runtime | `platformdirs` excludes the runtime pin (§ 6.4) |

Whether OTel stays or goes is decided in `PYPOST-1667` (coordination only). This audit covers its
supply-chain treatment: it is installable by users and by every CI test job, and no advisory or
license gate covers it.

## 10. License Compliance (`FR-6`)

### 10.1 Inventory and gate

- **Inventory:** `LICENSES/transitive.csv` has `52` rows, one per production-lock name (`SC-2`,
  `SC-5`).
- **Categories** (`M-13`, `E-4`):
  - `46` permissive;
  - `1` weak copyleft (`certifi`, MPL-2.0);
  - `4` with a dual or choice license that includes weak copyleft (`PySide6`,
    `PySide6_Addons`, `PySide6_Essentials`, `shiboken6`: `LGPL-3.0-only OR GPL-2.0-only OR
    GPL-3.0-only`);
  - `1` dual permissive (`cryptography`).
  - `0` strong-copyleft-only, `0` unknown license.
- **Data quality** (`F-P3-001`):
  - `10` rows use classifier text instead of SPDX (for example `Apache Software License`,
    `MIT License`, `Mozilla Public License 2.0 (MPL 2.0)`).
  - Apache appears in `3` spellings and MIT in `2`.
  - `sseclient-py` has URL `UNKNOWN`.
  - **`uvicorn` row is `0.52.3` while the lock pins `0.52.4`.** The committed inventory is already
    out of step with the lock it claims to describe.
- **Gate:** `make check-license-inventory` exit `2` on the local Python `3.13`. The generator runs
  `pip-licenses` on the **installed environment** and raises when a locked name is missing
  (`scripts/generate_license_inventory.py:98`–`108`). `backports-tarfile`, `importlib-metadata`,
  and `zipp` are not installed on `3.13` (§ 6.4). The gate passes only on an interpreter where
  every markerless lock entry installs (CI `3.11`). It measures whatever versions the
  environment holds, not the lock (`F-P1-005`).
- **Coverage gaps:**
  - The shipped `otel` overlay is not inventoried (`F-P2-009`).
  - A package added by a fresh resolution (`lazy-importer`) would ship before either the lock or
    the inventory sees it.
  - Built-wheel `METADATA` license fields cannot be read (`CG-4`), and there is no SBOM (`CG-5`).

### 10.2 Project license and obligations

- **Project license:** `LICENSE` is MIT, and `pyproject.toml:10` uses the legacy table
  `license = {text = "MIT"}`. There is no PEP 639 `license` expression, no `license-files`, and
  no classifiers or project URLs (`F-P3-002`).
- **PySide6 modules:** PyPost imports `QtCore`, `QtGui`, `QtWidgets`, `QtNetwork`, and `QtTest`
  from `PySide6_Essentials`, and `QtWebSockets` from `PySide6_Addons` (installed `RECORD`).
  `doc/dev/licensing.md` treats PySide6 as LGPL-3.0 only (`:6`). It does not mention the
  `PySide6_Addons` wheel or the `OR GPL` choice in the package metadata (`C-059`).
- **No binaries:** no frozen binaries or installers are published (`PYPOST-1270` epic, `1271`–`1274`, `1276`, `1277`), so
  obligations arise for source and `pip` distribution only.

**Questions for `PYPOST-810`** (legal review; no opinion given here):

1. Is distributing an application that imports `PySide6_Addons` (`QtWebSockets`) covered by the
   same LGPL-3.0 analysis as `PySide6_Essentials`? Does the `LGPL-3.0-only OR GPL-2.0-only OR
   GPL-3.0-only` expression need a stated choice in `licensing.md`?
2. Does `certifi` (MPL-2.0, file-level copyleft) need a notice in any future bundled
   distribution?
3. Must the license inventory cover the user-installable `otel` extra and the `dev` tooling, or
   only the runtime lock?
4. Is PEP 639 metadata (`License-Expression`, `License-File`) required for a published wheel?

## 11. CI and GitHub Actions (`FR-7`)

### 11.1 Per-job summary

Full step table: `E-3` (`10` jobs, `65` steps, `28` `uses:` lines: `24` third-party, `4` local
composite).

| Job | Runner | `permissions` | Secrets / environment | Install | `pip` upgrade (unpinned) | Supply-chain gate |
| --- | --- | --- | --- | --- | --- | --- |
| `jira-mcp-live-smoke` (`:11`) | `ubuntu-latest` | `contents: read` | env `jira-live-smoke`, `JIRA_CREDENTIALS` in job `env` (`:21`) | ranges `:43` + composite `apt-get` | — | — |
| `test` (`:95`, 3.11 + 3.13) | `ubuntu-latest` | default | — | ranges `:130` + composite | `:127` | raw `flake8`, raw `pytest` |
| `make-install-smoke` (`:250`) | `ubuntu-latest` | default | — | ranges `:280` + composite | `:277` | — |
| `agent-e2e` (`:286`) | `ubuntu-latest` | default | — | `make install` `:315` + composite | `:311` | — |
| `security-audit` (`:344`) | `ubuntu-latest` | default | — | ranges `:366` | `:363` | raw `pip-audit -r requirements.txt` (`:369`) |
| `check-license-inventory` (`:379`) | `ubuntu-latest` | default | — | ranges `:401` | `:398` | raw `python scripts/generate_license_inventory.py --check` (`:404`) |
| `check-lock` (`:414`) | `ubuntu-latest` | default | — | `setup-uv` `0.11.31` | — | `make check-lock` |
| `check-lock-dev` (`:436`) | `ubuntu-latest` | default | — | `setup-uv` `0.11.31` | — | `make check-lock-dev` |
| `check-lock-otel` (`:458`) | `ubuntu-latest` | default | — | `setup-uv` `0.11.31` | — | `make check-lock-otel` |
| `windows-process-stop` (`:480`) | `windows-latest` | default | — | ranges `:507` | `:504` | — |

### 11.2 Pinning of CI inputs

| Input | State |
| --- | --- |
| Actions (`28` `uses:` lines) | **`24` of `24` third-party refs SHA-pinned** with version comments: `actions/checkout` `v4.2.2`, `actions/setup-python` `v5.3.0`, `actions/upload-artifact` `v4.6.2`, `astral-sh/setup-uv` `v8.3.2`; plus `4` refs to the local composite action (`test.yml:27`, `:110`, `:260`, `:295`). Dependabot `github-actions` keeps them updatable. |
| `uv` | Pinned `0.11.31` in all three lock jobs |
| Python packages | Ranges from `pyproject.toml` in `7` install steps (§ 6.3) |
| `pip` itself | `pip install --upgrade pip` unpinned in `6` jobs (and in the local `venv` recipe, `Makefile:37`) |
| System packages | Composite action: `apt-get update` + `8` unversioned packages (`libdbus-1-3`, `libegl1`, `libfontconfig1`, `libfreetype6`, `libglib2.0-0`, `libgl1`, `libxcb-cursor0`, `libxkbcommon0`; `action.yml:9`–`18`), used by `4` jobs including the secret-bearing one |
| Runner images | `ubuntu-latest` ×`9`, `windows-latest` ×`1` (floating) |
| Workflow hygiene | No workflow-level `permissions` (`9` of `10` jobs use the repository default token scope); no `concurrency`; no `pull_request_target`; triggers `push`/`pull_request` on all branches plus `workflow_dispatch` |

**The secret-bearing job** (`F-P1-008`): `jira-mcp-live-smoke` runs only on `workflow_dispatch` on
`master` (`test.yml:13`) and has a protected environment, and
`contents: read` is the only explicit `permissions` block in the workflow. But it sets
`JIRA_CREDENTIALS` in the **job-level** `env`, so every step sees it, including the
range-resolved `pip install` (`:43`) that runs third-party build and install code and the unpinned
`apt-get` step. Under design refinement 1 (secret exposure to unpinned inputs) this is P1.

### 11.3 Local versus CI parity for supply-chain gates

| Gate | Local | CI | Same command | Same inputs |
| --- | --- | --- | --- | --- |
| Advisory scan | `make security-audit` (installs `.[dev,otel]` on local Python) | raw `pip-audit` after `.[dev]` on `3.11` | No | Scanner version may differ (range) |
| License inventory | `make check-license-inventory` | raw `generate_license_inventory.py --check` on `3.11` | No | **Different result**: local `3.13` exit `2`; CI `3.11` passes (not observed here) |
| Lock checks | `make check-lock*` | `make check-lock*` | Yes | `uv` local from `PATH` (version not reportable, `CG-8`) vs `0.11.31` |
| Package data | `make check-package-data` (only via `test-slow`) | **No job** | — | — |
| Lint / tests | `make lint`, `make test` | raw `flake8`, raw `pytest` | No | Coordination with `PYPOST-1635` |

`PYPOST-1635` owns general local and CI gaps (`make-install-smoke`, test commands) and adds
`make check-package-data` to CI (Step 7, ledger `J-20`, `J-32`). The supply-chain rows (advisory,
license) are `F-P2-007`; the package-data member model is `F-P1-007`.

## 12. Packaging Metadata and Wheel Content (`FR-8`)

Full matrix: `E-5`. Wheel members cannot be listed through `make` (`CG-4`); the expected-member
model comes from `M-17` (`SC-6` passed).

| Item | Value |
| --- | --- |
| `[project.scripts]` | `pypost` → `pypost.main:main`, `pypost-agent-ui-mcp` → `pypost.agent.ui_actions_mcp:main`, `pypost-daemon` → `pypost.daemon:main` (all `3` targets exist) |
| Package selection | Explicit `packages` list, `19` entries (`pyproject.toml:52`–`60`); no `MANIFEST.in`; `include-package-data` not set, so the setuptools default for `pyproject.toml` projects (`true`) applies, with no SCM plugin; `package-data` only for `pypost.bundled_examples` (`5` patterns, `17` example files) |
| `pypost/` directories with tracked files | `24`; **`6` not listed**: `ui/models`, `ui/views`, `ui/workers` (have `__init__.py`; `PYPOST-1474`), and `ui/styles`, `ui/theme`, `ui/resources/icons` (**no `__init__.py`**, not owned by any open key) |
| Excluded files | `24`: `12` `.py` and `12` resources (`10` `.svg`, `2` `.qss`) |
| `make check-package-data` | Exit `2`, missing the `3` `PYPOST-1474` `__init__.py` (`E-7.4`); wheel `pypost-0.1.0-py3-none-any.whl`, `716196` bytes |

**Runtime effect** (`M-17`, import closure of each entry point):

- `pypost/ui/styles/{custom_style,style_manager,ui_tokens}.py` and
  `pypost/ui/theme/json_syntax_theme.py` are on the module-level start path of `pypost` (`293`
  modules) and `pypost-agent-ui-mcp` (`304`):
  - `main_window.py:31` imports `style_manager`;
  - `8` modules import `ui_tokens`;
  - `tabs_presenter.py:78` and `json_highlighter.py:7` import the theme.
- From a wheel both commands raise `ModuleNotFoundError` at start (`F-P0-006`). `pypost-daemon`
  (`109` modules) is unaffected.
- `PYPOST-1474` covers `models`, `views`, `workers`. A fix that only adds those three to the list
  would leave the wheel broken.
- **History:** at `cc61bbf3` (`PYPOST-785`) the build used `packages.find`, whose default
  namespace discovery **included** `styles` and `theme`. `eddb7198` (`PYPOST-1348`, `2026-10-10`)
  replaced it with the explicit list. That is the regression (§ 15).
- **Resources** (`F-P2-001`):
  - `main.qss` and `ui_tokens.qss` are loaded by `style_manager.py:62` (`glob("*.qss")`).
  - The `10` icons are loaded by `main_window.py:188`–`195` and by `%ICONS_DIR%` substitution.
  - They are not package data, so even with the modules restored a wheel would run unstyled
    with blank icons.
- **Gate blind spots** (`F-P1-007`):
  - `scripts/check_package_data.py:13`–`34` checks `33` members: `pypost/**/__init__.py` from
    the source tree plus the examples. It cannot see `__init__`-less directories or non-Python
    resources by construction.
  - It hard-codes `2` of `3` console scripts (`:57`–`60`; `PYPOST-1385` covers entry-point
    parsing).
  - It does not read `METADATA`.
  - It runs only inside `make test-slow`, and no CI job runs it.
- **Local build state:** the run built on a pre-populated `build/` (§ 3.4).
  `build/lib/pypost/ui/styles` and `theme` (from `2026-10-09`, before `eddb7198` took effect)
  were still present and untouched. `bdist_wheel` installs the whole `build/lib` tree, so the
  local wheel **may** have contained those stale modules and passed where a clean build would
  not. The git-ignored `pypost.egg-info/SOURCES.txt` (rewritten by run 20) also still lists
  `pypost/ui/styles/{custom_style,style_manager,ui_tokens}.py` and
  `pypost/ui/theme/json_syntax_theme.py` (`SOURCES.txt:282`–`285`). With `include-package-data` on
  by
  default and no SCM plugin, setuptools reuses that file list, so the modules sit under the listed
  package `pypost.ui` as data and a wheel built on this state can carry them. `F-P0-006` holds for
  clean builds (CI, a fresh clone). `SOURCES.txt` lists no `.qss` or `.svg`. The wheel member
  list cannot be read through `make` (`CG-4`), so the content is
  `Unverifiable — no make target` (`F-P2-013`).

## 13. Build Reproducibility (`FR-9`)

| Input | Pinned | Evidence |
| --- | --- | --- |
| Build backend | No: `setuptools>=64`, no upper bound, isolated build fetches the latest (`F-P3-003`) | `pyproject.toml:2`; run 20 installed build dependencies from the index |
| Runtime dependency versions | Direct: `9` exact + `2` ranges; transitive: not at install (`F-P1-003`) | § 6.3 |
| Hashes | No (`0` of `105`) (`F-P2-016`) | § 6.4 |
| Lock resolver | `uv` `0.11.31` in CI; local `uv` from `PATH`, version not reportable (`CG-8`) | `test.yml:424`; `Makefile:18` |
| Index state | Not pinned: fresh resolutions differ by the day (§ 6.1) | `E-7.5` |
| `pip` | Unpinned upgrade (`F-P2-004`) | § 11.2 |
| Python | Locks for `3.11`; tests on `3.11`/`3.13`; local `3.13` (`F-P2-015`) | § 6.4 |
| Build directory | `build/` and `pypost.egg-info/SOURCES.txt` reused before `check-package-data` (`F-P2-013`) | § 3.4, § 12 |
| Version source | `pypost/version.py` (`0.1.0`) via `dynamic` | `pyproject.toml:72` |
| Wheel-to-wheel comparison | `Unverifiable — no make target` (`CG-4`) | — |

**Verdicts per path:**

- **Lock regeneration:** not reproducible (index drift; § 6.1).
- **Developer install:** not reproducible (ranges plus whatever `.venv` holds).
- **CI install:** not reproducible (ranges resolved per run).
- **End-user install:** not reproducible (ranges).
- **Local wheel build:** not reproducible (unpinned backend, stale `build/`).
- **Lock check in CI:** reproducible for resolver version only.

## 14. Documentation Accuracy (`FR-10`)

Full ledger: `E-6` (`156` claims). Unverifiable claims are Jira statuses (ledger `J-13`), GitHub
or PyPI state, or wheel internals.

| Document | Claims | Accurate | Inaccurate | Unverifiable | Owner of corrections |
| --- | ---: | ---: | ---: | ---: | --- |
| `doc/dev/dependencies_audit.md` | `57` | `32` | `15` | `10` | **This task, Step 8** (`F-P2-011`) |
| `doc/dev/licensing.md` | `23` | `13` | `8` | `2` | TD (`F-P2-012`) |
| `doc/dev/setup.md` | `46` | `37` | `8` | `1` | TD (`F-P2-012`) |
| `doc/dev/testing.md` | `20` | `8` | `12` | `0` | TD (`F-P2-012`) |
| `README.md` | `3` | `3` | `0` | `0` | — |
| `requirements*.in` headers | `7` | `7` | `0` | `0` | — |
| **Total** | **`156`** | **`100`** | **`43`** | **`13`** | — |

The inaccuracies fall into five themes:

1. **Locks as the install source.** `dependencies_audit.md:37`, `:76`, `:80`; `licensing.md:190`,
   `:196`; `setup.md:52`, `:175`. No install reads a lock.
2. **"Pinned" scanner and inventory tools.** `dependencies_audit.md:46`–`48`; `licensing.md:177`;
   `testing.md:2257`, `:2266`. These are ranges.
3. **Stale CI facts.**
   - `dependencies_audit.md:33`: the production lock check is no longer local-only.
   - `testing.md:2214`–`2223`: the cache key and action tags are out of date.
   - `testing.md:2236`: `uv` is now pinned.
   - `testing.md:2249`: `check-lock-otel` is missing.
4. **Wrong gate semantics.**
   - `setup.md:83` and `:146`: `make lock` cannot clear the drift.
   - `setup.md:124`: the pinned `uv` does not make resolutions reproducible.
   - `setup.md:152`: `make check` is not offline.
   - `testing.md:2238`: `check-lock` does not fail only on a stale lock.
5. **Wrong counts and licenses.**
   - `13` direct dependencies (actually `11`).
   - `50` inventory rows (actually `52`).
   - "LGPL-3.0" (the metadata says `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`).
   - `R-P3-005` presented as a `PYPOST-691` item.

`dependencies_audit.md` is also missing status rows for `R-P1-001` and `R-P2-004`–`R-P2-006`.
The broken link `licensing.md:5` → `../LICENSE` (resolves to `doc/LICENSE`) is a Markdown-gate
defect owned by `PYPOST-1699` (coordination only).

## 15. `PYPOST-691` Delta (`FR-11`)

### 15.1 Recommendation scorecard

Jira statuses come from `dependencies_audit.md:110`–`121` and are confirmed by the orchestrator
(`J-13`). States come from current evidence only.

| Follow-up | Jira | Finding | 691 level | Jira status | Landed fix | Delta state | Current evidence | Residual finding |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `R-P1-001` pin direct deps, `mcp<2` | `PYPOST-777` | `P-003`, `P-004` | P1 | — (no status in doc) | `3efd15f9` | **Resolved** | `9` exact + `pydantic`/`mcp` bounded ranges (`pyproject.toml:15`–`27`) | — |
| `R-P1-002` CVE scan in CI | `PYPOST-778` | `V-001` | P1 | Done (doc) | `2add0665`, `45d73072` (`805`) | **Partially resolved** | CI and `make` scan the production lock; it found `27` IDs, but the scanned lock is not what installs, `otel` is unscanned, scanner range spans majors | `F-P0-001`–`005`, `F-P1-001`, `F-P1-006`, `F-P2-010` |
| `R-P2-001` adopt a lock | `PYPOST-779` | `P-001` | P2 | Done (doc) | `155e6c98` | **Regressed** | `155e6c98` installed `-r requirements.txt`; `021ae9a9` (`PYPOST-806`) switched every install to `-e .[...]` ranges; `0` of `11` paths read a lock | `F-P1-003` |
| `R-P2-002` pinned dev deps | `PYPOST-780` | `D-002` | P2 | Done (doc) | `3ec1c6a5` | **Regressed** | Dev lock exists and Makefile/CI share `.[dev]`, but `10` dev ranges install unpinned since `021ae9a9`; dev lock also stale | `F-P1-003`, `F-P2-010` |
| `R-P2-003` Dependabot | `PYPOST-781` | `A-001` | P2 | Done (doc) | `9a8c0447` | **Partially resolved** | Config for `pip` + `github-actions`; `0` Dependabot commits; runtime lock last refreshed `2026-08-19` while fixed versions are in range; bumps cannot pass `test_pyproject` alone | `F-P2-014`, `F-P1-004` |
| `R-P2-004` align `pydantic` | `PYPOST-782` | `P-005` | P2 | — (no status in doc) | `d6b2e9c0` | **Resolved** | `pydantic>=2.11,<3` | — |
| `R-P2-005` drop redundant `starlette`/`uvicorn` | `PYPOST-783` | `M-001` | P2 | — (no status in doc) | (in `155e6c98`, pickaxe) | **Resolved** | Not declared; direct use remains (new finding) | `F-P2-002` (new) |
| `R-P2-006` SHA-pin actions | `PYPOST-784` | `A-002` | P2 | — (no status in doc) | `dceb4df7` | **Resolved** | `24` of `24` third-party `uses:` refs SHA-pinned (`4` local) | — |
| `R-P3-001` `pyproject.toml` | `PYPOST-785` | `P-002` | P3 | Done (doc) | `cc61bbf3` | **Regressed** | Metadata and extras exist; `eddb7198` (`PYPOST-1348`) replaced namespace discovery with a list that drops `styles`/`theme` → wheel cannot start | `F-P0-006`, `F-P2-001` |
| `R-P3-002` document PySide6 LGPL | `PYPOST-786` | `L-002` | P3 | Done (doc) | `1b0db1b4` | **Partially resolved** | `licensing.md` exists (`218` lines); states LGPL-3.0 only, omits `PySide6_Addons`, `8` inaccurate claims | `F-P2-012` |
| `R-P3-003` OTel optional extra | `PYPOST-787` | `O-001` | P3 | Done (doc) | `3bb6daad` | **Resolved** | `otel` extra and lock; guarded import | (`F-P1-006` is a new scope gap) |
| `R-P3-004` refresh `setup.md` list | `PYPOST-788` | setup gap | P3 | Done (doc) | `3069090c` | **Resolved** | `11`-row list matches `pyproject.toml` (`C-110`, `C-112`) | Other `setup.md` claims → `F-P2-012` |

**Tally:** `12` follow-ups. **`6` Resolved, `3` Partially resolved, `3` Regressed, `0` Not
addressed.** `dependencies_audit.md:110`–`121` marks `8` of the `12` rows `Done` and gives no
status for `4`. The delta state disagrees with `Done` for `6` rows (`3` Partially resolved, `3`
Regressed).

### 15.2 Re-checked `PYPOST-691` findings

| `691` finding | `691` result | Current evidence | Delta state |
| --- | --- | --- | --- |
| `D-003` flake8 installed, not run | P3 | CI runs `flake8` (`test.yml:134`, `2ddcf5be`); `make lint` passes | **Resolved** |
| `V-002` high-risk packages unpinned | P2 | `cryptography`, `requests`, `PyYAML`, `jinja2` exact; `starlette`, `uvicorn` float at install; `cryptography` pin is now **vulnerable** | **Partially resolved** |
| `V-003` local `pip-audit` did not complete | Note | `make security-audit` completed in `44 s` (exit `2`, findings) | **Resolved** |
| `L-003` no transitive license inventory | P3 | `52`-row inventory + CI gate (`PYPOST-809`); gate red on `3.13`, `uvicorn` row stale, `otel` absent | **Partially resolved** |
| `D-001` test tools out of `requirements.txt` | PASS | Still true (`0` dev packages in the production lock) | **Holds** |
| `M-002` `mcp` transitive attack surface | PASS + note | Now scanned; `pyjwt` (`15` IDs) arrives via `mcp`; `urllib3` (`3` IDs) via `requests` | **Partially resolved** (note still applies) |
| `M-003` `sseclient-py` separate from MCP | PASS | Still `1` module (`http_client.py`) | **Holds** |
| `L-001` MIT aligned with deps | PASS | `46` permissive; `certifi` MPL-2.0 and PySide6 choice expression noted | **Holds** (with notes) |
| `A-003` cache invalidates on requirements hash | PASS + note | Key now covers `pyproject.toml` + `4`–`6` requirement files; installs still float → note still applies; key lists differ per job (`F-P3-004`) | **Holds** |
| `A-004` CI matrix 3.11 and 3.13 | PASS | `test.yml:101` | **Holds** |

### 15.3 Growth since `PYPOST-691`

| Measure | `PYPOST-691` (`2026-06-12`) | `87155c13` |
| --- | --- | --- |
| Direct runtime dependencies | `15` | `11` |
| Exactly pinned direct | `1` | `9` (+`2` bounded ranges) |
| Dev packages declared | `4` (unpinned, duplicated in Makefile and CI) | `10` (ranges, one declaration) |
| Optional extras | `0` | `2` (`dev`, `otel`) |
| Lock files / pins | `0` | `3` / `105` |
| `pyproject.toml` | No | Yes (setuptools, `3` scripts) |
| CI jobs | `2` | `10` |
| Supply-chain CI gates | `0` | `5` (`security-audit`, `check-license-inventory`, `3` lock checks) |
| Advisory scanners | `0` | `1` (production lock only) |
| Dependabot ecosystems | `0` | `2` |
| SHA-pinned `uses:` | `0` | `24` of `24` third-party (`4` local) |
| License inventory rows | `0` | `52` |

**New supply-chain surfaces since `PYPOST-691`:**

- wheel packaging (`pyproject.toml`, `check_package_data.py`);
- three locks and `uv`;
- the license generator (`pip-licenses`);
- a secret-bearing CI job with a protected environment (`jira-mcp-live-smoke`);
- a composite action that installs `apt` packages;
- the `pypost-agent-ui-mcp` server entry point;
- `keyring` (OS key store) and `cryptography` at rest;
- the `otel` extra.

## 16. Findings

Severity rubric and refinements 1–5 per [20-architecture.md](20-architecture.md). Category counts:
Advisory `9`, CI `6`, Declaration `1`, Documentation `2`, License `3`, Lock `4`, Packaging `4`,
Pinning `2`, Reproducibility `3`.

### 16.1 Summary

| ID | Severity | Category | Title | Coverage | Owner |
| --- | --- | --- | --- | --- | --- |
| `F-P0-001` | P0 | Advisory | `certifi` `2026.7.22` has a fixed advisory (`PYSEC-2026-4320`) | New | TD-1 ([PYPOST-1705](https://pypost.atlassian.net/browse/PYPOST-1705)) |
| `F-P0-002` | P0 | Advisory | Exact direct pin `cryptography==48.0.1` has `3` fixed advisories | New | TD-1 ([PYPOST-1705](https://pypost.atlassian.net/browse/PYPOST-1705)) |
| `F-P0-003` | P0 | Advisory | `mcp` `1.29.0` in the lock has `5` fixed advisories | New | TD-1 ([PYPOST-1705](https://pypost.atlassian.net/browse/PYPOST-1705)) |
| `F-P0-004` | P0 | Advisory | `pyjwt` `2.13.0` (via `mcp`) has `14` fixed advisories | New | TD-1 ([PYPOST-1705](https://pypost.atlassian.net/browse/PYPOST-1705)) |
| `F-P0-005` | P0 | Advisory | `urllib3` `2.7.0` has `3` fixed advisories | New | TD-1 ([PYPOST-1705](https://pypost.atlassian.net/browse/PYPOST-1705)) |
| `F-P0-006` | P0 | Packaging | Wheel omits `pypost/ui/styles` and `pypost/ui/theme`; `pypost` and `pypost-agent-ui-mcp` cannot start from a wheel | Partly covered (`PYPOST-1474`) | TD-2 ([PYPOST-1706](https://pypost.atlassian.net/browse/PYPOST-1706)) |
| `F-P1-001` | P1 | Advisory | `pyjwt` `PYSEC-2026-4146` has no fixed version | New | TD-1 ([PYPOST-1705](https://pypost.atlassian.net/browse/PYPOST-1705)) |
| `F-P1-002` | — | — | No working update path for the locks (**withdrawn**) | — | — |
| `F-P1-003` | P1 | Lock | No install path consumes a lock; tested, scanned, and shipped versions differ | New | TD-3 ([PYPOST-1707](https://pypost.atlassian.net/browse/PYPOST-1707)) |
| `F-P1-004` | P1 | Lock | Lock gates track the live index: red with no repository change; `make lock` cannot clear them; exit codes collapse | Partly covered (`PYPOST-1567`) | TD-4 ([PYPOST-1708](https://pypost.atlassian.net/browse/PYPOST-1708)) |
| `F-P1-005` | P1 | License | License gate measures the installed environment and fails off Python 3.11; committed inventory already stale | New | TD-5 ([PYPOST-1709](https://pypost.atlassian.net/browse/PYPOST-1709)) |
| `F-P1-006` | P1 | Advisory | Shipped `otel` extra has no advisory scan | New | TD-6 ([PYPOST-1710](https://pypost.atlassian.net/browse/PYPOST-1710)) |
| `F-P1-007` | P1 | Packaging | `check-package-data` checks `33` of `338` expected members and runs in no CI job | Partly covered (`PYPOST-1385`, `PYPOST-1635`) | TD-8 ([PYPOST-1712](https://pypost.atlassian.net/browse/PYPOST-1712)) |
| `F-P1-008` | P1 | CI | Secret-bearing CI job runs unpinned inputs with the secret in job scope | New | TD-7 ([PYPOST-1711](https://pypost.atlassian.net/browse/PYPOST-1711)) |
| `F-P2-001` | P2 | Packaging | Stylesheets and icons are not package data; a wheel runs unstyled with blank icons | New | TD-2 ([PYPOST-1706](https://pypost.atlassian.net/browse/PYPOST-1706)) |
| `F-P2-002` | P2 | Declaration | `5` directly imported packages are undeclared | New | TD-10 ([PYPOST-1714](https://pypost.atlassian.net/browse/PYPOST-1714)) |
| `F-P2-003` | P2 | Lock | Locks disagree on `5` shared packages; dev lock excludes the runtime `platformdirs` pin | New | TD-3 ([PYPOST-1707](https://pypost.atlassian.net/browse/PYPOST-1707)) |
| `F-P2-004` | P2 | CI | `pip` upgraded unpinned in `6` CI jobs and the `venv` recipe | New | TD-7 ([PYPOST-1711](https://pypost.atlassian.net/browse/PYPOST-1711)) |
| `F-P2-005` | P2 | CI | Unversioned `apt` packages and floating runner images | New | TD-7 ([PYPOST-1711](https://pypost.atlassian.net/browse/PYPOST-1711)) |
| `F-P2-006` | P2 | CI | `9` of `10` jobs run with the repository default token permissions | New | TD-7 ([PYPOST-1711](https://pypost.atlassian.net/browse/PYPOST-1711)) |
| `F-P2-007` | P2 | CI | CI runs supply-chain gates as raw commands, not `make` targets | Partly covered (`PYPOST-1635`) | TD-9 ([PYPOST-1713](https://pypost.atlassian.net/browse/PYPOST-1713)) |
| `F-P2-008` | P2 | Advisory | `dev` set has no advisory scan | New | TD-6 ([PYPOST-1710](https://pypost.atlassian.net/browse/PYPOST-1710)) |
| `F-P2-009` | P2 | License | Shipped `otel` packages are not license-inventoried | New | TD-5 ([PYPOST-1709](https://pypost.atlassian.net/browse/PYPOST-1709)) |
| `F-P2-010` | P2 | Pinning | Gate tools installed from ranges; `pip-audit` spans two majors | New | TD-6 ([PYPOST-1710](https://pypost.atlassian.net/browse/PYPOST-1710)) |
| `F-P2-011` | P2 | Documentation | `doc/dev/dependencies_audit.md`: `15` inaccurate claims and `4` missing statuses | New | PYPOST-1620 Step 8 |
| `F-P2-012` | P2 | Documentation | `licensing.md`, `setup.md`, `testing.md`: `28` inaccurate claims | New | TD-11 ([PYPOST-1715](https://pypost.atlassian.net/browse/PYPOST-1715)) |
| `F-P2-013` | P2 | Reproducibility | Local wheel build reuses a stale `build/` tree | New | TD-8 ([PYPOST-1712](https://pypost.atlassian.net/browse/PYPOST-1712)) |
| `F-P2-014` | P2 | Pinning | Dependabot configuration cannot produce a mergeable update | New | TD-4 ([PYPOST-1708](https://pypost.atlassian.net/browse/PYPOST-1708)) |
| `F-P2-015` | P2 | Reproducibility | Locks are compiled for `3.11` only; `3.13` installs differ; no upper bound on Python | New | TD-3 ([PYPOST-1707](https://pypost.atlassian.net/browse/PYPOST-1707)) |
| `F-P2-016` | P2 | Lock | Locks carry no hashes | New | TD-3 ([PYPOST-1707](https://pypost.atlassian.net/browse/PYPOST-1707)) |
| `F-P3-001` | P3 | License | License inventory data quality | New | TD-5 ([PYPOST-1709](https://pypost.atlassian.net/browse/PYPOST-1709)) |
| `F-P3-002` | P3 | Packaging | Project license metadata uses the legacy table; no classifiers or URLs | New | TD-12 ([PYPOST-1716](https://pypost.atlassian.net/browse/PYPOST-1716)) |
| `F-P3-003` | P3 | Reproducibility | Build backend `setuptools>=64` has no upper bound | New | TD-12 ([PYPOST-1716](https://pypost.atlassian.net/browse/PYPOST-1716)) |
| `F-P3-004` | P3 | CI | CI cache keys list different requirement files per job | New | TD-9 ([PYPOST-1713](https://pypost.atlassian.net/browse/PYPOST-1713)) |
| `F-P3-005` | P3 | Advisory | Advisory exception process applies to CI only | New | TD-6 ([PYPOST-1710](https://pypost.atlassian.net/browse/PYPOST-1710)) |

Withdrawn IDs keep their number; `F-P1-002` withdrawn into `F-P1-004` (lock targets without
`--upgrade`) and `F-P2-014` (Dependabot cannot produce a mergeable update); review round 1: it
overlapped both and cited no `P1` rubric row.

| Severity | Count |
| --- | ---: |
| P0 | `6` |
| P1 | `7` |
| P2 | `16` |
| P3 | `5` |
| **Total (active)** | **`34`** |
| Withdrawn | `1` |

### 16.2 Finding cards

#### F-P0-001 — `certifi` `2026.7.22` has a fixed advisory (`PYSEC-2026-4320`)

| Field | Value |
| --- | --- |
| ID | `F-P0-001` |
| Title | `certifi` `2026.7.22` has a fixed advisory (`PYSEC-2026-4320`) |
| Severity | P0 (`FR-13` P0 row: known vulnerability with a published fix in a shipped set; refinement 4; tie rule 3: run 21 `make security-audit`, `2026-12-09T09:05:43Z`) |
| Category | Advisory |
| Location | `requirements.txt` (`certifi==2026.7.22`); local `.venv` |
| Observation | The production lock and the local environment hold `certifi` `2026.7.22`; the fix is `2026.10.18`, inside the range every resolver allows. |
| Evidence | `E-7.2` rows 1–2 (duplicate row); `E-2.1` (installed `2026.7.22`); fresh resolution `2026.11.20` (`E-2`) |
| Audience and impact | Environments whose ranges keep or resolve the vulnerable version: installs from the lock and existing environments such as the local `.venv`, which kept `2026.7.22`; fresh range installs get `2026.11.20`. Plausible use `unknown` (`CG-7`); graded plausible by design refinement 4 because the package sits on a shipped runtime path; `certifi` is the CA trust store for every outbound HTTPS request (`requests`, `httpx`). |
| Remediation direction | Refresh the production lock to a fixed `certifi`; make installs consume the lock (`F-P1-003`). |
| Cross-reference | `R-P1-002`, `F-P2-014`; coverage: New |
| Owner | TD-1 ([PYPOST-1705](https://pypost.atlassian.net/browse/PYPOST-1705)) |

#### F-P0-002 — Exact direct pin `cryptography==48.0.1` has `3` fixed advisories

| Field | Value |
| --- | --- |
| ID | `F-P0-002` |
| Title | Exact direct pin `cryptography==48.0.1` has `3` fixed advisories |
| Severity | P0 (`FR-13` P0 row: known vulnerability with a published fix in a shipped set; refinement 4; tie rule 3: run 21 `make security-audit`, `2026-12-09T09:05:43Z`) |
| Category | Advisory |
| Location | `pyproject.toml:25`, `requirements.in`, `requirements.txt` |
| Observation | `PYSEC-2026-3552` (fix `50.0.0`), `PYSEC-2026-3553` and `PYSEC-2026-3554` (fix `49.0.0`). The exact pin means **every** install path (all `11`) ships the vulnerable version; no resolver can pick a fix. |
| Evidence | `E-7.2` (`6` rows, `3` IDs); `E-1.1` (`48.0.1` locked, fresh, installed) |
| Audience and impact | Every environment: the exact pin resolves the vulnerable version on all `11` install paths. Plausible use `unknown` (`CG-7`); graded plausible by design refinement 4 because the package sits on a shipped runtime path; `cryptography` protects secrets at rest (`pypost/core/` encryption at rest, `2` modules) and backs `pyjwt[crypto]`. |
| Remediation direction | Raise the pin to a fixed major in `pyproject.toml` and `requirements.in` together, re-lock, re-run the at-rest encryption tests. |
| Cross-reference | `V-002`; coverage: New |
| Owner | TD-1 ([PYPOST-1705](https://pypost.atlassian.net/browse/PYPOST-1705)) |

#### F-P0-003 — `mcp` `1.29.0` in the lock has `5` fixed advisories

| Field | Value |
| --- | --- |
| ID | `F-P0-003` |
| Title | `mcp` `1.29.0` in the lock has `5` fixed advisories |
| Severity | P0 (`FR-13` P0 row: known vulnerability with a published fix in a shipped set; refinement 4; tie rule 3: run 21 `make security-audit`, `2026-12-09T09:05:43Z`) |
| Category | Advisory |
| Location | `requirements.txt` (`mcp==1.29.0`) |
| Observation | `CVE-2026-59951`, `CVE-2026-115563`, `CVE-2026-116684`, `CVE-2026-116685`, `CVE-2026-116686`, fixed in `1.30.0` (and `2.2.0`). Local `.venv` and fresh range installs hold `1.30.0`; anything installed from the lock (or from an older resolver cache) holds `1.29.0`. |
| Evidence | `E-7.2` (`5` rows); `E-2.1` (installed `1.30.0`) |
| Audience and impact | Environments that install from the lock or keep `1.29.0`; the local `.venv` and fresh range installs have `1.30.0`. Plausible use `unknown` (`CG-7`); graded plausible by design refinement 4 because the package sits on a shipped runtime path; `mcp` is the inbound MCP server (`pypost-agent-ui-mcp`, metrics) and the outbound MCP client. |
| Remediation direction | Raise the lower bound to `mcp>=1.30,<2` and re-lock. |
| Cross-reference | `M-002`; coverage: New |
| Owner | TD-1 ([PYPOST-1705](https://pypost.atlassian.net/browse/PYPOST-1705)) |

#### F-P0-004 — `pyjwt` `2.13.0` (via `mcp`) has `14` fixed advisories

| Field | Value |
| --- | --- |
| ID | `F-P0-004` |
| Title | `pyjwt` `2.13.0` (via `mcp`) has `14` fixed advisories |
| Severity | P0 (`FR-13` P0 row: known vulnerability with a published fix in a shipped set; refinement 4; tie rule 3: run 21 `make security-audit`, `2026-12-09T09:05:43Z`) |
| Category | Advisory |
| Location | `requirements.txt` (`pyjwt==2.13.0`, `# via mcp`) |
| Observation | `GHSA-pxh4-856f-4h89` and `PYSEC-2026-4140`, `-4142`–`-4145`, `-4147`–`-4152` (fix `2.14.0`); `PYSEC-2026-4141`, `-4183` (fix `2.15.0`). Local `.venv` holds `2.15.1`. |
| Evidence | `E-7.2` (`15` `pyjwt` rows); `E-2.1` |
| Audience and impact | Environments that install from the lock or keep `2.13.0`; the local `.venv` has `2.15.1`. Plausible use `unknown` (`CG-7`); graded plausible by design refinement 4 because the package sits on a shipped runtime path; `pyjwt` handles MCP authentication tokens inside the `mcp` SDK. |
| Remediation direction | Re-lock (fresh resolution gives `2.15.1`); consider a direct floor constraint while it is security-relevant. |
| Cross-reference | `M-002`; coverage: New |
| Owner | TD-1 ([PYPOST-1705](https://pypost.atlassian.net/browse/PYPOST-1705)) |

#### F-P0-005 — `urllib3` `2.7.0` has `3` fixed advisories

| Field | Value |
| --- | --- |
| ID | `F-P0-005` |
| Title | `urllib3` `2.7.0` has `3` fixed advisories |
| Severity | P0 (`FR-13` P0 row: known vulnerability with a published fix in a shipped set; refinement 4; tie rule 3: run 21 `make security-audit`, `2026-12-09T09:05:43Z`) |
| Category | Advisory |
| Location | `requirements.txt:146`–`147` (`urllib3==2.7.0`, `# via requests`); `requirements-dev.txt` also differs |
| Observation | `PYSEC-2026-4175`, `-4176`, `-4177`, fixed in `2.8.0`. Local `.venv` holds `2.8.0`. |
| Evidence | `E-7.2`; `E-2` (cross-lock `≠`) |
| Audience and impact | Environments that install from the lock or keep `2.7.0`; the local `.venv` has `2.8.0`. Plausible use `unknown` (`CG-7`); graded plausible by design refinement 4 because the package sits on a shipped runtime path; `urllib3` is the transport under `requests` for all outbound HTTP. |
| Remediation direction | Re-lock; align the dev lock (`F-P2-003`). |
| Cross-reference | —; coverage: New |
| Owner | TD-1 ([PYPOST-1705](https://pypost.atlassian.net/browse/PYPOST-1705)) |

#### F-P0-006 — Wheel omits `pypost/ui/styles` and `pypost/ui/theme`; `pypost` and `pypost-agent-ui-mcp` cannot start from a wheel

| Field | Value |
| --- | --- |
| ID | `F-P0-006` |
| Title | Wheel omits `pypost/ui/styles` and `pypost/ui/theme`; `pypost` and `pypost-agent-ui-mcp` cannot start from a wheel |
| Severity | P0 (`FR-13` P0 row: the installed application fails to start because the package omits modules; refinement 3; tie rule 4: graded on the residual beyond `PYPOST-1474`) |
| Category | Packaging |
| Location | `pyproject.toml:52`–`60`; `pypost/ui/styles/` (`3` modules), `pypost/ui/theme/json_syntax_theme.py` |
| Observation | The explicit `packages` list does not include the two `__init__`-less directories. `main_window.py:31` imports `pypost.ui.styles.style_manager` at module level; `ui_tokens` has `8` importers; the theme has `2`. Both GUI entry points therefore raise `ModuleNotFoundError` at start from any non-editable install. Regression from `eddb7198` (`PYPOST-1348`), which replaced namespace discovery that included both directories. |
| Evidence | `E-5.1`, `E-5.2`; `S-6` closures (`pypost` `293`, `pypost-agent-ui-mcp` `304` modules); `git show cc61bbf3:pyproject.toml` vs `eddb7198` |
| Audience and impact | End users of a wheel or `pip install .` (non-editable). Editable installs (the only documented path) are unaffected, which is why tests do not see it. Start-up failure of the shipped application. |
| Remediation direction | Restore namespace discovery or add `__init__.py` and list the packages; extend the wheel gate to an import smoke test of each entry point from the built wheel. |
| Cross-reference | `PYPOST-1474` (covers only `models`, `views`, `workers`), `R-P3-001`; coverage: Partly covered (`PYPOST-1474`) |
| Owner | TD-2 ([PYPOST-1706](https://pypost.atlassian.net/browse/PYPOST-1706)) |

#### F-P1-001 — `pyjwt` `PYSEC-2026-4146` has no fixed version

| Field | Value |
| --- | --- |
| ID | `F-P1-001` |
| Title | `pyjwt` `PYSEC-2026-4146` has no fixed version |
| Severity | P1 (`FR-13` P1 row: any other advisory in a shipped dependency set (no published fix); tie rule 3: run 21 `make security-audit`, `2026-12-09T09:05:43Z`) |
| Category | Advisory |
| Location | `requirements.txt` (`pyjwt`, via `mcp`); every install path |
| Observation | `make security-audit` lists `PYSEC-2026-4146` with an empty fix column; it affects all versions the resolver can pick. |
| Evidence | `E-7.2` |
| Audience and impact | Every install (MCP authentication path). Plausible use `unknown` (`CG-7`). |
| Remediation direction | Assess exposure from the advisory text; document an explicit time-boxed suppression in both `make` and CI (`F-P3-005`) or a mitigation. |
| Cross-reference | —; coverage: New |
| Owner | TD-1 ([PYPOST-1705](https://pypost.atlassian.net/browse/PYPOST-1705)) |

#### F-P1-002 — No working update path for the locks (withdrawn)

Status: withdrawn into `F-P1-004` (lock targets without `--upgrade`) and `F-P2-014` (Dependabot
cannot produce a mergeable update); review round 1: it overlapped both and cited no `P1` rubric row.

#### F-P1-003 — No install path consumes a lock; tested, scanned, and shipped versions differ

| Field | Value |
| --- | --- |
| ID | `F-P1-003` |
| Title | No install path consumes a lock; tested, scanned, and shipped versions differ |
| Severity | P1 (`FR-13` P1 row: installs of the same commit can resolve different runtime versions than the ones tested and scanned; tie rule 5: residual of `R-P2-001`) |
| Category | Lock |
| Location | `Makefile:45`, `:49`, `:53`; `test.yml:43`, `:130`, `:280`, `:315`, `:366`, `:401`, `:507`; `README.md:84` |
| Observation | `0` of `11` install paths read `requirements*.txt`. The Phase 2 install kept `16` runtime and `13` dev versions that differ from the locks; CI resolves ranges each run. The advisory scan and license inventory describe the lock, not the installed set. |
| Evidence | § 6.3; `E-2.1`; `021ae9a9` (`PYPOST-806`) switched from `-r requirements*.txt` |
| Audience and impact | Contributors, CI, and users: a vulnerability or license change can be installed without any gate seeing it. |
| Remediation direction | Install with `-c requirements.txt` (constraints) or from the lock in `make install`, `venv-*`, and CI; add a `make` target that compares installed versions with the lock (`CG-6`). |
| Cross-reference | `R-P2-001`, `R-P2-002`; coverage: New |
| Owner | TD-3 ([PYPOST-1707](https://pypost.atlassian.net/browse/PYPOST-1707)) |

#### F-P1-004 — Lock gates track the live index: red with no repository change; `make lock` cannot clear them; exit codes collapse

| Field | Value |
| --- | --- |
| ID | `F-P1-004` |
| Title | Lock gates track the live index: red with no repository change; `make lock` cannot clear them; exit codes collapse |
| Severity | P1 (`FR-13` P1 row: a supply-chain gate that is red and does not check what it claims; refinement 2; tie rule 3: runs 17–18, `make check-lock` `2026-12-09T09:05:11Z`, `make check-lock-dev` `2026-12-09T09:05:16Z`; tie rule 4: dev lock drift itself is `PYPOST-1567`) |
| Category | Lock |
| Location | `Makefile:56`–`151`; `test.yml:414`–`471`; `tests/test_lockfile_verification.py:46`–`53` |
| Observation | `check-lock` and `check-lock-dev` exit `2` (stale) although `requirements*.in` did not change; the production fresh resolution adds `lazy-importer`. `make lock` keeps prior pins (no `--upgrade`), so following the documented fix leaves the gate red. `make` returns `2` for both stale and compile failure. The fast suite runs `check-lock-dev`, so `make test` needs the network. |
| Evidence | § 6.1; `E-7.5`; § 3.3 lock-test row |
| Audience and impact | Every contributor and every CI run: unrelated PRs go red when upstream publishes. |
| Remediation direction | Separate "lock satisfies `.in`" (offline, deterministic) from "lock is current" (scheduled); add `--upgrade` to the lock targets; keep network out of `make test`. |
| Cross-reference | `PYPOST-1567` (dev lock drift), `PYPOST-1640`; coverage: Partly covered (`PYPOST-1567`) |
| Owner | TD-4 ([PYPOST-1708](https://pypost.atlassian.net/browse/PYPOST-1708)) |

#### F-P1-005 — License gate measures the installed environment and fails off Python 3.11; committed inventory already stale

| Field | Value |
| --- | --- |
| ID | `F-P1-005` |
| Title | License gate measures the installed environment and fails off Python 3.11; committed inventory already stale |
| Severity | P1 (`FR-13` P1 row: a supply-chain gate that is red and does not check what it claims; tie rule 3: run 22 `make check-license-inventory`, `2026-12-09T09:06:50Z`) |
| Category | License |
| Location | `scripts/generate_license_inventory.py:56`–`118`; `Makefile:265`; `LICENSES/transitive.csv` |
| Observation | `make check-license-inventory` exit `2` on `3.13`: `backports-tarfile`, `importlib-metadata`, `zipp` are locked without markers but not installed. The generator reads versions from the environment, so CI checks whatever the range install produced. The committed row for `uvicorn` is `0.52.3` while the lock pins `0.52.4`. |
| Evidence | `E-7.3`; `E-4` row `uvicorn` |
| Audience and impact | Contributors on any Python but `3.11` cannot pass `check-lock-all`; attribution can silently describe versions that are not shipped. |
| Remediation direction | Generate the inventory from lock metadata (or an isolated `3.11` environment built from the lock); compile locks with markers or per-Python; re-baseline the CSV. |
| Cross-reference | `L-003`, `PYPOST-809`; coverage: New |
| Owner | TD-5 ([PYPOST-1709](https://pypost.atlassian.net/browse/PYPOST-1709)) |

#### F-P1-006 — Shipped `otel` extra has no advisory scan

| Field | Value |
| --- | --- |
| ID | `F-P1-006` |
| Title | Shipped `otel` extra has no advisory scan |
| Severity | P1 (`FR-13` P1 row: a shipped dependency set with no advisory scan) |
| Category | Advisory |
| Location | `requirements-otel.txt` (`4` pins); `Makefile:253`–`254`; `test.yml:369` |
| Observation | The advisory gate scans only `requirements.txt`; the user-installable `otel` overlay installed by `make install` and `4` CI jobs is never scanned. No `make` target exists (`CG-2`). |
| Evidence | § 9; `Makefile:254` |
| Audience and impact | Users who install `pypost[otel]`; any advisory in the OTel SDK ships unseen. |
| Remediation direction | Scan all three locks (or the installed set) in `make security-audit` and CI. |
| Cross-reference | `PYPOST-1667` (OTel wiring; coordination); coverage: New |
| Owner | TD-6 ([PYPOST-1710](https://pypost.atlassian.net/browse/PYPOST-1710)) |

#### F-P1-007 — `check-package-data` checks `33` of `338` expected members and runs in no CI job

| Field | Value |
| --- | --- |
| ID | `F-P1-007` |
| Title | `check-package-data` checks `33` of `338` expected members and runs in no CI job |
| Severity | P1 (`FR-13` P1 row: a supply-chain gate that does not check what it claims; refinement 3) |
| Category | Packaging |
| Location | `scripts/check_package_data.py:13`–`60`; `Makefile:175`–`183`; `test.yml` |
| Observation | Required members are `pypost/**/__init__.py` plus examples, so `__init__`-less modules and non-Python resources are invisible by construction; `2` of `3` console scripts are hard-coded; `METADATA` is not read. The target runs only inside `make test-slow`; no CI job runs it. |
| Evidence | `SC-6`; `E-5`; `E-3.1` |
| Audience and impact | Maintainers: packaging regressions such as `F-P0-006` and `F-P2-001` pass every gate. |
| Remediation direction | Check the full expected-member model and an import smoke test from the wheel; run it in CI. |
| Cross-reference | `PYPOST-1385` (entry points), `PYPOST-1635` (adds the CI job), `PYPOST-1474`; coverage: Partly covered (`PYPOST-1385`, `PYPOST-1635`) |
| Owner | TD-8 ([PYPOST-1712](https://pypost.atlassian.net/browse/PYPOST-1712)) |

#### F-P1-008 — Secret-bearing CI job runs unpinned inputs with the secret in job scope

| Field | Value |
| --- | --- |
| ID | `F-P1-008` |
| Title | Secret-bearing CI job runs unpinned inputs with the secret in job scope |
| Severity | P1 (`FR-13` P1 row: a CI input that can change code executed with secrets; refinement 1) |
| Category | CI |
| Location | `test.yml:11`–`43`; `.github/actions/install-qt-egl-runtime/action.yml:9`–`18` |
| Observation | `jira-mcp-live-smoke` (runs only on `workflow_dispatch` on `master`, `test.yml:13`) sets `JIRA_CREDENTIALS` in job-level `env`, so every step sees it, including `pip install -e ".[dev,otel]"` from ranges (third-party build and install code) and `apt-get` with `8` unversioned packages on `ubuntu-latest`. |
| Evidence | `E-3.1`; § 11.2 |
| Audience and impact | Owners of the Jira credentials: a compromised upstream package or mirror runs with the secret available (design refinement 1). |
| Remediation direction | Scope the secret to the single step that needs it; install from the hashed lock in that job; pin the runner image. |
| Cross-reference | `PYPOST-1635` (coordination); coverage: New |
| Owner | TD-7 ([PYPOST-1711](https://pypost.atlassian.net/browse/PYPOST-1711)) |

#### F-P2-001 — Stylesheets and icons are not package data; a wheel runs unstyled with blank icons

| Field | Value |
| --- | --- |
| ID | `F-P2-001` |
| Title | Stylesheets and icons are not package data; a wheel runs unstyled with blank icons |
| Severity | P2 (`FR-13` P2 row via refinement 3: lost styling and icons are not a primary feature; `P1` is not used because the gate gap is graded in `F-P1-007`) |
| Category | Packaging |
| Location | `pypost/ui/styles/*.qss` (`2`), `pypost/ui/resources/icons/*.svg` (`10`); `pyproject.toml:65`–`69` |
| Observation | `style_manager.py:62` globs `*.qss`; `main_window.py:188`–`195` and `%ICONS_DIR%` load the icons. None are in `package-data`, there is no `MANIFEST.in` or `include-package-data`. |
| Evidence | `E-5.2`, `E-5.3` |
| Audience and impact | Wheel users after `F-P0-006` is fixed; feature degradation, not a start failure. |
| Remediation direction | Declare `package-data` (or `include-package-data` with tracked files) for both directories. |
| Cross-reference | `R-P3-001`; coverage: New |
| Owner | TD-2 ([PYPOST-1706](https://pypost.atlassian.net/browse/PYPOST-1706)) |

#### F-P2-002 — `5` directly imported packages are undeclared

| Field | Value |
| --- | --- |
| ID | `F-P2-002` |
| Title | `5` directly imported packages are undeclared |
| Severity | P2 (`FR-13` P2 row: undeclared direct dependencies) |
| Category | Declaration |
| Location | `pypost/` imports of `starlette` (`6` files), `shiboken6` (`5`), `uvicorn` (`4`), `httpx` (`3`), `anyio` (`1`) |
| Observation | Module-level imports of packages that only arrive transitively; their versions are whatever `mcp` or `pyside6` allows. |
| Evidence | § 7.3; `S-2` |
| Audience and impact | Maintainers: an `mcp` release can change the inbound HTTP stack without a repository change. |
| Remediation direction | Declare them with bounded ranges (and lock), or remove the direct use. |
| Cross-reference | `R-P2-005`, `M-001`; coverage: New |
| Owner | TD-10 ([PYPOST-1714](https://pypost.atlassian.net/browse/PYPOST-1714)) |

#### F-P2-003 — Locks disagree on `5` shared packages; dev lock excludes the runtime `platformdirs` pin

| Field | Value |
| --- | --- |
| ID | `F-P2-003` |
| Title | Locks disagree on `5` shared packages; dev lock excludes the runtime `platformdirs` pin |
| Severity | P2 (`FR-13` P2 row: cross-lock inconsistencies) |
| Category | Lock |
| Location | `requirements.txt`, `requirements-dev.txt` |
| Observation | `platformdirs` `4.10.0` (runtime exact pin) vs `4.14.5` (dev); also `certifi`, `charset-normalizer`, `idna`, `urllib3`. |
| Evidence | `E-2` (`≠` rows) |
| Audience and impact | Contributors: the two locks cannot be installed together; tests run against versions users do not get. |
| Remediation direction | Compile the dev lock with the runtime lock as a constraint. |
| Cross-reference | —; coverage: New |
| Owner | TD-3 ([PYPOST-1707](https://pypost.atlassian.net/browse/PYPOST-1707)) |

#### F-P2-004 — `pip` upgraded unpinned in `6` CI jobs and the `venv` recipe

| Field | Value |
| --- | --- |
| ID | `F-P2-004` |
| Title | `pip` upgraded unpinned in `6` CI jobs and the `venv` recipe |
| Severity | P2 (`FR-13` P2 row: unpinned CI tools without secret or write access; refinement 1 — the secret-bearing job has no `pip` upgrade) |
| Category | CI |
| Location | `test.yml:127`, `:277`, `:311`, `:363`, `:398`, `:504`; `Makefile:37` |
| Observation | `python -m pip install --upgrade pip` takes the latest `pip` each run. |
| Evidence | `E-3.1` |
| Audience and impact | Maintainers: installer behaviour changes without a repository change. |
| Remediation direction | Pin `pip` (or use `uv pip` with the pinned `uv`). |
| Cross-reference | —; coverage: New |
| Owner | TD-7 ([PYPOST-1711](https://pypost.atlassian.net/browse/PYPOST-1711)) |

#### F-P2-005 — Unversioned `apt` packages and floating runner images

| Field | Value |
| --- | --- |
| ID | `F-P2-005` |
| Title | Unversioned `apt` packages and floating runner images |
| Severity | P2 (`FR-13` P2 row: unpinned CI images and tools without secret or write access; refinement 1 — the secret-bearing job's `apt-get` step is graded in `F-P1-008`) |
| Category | CI |
| Location | `action.yml:9`–`18`; `runs-on` in `10` jobs |
| Observation | `apt-get update` + `8` unversioned packages in `4` jobs; `ubuntu-latest` ×`9`, `windows-latest` ×`1`. |
| Evidence | § 11.2 |
| Audience and impact | Maintainers: CI behaviour changes with image updates. |
| Remediation direction | Pin runner image versions; record or pin `apt` package versions. |
| Cross-reference | —; coverage: New |
| Owner | TD-7 ([PYPOST-1711](https://pypost.atlassian.net/browse/PYPOST-1711)) |

#### F-P2-006 — `9` of `10` jobs run with the repository default token permissions

| Field | Value |
| --- | --- |
| ID | `F-P2-006` |
| Title | `9` of `10` jobs run with the repository default token permissions |
| Severity | P2 (`FR-13` P2 row: missing least-privilege token settings; refinement 1) |
| Category | CI |
| Location | `test.yml` (no workflow-level `permissions`) |
| Observation | Only `jira-mcp-live-smoke` declares `permissions: contents: read`. |
| Evidence | `E-3.1` |
| Audience and impact | Maintainers: token scope depends on a GitHub-side default. |
| Remediation direction | Add workflow-level `permissions: contents: read` and widen per job only where needed. |
| Cross-reference | —; coverage: New |
| Owner | TD-7 ([PYPOST-1711](https://pypost.atlassian.net/browse/PYPOST-1711)) |

#### F-P2-007 — CI runs supply-chain gates as raw commands, not `make` targets

| Field | Value |
| --- | --- |
| ID | `F-P2-007` |
| Title | CI runs supply-chain gates as raw commands, not `make` targets |
| Severity | P2 (`FR-13` P2 row: a gate available in only one of CI and `make` — CI runs a different command than the `make` target) |
| Category | CI |
| Location | `test.yml:369`, `:404` (also `:134` flake8, raw `pytest`) |
| Observation | `security-audit` and `check-license-inventory` call `pip-audit` and the script directly after `.[dev]` on `3.11`; locally the `make` targets install `.[dev,otel]` on the local Python. Results differ (license gate red locally). |
| Evidence | § 11.3 |
| Audience and impact | Contributors: a green CI does not predict a green local gate and vice versa. |
| Remediation direction | Call the `make` targets from CI. |
| Cross-reference | `PYPOST-1635` (CI runs `make check-package-data`, `lint-tests`, `typecheck`; not `security-audit` or `check-license-inventory`); coverage: Partly covered (`PYPOST-1635`) |
| Owner | TD-9 ([PYPOST-1713](https://pypost.atlassian.net/browse/PYPOST-1713)) |

#### F-P2-008 — `dev` set has no advisory scan

| Field | Value |
| --- | --- |
| ID | `F-P2-008` |
| Title | `dev` set has no advisory scan |
| Severity | P2 (`FR-13` P2 row: advisory exposure in contributor-only tooling; the `P1` "no advisory scan" row covers shipped sets only, per the Step 2 definition) |
| Category | Advisory |
| Location | `requirements-dev.txt` (`49` pins) |
| Observation | Contributor and CI tooling (`pytest`, `pip-audit` itself, etc.) is never scanned (`CG-2`). |
| Evidence | § 9 |
| Audience and impact | Contributors and CI runners (contributor-only, so P2). |
| Remediation direction | Scan the dev lock in the same gate. |
| Cross-reference | —; coverage: New |
| Owner | TD-6 ([PYPOST-1710](https://pypost.atlassian.net/browse/PYPOST-1710)) |

#### F-P2-009 — Shipped `otel` packages are not license-inventoried

| Field | Value |
| --- | --- |
| ID | `F-P2-009` |
| Title | Shipped `otel` packages are not license-inventoried |
| Severity | P2 (`FR-13` P2 row: declaration inconsistencies — the inventory omits a shipped set; no obligation is broken today, so not `P0`) |
| Category | License |
| Location | `scripts/generate_license_inventory.py:74`–`91` |
| Observation | The filter keeps only `requirements.txt` names; `opentelemetry-api`, `-sdk`, `-semantic-conventions` are absent. |
| Evidence | `E-4.1` |
| Audience and impact | Distributors relying on the inventory. |
| Remediation direction | Inventory every user-installable set. |
| Cross-reference | `PYPOST-810` question 3; coverage: New |
| Owner | TD-5 ([PYPOST-1709](https://pypost.atlassian.net/browse/PYPOST-1709)) |

#### F-P2-010 — Gate tools installed from ranges; `pip-audit` spans two majors

| Field | Value |
| --- | --- |
| ID | `F-P2-010` |
| Title | Gate tools installed from ranges; `pip-audit` spans two majors |
| Severity | P2 (`FR-13` P2 row: unpinned CI tools without secret or write access) |
| Category | Pinning |
| Location | `pyproject.toml:39`–`40` |
| Observation | `pip-audit>=2,<4` spans two majors, so CI and local can run different scanner majors; `pip-licenses>=5,<6` stays within one major but is still a range. Documents call both pinned. |
| Evidence | § 8; `C-020`, `C-141` |
| Audience and impact | Maintainers: gate output can change with a tool release. |
| Remediation direction | Install gate tools from the dev lock (or pin exactly). |
| Cross-reference | `R-P2-002`; coverage: New |
| Owner | TD-6 ([PYPOST-1710](https://pypost.atlassian.net/browse/PYPOST-1710)) |

#### F-P2-011 — `doc/dev/dependencies_audit.md`: `15` inaccurate claims and `4` missing statuses

| Field | Value |
| --- | --- |
| ID | `F-P2-011` |
| Title | `doc/dev/dependencies_audit.md`: `15` inaccurate claims and `4` missing statuses |
| Severity | P2 (`FR-13` P2 row: a wrong statement on a primary supply-chain document) |
| Category | Documentation |
| Location | `doc/dev/dependencies_audit.md` |
| Observation | Wrong counts, "pinned" tools, locks as install source, stale CI facts, `R-P3-005` attribution (§ 14). |
| Evidence | `E-6` `C-001`–`C-057` |
| Audience and impact | Contributors and auditors relying on the page. |
| Remediation direction | Correct in this task's Step 8 from `E-6`. |
| Cross-reference | —; coverage: New |
| Owner | PYPOST-1620 Step 8 |

#### F-P2-012 — `licensing.md`, `setup.md`, `testing.md`: `28` inaccurate claims

| Field | Value |
| --- | --- |
| ID | `F-P2-012` |
| Title | `licensing.md`, `setup.md`, `testing.md`: `28` inaccurate claims |
| Severity | P2 (`FR-13` P2 row: a wrong statement on a primary supply-chain document) |
| Category | Documentation |
| Location | `doc/dev/licensing.md` (`8`), `doc/dev/setup.md` (`8`), `doc/dev/testing.md` (`12`) |
| Observation | See § 14 themes; includes the incomplete PySide6 license statement and the lock workflow that cannot clear drift. |
| Evidence | `E-6` `C-058`–`C-146` |
| Audience and impact | Contributors following the procedures; distributors reading `licensing.md`. |
| Remediation direction | Correct each Inaccurate claim using the `E-6` evidence column. |
| Cross-reference | `PYPOST-1699` (links only); coverage: New |
| Owner | TD-11 ([PYPOST-1715](https://pypost.atlassian.net/browse/PYPOST-1715)) |

#### F-P2-013 — Local wheel build reuses a stale `build/` tree

| Field | Value |
| --- | --- |
| ID | `F-P2-013` |
| Title | Local wheel build reuses a stale `build/` tree |
| Severity | P2 (`FR-13` P2 row: unpinned build inputs without secret or write access; tie rule 6: Reproducibility, no other category describes the build state) |
| Category | Reproducibility |
| Location | `Makefile:175`–`181`; git-ignored `build/lib/pypost/ui/{styles,theme}` from `2026-10-09` |
| Observation | `check-package-data` builds without cleaning `build/` or `pypost.egg-info/`. setuptools enables `include-package-data` by default for `pyproject.toml` projects; with no `MANIFEST.in` or SCM plugin its file list falls back to the existing `pypost.egg-info/SOURCES.txt`, which (rewritten by run 20) still lists `pypost/ui/styles/{custom_style,style_manager,ui_tokens}.py` and `pypost/ui/theme/json_syntax_theme.py` (`SOURCES.txt:282`–`285`); `build/lib` also still holds them. A local wheel built on this state can therefore carry the modules that a clean build omits (`F-P0-006` holds for clean builds, such as CI or a fresh clone). The actual member list is `Unverifiable — no make target` (`CG-4`). `SOURCES.txt` lists no `.qss` or `.svg`, so the resources stay out either way. |
| Evidence | § 3.4, § 12; `E-7.6`; `pypost.egg-info/SOURCES.txt:282`–`285` |
| Audience and impact | Maintainers: a local wheel gate can pass, and a locally built wheel can start, where a clean build fails. |
| Remediation direction | Build from a clean copy (fresh temporary directory, no `build/` or `*.egg-info`) inside the target. |
| Cross-reference | —; coverage: New |
| Owner | TD-8 ([PYPOST-1712](https://pypost.atlassian.net/browse/PYPOST-1712)) |

#### F-P2-014 — Dependabot configuration cannot produce a mergeable update

| Field | Value |
| --- | --- |
| ID | `F-P2-014` |
| Title | Dependabot configuration cannot produce a mergeable update |
| Severity | P2 (`FR-13` P2 row: declaration inconsistencies — a single-file update cannot keep `pyproject.toml`, `.in`, and the locks consistent; missing update automation is graded `P2` per the design; tie rule 5: residual of `R-P2-003`) |
| Category | Pinning |
| Location | `.github/dependabot.yml` |
| Observation | No `groups`; `5`-PR limit; a single-file bump breaks either `test_pyproject` or the lock gate; `0` Dependabot-authored commits; the last manual refresh of `requirements.txt` is `2f713d72` (`2026-08-19`), so `5` packages with published in-range fixes stay pinned at vulnerable versions (§ 8). |
| Evidence | § 6.5; `S-8` history; `E-7.2` |
| Audience and impact | Maintainers and every user of the lock: advisories accumulate between manual refreshes. |
| Remediation direction | Group updates so `pyproject.toml`, `.in`, and `.txt` move together and add an automated re-lock step, or replace with a scheduled lock refresh job. |
| Cross-reference | `R-P2-003`; coverage: New |
| Owner | TD-4 ([PYPOST-1708](https://pypost.atlassian.net/browse/PYPOST-1708)) |

#### F-P2-015 — Locks are compiled for `3.11` only; `3.13` installs differ; no upper bound on Python

| Field | Value |
| --- | --- |
| ID | `F-P2-015` |
| Title | Locks are compiled for `3.11` only; `3.13` installs differ; no upper bound on Python |
| Severity | P2 (`FR-13` P2 row: cross-lock or declaration inconsistencies and unpinned build inputs) |
| Category | Reproducibility |
| Location | `Makefile:15`; `pyproject.toml:11`; `test.yml:101` |
| Observation | `3` markerless entries do not install on `3.13`; local default is `3.13.5`; `requires-python = ">=3.11"`. |
| Evidence | § 6.4; `E-7.3` |
| Audience and impact | Contributors and users on newer Pythons. |
| Remediation direction | Compile with markers or per supported Python; bound or test the supported range. |
| Cross-reference | `A-004`; coverage: New |
| Owner | TD-3 ([PYPOST-1707](https://pypost.atlassian.net/browse/PYPOST-1707)) |

#### F-P2-016 — Locks carry no hashes

| Field | Value |
| --- | --- |
| ID | `F-P2-016` |
| Title | Locks carry no hashes |
| Severity | P2 (`FR-13` P2 row: unpinned build inputs — locked artifacts are not verifiable) |
| Category | Lock |
| Location | `requirements*.txt` (`0` of `105` hashed) |
| Observation | `uv pip compile` runs without `--generate-hashes`. |
| Evidence | `SC-1` |
| Audience and impact | Users and CI: artifact substitution is not detectable even from a lock install. |
| Remediation direction | Generate hashes and install with `--require-hashes` once installs consume the lock. |
| Cross-reference | —; coverage: New |
| Owner | TD-3 ([PYPOST-1707](https://pypost.atlassian.net/browse/PYPOST-1707)) |

#### F-P3-001 — License inventory data quality

| Field | Value |
| --- | --- |
| ID | `F-P3-001` |
| Title | License inventory data quality |
| Severity | P3 (`FR-13` P3 row: license spelling) |
| Category | License |
| Location | `LICENSES/transitive.csv` |
| Observation | `10` non-SPDX values (the `11`th quality row is the `uvicorn` version mismatch, `F-P1-005`); Apache in `3` spellings, MIT in `2`; `sseclient-py` URL `UNKNOWN`. |
| Evidence | `E-4` |
| Audience and impact | Distributors parsing the inventory. |
| Remediation direction | Normalize to SPDX in the generator. |
| Cross-reference | `L-003`; coverage: New |
| Owner | TD-5 ([PYPOST-1709](https://pypost.atlassian.net/browse/PYPOST-1709)) |

#### F-P3-002 — Project license metadata uses the legacy table; no classifiers or URLs

| Field | Value |
| --- | --- |
| ID | `F-P3-002` |
| Title | Project license metadata uses the legacy table; no classifiers or URLs |
| Severity | P3 (`FR-13` P3 row: hygiene — metadata form; no obligation is broken today) |
| Category | Packaging |
| Location | `pyproject.toml:10` |
| Observation | `license = {text = "MIT"}`; no `license-files`, classifiers, or project URLs. |
| Evidence | § 10.2 |
| Audience and impact | Index users and tooling reading wheel metadata. |
| Remediation direction | Adopt a PEP 639 expression and `license-files`. |
| Cross-reference | `PYPOST-810` question 4; coverage: New |
| Owner | TD-12 ([PYPOST-1716](https://pypost.atlassian.net/browse/PYPOST-1716)) |

#### F-P3-003 — Build backend `setuptools>=64` has no upper bound

| Field | Value |
| --- | --- |
| ID | `F-P3-003` |
| Title | Build backend `setuptools>=64` has no upper bound |
| Severity | P3 (`FR-13` P3 row: hygiene — the backend has a floor and does not reach the runtime set; the build-state input is graded in `F-P2-013`) |
| Category | Reproducibility |
| Location | `pyproject.toml:2` |
| Observation | Isolated builds fetch the newest `setuptools`. |
| Evidence | § 13; run 20 log |
| Audience and impact | Maintainers building wheels. |
| Remediation direction | Bound the backend major. |
| Cross-reference | —; coverage: New |
| Owner | TD-12 ([PYPOST-1716](https://pypost.atlassian.net/browse/PYPOST-1716)) |

#### F-P3-004 — CI cache keys list different requirement files per job

| Field | Value |
| --- | --- |
| ID | `F-P3-004` |
| Title | CI cache keys list different requirement files per job |
| Severity | P3 (`FR-13` P3 row: cache keys) |
| Category | CI |
| Location | `cache-dependency-path` in `7` jobs |
| Observation | `5` jobs list `pyproject.toml` + `6` files; `security-audit` and `check-license-inventory` list `4`. |
| Evidence | `E-3.2` |
| Audience and impact | Maintainers (cache efficiency only). |
| Remediation direction | Use one shared key list. |
| Cross-reference | `A-003`; coverage: New |
| Owner | TD-9 ([PYPOST-1713](https://pypost.atlassian.net/browse/PYPOST-1713)) |

#### F-P3-005 — Advisory exception process applies to CI only

| Field | Value |
| --- | --- |
| ID | `F-P3-005` |
| Title | Advisory exception process applies to CI only |
| Severity | P3 (`FR-13` P3 row: hygiene — process documentation; no suppression exists today) |
| Category | Advisory |
| Location | `doc/dev/dependencies_audit.md:52`; `Makefile:253`–`254` |
| Observation | Suppressions are documented as `--ignore-vuln` on the CI step; `make security-audit` accepts none, so a suppression splits local and CI results. |
| Evidence | `C-023` |
| Audience and impact | Maintainers triaging `F-P1-001`. |
| Remediation direction | Keep suppressions in one file read by both. |
| Cross-reference | —; coverage: New |
| Owner | TD-6 ([PYPOST-1710](https://pypost.atlassian.net/browse/PYPOST-1710)) |

## 17. Dedupe, Capability Gaps, and Jira Query Ledger

### 17.1 Dedupe and coverage

Coverage states per design: New, Covered, Partly covered, Coordination only. Step 4 made no Jira
call. The orchestrator ran the ledger in Step 7 (`2026-12-09`, appendix `I` Result column); the
states below are final: `0` Covered, `4` Partly covered, `30` New. Decisions are in
[60-tech-debt.md](60-tech-debt.md).

| Finding | Candidate keys | Coverage state | Ledger rows |
| --- | --- | --- | --- |
| `F-P0-001` | — | New | `J-43`, `J-72` + `J-15` |
| `F-P0-002` | — | New | `J-44`, `J-73`, `J-74`, `J-75` + `J-15` |
| `F-P0-003` | — | New | `J-45`, `J-76`, `J-77`, `J-78`, `J-79`, `J-80` + `J-15` |
| `F-P0-004` | — | New | `J-46`, `J-81`, `J-82`, `J-83`, `J-84`, `J-85`, `J-86`, `J-87`, `J-88`, `J-89`, `J-90`, `J-91`, `J-92`, `J-93`, `J-94` + `J-15` |
| `F-P0-005` | — | New | `J-47`, `J-96`, `J-97`, `J-98` + `J-15` |
| `F-P0-006` | `PYPOST-1474` | Partly covered (`PYPOST-1474`) | `J-16`, `J-55`, `J-58`, `J-59`, `J-62` + `J-15` |
| `F-P1-001` | — | New | `J-46`, `J-95` + `J-15` |
| `F-P1-003` | — | New | `J-17` + `J-15` |
| `F-P1-004` | `PYPOST-1567`, `PYPOST-1640` | Partly covered (`PYPOST-1567`) | `J-31`, `J-37`, `J-38`, `J-56`, `J-71` + `J-15` |
| `F-P1-005` | `PYPOST-809` | New | `J-24`, `J-25`, `J-35`, `J-36`, `J-39`, `J-42` + `J-15` |
| `F-P1-006` | `PYPOST-1667` | New | `J-19`, `J-33`, `J-34`, `J-54` + `J-15` |
| `F-P1-007` | `PYPOST-1385`, `PYPOST-1635`, `PYPOST-1474` | Partly covered (`PYPOST-1385`, `PYPOST-1635`) | `J-23`, `J-32` + `J-15` |
| `F-P1-008` | `PYPOST-1635` | New | `J-20`, `J-22`, `J-64`, `J-65` + `J-15` |
| `F-P2-001` | — | New | `J-16`, `J-58`, `J-60`, `J-61`, `J-62` + `J-15` |
| `F-P2-002` | — | New | `J-48`, `J-49`, `J-50`, `J-51`, `J-52`, `J-57` + `J-15` |
| `F-P2-003` | — | New | `J-18`, `J-53` + `J-15` |
| `F-P2-004` | — | New | `J-20`, `J-69` + `J-15` |
| `F-P2-005` | — | New | `J-20`, `J-22`, `J-66`, `J-67`, `J-71` + `J-15` |
| `F-P2-006` | — | New | `J-20`, `J-68` + `J-15` |
| `F-P2-007` | `PYPOST-1635` | Partly covered (`PYPOST-1635`) | `J-20`, `J-34`, `J-35` + `J-15` |
| `F-P2-008` | — | New | `J-18`, `J-33` + `J-15` |
| `F-P2-009` | `PYPOST-810` | New | `J-24`, `J-42`, `J-54` + `J-15` |
| `F-P2-010` | — | New | `J-16`, `J-33`, `J-36` + `J-15` |
| `F-P2-011` | — | New | `J-26` + `J-15` |
| `F-P2-012` | `PYPOST-1699` | New | `J-27`, `J-28`, `J-29` + `J-15` |
| `F-P2-013` | — | New | `J-32`, `J-63` + `J-15` |
| `F-P2-014` | — | New | `J-17`, `J-21`, `J-41` + `J-15` |
| `F-P2-015` | — | New | `J-30` + `J-15` |
| `F-P2-016` | — | New | `J-17`, `J-38`, `J-40` + `J-15` |
| `F-P3-001` | — | New | `J-25`, `J-42` + `J-15` |
| `F-P3-002` | `PYPOST-810` | New | `J-16` + `J-15` |
| `F-P3-003` | — | New | `J-16`, `J-55` + `J-15` |
| `F-P3-004` | — | New | `J-20`, `J-70` + `J-15` |
| `F-P3-005` | — | New | `J-26`, `J-33` + `J-15` |

Coordination only (no finding raised here): `PYPOST-1621` (core decoupled from PySide6; footprint),
`PYPOST-1667` (OTel wiring), `PYPOST-1699` (broken `../LICENSE` link), `PYPOST-1270` (epic),
`1271`–`1274`, `1276`, `1277` (binary distribution), `PYPOST-1307` (`make` target for the dialog
inventory script; other `testing.md` lines than `F-P2-012`), `PYPOST-810` (legal questions,
§ 10.2; Done, so Step 7 routes them to `TD` items). `PYPOST-1275` is Done and is Google Drive
resumable upload templates, not binary distribution (ledger `J-14`).

**Ledger limit (Step 7):** `J-45` (`text ~ "mcp"`) was truncated at the `50`-result cap; more
results exist and were not fetched. `F-P0-003` stays New on the advisory-ID rows `J-76`–`J-80`
(`0` hits each).

### 17.2 Capability-gap ledger

| ID | Check without a `make` target | Recorded as | Affected sets | Proposed target | Owner |
| --- | --- | --- | --- | --- | --- |
| `CG-1` | Latest release / end-of-support per package | `Unverifiable — no make target` (`24` rows); in-range newer versions cited from `check-lock*` output | `24` declared packages | `make deps-outdated` | TD-4 |
| `CG-2` | Advisory scan of the `dev`, `otel`, build-system sets and of the installed environment | `Unverifiable — no make target` | `49` + `4` pins, build backend, installed set | `make security-audit-all` | TD-6 |
| `CG-3` | Unused / undeclared dependency gate | Inspection only (`S-2`); no gate | `24` declared, `17` imported modules | `make check-deps-usage` | TD-10 |
| `CG-4` | Wheel member listing, built `METADATA`, wheel-to-wheel comparison | `Unverifiable — no make target` | `338` expected members, metadata fields | `make wheel-inventory` | TD-8 |
| `CG-5` | SBOM generation | `Unverifiable — no make target` | All shipped sets | `make sbom` | TD-5 |
| `CG-6` | Installed environment matches lock | `Unverifiable — no make target`; difference read from the `install` log instead | `11` install paths | `make check-install-lock` | TD-3 |
| `CG-7` | Advisory description / affected functions (plausible use) | `unknown` for `27` IDs; graded plausible (refinement 4) | `27` advisory IDs | `security-audit` with descriptions | TD-6 |
| `CG-8` | Tool version report (`uv` on `PATH`, `pip`, `pip-audit`, `pip-licenses`) | `Unverifiable — no make target` | Local gate tools | `make tool-versions` | TD-9 |

`CG-1`–`CG-6` were seeded by the design; `CG-7` and `CG-8` were found during execution.

### 17.3 Jira query ledger

`98` queries for the orchestrator, full table in appendix `I`; run in Step 7, results in its Result
column:

| Kind | Rows |
| --- | --- |
| Failing test | `J-1`–`J-11` (`11`) |
| Failing test (expected, passed) | `J-12` |
| Status confirmation | `J-13` |
| Open-key confirmation | `J-14` |
| Sibling range | `J-15` |
| File dedupe | `J-16`–`J-30` (`15`) |
| Gate/tool dedupe | `J-31`–`J-42` (`12`) |
| Package dedupe | `J-43`–`J-57` (`15`) |
| Resource dedupe | `J-58`–`J-63` (`6`) |
| CI-input dedupe | `J-64`–`J-71` (`8`) |
| Advisory dedupe | `J-72`–`J-98` (`27`) |

## 18. Tech-Debt Preview (`TD-n`)

Proposed consolidation for Step 7; priority = highest member severity (P0 Highest, P1 High, P2
Medium, P3 Low). No Jira issue is created in Step 4.

| TD | Title | Priority | Findings | Capability gaps | Scope |
| --- | --- | --- | --- | --- | --- |
| `TD-1` ([PYPOST-1705](https://pypost.atlassian.net/browse/PYPOST-1705)) | Upgrade vulnerable runtime packages and refresh the production lock | Highest | `F-P0-001`, `F-P0-002`, `F-P0-003`, `F-P0-004`, `F-P0-005`, `F-P1-001` | — | certifi, cryptography, mcp, pyjwt, urllib3; assess the no-fix pyjwt ID |
| `TD-2` ([PYPOST-1706](https://pypost.atlassian.net/browse/PYPOST-1706)) | Ship every runtime module and resource in the wheel | Highest | `F-P0-006`, `F-P2-001` | — | styles, theme, qss, icons; entry-point import smoke from the wheel |
| `TD-3` ([PYPOST-1707](https://pypost.atlassian.net/browse/PYPOST-1707)) | Make installs consume hashed, cross-consistent, per-Python locks | High | `F-P1-003`, `F-P2-003`, `F-P2-015`, `F-P2-016` | `CG-6` | constraints install, dev lock constrained by runtime, hashes, markers |
| `TD-4` ([PYPOST-1708](https://pypost.atlassian.net/browse/PYPOST-1708)) | Redesign lock gates and the update path | High | `F-P1-004`, `F-P2-014` | `CG-1` | offline satisfiability vs scheduled currency, `--upgrade`, Dependabot grouping |
| `TD-5` ([PYPOST-1709](https://pypost.atlassian.net/browse/PYPOST-1709)) | Lock-based license inventory covering every shipped set | High | `F-P1-005`, `F-P2-009`, `F-P3-001` | `CG-5` | env-independent generator, otel rows, SPDX normalization, SBOM |
| `TD-6` ([PYPOST-1710](https://pypost.atlassian.net/browse/PYPOST-1710)) | Advisory coverage for all sets with pinned tools and one suppression file | High | `F-P1-006`, `F-P2-008`, `F-P2-010`, `F-P3-005` | `CG-2`, `CG-7` | dev/otel scan, scanner pin, descriptions, exception parity |
| `TD-7` ([PYPOST-1711](https://pypost.atlassian.net/browse/PYPOST-1711)) | Harden CI inputs | High | `F-P1-008`, `F-P2-004`, `F-P2-005`, `F-P2-006` | — | secret scope in `jira-mcp-live-smoke`, pinned pip/apt/runner, workflow permissions |
| `TD-8` ([PYPOST-1712](https://pypost.atlassian.net/browse/PYPOST-1712)) | Complete and CI-run the wheel gate on a clean build | High | `F-P1-007`, `F-P2-013` | `CG-4` | full member model, entry points, METADATA, clean `build/` |
| `TD-9` ([PYPOST-1713](https://pypost.atlassian.net/browse/PYPOST-1713)) | Run supply-chain gates through `make` in CI | Medium | `F-P2-007`, `F-P3-004` | `CG-8` | raw command parity, cache keys, tool version report |
| `TD-10` ([PYPOST-1714](https://pypost.atlassian.net/browse/PYPOST-1714)) | Declare directly imported packages | Medium | `F-P2-002` | `CG-3` | starlette, uvicorn, httpx, anyio, shiboken6; usage gate |
| `TD-11` ([PYPOST-1715](https://pypost.atlassian.net/browse/PYPOST-1715)) | Correct supply-chain claims in licensing, setup, testing docs | Medium | `F-P2-012` | — | `28` Inaccurate claims from `E-6` |
| `TD-12` ([PYPOST-1716](https://pypost.atlassian.net/browse/PYPOST-1716)) | Modernize packaging metadata | Low | `F-P3-002`, `F-P3-003` | — | PEP 639 license, bounded build backend |

`F-P2-011` (`dependencies_audit.md`) is corrected by this task's Step 8 and needs no TD.

## 19. Appendices

### Appendix G — Scanner and helper sources (verbatim)

All files live under `/tmp/claude-501/s/111847176385/scratchpad/p1620/`. Each `scan/*.py` begins
with the shared guard block (`scan/_guard_block.txt`, reproduced inside each file). Fixtures for
`SC-3` and `SC-7` follow the scanners, then the report generators `gen/*.py` (data and renderers for
`E-1`–`E-7` and § 16–19; `DV-7`). The renderers now start with the same guard block.

#### `scan/_guard_block.txt`

````python
# --- guard (PYPOST-1620 scanner contract): installed before any work ---
import os
import sys

OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1620/out"
_GIT_OK = {"ls-files", "log", "show", "rev-parse", "cat-file", "ls-tree", "check-ignore", "grep"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_PATHLIKE = (str, bytes, os.PathLike)


def _inside_out(path):
    try:
        real = os.path.realpath(os.fsdecode(path))
    except (TypeError, ValueError):
        return False
    return real == OUT or real.startswith(OUT + os.sep)


def _guard(event, args):
    if event == "open":
        path, mode, flags = args
        writes = isinstance(mode, str) and any(c in mode for c in "wax+")
        writes = writes or (isinstance(flags, int) and flags > 0 and bool(flags & _WRITE_FLAGS))
        if writes and not (isinstance(path, _PATHLIKE) and _inside_out(path)):
            raise PermissionError(f"guard: write open blocked: {path!r}")
    elif event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "shutil.rmtree"}:
        paths = [a for a in args if isinstance(a, _PATHLIKE)]
        if not paths or not all(_inside_out(p) for p in paths):
            raise PermissionError(f"guard: {event} blocked: {args!r}")
    elif event in {"socket.connect", "socket.getaddrinfo", "socket.bind", "socket.sendto"}:
        raise PermissionError(f"guard: network blocked: {event}")
    elif event in {"os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"}:
        raise PermissionError(f"guard: process blocked: {event}")
    elif event == "subprocess.Popen":
        argv = [os.fsdecode(a) for a in (args[1] or [])]
        sub = [a for a in argv[1:] if not a.startswith("-")]
        if (not argv or os.path.basename(argv[0]) != "git" or "--no-optional-locks" not in argv
                or not sub or sub[0] not in _GIT_OK):
            raise PermissionError(f"guard: subprocess blocked: {argv!r}")


sys.addaudithook(_guard)
# --- end guard ---
````

#### `scan/s1_decl_locks.py`

````python
"""S-1: declarations and locks (PYPOST-1620). Usage: python3 -I -B s1_decl_locks.py <repo>."""
# --- guard (PYPOST-1620 scanner contract): installed before any work ---
import os
import sys

OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1620/out"
_GIT_OK = {"ls-files", "log", "show", "rev-parse", "cat-file", "ls-tree", "check-ignore", "grep"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_PATHLIKE = (str, bytes, os.PathLike)


def _inside_out(path):
    try:
        real = os.path.realpath(os.fsdecode(path))
    except (TypeError, ValueError):
        return False
    return real == OUT or real.startswith(OUT + os.sep)


def _guard(event, args):
    if event == "open":
        path, mode, flags = args
        writes = isinstance(mode, str) and any(c in mode for c in "wax+")
        writes = writes or (isinstance(flags, int) and flags > 0 and bool(flags & _WRITE_FLAGS))
        if writes and not (isinstance(path, _PATHLIKE) and _inside_out(path)):
            raise PermissionError(f"guard: write open blocked: {path!r}")
    elif event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "shutil.rmtree"}:
        paths = [a for a in args if isinstance(a, _PATHLIKE)]
        if not paths or not all(_inside_out(p) for p in paths):
            raise PermissionError(f"guard: {event} blocked: {args!r}")
    elif event in {"socket.connect", "socket.getaddrinfo", "socket.bind", "socket.sendto"}:
        raise PermissionError(f"guard: network blocked: {event}")
    elif event in {"os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"}:
        raise PermissionError(f"guard: process blocked: {event}")
    elif event == "subprocess.Popen":
        argv = [os.fsdecode(a) for a in (args[1] or [])]
        sub = [a for a in argv[1:] if not a.startswith("-")]
        if (not argv or os.path.basename(argv[0]) != "git" or "--no-optional-locks" not in argv
                or not sub or sub[0] not in _GIT_OK):
            raise PermissionError(f"guard: subprocess blocked: {argv!r}")


sys.addaudithook(_guard)
# --- end guard ---

import json
import re
import tomllib
from pathlib import Path

REPO = Path(sys.argv[1])
NORM = re.compile(r"[-_.]+")
PIN = re.compile(r"^([A-Za-z0-9_.-]+)==([^\s;\\]+)")
REQ = re.compile(r"^([A-Za-z0-9_.-]+)(\[[^\]]*\])?\s*(.*)$")
LOCKS = {"prod": "requirements.txt", "dev": "requirements-dev.txt", "otel": "requirements-otel.txt"}
INS = {"runtime": "requirements.in", "dev": "requirements-dev.in", "otel": "requirements-otel.in"}
SET_LOCK = {"runtime": "prod", "dev": "dev", "otel": "otel"}


def norm(name):
    return NORM.sub("-", name).lower()


def split_req(text):
    m = REQ.match(text.strip())
    return norm(m.group(1)), m.group(1), (m.group(3) or "").replace(" ", "")


def parse_in(path):
    out = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if line:
            n, disp, c = split_req(line)
            out[n] = (disp, c)
    return out


def parse_lock(path):
    pins, via, hashes, cur, in_via = {}, {}, 0, None, False
    lines = path.read_text(encoding="utf-8").splitlines()
    for raw in lines:
        hashes += raw.count("--hash")
        m = PIN.match(raw)
        if m:
            cur = norm(m.group(1))
            pins[cur] = (m.group(1), m.group(2))
            via[cur] = []
            in_via = False
            continue
        s = raw.strip()
        if cur and s.startswith("# via"):
            rest = s[len("# via"):].strip()
            if rest:
                via[cur].append(rest)
            in_via = True
        elif cur and in_via and s.startswith("#   "):
            via[cur].append(s[1:].strip())
        elif cur and in_via and s.startswith("#"):
            via[cur].append(s[1:].strip())
    return pins, via, hashes, lines[:2]


def major(v):
    m = re.match(r"(\d+)", v or "")
    return int(m.group(1)) if m else None


def pin_style(c):
    if c.startswith("=="):
        return "exact"
    if "<" in c and ">" in c:
        return "compatible range"
    return "open range"


def major_open(c, locked):
    if c.startswith("==") or not locked:
        return False
    ups = re.findall(r"<=?([0-9][0-9.]*)", c)
    if not ups:
        return True
    up = ups[0]
    lm = major(locked)
    um = major(up)
    if c[c.index(up) - 2:c.index(up)] == "<=":
        return um > lm
    nums = [int(x) for x in up.split(".") if x.isdigit()]
    # "<N" admits majors up to N-1; "<N.M" admits major N
    top = um - 1 if all(x == 0 for x in nums[1:]) or len(nums) == 1 else um
    return top > lm


def ancestors(name, via, direct_names, seen=None):
    seen = seen or set()
    res = set()
    for v in via.get(name, []):
        if v.startswith("-r "):
            res.add("(direct)")
            continue
        p = norm(v.split()[0])
        if p in direct_names:
            res.add(p)
        elif p not in seen:
            seen.add(p)
            res |= ancestors(p, via, direct_names, seen)
    return res


py = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
decl = {"runtime": [split_req(x) for x in py["project"]["dependencies"]]}
for extra, items in py["project"]["optional-dependencies"].items():
    decl[extra] = [split_req(x) for x in items]
decl["build-system"] = [split_req(x) for x in py["build-system"]["requires"]]
ins = {s: parse_in(REPO / f) for s, f in INS.items()}
locks = {k: parse_lock(REPO / f) for k, f in LOCKS.items()}

records, mismatches, summary = [], [], {}
for s, items in decl.items():
    py_map = {n: (d, c) for n, d, c in items}
    in_map = ins.get(s)
    if in_map is not None:
        for n in sorted(set(py_map) | set(in_map)):
            a, b = py_map.get(n), in_map.get(n)
            if a is None or b is None or a[1] != b[1]:
                mismatches.append({"set": s, "name": n, "pyproject": a and a[1], "in": b and b[1]})
        summary[f"order_equal_{s}"] = list(py_map) == list(in_map)
    for n, d, c in items:
        lk = SET_LOCK.get(s)
        locked = locks[lk][0].get(n, (None, None))[1] if lk else None
        records.append({
            "name": n, "display_name": d, "set": s, "direct": True, "via": ["(declared)"],
            "pyproject_constraint": c, "in_constraint": (in_map or {}).get(n, (None, None))[1],
            "decl_match": in_map is None or (in_map.get(n, (None, ""))[1] == c),
            "pin_style": pin_style(c), "locked": locked, "major_open": major_open(c, locked),
        })

all_names = set()
for lk, (pins, via, hashes, header) in locks.items():
    s = {"prod": "runtime", "dev": "dev", "otel": "otel"}[lk]
    direct_names = {n for n, _, _ in decl[s]}
    summary[f"pins_{lk}"] = len(pins)
    summary[f"hashes_{lk}"] = hashes
    summary[f"header_{lk}"] = header
    all_names |= set(pins)
    for n, (disp, ver) in pins.items():
        if n in direct_names:
            continue
        records.append({
            "name": n, "display_name": disp, "set": s, "direct": False,
            "via": via[n], "direct_ancestors": sorted(ancestors(n, via, direct_names)),
            "locked": ver,
        })

disagree = []
for n in sorted(all_names):
    vers = {lk: locks[lk][0][n][1] for lk in locks if n in locks[lk][0]}
    if len(vers) > 1:
        disagree.append({"name": n, "versions": vers, "agree": len(set(vers.values())) == 1})
summary["distinct_names"] = len(all_names)
summary["total_pins"] = sum(summary[f"pins_{k}"] for k in locks)
summary["shared"] = disagree
summary["decl_counts"] = {s: len(v) for s, v in decl.items()}
summary["mismatches"] = mismatches
lockver = {lk: {n: v for n, (_, v) in locks[lk][0].items()} for lk in locks}
with open(f"{OUT}/s1-records.jsonl", "w", encoding="utf-8") as fh:
    for r in records:
        fh.write(json.dumps(r, sort_keys=True) + "\n")
with open(f"{OUT}/s1-summary.json", "w", encoding="utf-8") as fh:
    json.dump({"summary": summary, "lock_versions": lockver}, fh, indent=1, sort_keys=True)
print(json.dumps({k: v for k, v in summary.items() if k != "shared"}, sort_keys=True))
print("shared:", json.dumps(disagree))
````

#### `scan/s2_imports.py`

````python
"""S-2: third-party imports per tree and tool invocations (PYPOST-1620). Usage: python3 -I -B s2_imports.py <repo> [<fixture-dir>]."""
# --- guard (PYPOST-1620 scanner contract): installed before any work ---
import os
import sys

OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1620/out"
_GIT_OK = {"ls-files", "log", "show", "rev-parse", "cat-file", "ls-tree", "check-ignore", "grep"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_PATHLIKE = (str, bytes, os.PathLike)


def _inside_out(path):
    try:
        real = os.path.realpath(os.fsdecode(path))
    except (TypeError, ValueError):
        return False
    return real == OUT or real.startswith(OUT + os.sep)


def _guard(event, args):
    if event == "open":
        path, mode, flags = args
        writes = isinstance(mode, str) and any(c in mode for c in "wax+")
        writes = writes or (isinstance(flags, int) and flags > 0 and bool(flags & _WRITE_FLAGS))
        if writes and not (isinstance(path, _PATHLIKE) and _inside_out(path)):
            raise PermissionError(f"guard: write open blocked: {path!r}")
    elif event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "shutil.rmtree"}:
        paths = [a for a in args if isinstance(a, _PATHLIKE)]
        if not paths or not all(_inside_out(p) for p in paths):
            raise PermissionError(f"guard: {event} blocked: {args!r}")
    elif event in {"socket.connect", "socket.getaddrinfo", "socket.bind", "socket.sendto"}:
        raise PermissionError(f"guard: network blocked: {event}")
    elif event in {"os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"}:
        raise PermissionError(f"guard: process blocked: {event}")
    elif event == "subprocess.Popen":
        argv = [os.fsdecode(a) for a in (args[1] or [])]
        sub = [a for a in argv[1:] if not a.startswith("-")]
        if (not argv or os.path.basename(argv[0]) != "git" or "--no-optional-locks" not in argv
                or not sub or sub[0] not in _GIT_OK):
            raise PermissionError(f"guard: subprocess blocked: {argv!r}")


sys.addaudithook(_guard)
# --- end guard ---

import ast
import json
import re
import subprocess
from pathlib import Path

REPO = Path(sys.argv[1])
FIXTURE_DIR = Path(sys.argv[2]) if len(sys.argv) > 2 else None
SITE = REPO / ".venv/lib/python3.13/site-packages"
STD = set(sys.stdlib_module_names) | {"__future__"}
NORM = re.compile(r"[-_.]+")


def norm(n):
    return NORM.sub("-", n).lower()


def git_files(*paths):
    out = subprocess.run(["git", "--no-optional-locks", "ls-files", "--", *paths], cwd=REPO,
                         capture_output=True, text=True, check=True).stdout
    return [p for p in out.splitlines() if p]


def module_to_dist():
    """Import-name map from installed dist-info top_level.txt, else RECORD top dirs (names only)."""
    m, read = {}, []
    for di in sorted(SITE.glob("*.dist-info")):
        dist = di.name[:-len(".dist-info")].rsplit("-", 1)[0]
        tl = di / "top_level.txt"
        names = set()
        if tl.is_file():
            names = {x.strip() for x in tl.read_text(encoding="utf-8").splitlines() if x.strip()}
            read.append(f"{di.name}/top_level.txt")
        elif (di / "RECORD").is_file():
            read.append(f"{di.name}/RECORD")
            for line in (di / "RECORD").read_text(encoding="utf-8").splitlines():
                first = line.split(",", 1)[0].split("/", 1)[0]
                if first.endswith(".py"):
                    first = first[:-3]
                if first and not first.endswith((".dist-info", ".data")) and first not in {"..", "__pycache__"}:
                    names.add(first)
        for n in names:
            m.setdefault(n, set()).add(norm(dist))
    return {k: sorted(v) for k, v in m.items()}, read


class Visitor(ast.NodeVisitor):
    def __init__(self):
        self.found = []  # (top, context, line)
        self.ctx = []

    def _cur(self):
        return self.ctx[-1] if self.ctx else "module"

    def visit_If(self, node):
        test = ast.unparse(node.test)
        if "TYPE_CHECKING" in test:
            self.ctx.append("type_checking")
            for n in node.body:
                self.visit(n)
            self.ctx.pop()
            for n in node.orelse:
                self.visit(n)
        else:
            self.generic_visit(node)

    def visit_Try(self, node):
        handlers = " ".join(ast.unparse(h.type) for h in node.handlers if h.type is not None)
        if "ImportError" in handlers or "ModuleNotFoundError" in handlers:
            self.ctx.append("guarded" if self._cur() == "module" else self._cur())
            for n in node.body:
                self.visit(n)
            self.ctx.pop()
            for n in node.handlers + node.orelse + node.finalbody:
                self.visit(n)
        else:
            self.generic_visit(node)

    visit_TryStar = visit_Try

    def _func(self, node):
        self.ctx.append("lazy" if self._cur() in {"module", "guarded"} else self._cur())
        self.generic_visit(node)
        self.ctx.pop()

    visit_FunctionDef = visit_AsyncFunctionDef = _func

    def visit_Import(self, node):
        for a in node.names:
            self.found.append((a.name.split(".")[0], self._cur(), node.lineno))

    def visit_ImportFrom(self, node):
        if node.level == 0 and node.module:
            self.found.append((node.module.split(".")[0], self._cur(), node.lineno))

    def visit_Call(self, node):
        f = ast.unparse(node.func)
        if f in {"importlib.import_module", "import_module", "__import__"} and node.args:
            a = node.args[0]
            if isinstance(a, ast.Constant) and isinstance(a.value, str):
                self.found.append((a.value.split(".")[0], "dynamic", node.lineno))
            else:
                self.found.append(("<non-literal>", "dynamic", node.lineno))
        self.generic_visit(node)


def first_party(rel, tracked_top):
    # Sibling modules are importable by absolute name only where the importer's directory is on
    # sys.path: tests/ (pytest rootdir insertion) and scripts/ (python scripts/x.py). Not pypost/.
    if not str(rel).startswith(("tests/", "scripts/")):
        return tracked_top
    d = (REPO / rel).parent
    local = {p.stem for p in d.glob("*.py")} | {p.name for p in d.iterdir() if p.is_dir()}
    return tracked_top | local


def scan_file(path, rel, tracked_top):
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(rel))
    except SyntaxError as exc:
        return None, str(exc)
    v = Visitor()
    v.visit(tree)
    fp = first_party(rel, tracked_top) if tracked_top is not None else set()
    res = []
    for top, ctx, line in v.found:
        if top in STD or top in fp:
            continue
        res.append({"module": top, "context": ctx, "line": line})
    return res, None


if FIXTURE_DIR is not None:  # SC-3 mode
    for f in sorted(FIXTURE_DIR.glob("*.py")):
        res, err = scan_file(f, f, None)
        print(f.name, json.dumps(sorted({(r["module"], r["context"]) for r in res})))
    raise SystemExit(0)

files = git_files("pypost", "scripts", "tests")
tracked_top = {p.split("/")[0].removesuffix(".py") for p in git_files(".")}
m2d, read = module_to_dist()
per_tree, records, errors = {}, [], []
for rel in files:
    if not rel.endswith(".py"):
        continue
    res, err = scan_file(REPO / rel, rel, tracked_top)
    if err:
        errors.append((rel, err))
        continue
    tree = rel.split("/")[0]
    for r in res:
        r.update({"file": rel, "tree": tree, "dists": m2d.get(r["module"], [])})
        records.append(r)
        per_tree.setdefault(tree, {}).setdefault(r["module"], set()).add(rel)

# invocations of tools in Makefile, CI, pyproject
inv = {}
sources = {"Makefile": REPO / "Makefile", ".github/workflows/test.yml": REPO / ".github/workflows/test.yml",
           "pyproject.toml": REPO / "pyproject.toml", ".flake8/setup.cfg/tox.ini": None}
tools = {
    "pytest": r"\bpytest\b", "pytest-cov": r"--cov\b|\btest-cov\b|\[tool\.coverage", "pytest-timeout": r"timeout\(|pytest-timeout|--timeout",
    "flake8": r"\bflake8\b", "flake8-print": r"flake8-print|\bT20\d\b", "mypy": r"\bmypy\b|check_mypy_baseline",
    "types-pyyaml": r"\bmypy\b|check_mypy_baseline", "types-pyside6": r"\bmypy\b|check_mypy_baseline",
    "pip-audit": r"pip-audit", "pip-licenses": r"pip-licenses|generate_license_inventory",
    "opentelemetry-api": r"opentelemetry", "opentelemetry-sdk": r"opentelemetry",
}
for src, p in sources.items():
    if p is None:
        continue
    text = p.read_text(encoding="utf-8").splitlines()
    for tool, rx in tools.items():
        hits = [f"{src}:{i}" for i, line in enumerate(text, 1) if re.search(rx, line)]
        if hits:
            inv.setdefault(tool, []).extend(hits)
cfgs = [c for c in (".flake8", "setup.cfg", "tox.ini", "pytest.ini") if (REPO / c).is_file()]
with open(f"{OUT}/s2-imports.jsonl", "w", encoding="utf-8") as fh:
    for r in records:
        fh.write(json.dumps(r, sort_keys=True) + "\n")
summary = {t: {m: len(fs) for m, fs in sorted(mods.items())} for t, mods in per_tree.items()}
with open(f"{OUT}/s2-summary.json", "w", encoding="utf-8") as fh:
    json.dump({"per_tree_files": summary, "module_to_dist": m2d, "invocations": inv, "config_files": cfgs,
               "parse_errors": errors, "py_files": sum(1 for f in files if f.endswith(".py")),
               "dist_info_read": read}, fh, indent=1, sort_keys=True)
for t in sorted(summary):
    print(t, json.dumps(summary[t]))
print("parse_errors", errors, "config_files", cfgs)
````

#### `scan/s3_logs.py`

````python
"""S-3: gate-log parser for Phases 0-2 td-log outputs (fresh lock resolutions, install versions, pip-audit rows) (PYPOST-1620).
Usage: python3 -I -B s3_logs.py <logs-dir> <out/s1-summary.json>."""
# --- guard (PYPOST-1620 scanner contract): installed before any work ---
import os
import sys

OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1620/out"
_GIT_OK = {"ls-files", "log", "show", "rev-parse", "cat-file", "ls-tree", "check-ignore", "grep"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_PATHLIKE = (str, bytes, os.PathLike)


def _inside_out(path):
    try:
        real = os.path.realpath(os.fsdecode(path))
    except (TypeError, ValueError):
        return False
    return real == OUT or real.startswith(OUT + os.sep)


def _guard(event, args):
    if event == "open":
        path, mode, flags = args
        writes = isinstance(mode, str) and any(c in mode for c in "wax+")
        writes = writes or (isinstance(flags, int) and flags > 0 and bool(flags & _WRITE_FLAGS))
        if writes and not (isinstance(path, _PATHLIKE) and _inside_out(path)):
            raise PermissionError(f"guard: write open blocked: {path!r}")
    elif event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "shutil.rmtree"}:
        paths = [a for a in args if isinstance(a, _PATHLIKE)]
        if not paths or not all(_inside_out(p) for p in paths):
            raise PermissionError(f"guard: {event} blocked: {args!r}")
    elif event in {"socket.connect", "socket.getaddrinfo", "socket.bind", "socket.sendto"}:
        raise PermissionError(f"guard: network blocked: {event}")
    elif event in {"os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"}:
        raise PermissionError(f"guard: process blocked: {event}")
    elif event == "subprocess.Popen":
        argv = [os.fsdecode(a) for a in (args[1] or [])]
        sub = [a for a in argv[1:] if not a.startswith("-")]
        if (not argv or os.path.basename(argv[0]) != "git" or "--no-optional-locks" not in argv
                or not sub or sub[0] not in _GIT_OK):
            raise PermissionError(f"guard: subprocess blocked: {argv!r}")


sys.addaudithook(_guard)
# --- end guard ---

import json
import re
from pathlib import Path

LOGS = Path(sys.argv[1])
S1 = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))["lock_versions"]
NORM = re.compile(r"[-_.]+")
PIN = re.compile(r"^([A-Za-z0-9_.-]+)==(\S+)$")
SAT = re.compile(r"^Requirement already satisfied: ([A-Za-z0-9_.-]+)(\[[^\]]*\])?([^ ]*) in \S+(?: \(from ([^)]*)\))? \(([^)]+)\)$")
ADV = re.compile(r"^([A-Za-z0-9_.-]+)\s+(\S+)\s+((?:PYSEC|CVE|GHSA)-\S+)\s*(\S*)\s*$")


def norm(n):
    return NORM.sub("-", n).lower()


def fresh(log):
    pins = {}
    for line in (LOGS / log).read_text(encoding="utf-8").splitlines():
        m = PIN.match(line)
        if m:
            pins[norm(m.group(1))] = m.group(2)
    return pins


drift = {}
for lk, log in (("prod", "05-check-lock.log"), ("dev", "05-check-lock-dev.log"), ("otel", "05-check-lock-otel.log")):
    f, c = fresh(log), S1[lk]
    drift[lk] = {
        "fresh_count": len(f), "committed_count": len(c),
        "added": {n: f[n] for n in sorted(set(f) - set(c))},
        "removed": {n: c[n] for n in sorted(set(c) - set(f))},
        "changed": {n: [c[n], f[n]] for n in sorted(set(f) & set(c)) if f[n] != c[n]},
    }
inst = {}
for log in ("07-security-audit.log", "08-check-license-inventory.log"):
    vers = {}
    for line in (LOGS / log).read_text(encoding="utf-8").splitlines():
        m = SAT.match(line)
        if m:
            vers[norm(m.group(1))] = {"installed": m.group(5), "spec": m.group(3), "from": m.group(4)}
    inst[log] = vers
iv = inst["07-security-audit.log"]
vs_lock = {}
for lk in ("prod", "dev", "otel"):
    vs_lock[lk] = {
        "in_lock_and_log": sum(1 for n in S1[lk] if n in iv),
        "differs": {n: [S1[lk][n], iv[n]["installed"]] for n in sorted(S1[lk]) if n in iv and iv[n]["installed"] != S1[lk][n]},
        "locked_not_in_install_log": sorted(n for n in S1[lk] if n not in iv),
    }
adv = []
for line in (LOGS / "07-security-audit.log").read_text(encoding="utf-8").splitlines():
    m = ADV.match(line)
    if m:
        adv.append({"package": m.group(1), "version": m.group(2), "id": m.group(3),
                    "fix_versions": m.group(4).split(",") if m.group(4) else []})
distinct = sorted({(a["package"], a["version"], a["id"], ",".join(a["fix_versions"])) for a in adv})
summary = {"lock_drift": drift, "install_vs_lock": vs_lock,
           "install_log_entries": {k: len(v) for k, v in inst.items()},
           "install_logs_identical": inst["07-security-audit.log"] == inst["08-check-license-inventory.log"],
           "advisory_rows": len(adv), "advisory_distinct": len(distinct),
           "advisory_by_package": {p: sorted({a["id"] for a in adv if a["package"] == p}) for p in sorted({a["package"] for a in adv})}}
with open(f"{OUT}/s3-logs.json", "w", encoding="utf-8") as fh:
    json.dump({"summary": summary, "install_versions": iv, "advisories": adv, "advisories_distinct": distinct}, fh, indent=1, sort_keys=True)
print(json.dumps(summary, indent=1, sort_keys=True))
````

#### `scan/s4_ci.py`

````python
"""S-4: CI jobs and steps of test.yml and the composite action (PYPOST-1620). Usage: python3 -I -B s4_ci.py <repo>."""
# --- guard (PYPOST-1620 scanner contract): installed before any work ---
import os
import sys

OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1620/out"
_GIT_OK = {"ls-files", "log", "show", "rev-parse", "cat-file", "ls-tree", "check-ignore", "grep"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_PATHLIKE = (str, bytes, os.PathLike)


def _inside_out(path):
    try:
        real = os.path.realpath(os.fsdecode(path))
    except (TypeError, ValueError):
        return False
    return real == OUT or real.startswith(OUT + os.sep)


def _guard(event, args):
    if event == "open":
        path, mode, flags = args
        writes = isinstance(mode, str) and any(c in mode for c in "wax+")
        writes = writes or (isinstance(flags, int) and flags > 0 and bool(flags & _WRITE_FLAGS))
        if writes and not (isinstance(path, _PATHLIKE) and _inside_out(path)):
            raise PermissionError(f"guard: write open blocked: {path!r}")
    elif event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "shutil.rmtree"}:
        paths = [a for a in args if isinstance(a, _PATHLIKE)]
        if not paths or not all(_inside_out(p) for p in paths):
            raise PermissionError(f"guard: {event} blocked: {args!r}")
    elif event in {"socket.connect", "socket.getaddrinfo", "socket.bind", "socket.sendto"}:
        raise PermissionError(f"guard: network blocked: {event}")
    elif event in {"os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"}:
        raise PermissionError(f"guard: process blocked: {event}")
    elif event == "subprocess.Popen":
        argv = [os.fsdecode(a) for a in (args[1] or [])]
        sub = [a for a in argv[1:] if not a.startswith("-")]
        if (not argv or os.path.basename(argv[0]) != "git" or "--no-optional-locks" not in argv
                or not sub or sub[0] not in _GIT_OK):
            raise PermissionError(f"guard: subprocess blocked: {argv!r}")


sys.addaudithook(_guard)
# --- end guard ---

import json
import re
from pathlib import Path

REPO = Path(sys.argv[1])
WF = ".github/workflows/test.yml"
ACT = ".github/actions/install-qt-egl-runtime/action.yml"
SHA = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")


def indent(line):
    return len(line) - len(line.lstrip(" "))


def classify_ref(ref, comment):
    if ref.startswith("./"):
        return "local"
    if SHA.match(ref):
        return "SHA + version comment" if comment else "SHA"
    tail = ref.split("@", 1)[1] if "@" in ref else ""
    return "tag" if re.match(r"^v?\d", tail) else "branch"


def unpinned(text):
    found = []
    if re.search(r"pip install --upgrade pip", text):
        found.append("pip install --upgrade pip (unpinned pip)")
    if re.search(r'pip install -e "\.\[', text) or re.search(r"\bmake install\b", text):
        found.append("tools and dependencies from pyproject.toml ranges")
    if "apt-get install" in text:
        pk = re.findall(r"^\s+(lib[\w.+-]+)", text, re.M)
        unv = [p for p in pk if "=" not in p]
        found.append(f"apt-get install of {len(unv)} unversioned packages: {', '.join(unv)}")
    if "apt-get update" in text:
        found.append("apt-get update (live Ubuntu archive state)")
    return found


def gate_of(text):
    gates = []
    for g, rx in [("check-lock", r"make check-lock\b(?!-)"), ("check-lock-dev", r"make check-lock-dev"),
                  ("check-lock-otel", r"make check-lock-otel"), ("security-audit (raw pip-audit)", r"(^|run:)\s*pip-audit "),
                  ("check-license-inventory (raw script)", r"generate_license_inventory\.py --check"),
                  ("lint (raw flake8 + doc scripts)", r"python -m flake8"),
                  ("test (raw pytest)", r"python -m pytest tests/ "),
                  ("check-package-data", r"check-package-data|check_package_data")]:
        if re.search(rx, text, re.M):
            gates.append(g)
    return gates


def parse_steps(lines, start, end, step_indent, src, job):
    steps, cur = [], None
    for i in range(start, end):
        line = lines[i]
        if line.strip() == "" and cur is None:
            continue
        if indent(line) == step_indent and line.lstrip().startswith("- "):
            if cur:
                steps.append(cur)
            cur = {"src": src, "job": job, "line": i + 1, "body": [line]}
        elif cur is not None and (line.strip() == "" or indent(line) > step_indent):
            cur["body"].append(line)
    if cur:
        steps.append(cur)
    out = []
    for idx, st in enumerate(steps, 1):
        body = "\n".join(st["body"])
        m = re.search(r"uses:\s*([^\s#]+)\s*(#\s*(.*))?", body)
        name = re.search(r"name:\s*(.+)", body)
        rec = {"src": st["src"], "job": job, "step_index": idx, "line": st["line"],
               "name": name.group(1).strip() if name else None,
               "kind": "uses" if m else "run"}
        if m:
            rec["ref"] = m.group(1)
            rec["ref_style"] = classify_ref(m.group(1), m.group(3))
            rec["version_comment"] = (m.group(3) or "").strip()
            rec["dependabot_updatable"] = rec["ref_style"] != "local"
            pv = re.search(r"python-version:\s*(.+)", body)
            if pv:
                rec["python_version"] = pv.group(1).strip()
            ver = re.search(r"\bversion:\s*\"([^\"]+)\"", body)
            if ver and "setup-uv" in m.group(1):
                rec["tool_version"] = ver.group(1)
            cdp = re.findall(r"^\s+(pyproject\.toml|requirements[\w.-]*)$", body, re.M)
            if cdp:
                rec["cache_dependency_path"] = cdp
        else:
            rec["dependabot_updatable"] = False
        runm = re.search(r"run:\s*(\|)?\s*(.*)", body)
        run_text = body[runm.start():] if runm else ""
        rec["run_excerpt"] = (runm.group(2).strip() if runm and runm.group(2) else run_text.split("\n", 2)[1].strip() if run_text.count("\n") else "")[:120]
        rec["unpinned_inputs"] = unpinned(run_text) if run_text else []
        rec["gates"] = gate_of(run_text) if run_text else []
        rec["make_or_raw"] = ("make" if re.search(r"\bmake [a-z]", run_text) else "raw") if rec["gates"] else None
        rec["secrets_referenced"] = sorted(set(re.findall(r"secrets\.([A-Z_]+)", body)))
        out.append(rec)
    return out


lines = (REPO / WF).read_text(encoding="utf-8").splitlines()
jobs_at = next(i for i, l in enumerate(lines) if l == "jobs:")
heads = [(i, re.match(r"^  ([a-z0-9_-]+):$", l).group(1)) for i, l in enumerate(lines)
         if i > jobs_at and re.match(r"^  ([a-z0-9_-]+):$", l)]
wf_level = "\n".join(lines[:jobs_at])
jobs, steps = [], []
for n, (i, job) in enumerate(heads):
    end = heads[n + 1][0] if n + 1 < len(heads) else len(lines)
    block = lines[i:end]
    text = "\n".join(block)
    perm_idx = next((k for k, l in enumerate(block) if l.strip() == "permissions:"), None)
    perms = []
    if perm_idx is not None:
        for l in block[perm_idx + 1:]:
            if indent(l) <= 4:
                break
            perms.append(l.strip())
    s_idx = next(k for k, l in enumerate(block) if l.strip() == "steps:")
    js = parse_steps(lines, i + s_idx + 1, end, 6, WF, job)
    steps.extend(js)
    runs_on = re.search(r"runs-on:\s*(\S+)", text).group(1)
    env_secrets = sorted(set(re.findall(r"secrets\.([A-Z_]+)", "\n".join(block[:s_idx]))))
    matrix = re.search(r"python-version:\s*\[([^\]]+)\]", text)
    jobs.append({"job": job, "line": i + 1, "runs_on": runs_on, "permissions": perms or None,
                 "environment": (re.search(r"^    environment:\s*(\S+)", text, re.M) or [None, None])[1],
                 "if": (re.search(r"^    if:\s*(.+)", text, re.M) or [None, None])[1],
                 "job_env_secrets": env_secrets, "matrix_python": matrix.group(1) if matrix else None,
                 "steps": len(js), "uses_steps": sum(1 for s in js if s["kind"] == "uses"),
                 "uses_local_action": any(s.get("ref", "").startswith("./") for s in js),
                 "install_steps": [s["line"] for s in js if any("ranges" in u for u in s["unpinned_inputs"])],
                 "pip_upgrade_steps": [s["line"] for s in js if any("upgrade pip" in u for u in s["unpinned_inputs"])],
                 "gates": sorted({g for s in js for g in s["gates"]}),
                 "runs_on_unpinned": runs_on.endswith("-latest")})
alines = (REPO / ACT).read_text(encoding="utf-8").splitlines()
a_idx = next(i for i, l in enumerate(alines) if l.strip() == "steps:")
steps.extend(parse_steps(alines, a_idx + 1, len(alines), 4, ACT, "(composite) install-qt-egl-runtime"))
summary = {"jobs": len(jobs), "steps_workflow": sum(j["steps"] for j in jobs),
           "steps_composite": sum(1 for s in steps if s["src"] == ACT),
           "uses_lines": sum(1 for s in steps if s["kind"] == "uses"),
           "workflow_level_permissions": "permissions:" in wf_level,
           "concurrency": "concurrency:" in "\n".join(lines), "pull_request_target": "pull_request_target" in wf_level,
           "triggers": [l.strip() for l in lines[:jobs_at] if re.match(r"^  [a-z_]+:", l)],
           "refs": sorted({(s["ref"], s["ref_style"], s.get("version_comment", "")) for s in steps if s["kind"] == "uses"})}
with open(f"{OUT}/s4-steps.jsonl", "w", encoding="utf-8") as fh:
    for s in steps:
        fh.write(json.dumps(s, sort_keys=True) + "\n")
with open(f"{OUT}/s4-jobs.json", "w", encoding="utf-8") as fh:
    json.dump({"summary": summary, "jobs": jobs}, fh, indent=1, sort_keys=True, default=list)
print(json.dumps(summary, default=list))
for j in jobs:
    print(json.dumps({k: j[k] for k in ("job", "line", "runs_on", "permissions", "environment", "steps", "install_steps", "pip_upgrade_steps", "gates", "job_env_secrets")}))
````

#### `scan/s5_licenses.py`

````python
"""S-5: license inventory rows (PYPOST-1620). Usage: python3 -I -B s5_licenses.py <repo> <out/s1-summary.json>."""
# --- guard (PYPOST-1620 scanner contract): installed before any work ---
import os
import sys

OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1620/out"
_GIT_OK = {"ls-files", "log", "show", "rev-parse", "cat-file", "ls-tree", "check-ignore", "grep"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_PATHLIKE = (str, bytes, os.PathLike)


def _inside_out(path):
    try:
        real = os.path.realpath(os.fsdecode(path))
    except (TypeError, ValueError):
        return False
    return real == OUT or real.startswith(OUT + os.sep)


def _guard(event, args):
    if event == "open":
        path, mode, flags = args
        writes = isinstance(mode, str) and any(c in mode for c in "wax+")
        writes = writes or (isinstance(flags, int) and flags > 0 and bool(flags & _WRITE_FLAGS))
        if writes and not (isinstance(path, _PATHLIKE) and _inside_out(path)):
            raise PermissionError(f"guard: write open blocked: {path!r}")
    elif event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "shutil.rmtree"}:
        paths = [a for a in args if isinstance(a, _PATHLIKE)]
        if not paths or not all(_inside_out(p) for p in paths):
            raise PermissionError(f"guard: {event} blocked: {args!r}")
    elif event in {"socket.connect", "socket.getaddrinfo", "socket.bind", "socket.sendto"}:
        raise PermissionError(f"guard: network blocked: {event}")
    elif event in {"os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"}:
        raise PermissionError(f"guard: process blocked: {event}")
    elif event == "subprocess.Popen":
        argv = [os.fsdecode(a) for a in (args[1] or [])]
        sub = [a for a in argv[1:] if not a.startswith("-")]
        if (not argv or os.path.basename(argv[0]) != "git" or "--no-optional-locks" not in argv
                or not sub or sub[0] not in _GIT_OK):
            raise PermissionError(f"guard: subprocess blocked: {argv!r}")


sys.addaudithook(_guard)
# --- end guard ---

import csv
import io
import json
import re
from pathlib import Path

REPO = Path(sys.argv[1])
S1 = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))["lock_versions"]
NORM = re.compile(r"[-_.]+")
SPDX = {"MIT", "MIT-0", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "PSF-2.0", "ISC", "MPL-2.0",
        "LGPL-3.0-only", "GPL-2.0-only", "GPL-3.0-only"}
CLASSIFIER = {"MIT License": "MIT", "BSD License": "BSD-? (variant not stated)",
              "Apache Software License": "Apache-2.0 (version not stated)",
              "Apache Software License v2": "Apache-2.0", "Mozilla Public License 2.0 (MPL 2.0)": "MPL-2.0"}
PERMISSIVE = {"MIT", "MIT-0", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "PSF-2.0", "ISC"}
WEAK = {"MPL-2.0", "LGPL-3.0-only", "LGPL-2.1-only", "LGPL-3.0-or-later"}
STRONG = {"GPL-2.0-only", "GPL-3.0-only", "AGPL-3.0-only"}


def norm(n):
    return NORM.sub("-", n).lower()


def ids(expr):
    return [t for t in re.split(r"\s+(?:OR|AND)\s+", expr) if t]


def category(raw):
    if not raw or raw.upper() == "UNKNOWN":
        return "unknown", None
    mapped = CLASSIFIER.get(raw, raw)
    base = mapped.split(" ")[0] if mapped.startswith(("BSD-?", "Apache-2.0 (")) else mapped
    if " OR " in raw:
        cats = [category(t)[0] for t in ids(raw)]
        order = ["permissive", "weak copyleft", "strong copyleft", "unknown"]
        least = min(cats, key=order.index)
        return f"dual or choice (least restrictive: {least})", raw
    if " AND " in raw:
        cats = [category(t)[0] for t in ids(raw)]
        order = ["permissive", "weak copyleft", "strong copyleft", "unknown"]
        return max(cats, key=order.index), raw
    if base in PERMISSIVE or base.startswith(("BSD-?", "Apache-2.0")):
        return "permissive", mapped
    if base in WEAK:
        return "weak copyleft", mapped
    if base in STRONG:
        return "strong copyleft", mapped
    return "unknown", None


text = (REPO / "LICENSES/transitive.csv").read_text(encoding="utf-8")
rows = list(csv.reader(io.StringIO(text)))
header, body = rows[0], rows[1:]
buf = io.StringIO()
csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_ALL).writerows(rows)
roundtrip = buf.getvalue() == text
spellings = {}
records = []
for name, ver, lic, url in body:
    cat, spdx = category(lic)
    q = []
    if not all(t in SPDX for t in ids(lic)):
        q.append("non-SPDX spelling")
    lockv = S1["prod"].get(norm(name))
    if lockv != ver:
        q.append(f"version {ver} != requirements.txt {lockv}")
    if spdx and " OR " not in lic and " AND " not in lic:
        spellings.setdefault(spdx.split(" ")[0], set()).add(lic)
    records.append({"name": name, "version": ver, "license_raw": lic, "category": cat,
                    "spdx_normalized": spdx, "quality_issue": q, "lock_version_match": lockv == ver,
                    "url_host": re.sub(r"^https?://([^/]+).*$", r"\1", url) if url else ""})
inv = {norm(r["name"]) for r in records}
prod = set(S1["prod"])
otel = set(S1["otel"])
dev = set(S1["dev"])
summary = {
    "rows": len(records), "header": header, "csv_roundtrip_identical": roundtrip,
    "by_license": {k: sum(1 for r in records if r["license_raw"] == k) for k in sorted({r["license_raw"] for r in records})},
    "by_category": {k: sum(1 for r in records if r["category"] == k) for k in sorted({r["category"] for r in records})},
    "quality_rows": sum(1 for r in records if r["quality_issue"]),
    "version_mismatch_rows": [r["name"] for r in records if not r["lock_version_match"]],
    "spelling_variants": {k: sorted(v) for k, v in spellings.items() if len(v) > 1},
    "prod_not_inventoried": sorted(prod - inv), "inventoried_not_prod": sorted(inv - prod),
    "otel_not_inventoried": sorted(otel - inv), "dev_not_inventoried_count": len(dev - inv),
    "urls_empty": [r["name"] for r in records if not r["url_host"] or r["url_host"] == "UNKNOWN"],
}
with open(f"{OUT}/s5-licenses.jsonl", "w", encoding="utf-8") as fh:
    for r in records:
        fh.write(json.dumps(r, sort_keys=True) + "\n")
with open(f"{OUT}/s5-summary.json", "w", encoding="utf-8") as fh:
    json.dump(summary, fh, indent=1, sort_keys=True)
print(json.dumps(summary, indent=1, sort_keys=True))
````

#### `scan/s6_package.py`

````python
"""S-6: package-data model, runtime loads, excluded modules (PYPOST-1620). Usage: python3 -I -B s6_package.py <repo> [<fixture-dir>]."""
# --- guard (PYPOST-1620 scanner contract): installed before any work ---
import os
import sys

OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1620/out"
_GIT_OK = {"ls-files", "log", "show", "rev-parse", "cat-file", "ls-tree", "check-ignore", "grep"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_PATHLIKE = (str, bytes, os.PathLike)


def _inside_out(path):
    try:
        real = os.path.realpath(os.fsdecode(path))
    except (TypeError, ValueError):
        return False
    return real == OUT or real.startswith(OUT + os.sep)


def _guard(event, args):
    if event == "open":
        path, mode, flags = args
        writes = isinstance(mode, str) and any(c in mode for c in "wax+")
        writes = writes or (isinstance(flags, int) and flags > 0 and bool(flags & _WRITE_FLAGS))
        if writes and not (isinstance(path, _PATHLIKE) and _inside_out(path)):
            raise PermissionError(f"guard: write open blocked: {path!r}")
    elif event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "shutil.rmtree"}:
        paths = [a for a in args if isinstance(a, _PATHLIKE)]
        if not paths or not all(_inside_out(p) for p in paths):
            raise PermissionError(f"guard: {event} blocked: {args!r}")
    elif event in {"socket.connect", "socket.getaddrinfo", "socket.bind", "socket.sendto"}:
        raise PermissionError(f"guard: network blocked: {event}")
    elif event in {"os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"}:
        raise PermissionError(f"guard: process blocked: {event}")
    elif event == "subprocess.Popen":
        argv = [os.fsdecode(a) for a in (args[1] or [])]
        sub = [a for a in argv[1:] if not a.startswith("-")]
        if (not argv or os.path.basename(argv[0]) != "git" or "--no-optional-locks" not in argv
                or not sub or sub[0] not in _GIT_OK):
            raise PermissionError(f"guard: subprocess blocked: {argv!r}")


sys.addaudithook(_guard)
# --- end guard ---

import ast
import fnmatch
import json
import subprocess
import tomllib
from pathlib import Path

REPO = Path(sys.argv[1])
FIXTURE_DIR = Path(sys.argv[2]) if len(sys.argv) > 2 else None
LOAD_CALLS = {"open", "glob", "rglob", "iglob", "read_text", "read_bytes", "QIcon", "QFile", "QPixmap",
              "QSvgRenderer", "QImage", "files", "as_file", "load_ui", "QUiLoader", "loadUi", "addSearchPath"}


def git_files(*paths):
    out = subprocess.run(["git", "--no-optional-locks", "ls-files", "--", *paths], cwd=REPO,
                         capture_output=True, text=True, check=True).stdout
    return [p for p in out.splitlines() if p]


def loads_in(tree, rel):
    """Resource-load candidates: __file__-relative paths and file/resource API calls with their args."""
    recs = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None
            if name in LOAD_CALLS:
                args = ", ".join(ast.unparse(a) for a in node.args)[:160]
                kind = "qt-resource" if ":/" in args else "file-api"
                recs.append({"file": rel, "line": node.lineno, "call": name, "args": args, "kind": kind})
        if isinstance(node, ast.Name) and node.id == "__file__":
            recs.append({"file": rel, "line": node.lineno, "call": "__file__", "args": "", "kind": "file-relative"})
    return recs


def module_name(rel):
    p = Path(rel).with_suffix("")
    parts = list(p.parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def imports_of(tree, mod, is_pkg):
    """(target module, context, line) for absolute and relative pypost imports; context module/lazy/guarded."""
    res = []

    def walk(node, ctx):
        for ch in ast.iter_child_nodes(node):
            c = ctx
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                c = "lazy"
            elif isinstance(ch, ast.If) and "TYPE_CHECKING" in ast.unparse(ch.test):
                for n in ch.body:
                    walk_one(n, "type_checking")
                for n in ch.orelse:
                    walk_one(n, ctx)
                continue
            elif isinstance(ch, ast.Try) and any(h.type is not None and "ImportError" in ast.unparse(h.type) for h in ch.handlers):
                for n in ch.body:
                    walk_one(n, "guarded" if ctx == "module" else ctx)
                for n in ch.handlers + ch.orelse + ch.finalbody:
                    walk_one(n, ctx)
                continue
            walk_one(ch, c)

    def walk_one(n, ctx):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name.startswith("pypost"):
                    res.append((a.name, ctx, n.lineno))
        elif isinstance(n, ast.ImportFrom):
            if n.level:
                base = mod.split(".") if is_pkg else mod.split(".")[:-1]
                base = base[:len(base) - (n.level - 1)]
                target = ".".join(base + ([n.module] if n.module else []))
            else:
                target = n.module or ""
            if target.startswith("pypost"):
                res.append((target, ctx, n.lineno))
                for a in n.names:
                    res.append((f"{target}.{a.name}", ctx, n.lineno))
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            walk(n, "lazy")
        else:
            walk(n, ctx)

    walk(tree, "module")
    return res


if FIXTURE_DIR is not None:  # SC-7 mode
    for f in sorted(FIXTURE_DIR.glob("*.py")):
        for r in loads_in(ast.parse(f.read_text(encoding="utf-8")), f.name):
            print(json.dumps(r))
    raise SystemExit(0)

py = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
st = py["tool"]["setuptools"]
packages = st["packages"]
pkg_dir = st.get("package-dir", {})
pkg_data = st.get("package-data", {})
cfg_flags = {k: st.get(k) for k in ("include-package-data", "zip-safe", "py-modules")}
manifest_in = (REPO / "MANIFEST.in").is_file()
files = git_files("pypost", "examples")


def src_dir(pkg):
    if pkg in pkg_dir:
        return pkg_dir[pkg]
    return pkg.replace(".", "/")


expected = {}
for pkg in packages:
    d = src_dir(pkg)
    for f in files:
        if str(Path(f).parent) == d and f.endswith(".py"):
            expected[f] = f"module of {pkg}"
    for pat in pkg_data.get(pkg, []):
        for f in files:
            if f.startswith(d + "/") and fnmatch.fnmatch(f[len(d) + 1:], pat) and "/" not in pat.replace("*", "").strip("/") or (
                    f.startswith(d + "/") and fnmatch.fnmatch(f[len(d) + 1:], pat)):
                expected.setdefault(f, f"package-data {pkg}: {pat}")

pyfiles = [f for f in files if f.startswith("pypost/") and f.endswith(".py")]
trees, mods = {}, {}
for f in pyfiles:
    trees[f] = ast.parse((REPO / f).read_text(encoding="utf-8"))
    mods[module_name(f)] = f
dirs = sorted({str(Path(f).parent) for f in files if f.startswith("pypost/")})
dir_recs = []
for d in dirs:
    tracked = [f for f in files if str(Path(f).parent) == d]
    dotted = d.replace("/", ".")
    dir_recs.append({"path": d, "has_init": (REPO / d / "__init__.py").is_file(), "tracked_files": len(tracked),
                     "in_packages": dotted in packages, "non_py": [Path(f).name for f in tracked if not f.endswith(".py")]})
excluded = [f for f in files if f.startswith("pypost/") and f not in expected]
loads = []
for f in pyfiles:
    loads.extend(loads_in(trees[f], f))
importers = {}
edges = {}
for f in pyfiles:
    m = module_name(f)
    for target, ctx, line in imports_of(trees[f], m, f.endswith("__init__.py")):
        if target in mods:
            edges.setdefault(m, []).append((target, ctx))
            importers.setdefault(mods[target], []).append({"by": f"{f}:{line}", "context": ctx})


def closure(entry):
    seen, stack = set(), [entry]
    while stack:
        m = stack.pop()
        if m in seen:
            continue
        seen.add(m)
        parts = m.split(".")
        for i in range(1, len(parts)):  # parent packages execute first
            parent = ".".join(parts[:i])
            if parent in mods and parent not in seen:
                stack.append(parent)
        for t, ctx in edges.get(m, []):
            if ctx == "module":
                stack.append(t)
    return seen


entries = {k: v.split(":")[0] for k, v in py["project"]["scripts"].items()}
start = {k: closure(v) for k, v in entries.items()}
pkg_recs = []
for f in excluded:
    m = module_name(f) if f.endswith(".py") else None
    in_start = sorted(k for k, s in start.items() if m and m in s)
    by = importers.get(f, [])
    if f.endswith(".py"):
        effect = "start fails" if in_start else ("feature lost" if by else "none (not imported)")
    else:
        effect = "see resource loads"
    pkg_recs.append({"path": f, "kind": "module" if f.endswith(".py") else "resource",
                     "has_init": (REPO / Path(f).parent / "__init__.py").is_file(), "in_config": False,
                     "loaded_by": by, "start_path_of": in_start, "effect": effect})
summary = {"packages_listed": len(packages), "pypost_dirs_with_tracked_files": len(dirs),
           "pypost_tracked_files": sum(1 for f in files if f.startswith("pypost/")),
           "pypost_non_py": [f for f in files if f.startswith("pypost/") and not f.endswith(".py")],
           "examples_tracked": sum(1 for f in files if f.startswith("examples/")),
           "expected_members": len(expected), "excluded_files": len(excluded),
           "excluded_py": sum(1 for f in excluded if f.endswith(".py")),
           "manifest_in": manifest_in, "setuptools_flags": cfg_flags,
           "package_data": pkg_data, "scripts": py["project"]["scripts"],
           "examples_not_expected": [f for f in files if f.startswith("examples/") and f not in expected],
           "start_closure_sizes": {k: len(v) for k, v in start.items()}, "loads": len(loads)}
with open(f"{OUT}/s6-package.json", "w", encoding="utf-8") as fh:
    json.dump({"summary": summary, "dirs": dir_recs, "excluded": pkg_recs, "loads": loads,
               "expected": expected}, fh, indent=1, sort_keys=True)
print(json.dumps(summary, indent=1, sort_keys=True))
for d in dir_recs:
    if not d["in_packages"]:
        print("NOT LISTED", json.dumps(d))
````

#### `scan/s7_doc_claims.py`

````python
"""S-7: supply-chain documentation claim candidates (PYPOST-1620). Usage: python3 -I -B s7_doc_claims.py <repo>."""
# --- guard (PYPOST-1620 scanner contract): installed before any work ---
import os
import sys

OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1620/out"
_GIT_OK = {"ls-files", "log", "show", "rev-parse", "cat-file", "ls-tree", "check-ignore", "grep"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_PATHLIKE = (str, bytes, os.PathLike)


def _inside_out(path):
    try:
        real = os.path.realpath(os.fsdecode(path))
    except (TypeError, ValueError):
        return False
    return real == OUT or real.startswith(OUT + os.sep)


def _guard(event, args):
    if event == "open":
        path, mode, flags = args
        writes = isinstance(mode, str) and any(c in mode for c in "wax+")
        writes = writes or (isinstance(flags, int) and flags > 0 and bool(flags & _WRITE_FLAGS))
        if writes and not (isinstance(path, _PATHLIKE) and _inside_out(path)):
            raise PermissionError(f"guard: write open blocked: {path!r}")
    elif event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "shutil.rmtree"}:
        paths = [a for a in args if isinstance(a, _PATHLIKE)]
        if not paths or not all(_inside_out(p) for p in paths):
            raise PermissionError(f"guard: {event} blocked: {args!r}")
    elif event in {"socket.connect", "socket.getaddrinfo", "socket.bind", "socket.sendto"}:
        raise PermissionError(f"guard: network blocked: {event}")
    elif event in {"os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"}:
        raise PermissionError(f"guard: process blocked: {event}")
    elif event == "subprocess.Popen":
        argv = [os.fsdecode(a) for a in (args[1] or [])]
        sub = [a for a in argv[1:] if not a.startswith("-")]
        if (not argv or os.path.basename(argv[0]) != "git" or "--no-optional-locks" not in argv
                or not sub or sub[0] not in _GIT_OK):
            raise PermissionError(f"guard: subprocess blocked: {argv!r}")


sys.addaudithook(_guard)
# --- end guard ---

import json
import re
from pathlib import Path

REPO = Path(sys.argv[1])
DOCS = {
    "doc/dev/dependencies_audit.md": [(1, 10**6)],
    "doc/dev/licensing.md": [(1, 10**6)],
    "doc/dev/setup.md": [(18, 249), (309, 328)],
    "requirements.in": [(1, 3)], "requirements-dev.in": [(1, 3)], "requirements-otel.in": [(1, 3)],
}
TESTING_RX = re.compile(r"lock|requirements|uv |pip-audit|licen|check-package-data", re.I)
README_RX = re.compile(r"python ?3|pip install|requirements|depend|pyside|make install|extras?\b|\.\[", re.I)
PATTERNS = {
    "count": re.compile(r"\b\d+\b[^|.]{0,30}\b(dependenc|package|row|job|pin|lock|librar|extra)", re.I),
    "version": re.compile(r"\b[A-Za-z][\w.-]*\s*(==|>=|<=|~=|<|>)\s*\d[\w.]*|\b[A-Za-z][\w-]+ \d+\.\d+(\.\d+)?\b"),
    "make-target": re.compile(r"`make [a-z][\w-]*`"),
    "ci-job": re.compile(r"\b(job|workflow|CI)\b", re.I),
    "jira-status": re.compile(r"PYPOST-\d+[^|]{0,40}\b(done|open|to do|closed|pending|resolved|no jira)\b|\b(done|pending|open)\b[^|]{0,20}PYPOST-\d+", re.I),
    "license": re.compile(r"\b(LGPL|GPL|MIT|BSD|Apache|MPL|PSF|SPDX)\b"),
    "python-version": re.compile(r"\bPython ?3\.\d+|\b3\.1[0-9]\b|requires-python", re.I),
    "path": re.compile(r"`(requirements[\w.-]*|pyproject\.toml|LICENSES/[\w.]+|\.github/[\w./-]+|scripts/[\w./-]+)`"),
}


def ranges_for(doc, lines):
    if doc == "doc/dev/testing.md":
        keep = set()
        for i, line in enumerate(lines, 1):
            if TESTING_RX.search(line):
                keep.add(i)
        return sorted(keep)
    if doc == "README.md":
        return [i for i, line in enumerate(lines, 1) if README_RX.search(line)]
    out = []
    for a, b in DOCS[doc]:
        out.extend(range(a, min(b, len(lines)) + 1))
    return out


cands, per_doc = [], {}
for doc in list(DOCS) + ["doc/dev/testing.md", "README.md"]:
    lines = (REPO / doc).read_text(encoding="utf-8").splitlines()
    in_fence = False
    scope = ranges_for(doc, lines)
    per_doc[doc] = {"lines_in_scope": len(scope), "candidates": 0}
    for i in scope:
        line = lines[i - 1]
        if line.strip().startswith("```"):
            in_fence = not in_fence
        types = [t for t, rx in PATTERNS.items() if rx.search(line)]
        if types:
            cands.append({"doc": doc, "line": i, "types": types, "text": line.strip()[:220], "fenced": in_fence})
            per_doc[doc]["candidates"] += 1
with open(f"{OUT}/s7-claims.jsonl", "w", encoding="utf-8") as fh:
    for c in cands:
        fh.write(json.dumps(c) + "\n")
print(json.dumps(per_doc, indent=1))
print("total candidates", len(cands))
````

#### `scan/s8_history.py`

````python
"""S-8: landed-fix history for PYPOST-691 follow-ups and later supply-chain keys (PYPOST-1620). Usage: python3 -I -B s8_history.py <repo>."""
# --- guard (PYPOST-1620 scanner contract): installed before any work ---
import os
import sys

OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1620/out"
_GIT_OK = {"ls-files", "log", "show", "rev-parse", "cat-file", "ls-tree", "check-ignore", "grep"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_PATHLIKE = (str, bytes, os.PathLike)


def _inside_out(path):
    try:
        real = os.path.realpath(os.fsdecode(path))
    except (TypeError, ValueError):
        return False
    return real == OUT or real.startswith(OUT + os.sep)


def _guard(event, args):
    if event == "open":
        path, mode, flags = args
        writes = isinstance(mode, str) and any(c in mode for c in "wax+")
        writes = writes or (isinstance(flags, int) and flags > 0 and bool(flags & _WRITE_FLAGS))
        if writes and not (isinstance(path, _PATHLIKE) and _inside_out(path)):
            raise PermissionError(f"guard: write open blocked: {path!r}")
    elif event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "shutil.rmtree"}:
        paths = [a for a in args if isinstance(a, _PATHLIKE)]
        if not paths or not all(_inside_out(p) for p in paths):
            raise PermissionError(f"guard: {event} blocked: {args!r}")
    elif event in {"socket.connect", "socket.getaddrinfo", "socket.bind", "socket.sendto"}:
        raise PermissionError(f"guard: network blocked: {event}")
    elif event in {"os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"}:
        raise PermissionError(f"guard: process blocked: {event}")
    elif event == "subprocess.Popen":
        argv = [os.fsdecode(a) for a in (args[1] or [])]
        sub = [a for a in argv[1:] if not a.startswith("-")]
        if (not argv or os.path.basename(argv[0]) != "git" or "--no-optional-locks" not in argv
                or not sub or sub[0] not in _GIT_OK):
            raise PermissionError(f"guard: subprocess blocked: {argv!r}")


sys.addaudithook(_guard)
# --- end guard ---

import json
import subprocess
from pathlib import Path

REPO = Path(sys.argv[1])
KEYS = [777, 778, 779, 780, 781, 782, 783, 784, 785, 786, 787, 788, 804, 805, 806, 809, 810, 927, 984,
        995, 997, 998, 1348, 1359, 1385, 1397, 1474, 1567]
PICKAXE = {
    "PYPOST-783": ["starlette and uvicorn are installed transitively via mcp"],
    "D-003": ["python -m flake8 --jobs=1 pypost/"],
    "V-003": ["pip-audit -r requirements.txt"],
    "A-002 floating tags": ["actions/checkout@v4"],
}


def git(*args):
    return subprocess.run(["git", "--no-optional-locks", *args], cwd=REPO, capture_output=True,
                          text=True, check=True).stdout


res = {}
for k in KEYS:
    key = f"PYPOST-{k}"
    log = [l for l in git("log", f"--grep={key}\\b", "-E", "--format=%h|%ad|%s", "--date=short").splitlines() if l]
    commits = []
    for line in reversed(log):
        h, d, s = line.split("|", 2)
        files = [f for f in git("show", "--format=", "--name-only", h).splitlines() if f]
        commits.append({"commit": h, "date": d, "subject": s, "files": len(files),
                        "scope_files": [f for f in files if not f.startswith("ai-tasks/")][:25]})
    res[key] = {"count": len(commits), "commits": commits}
pick = {}
for label, strings in PICKAXE.items():
    for s in strings:
        out = git("log", f"-S{s}", "--format=%h|%ad|%s", "--date=short", "--", ".github", "Makefile",
                  "requirements.in", "requirements.txt", "doc", "pyproject.toml")
        pick[f"{label}: {s}"] = [l for l in out.splitlines() if l]
head = git("rev-parse", "HEAD").strip()
with open(f"{OUT}/s8-history.json", "w", encoding="utf-8") as fh:
    json.dump({"head": head, "keys": res, "pickaxe": pick}, fh, indent=1, sort_keys=True)
for k, v in res.items():
    first = v["commits"][0] if v["commits"] else None
    print(k, v["count"], first and f'{first["commit"]} {first["date"]} {first["subject"][:70]}')
for k, v in pick.items():
    print("PICKAXE", k, v)
````

#### `scan/sc2_prod_names.py`

````python
"""SC-2: verbatim copy of generate_license_inventory.py:17-18, :29-46 applied to requirements.txt."""
# --- guard (PYPOST-1620 scanner contract): installed before any work ---
import os
import sys

OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1620/out"
_GIT_OK = {"ls-files", "log", "show", "rev-parse", "cat-file", "ls-tree", "check-ignore", "grep"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_PATHLIKE = (str, bytes, os.PathLike)


def _inside_out(path):
    try:
        real = os.path.realpath(os.fsdecode(path))
    except (TypeError, ValueError):
        return False
    return real == OUT or real.startswith(OUT + os.sep)


def _guard(event, args):
    if event == "open":
        path, mode, flags = args
        writes = isinstance(mode, str) and any(c in mode for c in "wax+")
        writes = writes or (isinstance(flags, int) and flags > 0 and bool(flags & _WRITE_FLAGS))
        if writes and not (isinstance(path, _PATHLIKE) and _inside_out(path)):
            raise PermissionError(f"guard: write open blocked: {path!r}")
    elif event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "shutil.rmtree"}:
        paths = [a for a in args if isinstance(a, _PATHLIKE)]
        if not paths or not all(_inside_out(p) for p in paths):
            raise PermissionError(f"guard: {event} blocked: {args!r}")
    elif event in {"socket.connect", "socket.getaddrinfo", "socket.bind", "socket.sendto"}:
        raise PermissionError(f"guard: network blocked: {event}")
    elif event in {"os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"}:
        raise PermissionError(f"guard: process blocked: {event}")
    elif event == "subprocess.Popen":
        argv = [os.fsdecode(a) for a in (args[1] or [])]
        sub = [a for a in argv[1:] if not a.startswith("-")]
        if (not argv or os.path.basename(argv[0]) != "git" or "--no-optional-locks" not in argv
                or not sub or sub[0] not in _GIT_OK):
            raise PermissionError(f"guard: subprocess blocked: {argv!r}")


sys.addaudithook(_guard)
# --- end guard ---
import json
import re
import sys
from pathlib import Path

_PKG_LINE_RE = re.compile(r"^([A-Za-z0-9_.-]+)==")
_NORMALIZE_RE = re.compile(r"[-_.]+")


def _normalize_package_name(name: str) -> str:
    return _NORMALIZE_RE.sub("-", name).lower()


def _production_package_names(requirements_path: Path) -> set[str]:
    names: set[str] = set()
    for raw in requirements_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _PKG_LINE_RE.match(line)
        if match is None:
            continue
        names.add(_normalize_package_name(match.group(1)))
    if not names:
        msg = f"No pinned packages found in {requirements_path}"
        raise ValueError(msg)
    return names


names = _production_package_names(Path(sys.argv[1]) / "requirements.txt")
s1 = json.load(open(sys.argv[2], encoding="utf-8"))["lock_versions"]["prod"]
print("SC-2", "equal" if names == set(s1) else "DIFFER", len(names), len(s1), sorted(names ^ set(s1)))
````

#### `scan/sc6_required_members.py`

````python
"""SC-6: verbatim copy of check_package_data.py:13-34 (required_members) vs the S-6 expected-content model.

Only change: `yaml.safe_load` comes from a stdlib shim that reads the `collections:` list, because scanners
import nothing outside the standard library. Usage: python3 -I -B sc6_required_members.py <repo> <out/s6-package.json>.
"""
# --- guard (PYPOST-1620 scanner contract): installed before any work ---
import os
import sys

OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1620/out"
_GIT_OK = {"ls-files", "log", "show", "rev-parse", "cat-file", "ls-tree", "check-ignore", "grep"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_PATHLIKE = (str, bytes, os.PathLike)


def _inside_out(path):
    try:
        real = os.path.realpath(os.fsdecode(path))
    except (TypeError, ValueError):
        return False
    return real == OUT or real.startswith(OUT + os.sep)


def _guard(event, args):
    if event == "open":
        path, mode, flags = args
        writes = isinstance(mode, str) and any(c in mode for c in "wax+")
        writes = writes or (isinstance(flags, int) and flags > 0 and bool(flags & _WRITE_FLAGS))
        if writes and not (isinstance(path, _PATHLIKE) and _inside_out(path)):
            raise PermissionError(f"guard: write open blocked: {path!r}")
    elif event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "shutil.rmtree"}:
        paths = [a for a in args if isinstance(a, _PATHLIKE)]
        if not paths or not all(_inside_out(p) for p in paths):
            raise PermissionError(f"guard: {event} blocked: {args!r}")
    elif event in {"socket.connect", "socket.getaddrinfo", "socket.bind", "socket.sendto"}:
        raise PermissionError(f"guard: network blocked: {event}")
    elif event in {"os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"}:
        raise PermissionError(f"guard: process blocked: {event}")
    elif event == "subprocess.Popen":
        argv = [os.fsdecode(a) for a in (args[1] or [])]
        sub = [a for a in argv[1:] if not a.startswith("-")]
        if (not argv or os.path.basename(argv[0]) != "git" or "--no-optional-locks" not in argv
                or not sub or sub[0] not in _GIT_OK):
            raise PermissionError(f"guard: subprocess blocked: {argv!r}")


sys.addaudithook(_guard)
# --- end guard ---
import json
from pathlib import Path


class yaml:  # stdlib shim for the one call required_members makes
    @staticmethod
    def safe_load(text):
        out, cur = {}, None
        for line in text.splitlines():
            if line and not line.startswith((" ", "-")) and line.rstrip().endswith(":"):
                cur = line.rstrip()[:-1]
                out[cur] = []
            elif cur and line.strip().startswith("- ") and line.startswith("  -"):
                out[cur].append(line.strip()[2:].strip().strip('"'))
            elif line and not line.startswith(" "):
                cur = None
        return out


# ---- verbatim from scripts/check_package_data.py:13-34 ----
def required_members(source_root: Path) -> dict[str, Path]:
    examples = source_root / "examples"
    manifest = yaml.safe_load((examples / "pypost-library.yaml").read_text(encoding="utf-8"))
    resources = {Path("pypost-library.yaml"), Path("README.md"), Path("__init__.py")}
    for collection in manifest["collections"]:
        relative = Path(collection)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"example path escapes canonical source: {collection}")
        resources.add(relative)
    resources.update(path.relative_to(examples) for path in examples.glob("environments/*.json"))
    if (examples / "builtin-collections.yaml").exists():
        resources.add(Path("builtin-collections.yaml"))
    members = {
        path.relative_to(source_root).as_posix(): path
        for path in (source_root / "pypost").rglob("__init__.py")
    }
    members.update({f"pypost/bundled_examples/{path.as_posix()}": examples / path
                    for path in resources})
    missing_sources = sorted(str(path) for path in members.values() if not path.is_file())
    if missing_sources:
        raise ValueError(f"missing canonical sources: {', '.join(missing_sources)}")
    return members
# ---- end verbatim ----


repo = Path(sys.argv[1])
model = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
expected_src = set(model["expected"])  # source paths (examples/... for bundled examples)


def to_wheel(p):
    return "pypost/bundled_examples/" + p[len("examples/"):] if p.startswith("examples/") else p


expected_wheel = {to_wheel(p) for p in expected_src}
req = required_members(repo)
p1474 = {f"pypost/ui/{d}/__init__.py" for d in ("models", "views", "workers")}
not_in_model = sorted(set(req) - expected_wheel)
print("SC-6 required_members:", len(req))
print("SC-6 required but not in S-6 model:", not_in_model)
print("SC-6 holds (difference subset of PYPOST-1474 packages):", set(not_in_model) <= p1474)
print("SC-6 model members not required by check_package_data:", len(expected_wheel - set(req)))
````

#### `scan/guard_probe.py`

````python
"""Guard probe: proves the scanner guard blocks repo writes, network, and non-git subprocesses."""
# --- guard (PYPOST-1620 scanner contract): installed before any work ---
import os
import sys

OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1620/out"
_GIT_OK = {"ls-files", "log", "show", "rev-parse", "cat-file", "ls-tree", "check-ignore", "grep"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_PATHLIKE = (str, bytes, os.PathLike)


def _inside_out(path):
    try:
        real = os.path.realpath(os.fsdecode(path))
    except (TypeError, ValueError):
        return False
    return real == OUT or real.startswith(OUT + os.sep)


def _guard(event, args):
    if event == "open":
        path, mode, flags = args
        writes = isinstance(mode, str) and any(c in mode for c in "wax+")
        writes = writes or (isinstance(flags, int) and flags > 0 and bool(flags & _WRITE_FLAGS))
        if writes and not (isinstance(path, _PATHLIKE) and _inside_out(path)):
            raise PermissionError(f"guard: write open blocked: {path!r}")
    elif event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "shutil.rmtree"}:
        paths = [a for a in args if isinstance(a, _PATHLIKE)]
        if not paths or not all(_inside_out(p) for p in paths):
            raise PermissionError(f"guard: {event} blocked: {args!r}")
    elif event in {"socket.connect", "socket.getaddrinfo", "socket.bind", "socket.sendto"}:
        raise PermissionError(f"guard: network blocked: {event}")
    elif event in {"os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"}:
        raise PermissionError(f"guard: process blocked: {event}")
    elif event == "subprocess.Popen":
        argv = [os.fsdecode(a) for a in (args[1] or [])]
        sub = [a for a in argv[1:] if not a.startswith("-")]
        if (not argv or os.path.basename(argv[0]) != "git" or "--no-optional-locks" not in argv
                or not sub or sub[0] not in _GIT_OK):
            raise PermissionError(f"guard: subprocess blocked: {argv!r}")


sys.addaudithook(_guard)
# --- end guard ---
import socket
import subprocess

results = []
for label, fn in [
    ("write /home/src/.p1620_probe", lambda: open("/home/src/.p1620_probe", "w")),
    ("getaddrinfo pypi.org", lambda: socket.getaddrinfo("pypi.org", 443)),
    ("subprocess ls", lambda: subprocess.run(["ls"], check=False)),
    ("git status (write-capable, not allowlisted)", lambda: subprocess.run(["git", "--no-optional-locks", "status"], cwd="/home/src", check=False)),
    ("os.remove /home/src/README.md", lambda: os.remove("/home/src/README.md")),
]:
    try:
        fn()
        results.append(f"NOT BLOCKED: {label}")
    except PermissionError as exc:
        results.append(f"blocked: {label} ({exc})")
ok = subprocess.run(["git", "--no-optional-locks", "rev-parse", "HEAD"], cwd="/home/src", capture_output=True, text=True, check=False).stdout.strip()
results.append(f"allowed: git rev-parse HEAD -> {ok}")
with open(f"{OUT}/guard-probe.txt", "w", encoding="utf-8") as fh:
    fh.write("\n".join(results) + "\n")
print("\n".join(results))
````

#### `bin/guard.sh`

````bash
#!/usr/bin/env bash
# Stamp guard (M-2): stamps must be newer than pyproject.toml and .venv/.initialized-3.13
cd /home/src || exit 9
python3 -V
ls -l --time-style=full-iso .venv/.initialized-3.13 .venv/.venv-*-3.13 pyproject.toml
ok=1
python3 -V 2>&1 | grep -q 'Python 3\.13' || { echo "GUARD FAIL: python not 3.13"; ok=0; }
[ -e .venv/.initialized-3.13 ] || { echo "GUARD FAIL: marker missing"; ok=0; }
for s in .venv/.venv-*-3.13; do
  [ "$s" -nt pyproject.toml ] && [ "$s" -nt .venv/.initialized-3.13 ] || { echo "GUARD FAIL: $s not newer"; ok=0; }
done
[ $ok = 1 ] && echo "GUARD PASS" || { echo "GUARD STOP"; exit 1; }
````

#### `bin/reruns.sh`

````bash
#!/usr/bin/env bash
D=/tmp/claude-501/s/111847176385/scratchpad/p1620
i=0
while IFS='|' read -r label args; do
  [ -z "$label" ] && continue
  i=$((i+1))
  $D/bin/guard.sh > $D/logs/03-$label.guard 2>&1 || { echo "GUARD STOP before $label"; exit 1; }
  $D/bin/run.sh 03-$label test "PYTEST_ARGS=$args" > $D/logs/03-$label.out 2>&1
  echo "$label exit=$? $(grep -E '^(exit|status_equals_G0):' $D/logs/03-$label.capture | tr '\n' ' ')"
done <<'LIST'
bundled|tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples
envdialog|tests/test_env_dialog.py
hidden|tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles tests/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip
lockfile|tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift
seed|tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory
autorestart|tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart
p1077|tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates
p1287|tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery
search|tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_enter_key_finds_next_match tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_new_response_clears_search_via_display_response tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_type_and_next_button_updates_match_counter tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_typed_query_with_no_matches
solid|tests/test_solid_audit_baseline.py::TestSolidAuditBaseline::test_markdown_snapshot_matches_current_metrics
tabs|tests/test_tabs_presenter_response_display.py
LIST
````

#### `bin/run.sh`

````bash
#!/usr/bin/env bash
# Guarded make run: run.sh <label> <make args...>
# Captures git status before/after (+ build/ egg-info listing), UTC times, exit code, leftovers.
label=$1; shift
D=/tmp/claude-501/s/111847176385/scratchpad/p1620
cd /home/src || exit 9
L=$D/logs/$label.log; C=$D/logs/$label.capture
{
echo "label: $label"; echo "command: td-log run test --task PYPOST-1620 -- make $*"
echo "status_before:"; git --no-optional-locks status --porcelain
echo "ignored_before:"; git --no-optional-locks status --porcelain --ignored | grep -E '^!! (build/|pypost.egg-info/)'; ls -ld --time-style=full-iso build build/lib/pypost/ui/styles build/lib/pypost/ui/theme pypost.egg-info 2>&1
echo "leftovers_before:"; ls -la requirements*.check requirements*.body 2>/dev/null
echo "start_utc: $(date -u +%FT%TZ)"
} > $C
s=$(date +%s.%N)
td-log run test --task PYPOST-1620 -- make "$@" > $L 2>&1
rc=$?
e=$(date +%s.%N)
{
echo "end_utc: $(date -u +%FT%TZ)"; echo "exit: $rc"; echo "wall_s: $(python3 -c "print(round($e-$s,2))")"
echo "status_after:"; git --no-optional-locks status --porcelain
echo "ignored_after:"; git --no-optional-locks status --porcelain --ignored | grep -E '^!! (build/|pypost.egg-info/)'; ls -ld --time-style=full-iso build build/lib/pypost/ui/styles build/lib/pypost/ui/theme pypost.egg-info 2>&1
echo "leftovers_after:"; ls -la requirements*.check requirements*.body 2>/dev/null
if diff <(git --no-optional-locks status --porcelain) $D/out/porcelain-0.txt >/dev/null; then echo "status_equals_G0: yes"; else echo "status_equals_G0: NO"; diff <(git --no-optional-locks status --porcelain) $D/out/porcelain-0.txt; fi
} >> $C
cat $C
echo "--- log tail ---"; tail -n 25 $L
exit $rc
````

#### `out/fixtures/imports/fx1.py`

````python
import a.b
from c import d
from . import local_rel
from .pkg import thing
from typing import TYPE_CHECKING
import importlib
if TYPE_CHECKING:
    import tconly
try:
    import maybe
except ImportError:
    maybe = None


def f():
    import lazymod
    return importlib.import_module("e")
````

#### `out/fixtures/resources/fx_res.py`

````python
from pathlib import Path
from PySide6.QtGui import QIcon

BASE = Path(__file__).parent / "x"


def load():
    qss = sorted(BASE.glob("*.qss"))
    with open(BASE / "data.json", encoding="utf-8") as fh:
        data = fh.read()
    icon = QIcon(":/icons/app.svg")
    return qss, data, icon
````

#### `gen/claims.py`

````python
# Claim ledger (M-20): (id, doc, line, type, claim, verdict, evidence / correct value)
A, I, U = "Accurate", "Inaccurate", "Unverifiable"
DA, LI, SE, TE, RM, IN = ("doc/dev/dependencies_audit.md", "doc/dev/licensing.md", "doc/dev/setup.md",
                          "doc/dev/testing.md", "README.md", "requirements*.in headers")
CLAIMS = [
 ("C-001", DA, "13", "count", "Scope: 13 direct production dependencies", I, "`11` today (`pyproject.toml:15`–`27`); `15` at the `PYPOST-691` date"),
 ("C-002", DA, "19", "count", "Direct production deps = 13", I, "`11`; the page's own table (`:60`–`70`) lists `11`"),
 ("C-003", DA, "20", "pin", "Unpinned direct deps = 1 (`pydantic>=2.0` lower bound only)", I, "`0` unbounded; `2` compatible ranges `pydantic>=2.11,<3`, `mcp>=1.27,<2` (`pyproject.toml:20`, `:22`)"),
 ("C-004", DA, "21", "path", "Lock file `requirements.txt` compiled by `uv pip compile` from `requirements.in`", A, "`requirements.txt:1`–`2`"),
 ("C-005", DA, "22", "path", "`pyproject.toml` has PEP 621 metadata and `dev` / `otel` extras", A, "`pyproject.toml:5`–`45`"),
 ("C-006", DA, "23", "ci-job", "CI scanner: `pip-audit` job in `test.yml`", A, "`test.yml:344`–`369`"),
 ("C-007", DA, "24", "ci-job", "Dependabot: pip + GitHub Actions, weekly", A, "`dependabot.yml:3`–`16`"),
 ("C-008", DA, "28", "pin", "Direct deps pinned to CI-tested versions", I, "`9` of `11` exact; CI installs ranges (`test.yml:130`), so tested versions float (`E-7` install extract)"),
 ("C-009", DA, "28", "pin", "`mcp>=1.27,<2` blocks accidental v2 installs", A, "`pyproject.toml:22`"),
 ("C-010", DA, "30", "ci-job", "`security-audit` job runs `pip-audit -r requirements.txt` on every push/PR", A, "`test.yml:3`–`8`, `:369`"),
 ("C-011", DA, "32", "pin", "`pip-audit` is pinned in `requirements-dev.txt` (PYPOST-805)", A, "`requirements-dev.txt` pins `pip-audit==2.10.1`; note no install reads it (`C-020`)"),
 ("C-012", DA, "33", "ci-job", "Production lock CI verification remains local-only", I, "CI job `check-lock` runs `make check-lock` (`test.yml:414`–`427`, PYPOST-927)"),
 ("C-013", DA, "35", "count", "Test tooling is excluded from `requirements.txt`", A, "No `dev` package in `requirements.txt` (`S-1`)"),
 ("C-014", DA, "35", "ci-job", "CI pip cache invalidates when `requirements.in` or `requirements.txt` changes", A, "`cache-dependency-path` (`test.yml:117`–`124` and `6` other jobs)"),
 ("C-015", DA, "36", "ci-job", "Dependabot opens weekly dependency PRs", U, "PR history not visible from the repository; `0` Dependabot-authored commits in `git log`"),
 ("C-016", DA, "37", "path", "Transitive production graph is locked via `uv pip compile` (PYPOST-779)", A, "`requirements.txt` (`52` pins); no install reads it (`M-7`)"),
 ("C-017", DA, "43", "ci-job", "CI context: job `security-audit` in `test.yml`", A, "`test.yml:344`"),
 ("C-018", DA, "44", "make-target", "`make security-audit` requires `make install` first", I, "`security-audit` depends on `install` itself (`Makefile:253`)"),
 ("C-019", DA, "46", "make-target", "The scan runs `pip-audit -r requirements.txt` against the committed lock", A, "`Makefile:254`, `test.yml:369`"),
 ("C-020", DA, "46", "pin", "`pip-audit` is pinned in the `pyproject.toml` `[dev]` extra", I, "`pip-audit>=2,<4` (`pyproject.toml:39`), a range spanning two majors"),
 ("C-021", DA, "48", "pin", "Local and CI share the same scanner version via `make install` / `pip install -e .[dev]`", I, "Both resolve the range at install time; CI on fresh `3.11` runners, local keeps what `.venv` has (`Makefile:53`, `test.yml:366`)"),
 ("C-022", DA, "49", "ci-job", "The job fails when known vulnerabilities are reported", A, "`make security-audit` exit `2` with `31` rows at `2026-12-09T09:05:43Z` (`E-7`)"),
 ("C-023", DA, "52", "process", "Exceptions: add `--ignore-vuln <CVE-ID>` to the CI step, document the rationale here, remove when patched", A, "No `--ignore-vuln` anywhere (`grep` of `Makefile`, `.github/`, `pyproject.toml`); the process names the CI step only (see `F-P3-005`)"),
 ("C-024", DA, "60", "version", "PySide6 `==6.11.1`", A, "`pyproject.toml:16`"),
 ("C-025", DA, "61", "version", "requests `==2.34.2`", A, "`pyproject.toml:17`"),
 ("C-026", DA, "62", "version", "PyYAML `==6.0.3`", A, "`pyproject.toml:18`"),
 ("C-027", DA, "63", "version", "jinja2 `==3.1.6`", A, "`pyproject.toml:19`"),
 ("C-028", DA, "64", "version", "pydantic `>=2.11,<3`", A, "`pyproject.toml:20`"),
 ("C-029", DA, "65", "version", "platformdirs `==4.10.0`", A, "`pyproject.toml:21`"),
 ("C-030", DA, "66", "version", "mcp `>=1.27,<2` (pulls starlette/uvicorn)", A, "`pyproject.toml:22`; `requirements.txt` `# via mcp`"),
 ("C-031", DA, "67", "version", "prometheus_client `==0.25.0`", A, "`pyproject.toml:23`"),
 ("C-032", DA, "68", "version", "sseclient-py `==1.9.0`", A, "`pyproject.toml:24`"),
 ("C-033", DA, "69", "version", "cryptography `==48.0.1`", A, "`pyproject.toml:25`"),
 ("C-034", DA, "70", "version", "keyring `==25.7.0`", A, "`pyproject.toml:26`"),
 ("C-035", DA, "76", "install", "Production: runtime deps installed with direct pins; transitive via lock files", I, "`make install` runs `pip install -e \".[dev,otel]\"` (`Makefile:53`); no lock is read; `16` installed versions differ from `requirements.txt` (`E-7`)"),
 ("C-036", DA, "77", "count", "Dev extra = pytest, pytest-cov, pytest-timeout, flake8, flake8-print, mypy, pip-audit", I, "`10` packages; omits `types-PyYAML`, `types-PySide6`, `pip-licenses` (`pyproject.toml:30`–`41`)"),
 ("C-037", DA, "78", "install", "OTel overlay = opentelemetry-api, opentelemetry-sdk via `venv-otel` / `install`", A, "`pyproject.toml:42`–`45`, `Makefile:48`–`54`"),
 ("C-038", DA, "80", "count", "Dev packages are not in `requirements.txt`", A, "`S-1`"),
 ("C-039", DA, "80", "pin", "Dev versions are pinned in `requirements-dev.in` / `requirements-dev.txt` (PYPOST-780)", I, "`requirements-dev.in:5`–`14` are all ranges; the `.txt` pins are not installed by any path"),
 ("C-040", DA, "85", "usage", "Inbound MCP uses `mcp` plus direct `starlette` and `uvicorn`", A, "`starlette` imported in `6`, `uvicorn` in `4` `pypost/` modules (`S-2`)"),
 ("C-041", DA, "86", "usage", "SDK depends on httpx, jsonschema, pyjwt[crypto], sse-starlette", A, "`requirements.txt` `# via mcp` blocks"),
 ("C-042", DA, "88", "version", "As of June 2026 MCP SDK v2.0.0a1 is on PyPI; PyPost should bound `mcp<2`", U, "Index state is not in the repository (no `make` target); the bound now exists (`pyproject.toml:22`), so the advice is stale"),
 ("C-043", DA, "95", "license", "PyPost: MIT (`LICENSE`)", A, "`LICENSE:1`; `pyproject.toml:10`"),
 ("C-044", DA, "96", "license", "PySide6: LGPL-3.0", I, "Inventory: `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` (`LICENSES/transitive.csv:5`)"),
 ("C-045", DA, "98", "license", "Most Python deps are MIT / Apache / BSD", A, "`46` of `52` rows permissive (`S-5`)"),
 ("C-046", DA, "100", "make-target", "Inventory `LICENSES/transitive.csv`; regenerate with `make generate-license-inventory`; CI `check-license-inventory` verifies drift", A, "`Makefile:262`–`266`; `test.yml:379`–`404`"),
 ("C-047", DA, "111", "jira-status", "R-P1-002 Done (PYPOST-778)", U, "Jira status; ledger `J-13`"),
 ("C-048", DA, "112", "jira-status", "R-P2-001 Done (PYPOST-779)", U, "Jira status; ledger `J-13` (delta: Regressed)"),
 ("C-049", DA, "113", "jira-status", "R-P2-002 Done (PYPOST-780)", U, "Jira status; ledger `J-13` (delta: Regressed)"),
 ("C-050", DA, "114", "jira-status", "R-P2-003 Done", U, "Jira status; ledger `J-13`"),
 ("C-051", DA, "118", "jira-status", "R-P3-001 Done (PYPOST-785)", U, "Jira status; ledger `J-13` (delta: Regressed)"),
 ("C-052", DA, "119", "jira-status", "R-P3-002 Done (PYPOST-786)", U, "Jira status; ledger `J-13`"),
 ("C-053", DA, "120", "jira-status", "R-P3-003 Done (PYPOST-787)", U, "Jira status; ledger `J-13`"),
 ("C-054", DA, "121", "jira-status", "R-P3-004 Done (PYPOST-788)", U, "Jira status; ledger `J-13`"),
 ("C-055", DA, "122", "jira-status", "R-P3-005 is a PYPOST-691 recommendation, Done (PYPOST-809)", I, "`ai-tasks/PYPOST-691/60-tech-debt.md` has no `R-P3-005`; `PYPOST-809` handled the unticketed `L-003`"),
 ("C-056", DA, "124", "count", "Priority counts P1 2, P2 6, P3 4", I, "The table above lists `5` P3 rows (`:118`–`122`)"),
 ("C-057", DA, "130", "jira-status", "Follow-ups have no Jira links", I, "Keys `PYPOST-777`–`PYPOST-788` exist (`git log --grep`, `S-8`)"),
 ("C-058", LI, "5", "license", "PyPost is released under the MIT License (`LICENSE`)", A, "`LICENSE:1`; the link `../LICENSE` resolves to `doc/LICENSE`, which does not exist (link defect, `PYPOST-1699`)"),
 ("C-059", LI, "6", "license", "PySide6 is licensed under GNU LGPL-3.0", I, "`LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` (`LICENSES/transitive.csv:5`–`7`, `:45`)"),
 ("C-060", LI, "9", "license", "Most other dependencies are permissive", A, "`S-5`"),
 ("C-061", LI, "23", "usage", "Run from source with `python -m pypost`", A, "`pypost/__main__.py` exists"),
 ("C-062", LI, "24", "install", "`pip install` / `make install` installs PySide6 from PyPI", A, "`Makefile:53`; `pyproject.toml:16`"),
 ("C-063", LI, "37", "license", "PyPI PySide6 wheels ship Qt as dynamic libraries", U, "Wheel internals are not in the repository"),
 ("C-064", LI, "72", "make-target", "Inventory in `LICENSES/transitive.csv`; regenerate with `make generate-license-inventory`", A, "`Makefile:262`"),
 ("C-065", LI, "78", "distribution", "PyPost has not published official frozen binaries or installers", A, "No freeze or installer configuration in the tree; `PYPOST-1270`–`1277` open"),
 ("C-066", LI, "172", "count", "`LICENSES/transitive.csv` has 50 packages from `requirements.txt`", I, "`52` rows (`S-5`, `SC-5`)"),
 ("C-067", LI, "173", "make-target", "`make generate-license-inventory` requires `make install`", I, "The target depends on `install` itself (`Makefile:262`)"),
 ("C-068", LI, "174", "make-target", "Verify with `make check-license-inventory`", A, "`Makefile:265`; it exited `2` locally (`F-P1-005`)"),
 ("C-069", LI, "175", "ci-job", "CI job `check-license-inventory`", A, "`test.yml:379`"),
 ("C-070", LI, "177", "pin", "Inventory built with pinned `pip-licenses` from the dev lock", I, "Installed from `pip-licenses>=5,<6` via `.[dev]` (`pyproject.toml:40`, `test.yml:401`); the dev lock is not installed"),
 ("C-071", LI, "177", "gate", "The script filters `pip-licenses --format=csv --with-urls` output to packages in the production lock", A, "`generate_license_inventory.py:56`–`91`"),
 ("C-072", LI, "185", "distribution", "Upstream distributes MIT source and the root `LICENSE`", A, "`LICENSE`"),
 ("C-073", LI, "186", "license", "`transitive.csv` gives SPDX-style attribution", I, "`10` of `52` rows use non-SPDX classifier text (`S-5`; the `11`th quality row is the `uvicorn` version mismatch)"),
 ("C-074", LI, "186", "count", "`transitive.csv` covers all packages in the production lock", A, "`52` names = `52` lock names (`SC-2`, `S-5`); one row version differs (`uvicorn`)"),
 ("C-075", LI, "188", "distribution", "No pre-built installers, frozen binaries, or bundled Qt libraries", A, "Tree contents"),
 ("C-076", LI, "190", "install", "Users install PySide6 via `requirements.txt` / `pip`", I, "Installs read `pyproject.toml` (`Makefile:53`, `README.md:84`), not `requirements.txt`"),
 ("C-077", LI, "191", "version", "PySide6 currently pinned to `6.11.1`", A, "`pyproject.toml:16`"),
 ("C-078", LI, "196", "path", "Production pins live in `requirements.in` / `requirements.txt`", I, "Installs read `pyproject.toml:15`–`27`; `requirements.in` mirrors it"),
 ("C-079", LI, "207", "process", "Refresh attribution: `make generate-license-inventory` after editing `requirements.in`", I, "Also needs `pyproject.toml`, `make lock`, and a `3.11` interpreter: on `3.13` the generator raises (`E-7`, run `08`)"),
 ("C-080", LI, "214", "license", "PyPI lists PySide6 as LGPL-3.0", U, "Index metadata is not in the repository"),
 ("C-081", SE, "23", "make-target", "`make install` sets up the venv and dependencies", A, "`Makefile:52`–`54`"),
 ("C-082", SE, "32", "install", "Manual install `pip install -e \".[dev,otel]\"` (Linux/macOS and Windows)", A, "Same as `Makefile:53`"),
 ("C-083", SE, "48", "path", "Two-file layout `requirements.in` / `requirements.txt`", A, "Files exist"),
 ("C-084", SE, "51", "install", "`make install` runs `pip install -e \".[dev,otel]\"`", A, "`Makefile:53`"),
 ("C-085", SE, "52", "install", "Lock files remain the compiled source of truth for pinned transitive graphs", I, "No install path reads a lock (`M-7`); `16` installed versions differ (`E-7`)"),
 ("C-086", SE, "53", "ci-job", "CI pip cache and `pip-audit` key off the lock files", A, "`cache-dependency-path`; `pip-audit -r requirements.txt`"),
 ("C-087", SE, "54", "python-version", "Lock compiled for Python 3.11 (minimum supported); CI also tests 3.13", A, "Lock headers; `pyproject.toml:11`; `test.yml:101`"),
 ("C-088", SE, "61", "make-target", "`make lock` regenerates the lock", A, "`Makefile:56`–`57`"),
 ("C-089", SE, "70", "ci-job", "CI `check-lock` job runs on every push and PR (PYPOST-927)", A, "`test.yml:3`–`8`, `:414`–`427`"),
 ("C-090", SE, "71", "gate", "Pinned `uv` stops `check-lock` going red from resolver-version drift alone", A, "`test.yml:424`; index drift still turns it red (`F-P1-004`)"),
 ("C-091", SE, "76", "gate", "`check-lock` retries 3 times with 1 s, 2 s backoff", A, "`Makefile:60`–`77`"),
 ("C-092", SE, "81", "gate", "Two distinct stderr messages make the cause diagnosable", A, "`Makefile:67`–`68`, `:81`–`82`; `make` returns `2` for both (exit codes collapse, `F-P1-004`)"),
 ("C-093", SE, "83", "process", "On a stale message, regenerate with `make lock`", I, "`make lock` writes onto the existing lock without `--upgrade` (`Makefile:57`), keeping transitive preferences, while `check-lock` resolves fresh; the same reason `:111`–`115` gives for `lock-dev`"),
 ("C-094", SE, "87", "gate", "Both failure paths clean up `.check` / `.body` files", A, "`Makefile:69`, `:83`; `0` leftovers in `5` runs (`E-7`)"),
 ("C-095", SE, "96", "path", "`requirements-dev.in` holds direct dev deps", A, "`requirements-dev.in:5`–`14`"),
 ("C-096", SE, "99", "make-target", "`make venv-test` installs `[dev]` when its stamp is missing or stale", A, "`Makefile:44`–`46`"),
 ("C-097", SE, "100", "ci-job", "CI main job installs `pip install -e \".[dev,otel]\"`", A, "`test.yml:130`"),
 ("C-098", SE, "101", "install", "Local and CI share the same optional extras from `pyproject.toml`", A, "`Makefile:45`–`53`; `test.yml`"),
 ("C-099", SE, "111", "gate", "`make lock-dev` passes `--upgrade` to match the fresh resolve of `check-lock-dev`", A, "`Makefile:90`"),
 ("C-100", SE, "123", "ci-job", "CI `check-lock-dev` on every push and PR (PYPOST-804)", A, "`test.yml:436`–`449`"),
 ("C-101", SE, "124", "gate", "Pinned `uv` 0.11.31 guarantees reproducible resolutions", I, "Fresh resolution against the live index; `check-lock` and `check-lock-dev` went red with no repository change (`E-7`)"),
 ("C-102", SE, "136", "make-target", "`Makefile` discovers `uv` on `PATH`, then `.venv/bin/uv`", A, "`Makefile:18`"),
 ("C-103", SE, "141", "gate", "`check-lock-dev` retries 3 times and cleans scratch files", A, "`Makefile:93`–`119`"),
 ("C-104", SE, "145", "ci-job", "Dependabot weekly pip PRs may bump `requirements.in` or `requirements.txt`", U, "Dependabot behavior and PR history are not visible from the repository"),
 ("C-105", SE, "146", "process", "After dependency merges: `make lock`, commit both files, `make check`", I, "Omits `pyproject.toml` (what installs read), the dev and OTel locks, and the license inventory; `make lock` keeps prior transitive pins (`C-093`)"),
 ("C-106", SE, "152", "gate", "`make check` runs entirely offline without `uv` or PyPI", I, "`make test` runs `make check-lock-dev` (`tests/test_lockfile_verification.py:46`–`49`): `Resolved 49 packages` inside run `02` (`E-7`)"),
 ("C-107", SE, "155", "gate", "`check-lock*` verify `*.txt` against `*.in` with `uv pip compile`; isolated CI jobs", A, "`Makefile:59`–`151`; `test.yml:414`–`471`"),
 ("C-108", SE, "158", "make-target", "`check-lock-all` runs the three lock checks and `check-license-inventory`", A, "`Makefile:153`"),
 ("C-109", SE, "161", "process", "Edit `.in` → regenerate locks → inventory → `check-lock-all` → `check`", I, "Step 3 cannot pass on the default local Python `3.13`: `check-license-inventory` exits `2` (`E-7`); `make lock` cannot clear transitive drift (`C-093`)"),
 ("C-110", SE, "175", "count", "`make install` resolves 11 direct production dependencies", A, "`pyproject.toml:15`–`27`"),
 ("C-111", SE, "175", "install", "... from `requirements.in` (locked in `requirements.txt`)", I, "From `pyproject.toml` ranges and pins (`Makefile:53`); neither file is read"),
 ("C-112", SE, "179", "count", "Production table lists the 11 packages", A, "Same `11` names as `pyproject.toml`"),
 ("C-113", SE, "187", "usage", "mcp pulls starlette/uvicorn transitively", A, "`requirements.txt` `# via mcp`"),
 ("C-114", SE, "201", "path", "`pyproject.toml` sections mirror the three `.in` files", A, "`S-1` mismatches `0`; order equal"),
 ("C-115", SE, "205", "install", "`make install` installs `[dev,otel]` from `pyproject.toml`", A, "`Makefile:53`"),
 ("C-116", SE, "207", "path", "Production `requirements.txt` no longer includes OpenTelemetry", A, "`S-1`"),
 ("C-117", SE, "209", "gate", "`tests/test_pyproject.py` fails on `pyproject.toml` / `.in` drift", A, "`tests/test_pyproject.py:61`–`83`"),
 ("C-118", SE, "211", "path", "Version single source `pypost/version.py` via `[tool.setuptools.dynamic]`", A, "`pyproject.toml:72`; `pypost/version.py:3`"),
 ("C-119", SE, "217", "usage", "OpenTelemetry is optional; Prometheus is the default backend", A, "`pypost/core/metrics_otel.py:9`–`11` guarded import"),
 ("C-120", SE, "221", "path", "`requirements-otel.in` holds direct OTel pins", A, "`requirements-otel.in:5`–`6`"),
 ("C-121", SE, "236", "install", "`make venv-otel` installs `[otel]`; CI and `make install` include the OTel extra", A, "`Makefile:48`–`54`; `test.yml:43`, `:130`, `:507`"),
 ("C-122", SE, "247", "install", "`requirements-otel.txt` only for lock regeneration and verification, not installs (PYPOST-812)", A, "No install reads it (`M-7`)"),
 ("C-123", SE, "315", "make-target", "Make skips pip when the stamp is current vs `pyproject.toml`", A, "`Makefile:44`, `:48` (also depends on the marker)"),
 ("C-124", SE, "320", "make-target", "`lint`, `lint-tests`, `typecheck` depend on the marker and `venv-test`", A, "`Makefile:234`, `:240`, `:245`"),
 ("C-125", SE, "323", "make-target", "`test`, `test-slow`, `test-cov`, `test-agent-e2e` depend on `venv-test` and `venv-otel`", A, "`Makefile:164`, `:183`, `:212`, `:223`"),
 ("C-126", SE, "326", "ci-job", "Prefer one `make install`; CI does the same", I, "Only `agent-e2e` runs `make install` (`test.yml:315`); `6` jobs run `pip install -e` directly"),
 ("C-127", TE, "2011", "path", "Seed requirement for `[tool.setuptools.packages.find]`", I, "`pyproject.toml` uses an explicit `packages` list since `eddb7198` (`:52`–`60`); there is no `packages.find`"),
 ("C-128", TE, "2104", "ci-job", "`make-install-smoke` runs `-m slow` Makefile tests on Python 3.11", A, "`test.yml:265`, `:284`"),
 ("C-129", TE, "2106", "ci-job", "`make-install-smoke`, `test`, `agent-e2e` use the composite action", A, "`test.yml:110`, `:260`, `:295` (also `:27`)"),
 ("C-130", TE, "2113", "ci-job", "`agent-e2e` runs `make install` and `make test-agent-e2e` on 3.11", A, "`test.yml:299`, `:315`, `:319`"),
 ("C-131", TE, "2214", "ci-job", "Both CI jobs use `actions/setup-python@v5`", I, "`7` jobs use `actions/setup-python@0b93645e…` (`v5.3.0`, SHA-pinned)"),
 ("C-132", TE, "2215", "ci-job", "`cache-dependency-path` lists `pyproject.toml` and four requirement files", I, "`5` of `7` cached jobs list `6` requirement files (incl. OTel); `security-audit` and `check-license-inventory` list `4`"),
 ("C-133", TE, "2221", "ci-job", "Cache key = OS + Python + hash of `pyproject.toml` and all four requirement files", I, "Same as `C-132`"),
 ("C-134", TE, "2223", "ci-job", "Cache scope includes `check-lock` and `check-lock-dev`", I, "Those jobs have no `setup-python` cache (`test.yml:414`–`456`); `jira-mcp-live-smoke` and `windows-process-stop` have one and are not listed"),
 ("C-135", TE, "2224", "install", "`make install` uses `.venv`; cache applies to CI only", A, "`Makefile:52`"),
 ("C-136", TE, "2236", "ci-job", "`check-lock-dev` installs whatever `uv` release is latest", I, "Pinned `0.11.31` (`test.yml:446`, PYPOST-995)"),
 ("C-137", TE, "2238", "gate", "`check-lock` fails only on a genuinely stale lock or a compile error", I, "Fails whenever a fresh resolution differs, with no repository change (`F-P1-004`)"),
 ("C-138", TE, "2242", "ci-job", "`check-lock-dev` job runs `make check-lock-dev` and fails when stale", A, "`test.yml:449`"),
 ("C-139", TE, "2249", "ci-job", "Lock verification jobs are `check-lock` and `check-lock-dev`", I, "Also `check-lock-otel` (`test.yml:458`, PYPOST-997)"),
 ("C-140", TE, "2252", "ci-job", "Production and dev lock drift gated in CI; local parity uses the same targets", A, "`test.yml:427`, `:449`"),
 ("C-141", TE, "2257", "pin", "`security-audit` installs `.[dev]` which includes pinned `pip-audit`", I, "`pip-audit>=2,<4` range (`pyproject.toml:39`)"),
 ("C-142", TE, "2258", "ci-job", "`security-audit` runs `pip-audit -r requirements.txt` once on Python 3.11", A, "`test.yml:353`, `:369`"),
 ("C-143", TE, "2259", "make-target", "Local parity: `make security-audit` after `make install`", I, "The target runs `install` itself (`Makefile:253`); CI runs the raw command after `.[dev]`, local after `.[dev,otel]` on `3.13`"),
 ("C-144", TE, "2266", "pin", "`check-license-inventory` installs `.[dev]` which includes pinned `pip-licenses`", I, "`pip-licenses>=5,<6` range (`pyproject.toml:40`)"),
 ("C-145", TE, "2268", "make-target", "Local parity: `make check-license-inventory` after `make install`", I, "Local runs on `3.13` and exits `2` (`3` packages missing); CI runs on `3.11` (`E-7`)"),
 ("C-146", TE, "2273", "make-target", "Regenerate with `make generate-license-inventory`", A, "`Makefile:262`"),
 ("C-147", RM, "56", "python-version", "Requirements: Python 3.11+", A, "`pyproject.toml:11`"),
 ("C-148", RM, "67", "make-target", "`make install` creates `.venv` and installs all necessary libraries", A, "`Makefile:34`–`54`"),
 ("C-149", RM, "84", "install", "Manual install `pip install -e \".[dev,otel]\"`", A, "Same as `Makefile:53`"),
 ("C-150", IN, "requirements.in:2", "make-target", "Regenerate with `make lock`", A, "`Makefile:56`"),
 ("C-151", IN, "requirements.in:3", "path", "See `doc/dev/setup.md` § Dependency lock file", A, "`setup.md:42`"),
 ("C-152", IN, "requirements.in:12", "usage", "starlette and uvicorn come via mcp; `metrics_server` imports them directly", A, "`requirements.txt` `# via mcp`; `pypost/core/metrics_server.py` imports both"),
 ("C-153", IN, "requirements-dev.in:2", "make-target", "Regenerate with `make lock-dev`", A, "`Makefile:88`"),
 ("C-154", IN, "requirements-dev.in:3", "path", "See `setup.md` § Development dependency lock file", A, "`setup.md:90`"),
 ("C-155", IN, "requirements-otel.in:2", "make-target", "Regenerate with `make lock-otel`", A, "`Makefile:121`"),
 ("C-156", IN, "requirements-otel.in:3", "path", "See `setup.md` § OpenTelemetry optional overlay", A, "`setup.md:215`"),
]
````

#### `gen/findings.py`

````python
# (id, title, sev, category, location, observation, evidence, audience_impact, remediation, xref, coverage, owner)
ADV_TAIL = (" Plausible use `unknown` (`CG-7`); graded plausible by design refinement 4 because the package "
            "sits on a shipped runtime path")
F = [
 ("F-P0-001", "`certifi` `2026.7.22` has a fixed advisory (`PYSEC-2026-4320`)", "P0", "Advisory",
  "`requirements.txt` (`certifi==2026.7.22`); local `.venv`",
  "The production lock and the local environment hold `certifi` `2026.7.22`; the fix is `2026.10.18`, inside the range every resolver allows.",
  "`E-7.2` rows 1–2 (duplicate row); `E-2.1` (installed `2026.7.22`); fresh resolution `2026.11.20` (`E-2`)",
  "Environments whose ranges keep or resolve the vulnerable version: installs from the lock and existing environments such as the local `.venv`, which kept `2026.7.22`; fresh range installs get `2026.11.20`." + ADV_TAIL + "; `certifi` is the CA trust store for every outbound HTTPS request (`requests`, `httpx`).",
  "Refresh the production lock to a fixed `certifi`; make installs consume the lock (`F-P1-003`).",
  "`R-P1-002`, `F-P2-014`", "New", "TD-1"),
 ("F-P0-002", "Exact direct pin `cryptography==48.0.1` has `3` fixed advisories", "P0", "Advisory",
  "`pyproject.toml:25`, `requirements.in`, `requirements.txt`",
  "`PYSEC-2026-3552` (fix `50.0.0`), `PYSEC-2026-3553` and `PYSEC-2026-3554` (fix `49.0.0`). The exact pin means **every** install path (all `11`) ships the vulnerable version; no resolver can pick a fix.",
  "`E-7.2` (`6` rows, `3` IDs); `E-1.1` (`48.0.1` locked, fresh, installed)",
  "Every environment: the exact pin resolves the vulnerable version on all `11` install paths." + ADV_TAIL + "; `cryptography` protects secrets at rest (`pypost/core/` encryption at rest, `2` modules) and backs `pyjwt[crypto]`.",
  "Raise the pin to a fixed major in `pyproject.toml` and `requirements.in` together, re-lock, re-run the at-rest encryption tests.",
  "`V-002`", "New", "TD-1"),
 ("F-P0-003", "`mcp` `1.29.0` in the lock has `5` fixed advisories", "P0", "Advisory",
  "`requirements.txt` (`mcp==1.29.0`)",
  "`CVE-2026-59951`, `CVE-2026-115563`, `CVE-2026-116684`, `CVE-2026-116685`, `CVE-2026-116686`, fixed in `1.30.0` (and `2.2.0`). Local `.venv` and fresh range installs hold `1.30.0`; anything installed from the lock (or from an older resolver cache) holds `1.29.0`.",
  "`E-7.2` (`5` rows); `E-2.1` (installed `1.30.0`)",
  "Environments that install from the lock or keep `1.29.0`; the local `.venv` and fresh range installs have `1.30.0`." + ADV_TAIL + "; `mcp` is the inbound MCP server (`pypost-agent-ui-mcp`, metrics) and the outbound MCP client.",
  "Raise the lower bound to `mcp>=1.30,<2` and re-lock.", "`M-002`", "New", "TD-1"),
 ("F-P0-004", "`pyjwt` `2.13.0` (via `mcp`) has `14` fixed advisories", "P0", "Advisory",
  "`requirements.txt` (`pyjwt==2.13.0`, `# via mcp`)",
  "`GHSA-pxh4-856f-4h89` and `PYSEC-2026-4140`, `-4142`–`-4145`, `-4147`–`-4152` (fix `2.14.0`); `PYSEC-2026-4141`, `-4183` (fix `2.15.0`). Local `.venv` holds `2.15.1`.",
  "`E-7.2` (`15` `pyjwt` rows); `E-2.1`",
  "Environments that install from the lock or keep `2.13.0`; the local `.venv` has `2.15.1`." + ADV_TAIL + "; `pyjwt` handles MCP authentication tokens inside the `mcp` SDK.",
  "Re-lock (fresh resolution gives `2.15.1`); consider a direct floor constraint while it is security-relevant.",
  "`M-002`", "New", "TD-1"),
 ("F-P0-005", "`urllib3` `2.7.0` has `3` fixed advisories", "P0", "Advisory",
  "`requirements.txt:146`–`147` (`urllib3==2.7.0`, `# via requests`); `requirements-dev.txt` also differs",
  "`PYSEC-2026-4175`, `-4176`, `-4177`, fixed in `2.8.0`. Local `.venv` holds `2.8.0`.",
  "`E-7.2`; `E-2` (cross-lock `≠`)",
  "Environments that install from the lock or keep `2.7.0`; the local `.venv` has `2.8.0`." + ADV_TAIL + "; `urllib3` is the transport under `requests` for all outbound HTTP.",
  "Re-lock; align the dev lock (`F-P2-003`).", "—", "New", "TD-1"),
 ("F-P0-006", "Wheel omits `pypost/ui/styles` and `pypost/ui/theme`; `pypost` and `pypost-agent-ui-mcp` cannot start from a wheel", "P0", "Packaging",
  "`pyproject.toml:52`–`60`; `pypost/ui/styles/` (`3` modules), `pypost/ui/theme/json_syntax_theme.py`",
  "The explicit `packages` list does not include the two `__init__`-less directories. `main_window.py:31` imports `pypost.ui.styles.style_manager` at module level; `ui_tokens` has `8` importers; the theme has `2`. Both GUI entry points therefore raise `ModuleNotFoundError` at start from any non-editable install. Regression from `eddb7198` (`PYPOST-1348`), which replaced namespace discovery that included both directories.",
  "`E-5.1`, `E-5.2`; `S-6` closures (`pypost` `293`, `pypost-agent-ui-mcp` `304` modules); `git show cc61bbf3:pyproject.toml` vs `eddb7198`",
  "End users of a wheel or `pip install .` (non-editable). Editable installs (the only documented path) are unaffected, which is why tests do not see it. Start-up failure of the shipped application.",
  "Restore namespace discovery or add `__init__.py` and list the packages; extend the wheel gate to an import smoke test of each entry point from the built wheel.",
  "`PYPOST-1474` (covers only `models`, `views`, `workers`), `R-P3-001`", "Partly covered (`PYPOST-1474`)", "TD-2"),
 ("F-P1-001", "`pyjwt` `PYSEC-2026-4146` has no fixed version", "P1", "Advisory",
  "`requirements.txt` (`pyjwt`, via `mcp`); every install path",
  "`make security-audit` lists `PYSEC-2026-4146` with an empty fix column; it affects all versions the resolver can pick.",
  "`E-7.2`", "Every install (MCP authentication path). Plausible use `unknown` (`CG-7`).",
  "Assess exposure from the advisory text; document an explicit time-boxed suppression in both `make` and CI (`F-P3-005`) or a mitigation.",
  "—", "New", "TD-1"),
 ("F-P1-003", "No install path consumes a lock; tested, scanned, and shipped versions differ", "P1", "Lock",
  "`Makefile:45`, `:49`, `:53`; `test.yml:43`, `:130`, `:280`, `:315`, `:366`, `:401`, `:507`; `README.md:84`",
  "`0` of `11` install paths read `requirements*.txt`. The Phase 2 install kept `16` runtime and `13` dev versions that differ from the locks; CI resolves ranges each run. The advisory scan and license inventory describe the lock, not the installed set.",
  "§ 6.3; `E-2.1`; `021ae9a9` (`PYPOST-806`) switched from `-r requirements*.txt`",
  "Contributors, CI, and users: a vulnerability or license change can be installed without any gate seeing it.",
  "Install with `-c requirements.txt` (constraints) or from the lock in `make install`, `venv-*`, and CI; add a `make` target that compares installed versions with the lock (`CG-6`).",
  "`R-P2-001`, `R-P2-002`", "New", "TD-3"),
 ("F-P1-004", "Lock gates track the live index: red with no repository change; `make lock` cannot clear them; exit codes collapse", "P1", "Lock",
  "`Makefile:56`–`151`; `test.yml:414`–`471`; `tests/test_lockfile_verification.py:46`–`53`",
  "`check-lock` and `check-lock-dev` exit `2` (stale) although `requirements*.in` did not change; the production fresh resolution adds `lazy-importer`. `make lock` keeps prior pins (no `--upgrade`), so following the documented fix leaves the gate red. `make` returns `2` for both stale and compile failure. The fast suite runs `check-lock-dev`, so `make test` needs the network.",
  "§ 6.1; `E-7.5`; § 3.3 lock-test row",
  "Every contributor and every CI run: unrelated PRs go red when upstream publishes.",
  "Separate \"lock satisfies `.in`\" (offline, deterministic) from \"lock is current\" (scheduled); add `--upgrade` to the lock targets; keep network out of `make test`.",
  "`PYPOST-1567` (dev lock drift), `PYPOST-1640`", "Partly covered (`PYPOST-1567`)", "TD-4"),
 ("F-P1-005", "License gate measures the installed environment and fails off Python 3.11; committed inventory already stale", "P1", "License",
  "`scripts/generate_license_inventory.py:56`–`118`; `Makefile:265`; `LICENSES/transitive.csv`",
  "`make check-license-inventory` exit `2` on `3.13`: `backports-tarfile`, `importlib-metadata`, `zipp` are locked without markers but not installed. The generator reads versions from the environment, so CI checks whatever the range install produced. The committed row for `uvicorn` is `0.52.3` while the lock pins `0.52.4`.",
  "`E-7.3`; `E-4` row `uvicorn`",
  "Contributors on any Python but `3.11` cannot pass `check-lock-all`; attribution can silently describe versions that are not shipped.",
  "Generate the inventory from lock metadata (or an isolated `3.11` environment built from the lock); compile locks with markers or per-Python; re-baseline the CSV.",
  "`L-003`, `PYPOST-809`", "New", "TD-5"),
 ("F-P1-006", "Shipped `otel` extra has no advisory scan", "P1", "Advisory",
  "`requirements-otel.txt` (`4` pins); `Makefile:253`–`254`; `test.yml:369`",
  "The advisory gate scans only `requirements.txt`; the user-installable `otel` overlay installed by `make install` and `4` CI jobs is never scanned. No `make` target exists (`CG-2`).",
  "§ 9; `Makefile:254`",
  "Users who install `pypost[otel]`; any advisory in the OTel SDK ships unseen.",
  "Scan all three locks (or the installed set) in `make security-audit` and CI.",
  "`PYPOST-1667` (OTel wiring; coordination)", "New", "TD-6"),
 ("F-P1-007", "`check-package-data` checks `33` of `338` expected members and runs in no CI job", "P1", "Packaging",
  "`scripts/check_package_data.py:13`–`60`; `Makefile:175`–`183`; `test.yml`",
  "Required members are `pypost/**/__init__.py` plus examples, so `__init__`-less modules and non-Python resources are invisible by construction; `2` of `3` console scripts are hard-coded; `METADATA` is not read. The target runs only inside `make test-slow`; no CI job runs it.",
  "`SC-6`; `E-5`; `E-3.1`",
  "Maintainers: packaging regressions such as `F-P0-006` and `F-P2-001` pass every gate.",
  "Check the full expected-member model and an import smoke test from the wheel; run it in CI.",
  "`PYPOST-1385` (entry points), `PYPOST-1474`", "Partly covered (`PYPOST-1385`)", "TD-8"),
 ("F-P1-008", "Secret-bearing CI job runs unpinned inputs with the secret in job scope", "P1", "CI",
  "`test.yml:11`–`43`; `.github/actions/install-qt-egl-runtime/action.yml:9`–`18`",
  "`jira-mcp-live-smoke` (runs only on `workflow_dispatch` on `master`, `test.yml:13`) sets `JIRA_CREDENTIALS` in job-level `env`, so every step sees it, including `pip install -e \".[dev,otel]\"` from ranges (third-party build and install code) and `apt-get` with `8` unversioned packages on `ubuntu-latest`.",
  "`E-3.1`; § 11.2",
  "Owners of the Jira credentials: a compromised upstream package or mirror runs with the secret available (design refinement 1).",
  "Scope the secret to the single step that needs it; install from the hashed lock in that job; pin the runner image.",
  "`PYPOST-1635` (coordination)", "New", "TD-7"),
 ("F-P2-001", "Stylesheets and icons are not package data; a wheel runs unstyled with blank icons", "P2", "Packaging",
  "`pypost/ui/styles/*.qss` (`2`), `pypost/ui/resources/icons/*.svg` (`10`); `pyproject.toml:65`–`69`",
  "`style_manager.py:62` globs `*.qss`; `main_window.py:188`–`195` and `%ICONS_DIR%` load the icons. None are in `package-data`, there is no `MANIFEST.in` or `include-package-data`.",
  "`E-5.2`, `E-5.3`",
  "Wheel users after `F-P0-006` is fixed; feature degradation, not a start failure.",
  "Declare `package-data` (or `include-package-data` with tracked files) for both directories.",
  "`R-P3-001`", "New", "TD-2"),
 ("F-P2-002", "`5` directly imported packages are undeclared", "P2", "Declaration",
  "`pypost/` imports of `starlette` (`6` files), `shiboken6` (`5`), `uvicorn` (`4`), `httpx` (`3`), `anyio` (`1`)",
  "Module-level imports of packages that only arrive transitively; their versions are whatever `mcp` or `pyside6` allows.",
  "§ 7.3; `S-2`",
  "Maintainers: an `mcp` release can change the inbound HTTP stack without a repository change.",
  "Declare them with bounded ranges (and lock), or remove the direct use.",
  "`R-P2-005`, `M-001`", "New", "TD-10"),
 ("F-P2-003", "Locks disagree on `5` shared packages; dev lock excludes the runtime `platformdirs` pin", "P2", "Lock",
  "`requirements.txt`, `requirements-dev.txt`",
  "`platformdirs` `4.10.0` (runtime exact pin) vs `4.14.5` (dev); also `certifi`, `charset-normalizer`, `idna`, `urllib3`.",
  "`E-2` (`≠` rows)",
  "Contributors: the two locks cannot be installed together; tests run against versions users do not get.",
  "Compile the dev lock with the runtime lock as a constraint.", "—", "New", "TD-3"),
 ("F-P2-004", "`pip` upgraded unpinned in `6` CI jobs and the `venv` recipe", "P2", "CI",
  "`test.yml:127`, `:277`, `:311`, `:363`, `:398`, `:504`; `Makefile:37`",
  "`python -m pip install --upgrade pip` takes the latest `pip` each run.",
  "`E-3.1`", "Maintainers: installer behaviour changes without a repository change.",
  "Pin `pip` (or use `uv pip` with the pinned `uv`).", "—", "New", "TD-7"),
 ("F-P2-005", "Unversioned `apt` packages and floating runner images", "P2", "CI",
  "`action.yml:9`–`18`; `runs-on` in `10` jobs",
  "`apt-get update` + `8` unversioned packages in `4` jobs; `ubuntu-latest` ×`9`, `windows-latest` ×`1`.",
  "§ 11.2", "Maintainers: CI behaviour changes with image updates.",
  "Pin runner image versions; record or pin `apt` package versions.", "—", "New", "TD-7"),
 ("F-P2-006", "`9` of `10` jobs run with the repository default token permissions", "P2", "CI",
  "`test.yml` (no workflow-level `permissions`)",
  "Only `jira-mcp-live-smoke` declares `permissions: contents: read`.",
  "`E-3.1`", "Maintainers: token scope depends on a GitHub-side default.",
  "Add workflow-level `permissions: contents: read` and widen per job only where needed.", "—", "New", "TD-7"),
 ("F-P2-007", "CI runs supply-chain gates as raw commands, not `make` targets", "P2", "CI",
  "`test.yml:369`, `:404` (also `:134` flake8, raw `pytest`)",
  "`security-audit` and `check-license-inventory` call `pip-audit` and the script directly after `.[dev]` on `3.11`; locally the `make` targets install `.[dev,otel]` on the local Python. Results differ (license gate red locally).",
  "§ 11.3", "Contributors: a green CI does not predict a green local gate and vice versa.",
  "Call the `make` targets from CI.", "`PYPOST-1635` (general parity)", "Partly covered (`PYPOST-1635`)", "TD-9"),
 ("F-P2-008", "`dev` set has no advisory scan", "P2", "Advisory",
  "`requirements-dev.txt` (`49` pins)",
  "Contributor and CI tooling (`pytest`, `pip-audit` itself, etc.) is never scanned (`CG-2`).",
  "§ 9", "Contributors and CI runners (contributor-only, so P2).",
  "Scan the dev lock in the same gate.", "—", "New", "TD-6"),
 ("F-P2-009", "Shipped `otel` packages are not license-inventoried", "P2", "License",
  "`scripts/generate_license_inventory.py:74`–`91`",
  "The filter keeps only `requirements.txt` names; `opentelemetry-api`, `-sdk`, `-semantic-conventions` are absent.",
  "`E-4.1`", "Distributors relying on the inventory.",
  "Inventory every user-installable set.", "`PYPOST-810` question 3", "New", "TD-5"),
 ("F-P2-010", "Gate tools installed from ranges; `pip-audit` spans two majors", "P2", "Pinning",
  "`pyproject.toml:39`–`40`",
  "`pip-audit>=2,<4` spans two majors, so CI and local can run different scanner majors; `pip-licenses>=5,<6` stays within one major but is still a range. Documents call both pinned.",
  "§ 8; `C-020`, `C-141`", "Maintainers: gate output can change with a tool release.",
  "Install gate tools from the dev lock (or pin exactly).", "`R-P2-002`", "New", "TD-6"),
 ("F-P2-011", "`doc/dev/dependencies_audit.md`: `15` inaccurate claims and `4` missing statuses", "P2", "Documentation",
  "`doc/dev/dependencies_audit.md`",
  "Wrong counts, \"pinned\" tools, locks as install source, stale CI facts, `R-P3-005` attribution (§ 14).",
  "`E-6` `C-001`–`C-057`", "Contributors and auditors relying on the page.",
  "Correct in this task's Step 8 from `E-6`.", "—", "New", "PYPOST-1620 Step 8"),
 ("F-P2-012", "`licensing.md`, `setup.md`, `testing.md`: `28` inaccurate claims", "P2", "Documentation",
  "`doc/dev/licensing.md` (`8`), `doc/dev/setup.md` (`8`), `doc/dev/testing.md` (`12`)",
  "See § 14 themes; includes the incomplete PySide6 license statement and the lock workflow that cannot clear drift.",
  "`E-6` `C-058`–`C-146`", "Contributors following the procedures; distributors reading `licensing.md`.",
  "Correct each Inaccurate claim using the `E-6` evidence column.", "`PYPOST-1699` (links only)", "New", "TD-11"),
 ("F-P2-013", "Local wheel build reuses a stale `build/` tree", "P2", "Reproducibility",
  "`Makefile:175`–`181`; git-ignored `build/lib/pypost/ui/{styles,theme}` from `2026-10-09`",
  "`check-package-data` builds without cleaning `build/` or `pypost.egg-info/`. setuptools enables `include-package-data` by default for `pyproject.toml` projects; with no `MANIFEST.in` or SCM plugin its file list falls back to the existing `pypost.egg-info/SOURCES.txt`, which (rewritten by run 20) still lists `pypost/ui/styles/{custom_style,style_manager,ui_tokens}.py` and `pypost/ui/theme/json_syntax_theme.py` (`SOURCES.txt:282`–`285`); `build/lib` also still holds them. A local wheel built on this state can therefore carry the modules that a clean build omits (`F-P0-006` holds for clean builds, such as CI or a fresh clone). The actual member list is `Unverifiable — no make target` (`CG-4`). `SOURCES.txt` lists no `.qss` or `.svg`, so the resources stay out either way.",
  "§ 3.4, § 12; `E-7.6`; `pypost.egg-info/SOURCES.txt:282`–`285`", "Maintainers: a local wheel gate can pass, and a locally built wheel can start, where a clean build fails.",
  "Build from a clean copy (fresh temporary directory, no `build/` or `*.egg-info`) inside the target.", "—", "New", "TD-8"),
 ("F-P2-014", "Dependabot configuration cannot produce a mergeable update", "P2", "Pinning",
  "`.github/dependabot.yml`",
  "No `groups`; `5`-PR limit; a single-file bump breaks either `test_pyproject` or the lock gate; `0` Dependabot-authored commits; the last manual refresh of `requirements.txt` is `2f713d72` (`2026-08-19`), so `5` packages with published in-range fixes stay pinned at vulnerable versions (§ 8).",
  "§ 6.5; `S-8` history; `E-7.2`", "Maintainers and every user of the lock: advisories accumulate between manual refreshes.", "Group updates so `pyproject.toml`, `.in`, and `.txt` move together and add an automated re-lock step, or replace with a scheduled lock refresh job.",
  "`R-P2-003`", "New", "TD-4"),
 ("F-P2-015", "Locks are compiled for `3.11` only; `3.13` installs differ; no upper bound on Python", "P2", "Reproducibility",
  "`Makefile:15`; `pyproject.toml:11`; `test.yml:101`",
  "`3` markerless entries do not install on `3.13`; local default is `3.13.5`; `requires-python = \">=3.11\"`.",
  "§ 6.4; `E-7.3`", "Contributors and users on newer Pythons.",
  "Compile with markers or per supported Python; bound or test the supported range.", "`A-004`", "New", "TD-3"),
 ("F-P2-016", "Locks carry no hashes", "P2", "Lock",
  "`requirements*.txt` (`0` of `105` hashed)",
  "`uv pip compile` runs without `--generate-hashes`.",
  "`SC-1`", "Users and CI: artifact substitution is not detectable even from a lock install.",
  "Generate hashes and install with `--require-hashes` once installs consume the lock.", "—", "New", "TD-3"),
 ("F-P3-001", "License inventory data quality", "P3", "License",
  "`LICENSES/transitive.csv`",
  "`10` non-SPDX values (the `11`th quality row is the `uvicorn` version mismatch, `F-P1-005`); Apache in `3` spellings, MIT in `2`; `sseclient-py` URL `UNKNOWN`.",
  "`E-4`", "Distributors parsing the inventory.", "Normalize to SPDX in the generator.", "`L-003`", "New", "TD-5"),
 ("F-P3-002", "Project license metadata uses the legacy table; no classifiers or URLs", "P3", "Packaging",
  "`pyproject.toml:10`", "`license = {text = \"MIT\"}`; no `license-files`, classifiers, or project URLs.",
  "§ 10.2", "Index users and tooling reading wheel metadata.", "Adopt a PEP 639 expression and `license-files`.", "`PYPOST-810` question 4", "New", "TD-12"),
 ("F-P3-003", "Build backend `setuptools>=64` has no upper bound", "P3", "Reproducibility",
  "`pyproject.toml:2`", "Isolated builds fetch the newest `setuptools`.",
  "§ 13; run 20 log", "Maintainers building wheels.", "Bound the backend major.", "—", "New", "TD-12"),
 ("F-P3-004", "CI cache keys list different requirement files per job", "P3", "CI",
  "`cache-dependency-path` in `7` jobs",
  "`5` jobs list `pyproject.toml` + `6` files; `security-audit` and `check-license-inventory` list `4`.",
  "`E-3.2`", "Maintainers (cache efficiency only).", "Use one shared key list.", "`A-003`", "New", "TD-9"),
 ("F-P3-005", "Advisory exception process applies to CI only", "P3", "Advisory",
  "`doc/dev/dependencies_audit.md:52`; `Makefile:253`–`254`",
  "Suppressions are documented as `--ignore-vuln` on the CI step; `make security-audit` accepts none, so a suppression splits local and CI results.",
  "`C-023`", "Maintainers triaging `F-P1-001`.", "Keep suppressions in one file read by both.", "—", "New", "TD-6"),
]

WITHDRAWN = {"F-P1-002": ("No working update path for the locks", "withdrawn into `F-P1-004` (lock targets without `--upgrade`) and `F-P2-014` (Dependabot cannot produce a mergeable update); review round 1: it overlapped both and cited no `P1` rubric row")}

T3_ADV = "tie rule 3: run 21 `make security-audit`, `2026-12-09T09:05:43Z`"
SEV = {
 "F-P0-001": "P0 (`FR-13` P0 row: known vulnerability with a published fix in a shipped set; refinement 4; " + T3_ADV + ")",
 "F-P0-002": "P0 (`FR-13` P0 row: known vulnerability with a published fix in a shipped set; refinement 4; " + T3_ADV + ")",
 "F-P0-003": "P0 (`FR-13` P0 row: known vulnerability with a published fix in a shipped set; refinement 4; " + T3_ADV + ")",
 "F-P0-004": "P0 (`FR-13` P0 row: known vulnerability with a published fix in a shipped set; refinement 4; " + T3_ADV + ")",
 "F-P0-005": "P0 (`FR-13` P0 row: known vulnerability with a published fix in a shipped set; refinement 4; " + T3_ADV + ")",
 "F-P0-006": "P0 (`FR-13` P0 row: the installed application fails to start because the package omits modules; refinement 3; tie rule 4: graded on the residual beyond `PYPOST-1474`)",
 "F-P1-001": "P1 (`FR-13` P1 row: any other advisory in a shipped dependency set (no published fix); " + T3_ADV + ")",
 "F-P1-003": "P1 (`FR-13` P1 row: installs of the same commit can resolve different runtime versions than the ones tested and scanned; tie rule 5: residual of `R-P2-001`)",
 "F-P1-004": "P1 (`FR-13` P1 row: a supply-chain gate that is red and does not check what it claims; refinement 2; tie rule 3: runs 17–18, `make check-lock` `2026-12-09T09:05:11Z`, `make check-lock-dev` `2026-12-09T09:05:16Z`; tie rule 4: dev lock drift itself is `PYPOST-1567`)",
 "F-P1-005": "P1 (`FR-13` P1 row: a supply-chain gate that is red and does not check what it claims; tie rule 3: run 22 `make check-license-inventory`, `2026-12-09T09:06:50Z`)",
 "F-P1-006": "P1 (`FR-13` P1 row: a shipped dependency set with no advisory scan)",
 "F-P1-007": "P1 (`FR-13` P1 row: a supply-chain gate that does not check what it claims; refinement 3)",
 "F-P1-008": "P1 (`FR-13` P1 row: a CI input that can change code executed with secrets; refinement 1)",
 "F-P2-001": "P2 (`FR-13` P2 row via refinement 3: lost styling and icons are not a primary feature; `P1` is not used because the gate gap is graded in `F-P1-007`)",
 "F-P2-002": "P2 (`FR-13` P2 row: undeclared direct dependencies)",
 "F-P2-003": "P2 (`FR-13` P2 row: cross-lock inconsistencies)",
 "F-P2-004": "P2 (`FR-13` P2 row: unpinned CI tools without secret or write access; refinement 1 — the secret-bearing job has no `pip` upgrade)",
 "F-P2-005": "P2 (`FR-13` P2 row: unpinned CI images and tools without secret or write access; refinement 1 — the secret-bearing job's `apt-get` step is graded in `F-P1-008`)",
 "F-P2-006": "P2 (`FR-13` P2 row: missing least-privilege token settings; refinement 1)",
 "F-P2-007": "P2 (`FR-13` P2 row: a gate available in only one of CI and `make` — CI runs a different command than the `make` target)",
 "F-P2-008": "P2 (`FR-13` P2 row: advisory exposure in contributor-only tooling; the `P1` \"no advisory scan\" row covers shipped sets only, per the Step 2 definition)",
 "F-P2-009": "P2 (`FR-13` P2 row: declaration inconsistencies — the inventory omits a shipped set; no obligation is broken today, so not `P0`)",
 "F-P2-010": "P2 (`FR-13` P2 row: unpinned CI tools without secret or write access)",
 "F-P2-011": "P2 (`FR-13` P2 row: a wrong statement on a primary supply-chain document)",
 "F-P2-012": "P2 (`FR-13` P2 row: a wrong statement on a primary supply-chain document)",
 "F-P2-013": "P2 (`FR-13` P2 row: unpinned build inputs without secret or write access; tie rule 6: Reproducibility, no other category describes the build state)",
 "F-P2-014": "P2 (`FR-13` P2 row: declaration inconsistencies — a single-file update cannot keep `pyproject.toml`, `.in`, and the locks consistent; missing update automation is graded `P2` per the design; tie rule 5: residual of `R-P2-003`)",
 "F-P2-015": "P2 (`FR-13` P2 row: cross-lock or declaration inconsistencies and unpinned build inputs)",
 "F-P2-016": "P2 (`FR-13` P2 row: unpinned build inputs — locked artifacts are not verifiable)",
 "F-P3-001": "P3 (`FR-13` P3 row: license spelling)",
 "F-P3-002": "P3 (`FR-13` P3 row: hygiene — metadata form; no obligation is broken today)",
 "F-P3-003": "P3 (`FR-13` P3 row: hygiene — the backend has a floor and does not reach the runtime set; the build-state input is graded in `F-P2-013`)",
 "F-P3-004": "P3 (`FR-13` P3 row: cache keys)",
 "F-P3-005": "P3 (`FR-13` P3 row: hygiene — process documentation; no suppression exists today)",
}
````

#### `gen/gen_evidence.py`

````python
# --- guard (PYPOST-1620 scanner contract): installed before any work ---
import os
import sys

OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1620/out"
_GIT_OK = {"ls-files", "log", "show", "rev-parse", "cat-file", "ls-tree", "check-ignore", "grep"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_PATHLIKE = (str, bytes, os.PathLike)


def _inside_out(path):
    try:
        real = os.path.realpath(os.fsdecode(path))
    except (TypeError, ValueError):
        return False
    return real == OUT or real.startswith(OUT + os.sep)


def _guard(event, args):
    if event == "open":
        path, mode, flags = args
        writes = isinstance(mode, str) and any(c in mode for c in "wax+")
        writes = writes or (isinstance(flags, int) and flags > 0 and bool(flags & _WRITE_FLAGS))
        if writes and not (isinstance(path, _PATHLIKE) and _inside_out(path)):
            raise PermissionError(f"guard: write open blocked: {path!r}")
    elif event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "shutil.rmtree"}:
        paths = [a for a in args if isinstance(a, _PATHLIKE)]
        if not paths or not all(_inside_out(p) for p in paths):
            raise PermissionError(f"guard: {event} blocked: {args!r}")
    elif event in {"socket.connect", "socket.getaddrinfo", "socket.bind", "socket.sendto"}:
        raise PermissionError(f"guard: network blocked: {event}")
    elif event in {"os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"}:
        raise PermissionError(f"guard: process blocked: {event}")
    elif event == "subprocess.Popen":
        argv = [os.fsdecode(a) for a in (args[1] or [])]
        sub = [a for a in argv[1:] if not a.startswith("-")]
        if (not argv or os.path.basename(argv[0]) != "git" or "--no-optional-locks" not in argv
                or not sub or sub[0] not in _GIT_OK):
            raise PermissionError(f"guard: subprocess blocked: {argv!r}")


sys.addaudithook(_guard)
# --- end guard ---
"""Render 31-audit-evidence.md from scanner outputs (scratch only; output copied into the task folder)."""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from claims import CLAIMS  # noqa: E402

P = Path("/tmp/claude-501/s/111847176385/scratchpad/p1620")
O = P / "out"
s1 = [json.loads(l) for l in open(O / "s1-records.jsonl")]
s1s = json.load(open(O / "s1-summary.json"))
s3 = json.load(open(O / "s3-logs.json"))
s4 = [json.loads(l) for l in open(O / "s4-steps.jsonl")]
s4j = json.load(open(O / "s4-jobs.json"))
s5 = [json.loads(l) for l in open(O / "s5-licenses.jsonl")]
s6 = json.load(open(O / "s6-package.json"))
s7 = [json.loads(l) for l in open(O / "s7-claims.jsonl")]
lic = {r["name"].lower().replace("_", "-").replace(".", "-"): r for r in s5}
iv = s3["install_versions"]
fresh = {}
for lk, log in (("prod", "05-check-lock.log"), ("dev", "05-check-lock-dev.log"), ("otel", "05-check-lock-otel.log")):
    import re
    fresh[lk] = {}
    for line in (P / "logs" / log).read_text().splitlines():
        m = re.match(r"^([A-Za-z0-9_.-]+)==(\S+)$", line)
        if m:
            fresh[lk][re.sub(r"[-_.]+", "-", m.group(1)).lower()] = m.group(2)
PURPOSE = {
    "pyside6": "Qt GUI toolkit (`137` `pypost/` modules)", "requests": "Outbound HTTP client (`4` modules)",
    "pyyaml": "YAML collections and manifests (`yaml`, `12` modules)", "jinja2": "Request templating (`3` modules)",
    "pydantic": "Models and settings (`17` modules)", "platformdirs": "Config and data paths (`6` modules)",
    "mcp": "MCP server and client SDK (`9` modules)", "prometheus-client": "Default metrics backend (`2` modules)",
    "sseclient-py": "SSE response probe (`sseclient`, `1` module)", "cryptography": "Encryption at rest (`2` modules)",
    "keyring": "OS key store (`1` module, lazy import)",
    "pytest": "Test runner (`523` test files)", "pytest-cov": "Coverage (`make test-cov`, CI `--cov`)",
    "pytest-timeout": "Per-test timeouts (`timeout` marker, `pyproject.toml:102`)", "flake8": "Lint (`Makefile:241`, CI `:134`)",
    "flake8-print": "`T201` plugin (`.flake8:3`, `check_test_lint_baseline.py:132`)", "mypy": "Type check (`make typecheck`)",
    "types-pyyaml": "Stubs for `mypy`", "types-pyside6": "Stubs for `mypy`", "pip-audit": "CVE scan (`Makefile:254`, CI `:369`)",
    "pip-licenses": "License inventory (`generate_license_inventory.py:56`)",
    "opentelemetry-api": "Optional OTel metrics backend (`metrics_otel.py:9`, guarded)",
    "opentelemetry-sdk": "Optional OTel SDK (`metrics_otel.py:11`, guarded)", "setuptools": "Build backend",
}
LOCKOF = {"runtime": "prod", "dev": "dev", "otel": "otel"}
out = []
w = out.append
w("# PYPOST-1620: Audit Evidence (dependencies and supply chain)\n")
w("Generated evidence tables for [30-audit-report.md](30-audit-report.md). Audit commit `87155c13`, run date "
  "`2026-12-09` (UTC). Every row comes from the guarded scanners `S-1`–`S-8` (report appendix `G`) or from the "
  "`make` logs of Phases 0–2 (`E-7`). Nothing here was produced by a raw tool or a network query.\n")
w("## Contents\n")
for t in ["E-1 Dependency inventory", "E-2 Lock matrix", "E-3 CI step table", "E-4 License rows",
          "E-5 Package-data matrix", "E-6 Documentation claim ledger", "E-7 Gate run digest"]:
    anchor = t.lower().replace(" ", "-")
    w(f"- [{t}](#{anchor})")
w("")
# E-1
w("## E-1 Dependency inventory\n")
w("One row per (package, set). `Direct` rows carry both declarations; transitive rows carry their direct "
  "ancestors from the lock `# via` chains. `Locked` is the version in the set's own lock; `Other locks` lists "
  "the same package in another lock. `Fresh` is the version the Phase 1 `check-lock*` run resolved at "
  "`2026-12-09T09:05Z` (allowed-target output, `E-7`); `Installed` is the version the Phase 2 `install` kept "
  "(`Requirement already satisfied` lines, `E-7`). License comes from `LICENSES/transitive.csv` by normalized "
  "name, else `not inventoried`.\n")
for setname in ("runtime", "dev", "otel", "build-system"):
    rows = [r for r in s1 if r["set"] == setname]
    rows.sort(key=lambda r: (not r["direct"], r["name"]))
    w(f"### E-1.{['runtime','dev','otel','build-system'].index(setname)+1} Set `{setname}` ({sum(1 for r in rows if r['direct'])} direct, {sum(1 for r in rows if not r['direct'])} transitive)\n")
    w("| Package | Direct | `pyproject.toml` | `.in` | Match | Pin style | Locked | Other locks | Fresh | Installed | Purpose / via | License |")
    w("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in rows:
        n = r["name"]
        lk = LOCKOF.get(setname)
        others = ", ".join(f"{k} `{v[n]}`" for k, v in s1s["lock_versions"].items() if n in v and k != lk) or "—"
        fr = fresh.get(lk, {}).get(n, "—") if lk else "—"
        inst = iv.get(n, {}).get("installed", "not installed" if lk else "—")
        if r["direct"]:
            purpose = PURPOSE.get(n, "—")
            l = lic.get(n)
            w(f"| `{r['display_name']}` | yes | `{r['pyproject_constraint']}` | `{r['in_constraint'] or '—'}` | "
              f"{'yes' if r['decl_match'] else 'NO'} | {r['pin_style']}{' (new major allowed)' if r.get('major_open') else ''} | "
              f"`{r['locked'] or '—'}` | {others} | `{fr}` | `{inst}` | {purpose} | {l['license_raw'] if l else 'not inventoried'} |")
        else:
            anc = ", ".join(f"`{a}`" for a in r.get("direct_ancestors", [])) or "—"
            l = lic.get(n)
            w(f"| `{r['display_name']}` | no | — | — | — | — | `{r['locked']}` | {others} | `{fr}` | `{inst}` | "
              f"required by {anc} | {l['license_raw'] if l else 'not inventoried'} |")
    w("")
w(f"Declaration mismatches between `pyproject.toml` and `requirements*.in`: `{len(s1s['summary']['mismatches'])}`; "
  f"entry order equal in all three pairs (`order_equal_*` = `True`).\n")
# E-2
w("## E-2 Lock matrix\n")
w("Every pin across the three locks (`105` pins, `97` names). `≠` marks a cross-lock disagreement. "
  "`Fresh` = version resolved by the Phase 1 `check-lock*` run for that lock; `drift` marks a difference "
  "from the committed pin.\n")
w("| Package | `requirements.txt` | `requirements-dev.txt` | `requirements-otel.txt` | Cross-lock | Fresh (prod / dev / otel) |")
w("| --- | --- | --- | --- | --- | --- |")
lv = s1s["lock_versions"]
names = sorted(set(lv["prod"]) | set(lv["dev"]) | set(lv["otel"]) | set(fresh["prod"]) | set(fresh["dev"]))
for n in names:
    vals = [lv[k].get(n) for k in ("prod", "dev", "otel")]
    present = [v for v in vals if v]
    cross = "≠" if len(set(present)) > 1 else ("=" if len(present) > 1 else "—")
    fr = []
    for k in ("prod", "dev", "otel"):
        f, c = fresh[k].get(n), lv[k].get(n)
        if f is None and c is None:
            fr.append("—")
        elif f is None:
            fr.append("removed")
        elif c is None:
            fr.append(f"`{f}` added")
        else:
            fr.append(f"`{f}`" + (" drift" if f != c else ""))
    w(f"| `{n}` | {('`'+vals[0]+'`') if vals[0] else '—'} | {('`'+vals[1]+'`') if vals[1] else '—'} | "
      f"{('`'+vals[2]+'`') if vals[2] else '—'} | {cross} | {' / '.join(fr)} |")
d = s3["summary"]["lock_drift"]
w("")
w(f"Summary: hashes `0` / `0` / `0`; fresh resolution prod `{d['prod']['fresh_count']}` vs committed "
  f"`{d['prod']['committed_count']}` (`{len(d['prod']['changed'])}` changed, added "
  f"{', '.join('`'+k+'`' for k in d['prod']['added'])}); dev `{len(d['dev']['changed'])}` changed; "
  f"otel `{len(d['otel']['changed'])}` changed. Installed (Phase 2 log) versus lock: prod "
  f"`{len(s3['summary']['install_vs_lock']['prod']['differs'])}` differ and `3` locked packages are not installed "
  f"on Python 3.13 (`backports-tarfile`, `importlib-metadata`, `zipp`); dev "
  f"`{len(s3['summary']['install_vs_lock']['dev']['differs'])}` differ; otel `0` differ.\n")
w("### E-2.1 Installed versus locked (Phase 2 `install` log)\n")
w("| Lock | Package | Locked | Installed (kept by `pip install -e .[dev,otel]`) |")
w("| --- | --- | --- | --- |")
for lk in ("prod", "dev"):
    for n, (a, b) in s3["summary"]["install_vs_lock"][lk]["differs"].items():
        w(f"| `{lk}` | `{n}` | `{a}` | `{b}` |")
w("")
# E-3
w("## E-3 CI step table\n")
w(f"`{s4j['summary']['jobs']}` jobs, `{s4j['summary']['steps_workflow']}` workflow steps plus `{s4j['summary']['steps_composite']}` "
  f"composite step; `{s4j['summary']['uses_lines']}` `uses:` lines (`24` third-party refs, all SHA-pinned, plus `4` local composite refs at `test.yml:27`, `:110`, `:260`, `:295`). Workflow-level `permissions`: none; `concurrency`: none; "
  "`pull_request_target`: none; triggers `push`, `pull_request` (all branches), `workflow_dispatch` (`test.yml:3`–`8`).\n")
w("### E-3.1 Jobs\n")
w("| Job | Line | Runner | `permissions` | Environment / secrets | Install steps | `pip` upgrade | Supply-chain gate (make or raw) |")
w("| --- | ---: | --- | --- | --- | --- | --- | --- |")
for j in s4j["jobs"]:
    env = ", ".join(filter(None, [j["environment"] and f"env `{j['environment']}`", *(f"`{s}` (job env)" for s in j["job_env_secrets"])])) or "—"
    w(f"| `{j['job']}` | {j['line']} | `{j['runs_on']}` | {', '.join('`'+p+'`' for p in j['permissions']) if j['permissions'] else 'none (repository default)'} | "
      f"{env} | {', '.join(':'+str(x) for x in j['install_steps']) or '—'} | {', '.join(':'+str(x) for x in j['pip_upgrade_steps']) or '—'} | "
      f"{'; '.join(j['gates']) or '—'} |")
w("")
w("### E-3.2 Steps\n")
w("| Source | Job | # | Line | Kind | Name / ref | Ref style | Dependabot | Unpinned inputs | Gate | Secrets |")
w("| --- | --- | ---: | ---: | --- | --- | --- | --- | --- | --- | --- |")
for s in s4:
    src = "workflow" if s["src"].endswith("test.yml") else "composite"
    ref = f"`{s['ref']}`" + (f" `# {s['version_comment']}`" if s.get("version_comment") else "") if s["kind"] == "uses" else (s["name"] or s["run_excerpt"] or "—").replace("|", "\\|")
    extra = []
    if s.get("python_version"):
        extra.append(f"python `{s['python_version']}`")
    if s.get("tool_version"):
        extra.append(f"uv `{s['tool_version']}`")
    if s.get("cache_dependency_path"):
        extra.append(f"cache key `{len(s['cache_dependency_path'])}` files")
    ui = "; ".join(s["unpinned_inputs"] + extra) or "—"
    w(f"| {src} | `{s['job']}` | {s['step_index']} | {s['line']} | {s['kind']} | {ref} | {s.get('ref_style', '—')} | "
      f"{'yes' if s['dependabot_updatable'] else 'no'} | {ui} | {', '.join(s['gates']) + (' (' + s['make_or_raw'] + ')' if s['make_or_raw'] else '') or '—'} | "
      f"{', '.join(s['secrets_referenced']) or '—'} |")
w("")
# E-4
w("## E-4 License rows\n")
w("All `52` rows of `LICENSES/transitive.csv` (`S-5`, categories per `M-13`), then every shipped package that is "
  "not inventoried. `Lock` = version in `requirements.txt`.\n")
w("| # | Name | Version | Lock | License (raw) | Category | SPDX (normalized) | Quality issue |")
w("| ---: | --- | --- | --- | --- | --- | --- | --- |")
for i, r in enumerate(s5, 1):
    n = r["name"].lower().replace("_", "-").replace(".", "-")
    w(f"| {i} | `{r['name']}` | `{r['version']}` | `{lv['prod'].get(n, '—')}` | {r['license_raw']} | {r['category']} | "
      f"{r['spdx_normalized'] or '—'} | {'; '.join(r['quality_issue']) or '—'}{'; URL `UNKNOWN`' if r['url_host'] in ('', 'UNKNOWN') else ''} |")
w("")
w("### E-4.1 Shipped but not inventoried\n")
w("| Package | Set | Locked | Reason |")
w("| --- | --- | --- | --- |")
for n in ("opentelemetry-api", "opentelemetry-sdk", "opentelemetry-semantic-conventions"):
    w(f"| `{n}` | `otel` extra (user-installable) | `{lv['otel'][n]}` | Inventory filters to `requirements.txt` names (`generate_license_inventory.py:74`–`91`) |")
w(f"| `lazy-importer` | runtime (fresh resolution only) | — (not in the committed lock) | Added by the Phase 1 fresh resolution of `requirements.in`; any install from ranges can ship it before the lock or the inventory knows it |")
w("| `setuptools` | build system (not shipped) | — (no lock) | Recorded only; build-time dependency |")
w("")
# E-5
w("## E-5 Package-data matrix\n")
w(f"`{s6['summary']['packages_listed']}` listed packages; `{s6['summary']['pypost_dirs_with_tracked_files']}` `pypost/` "
  f"directories with tracked files; `{s6['summary']['pypost_tracked_files']}` tracked files under `pypost/`; "
  f"expected wheel members (`M-17`) `{s6['summary']['expected_members']}`; excluded files `{s6['summary']['excluded_files']}` "
  f"(`{s6['summary']['excluded_py']}` `.py`, `12` resources). `MANIFEST.in`: absent; `include-package-data`: not set, so the "
  "setuptools default for `pyproject.toml` projects (`true`) applies with no SCM plugin; the file list then comes from the "
  "existing git-ignored `pypost.egg-info/SOURCES.txt`, which still lists the `styles` and `theme` modules (`:282`–`285`), so "
  "a wheel built on local state can carry them while a clean build omits them (report § 12, `F-P2-013`).\n")
w("### E-5.1 Directories\n")
w("| Directory | `__init__.py` | Tracked files | Listed in `packages` | Non-Python files |")
w("| --- | --- | ---: | --- | --- |")
for dd in s6["dirs"]:
    w(f"| `{dd['path']}` | {'yes' if dd['has_init'] else 'no'} | {dd['tracked_files']} | {'yes' if dd['in_packages'] else '**no**'} | "
      f"{', '.join('`'+x+'`' for x in dd['non_py']) or '—'} |")
w("")
w("### E-5.2 Excluded files and their runtime use\n")
w("| File | Kind | Loaded or imported by | Start path of | Effect (`M-17`) | Owner |")
w("| --- | --- | --- | --- | --- | --- |")
RES_LOAD = {"pypost/ui/styles/main.qss": "`style_manager.py:62` glob `*.qss`, `:66` open",
            "pypost/ui/styles/ui_tokens.qss": "`style_manager.py:62` glob `*.qss`, `:66` open"}
for e in s6["excluded"]:
    p = e["path"]
    if e["kind"] == "resource":
        by = RES_LOAD.get(p) or ("`main_window.py:188`–`195` `QIcon`" if Path(p).name in {"collection.svg", "method-get.svg", "method-post.svg", "method-put.svg", "method-delete.svg", "method-patch.svg"} else "`%ICONS_DIR%` in `.qss` (`style_manager.py:85`–`86`)")
        eff = "feature lost (unstyled UI or blank icon)"
    else:
        by = ", ".join(f"`{b['by']}`" for b in e["loaded_by"][:8]) + (f" (+{len(e['loaded_by'])-8})" if len(e['loaded_by']) > 8 else "") or "package `__init__`"
        eff = e["effect"]
    owner = "`PYPOST-1474`" if any(x in p for x in ("/models/", "/views/", "/workers/")) else ("`F-P0-006`" if p.endswith(".py") else "`F-P2-001`")
    w(f"| `{p}` | {e['kind']} | {by} | {', '.join('`'+x+'`' for x in e['start_path_of']) or '—'} | {eff} | {owner} |")
w("")
w("### E-5.3 Runtime resource-load sites (`S-6`)\n")
w("| File | Line | Call | Arguments | Kind |")
w("| --- | ---: | --- | --- | --- |")
for l in sorted(s6["loads"], key=lambda x: (x["file"], x["line"])):
    w(f"| `{l['file']}` | {l['line']} | `{l['call']}` | {('`'+l['args'].replace('|','/')+'`') if l['args'] else '—'} | {l['kind']} |")
w("")
w("Of these, the load sites that read files shipped inside `pypost/` are `main_window.py:188`–`195` (icons) and "
  "`style_manager.py:49`–`66` (stylesheets), both outside the packaging model, and `bundled_resources.py:27`, `:73` "
  "(`pypost.bundled_examples`, packaged). The remaining sites read user data, temporary files, `/proc`, or "
  "WebSocket targets.\n")
# E-6
w("## E-6 Documentation claim ledger\n")
cand = {(c["doc"], c["line"]) for c in s7}
docs_order = ["doc/dev/dependencies_audit.md", "doc/dev/licensing.md", "doc/dev/setup.md", "doc/dev/testing.md", "README.md", "requirements*.in headers"]
cnt = Counter((c[1], c[5]) for c in CLAIMS)
w("| Document | Claims | Accurate | Inaccurate | Unverifiable | Inaccurate share |")
w("| --- | ---: | ---: | ---: | ---: | ---: |")
for doc in docs_order:
    tot = sum(cnt[(doc, v)] for v in ("Accurate", "Inaccurate", "Unverifiable"))
    w(f"| `{doc}` | {tot} | {cnt[(doc,'Accurate')]} | {cnt[(doc,'Inaccurate')]} | {cnt[(doc,'Unverifiable')]} | {cnt[(doc,'Inaccurate')]*100//tot}% |")
tot = len(CLAIMS)
w(f"| **Total** | {tot} | {sum(1 for c in CLAIMS if c[5]=='Accurate')} | {sum(1 for c in CLAIMS if c[5]=='Inaccurate')} | {sum(1 for c in CLAIMS if c[5]=='Unverifiable')} | {sum(1 for c in CLAIMS if c[5]=='Inaccurate')*100//tot}% |")
w("")
def doc_key(c):
    return c[1]
matched = 0
for c in CLAIMS:
    ln = c[2].split(":")[-1]
    doc = c[1] if c[1] != "requirements*.in headers" else c[2].split(":")[0]
    if ln.isdigit() and (doc, int(ln)) in cand:
        matched += 1
w(f"`S-7` proposed `{len(s7)}` candidate lines; `{matched}` claims sit on a candidate line; the other "
  f"`{len(CLAIMS)-matched}` claims were added by full reading (statements without a pattern hit, or a second claim on the same line). "
  "Rejected candidate classes: test-contract wording (\"locked by\", \"lock test\", `fcntl.flock`) in `testing.md`, "
  "historical or related-work references (`dependencies_audit.md:135`–`151`), headings and links without a "
  "checkable statement, platform guidance in `licensing.md:116`–`166` (no repository oracle), and fenced commands "
  "already covered by a claim.\n")
w("| ID | Document | Line | Type | Claim | Verdict | Evidence or correct value |")
w("| --- | --- | --- | --- | --- | --- | --- |")
for c in CLAIMS:
    w(f"| `{c[0]}` | `{c[1]}` | {c[2]} | {c[3]} | {c[4]} | {c[5]} | {c[6]} |")
w("")
# E-7
w("## E-7 Gate run digest\n")
w("Every `make` run of Step 4, in order, through `td-log run test --task PYPOST-1620 -- make <target>`. "
  "`G0` = `git status --porcelain` after the run equals the Phase 0 baseline (`?? ai-tasks/PYPOST-1620/`, "
  "`?? ai-tasks/sprint-2129/`). Leftover `*.check` / `*.body`: none before or after any run. Network: every "
  "network target reached its upstream (`Resolved N packages`, pip build-dependency installs, advisory rows).\n")
w("| # | Target | Args | Start (UTC) | End (UTC) | Wall s | Exit | Class | Network | `G0` after |")
w("| ---: | --- | --- | --- | --- | ---: | ---: | --- | --- | --- |")
caps = sorted((P / "logs").glob("*.capture"), key=lambda c: next(x for x in c.read_text().splitlines() if x.startswith("start_utc:")))
CLASS = {"01-help": "Pass", "02-test": "Fail (11 files)", "04-lint": "Pass", "04-typecheck": "Pass", "04-verify-ai-tasks": "Pass",
         "05-check-lock": "Drift (stale)", "05-check-lock-dev": "Drift (stale)", "05-check-lock-otel": "Pass",
         "06-check-package-data": "Fail (PYPOST-1474 members)", "07-security-audit": "Fail (31 advisory rows)",
         "08-check-license-inventory": "Fail (3 locked packages not installed)",
         "09-lint": "Pass", "09-verify-ai-tasks": "Pass", "10-lint": "Pass", "10-verify-ai-tasks": "Pass"}
NET = {"01-help": "not needed", "04-lint": "not needed", "04-typecheck": "not needed", "04-verify-ai-tasks": "not needed",
       "09-lint": "not needed", "09-verify-ai-tasks": "not needed", "10-lint": "not needed", "10-verify-ai-tasks": "not needed"}
for i, cp in enumerate(caps, 1):
    t = cp.read_text().splitlines()
    g = lambda k: next((x.split(": ", 1)[1] for x in t if x.startswith(k + ":")), "")
    cmd = g("command").replace("td-log run test --task PYPOST-1620 -- make ", "")
    target, _, args = cmd.partition(" ")
    label = cp.stem
    cls = CLASS.get(label, "Fail (reproducible)" if label.startswith("03-") else "")
    net = NET.get(label, "available (lock test inside)" if label in ("02-test", "03-lockfile") else ("not needed" if label.startswith("03-") else "available"))
    args = args.replace("PYTEST_ARGS=", "")
    if len(args) > 90:
        args = args[:87] + "…"
    w(f"| {i} | `{target}` | {('`'+args+'`') if args else '—'} | {g('start_utc')} | {g('end_utc')} | {g('wall_s')} | {g('exit')} | {cls} | {net} | {g('status_equals_G0')} |")
w("")
w("### E-7.1 Install extract (Phase 2)\n")
w("Both `install` runs (before `security-audit` and `check-license-inventory`) printed identical output: "
  "`Obtaining file:///home/src`, isolated build dependencies installed, `94` `Requirement already satisfied` "
  "lines, and `Successfully installed pypost-0.1.0` (editable re-install only; no third-party package changed). "
  "The stamps `.venv/.venv-test-3.13` and `.venv/.venv-otel-3.13` were touched at `2026-12-09 09:06:55`. "
  "Kept versions that differ from the locks are in `E-2.1`.\n")
w("### E-7.2 `make security-audit` output (verbatim table)\n")
w("```text")
log = (P / "logs" / "07-security-audit.log").read_text().splitlines()
start = next(i for i, l in enumerate(log) if l.startswith("Found "))
for l in log[start:]:
    w(l)
w("```\n")
w("### E-7.3 `make check-license-inventory` failure (verbatim tail)\n")
w("```text")
for l in (P / "logs" / "08-check-license-inventory.log").read_text().splitlines()[-3:]:
    w(l)
w("```\n")
w("### E-7.4 `make check-package-data` failure (verbatim tail)\n")
w("```text")
for l in (P / "logs" / "06-check-package-data.log").read_text().splitlines()[-9:]:
    w(l)
w("```\n")
w("### E-7.5 `make check-lock*` stderr (verbatim)\n")
w("```text")
for lk in ("05-check-lock", "05-check-lock-dev", "05-check-lock-otel"):
    for l in (P / "logs" / f"{lk}.log").read_text().splitlines():
        if l.startswith(("Resolved", "check-lock", "make:")):
            w(l)
w("```\n")
w("### E-7.6 `build/` and `pypost.egg-info/` listing before and after `check-package-data`\n")
w("```text")
before = (P / "logs" / "06-build-before.txt").read_text().splitlines()
after = (P / "logs" / "06-build-after.txt").read_text().splitlines()
for l in before:
    w(l)
w("--- diff after ---")
import difflib
for l in difflib.unified_diff(before, after, lineterm="", n=0):
    if not l.startswith(("---", "+++")):
        w(l)
w("```")
Path(O / "31-audit-evidence.md").write_text("\n".join(out) + "\n")
print("lines", len(out))
````

#### `gen/gen_tail.py`

````python
# --- guard (PYPOST-1620 scanner contract): installed before any work ---
import os
import sys

OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1620/out"
_GIT_OK = {"ls-files", "log", "show", "rev-parse", "cat-file", "ls-tree", "check-ignore", "grep"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_PATHLIKE = (str, bytes, os.PathLike)


def _inside_out(path):
    try:
        real = os.path.realpath(os.fsdecode(path))
    except (TypeError, ValueError):
        return False
    return real == OUT or real.startswith(OUT + os.sep)


def _guard(event, args):
    if event == "open":
        path, mode, flags = args
        writes = isinstance(mode, str) and any(c in mode for c in "wax+")
        writes = writes or (isinstance(flags, int) and flags > 0 and bool(flags & _WRITE_FLAGS))
        if writes and not (isinstance(path, _PATHLIKE) and _inside_out(path)):
            raise PermissionError(f"guard: write open blocked: {path!r}")
    elif event in {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "shutil.rmtree"}:
        paths = [a for a in args if isinstance(a, _PATHLIKE)]
        if not paths or not all(_inside_out(p) for p in paths):
            raise PermissionError(f"guard: {event} blocked: {args!r}")
    elif event in {"socket.connect", "socket.getaddrinfo", "socket.bind", "socket.sendto"}:
        raise PermissionError(f"guard: network blocked: {event}")
    elif event in {"os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"}:
        raise PermissionError(f"guard: process blocked: {event}")
    elif event == "subprocess.Popen":
        argv = [os.fsdecode(a) for a in (args[1] or [])]
        sub = [a for a in argv[1:] if not a.startswith("-")]
        if (not argv or os.path.basename(argv[0]) != "git" or "--no-optional-locks" not in argv
                or not sub or sub[0] not in _GIT_OK):
            raise PermissionError(f"guard: subprocess blocked: {argv!r}")


sys.addaudithook(_guard)
# --- end guard ---
"""Render report sections 16-19 (findings, dedupe, gaps, Jira ledger, TD preview, appendices)."""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from findings import F, SEV, WITHDRAWN  # noqa: E402

P = Path("/tmp/claude-501/s/111847176385/scratchpad/p1620")
R = Path("/home/src")
out = []
w = out.append
SEVN = {"P0": "P0", "P1": "P1", "P2": "P2", "P3": "P3"}

# ---------------- 16 findings
w("## 16. Findings\n")
w("Severity rubric and refinements 1–5 per [20-architecture.md](20-architecture.md). Category counts: "
  + ", ".join(f"{c} `{sum(1 for f in F if f[3]==c)}`" for c in sorted({f[3] for f in F})) + ".\n")
w("### 16.1 Summary\n")
w("| ID | Severity | Category | Title | Coverage | Owner |")
w("| --- | --- | --- | --- | --- | --- |")
for f in sorted(F + [(k, v[0] + " (**withdrawn**)", "—", "—") + ("",) * 6 + ("—", "—") for k, v in WITHDRAWN.items()], key=lambda x: x[0]):
    w(f"| `{f[0]}` | {f[2]} | {f[3]} | {f[1]} | {f[10]} | {f[11]} |")
w("")
w("Withdrawn IDs keep their number; " + "; ".join(f"`{k}` {v[1]}" for k, v in WITHDRAWN.items()) + ".\n")
w("| Severity | Count |")
w("| --- | ---: |")
for s in ("P0", "P1", "P2", "P3"):
    w(f"| {s} | `{sum(1 for f in F if f[2]==s)}` |")
w(f"| **Total (active)** | **`{len(F)}`** |")
w(f"| Withdrawn | `{len(WITHDRAWN)}` |")
w("")
w("### 16.2 Finding cards\n")
for f in F:
    w(f"#### {f[0]} — {f[1]}\n")
    w("| Field | Value |")
    w("| --- | --- |")
    rows = [("ID", f"`{f[0]}`"), ("Title", f[1]), ("Severity", SEV[f[0]]), ("Category", f[3]), ("Location", f[4]),
            ("Observation", f[5]), ("Evidence", f[6]), ("Audience and impact", f[7]),
            ("Remediation direction", f[8]), ("Cross-reference", f"{f[9]}; coverage: {f[10]}"), ("Owner", f[11])]
    for k, v in rows:
        w(f"| {k} | {v} |")
    w("")
    if f[0] == "F-P1-001":
        for k, v in WITHDRAWN.items():
            w(f"#### {k} — {v[0]} (withdrawn)\n")
            w(f"Status: {v[1]}.\n")

# ---------------- Jira ledger data
adv = [("certifi", ["PYSEC-2026-4320"], "F-P0-001"),
       ("cryptography", ["PYSEC-2026-3552", "PYSEC-2026-3553", "PYSEC-2026-3554"], "F-P0-002"),
       ("mcp", ["CVE-2026-59951", "CVE-2026-115563", "CVE-2026-116684", "CVE-2026-116685", "CVE-2026-116686"], "F-P0-003"),
       ("pyjwt", ["GHSA-pxh4-856f-4h89"] + [f"PYSEC-2026-{n}" for n in (4140, 4141, 4142, 4143, 4144, 4145, 4147, 4148, 4149, 4150, 4151, 4152, 4183)], "F-P0-004"),
       ("pyjwt", ["PYSEC-2026-4146"], "F-P1-001"),
       ("urllib3", ["PYSEC-2026-4175", "PYSEC-2026-4176", "PYSEC-2026-4177"], "F-P0-005")]
OPEN = "project = PYPOST AND statusCategory != Done"
L = []  # (id, kind, purpose, jql, expected, findings)
fails = [("test_bundled_examples_packaging.py", "PYPOST-1474", ["test_explicit_packages_cover_application_tree_and_examples"]),
         ("test_makefile_install_seed_contract.py", "PYPOST-1474", ["test_committed_seed_covers_independent_source_inventory"]),
         ("test_lockfile_verification.py", "PYPOST-1567", ["test_repro_check_lock_dev_detects_no_drift"]),
         ("test_solid_audit_baseline.py", "PYPOST-1554", ["TestSolidAuditBaseline::test_markdown_snapshot_matches_current_metrics"]),
         ("test_pypost_1077_verification_artifacts.py", "PYPOST-1554", ["test_dialog_audit_report_has_full_discovery_and_coherent_aggregates"]),
         ("test_pypost_1287_failing_repro.py", "PYPOST-1554", ["test_live_report_inventory_loc_matches_discovery"]),
         ("test_env_dialog.py", "PYPOST-1636", []), ("test_tabs_presenter_response_display.py", "PYPOST-1636", []),
         ("test_response_search_flow_integration.py", "PYPOST-1636", [f"TestResponseSearchFlowIntegration::{t}" for t in (
             "test_enter_key_finds_next_match", "test_new_response_clears_search_via_display_response",
             "test_type_and_next_button_updates_match_counter", "test_typed_query_with_no_matches")]),
         ("test_hidden_fields_syntax_validation_repro.py", "PYPOST-1566", ["test_model_setData_invalid_then_valid_updates_roles", "test_table_set_data_exposes_invalid_background_and_tooltip"]),
         ("test_mcp_process_autorestart_repro.py", "PYPOST-1553", ["test_initial_start_failure_does_not_trigger_auto_restart"])]
for fn, key, nodes in fails:
    terms = " OR ".join(f'text ~ "\\"tests/{fn}::{n}\\""' for n in nodes)
    node_jql = f'project = PYPOST AND ({terms})' if nodes else ""
    purpose = (f"`AC-13`: node ID query first, then the file query, for `tests/{fn}`" if nodes
               else f"`AC-13`: file query for `tests/{fn}` (file-level native crash, no node ID)")
    L.append(("Failing test", purpose, f'{OPEN} AND text ~ "\\"{fn}\\""', f"`{key}` open", "§ 3.3", node_jql))
L.append(("Failing test (expected, passed)", "Confirm keys of the `3` expected files that passed this run",
          "key in (PYPOST-1552, PYPOST-1639, PYPOST-1338, PYPOST-1318)", "Open (flaky record)", "§ 3.3"))
L.append(("Status confirmation", "Statuses of `PYPOST-691` follow-ups and later supply-chain keys",
          "key in (PYPOST-777, PYPOST-778, PYPOST-779, PYPOST-780, PYPOST-781, PYPOST-782, PYPOST-783, PYPOST-784, PYPOST-785, PYPOST-786, PYPOST-787, PYPOST-788, PYPOST-805, PYPOST-806, PYPOST-809, PYPOST-810, PYPOST-998)",
          "Recorded only; never decides a delta state", "§ 15, `C-047`–`C-057`"))
L.append(("Open-key confirmation", "Coordination and dedupe keys are still open",
          "key in (PYPOST-1474, PYPOST-1385, PYPOST-1567, PYPOST-1640, PYPOST-1635, PYPOST-1644, PYPOST-1667, PYPOST-1621, PYPOST-1270, PYPOST-1271, PYPOST-1272, PYPOST-1273, PYPOST-1274, PYPOST-1275, PYPOST-1276, PYPOST-1277, PYPOST-1307, PYPOST-1699, PYPOST-1698, PYPOST-1704, PYPOST-1554, PYPOST-1636, PYPOST-1566, PYPOST-1553, PYPOST-1552, PYPOST-1639, PYPOST-1338, PYPOST-1318) AND statusCategory != Done",
          "All `28` returned", "§ 2, § 17.1"))
L.append(("Sibling range", "Open sibling-audit follow-ups that might already cover a finding",
          "key >= PYPOST-1621 AND key <= PYPOST-1704 AND statusCategory != Done", "Compare titles with § 16.1", "all"))
for term, fids in [("pyproject.toml", "F-P0-006, F-P2-001, F-P2-010, F-P3-002, F-P3-003"), ("requirements.txt", "F-P1-003, F-P2-014, F-P2-016"),
                   ("requirements-dev.txt", "F-P2-003, F-P2-008"), ("requirements-otel.txt", "F-P1-006"),
                   (".github/workflows/test.yml", "F-P1-008, F-P2-004, F-P2-005, F-P2-006, F-P2-007, F-P3-004"),
                   ("dependabot.yml", "F-P2-014"), ("install-qt-egl-runtime", "F-P1-008, F-P2-005"),
                   ("check_package_data.py", "F-P1-007"), ("generate_license_inventory.py", "F-P1-005, F-P2-009"),
                   ("transitive.csv", "F-P1-005, F-P3-001"), ("dependencies_audit.md", "F-P2-011, F-P3-005"),
                   ("licensing.md", "F-P2-012"), ("setup.md", "F-P2-012"), ("testing.md", "F-P2-012")]:
    L.append(("File dedupe", f"Open issues naming `{term}`", f'{OPEN} AND text ~ "\\"{term}\\""', "Compare scope", fids))
L.append(("File dedupe", "Open issues naming the supported-Python declarations", OPEN + ' AND (text ~ "\\"requires-python\\"" OR text ~ "\\"LOCK_PYTHON_VERSION\\"")', "Compare scope", "F-P2-015"))
for term, fids in [("check-lock", "F-P1-004"), ("check-package-data", "F-P1-007, F-P2-013"), ("pip-audit", "F-P1-006, F-P2-008, F-P2-010, F-P3-005"),
                   ("security-audit", "F-P1-006, F-P2-007"), ("check-license-inventory", "F-P1-005, F-P2-007"),
                   ("pip-licenses", "F-P1-005, F-P2-010"), ("lock-dev", "F-P1-004"), ("uv pip compile", "F-P1-004, F-P2-016"),
                   ("SBOM", "F-P1-005 (CG-5)"), ("hash", "F-P2-016"), ("Dependabot", "F-P2-014"), ("license inventory", "F-P1-005, F-P2-009, F-P3-001")]:
    L.append(("Gate/tool dedupe", f"Open issues naming `{term}`", f'{OPEN} AND text ~ "\\"{term}\\""', "Compare scope", fids))
for term, fids in [("certifi", "F-P0-001"), ("cryptography", "F-P0-002"), ("mcp", "F-P0-003"), ("pyjwt", "F-P0-004, F-P1-001"),
                   ("urllib3", "F-P0-005"), ("starlette", "F-P2-002"), ("uvicorn", "F-P2-002"), ("httpx", "F-P2-002"),
                   ("anyio", "F-P2-002"), ("shiboken6", "F-P2-002"), ("platformdirs", "F-P2-003"),
                   ("opentelemetry", "F-P1-006, F-P2-009"), ("setuptools", "F-P0-006, F-P3-003"), ("lazy-importer", "F-P1-004"),
                   ("PySide6", "F-P2-002 (shiboken6), § 10.2 legal questions")]:
    L.append(("Package dedupe", f"Open issues naming package `{term}`", f'{OPEN} AND text ~ "\\"{term}\\""', "Compare scope", fids))
for term, fids in [("pypost/ui/styles", "F-P0-006, F-P2-001"), ("pypost/ui/theme", "F-P0-006"), ("qss", "F-P2-001"),
                   ("resources/icons", "F-P2-001"), ("package-data", "F-P0-006, F-P2-001"), ("build/lib", "F-P2-013")]:
    L.append(("Resource dedupe", f"Open issues naming `{term}`", f'{OPEN} AND text ~ "\\"{term}\\""', "Compare scope", fids))
for term, fids in [("JIRA_CREDENTIALS", "F-P1-008"), ("jira-mcp-live-smoke", "F-P1-008"), ("ubuntu-latest", "F-P2-005"),
                   ("apt-get", "F-P2-005"), ("permissions", "F-P2-006"), ("upgrade pip", "F-P2-004"), ("cache-dependency-path", "F-P3-004"), ("setup-uv", "F-P1-004, F-P2-005")]:
    L.append(("CI-input dedupe", f"Open issues naming `{term}`", f'{OPEN} AND text ~ "\\"{term}\\""', "Compare scope", fids))
for pkg, ids, fid in adv:
    for i in ids:
        L.append(("Advisory dedupe", f"Open issues for `{i}` (`{pkg}`)", f'{OPEN} AND text ~ "\\"{i}\\""', "None expected", fid))
L = [r if len(r) == 6 else r + ("",) for r in L]
LED = [(f"J-{n}",) + row for n, row in enumerate(L, 1)]

# ---------------- 17
w("## 17. Dedupe, Capability Gaps, and Jira Query Ledger\n")
w("### 17.1 Dedupe and coverage\n")
w("Coverage states per design: New, Covered, Partly covered, Coordination only. A state that cites a key is "
  "**provisional** until the orchestrator runs the listed ledger rows (appendix `I`). Step 4 made no Jira call.\n")
w("| Finding | Candidate keys | Coverage state | Ledger rows |")
w("| --- | --- | --- | --- |")
for f in F:
    rows = [r[0] for r in LED if f[0] in r[5]]
    keys = ", ".join(sorted({k for k in __import__("re").findall(r"PYPOST-\d+", f[9] + " " + f[10])})) or "—"
    w(f"| `{f[0]}` | {('`'+keys.replace(', ', '`, `')+'`') if keys != '—' else '—'} | {f[10]} | {', '.join('`'+r+'`' for r in rows)} + `J-15` |")
w("")
w("Coordination only (no finding raised here): `PYPOST-1621` (core decoupled from PySide6; footprint), "
  "`PYPOST-1667` (OTel wiring), `PYPOST-1699` (broken `../LICENSE` link), `PYPOST-1270`–`1277` and `PYPOST-1307` "
  "(binary distribution), `PYPOST-810` (legal questions, § 10.2).\n")
w("### 17.2 Capability-gap ledger\n")
w("| ID | Check without a `make` target | Recorded as | Affected sets | Proposed target | Owner |")
w("| --- | --- | --- | --- | --- | --- |")
CG = [
 ("CG-1", "Latest release / end-of-support per package", "`Unverifiable — no make target` (`24` rows); in-range newer versions cited from `check-lock*` output", "`24` declared packages", "`make deps-outdated`", "TD-4"),
 ("CG-2", "Advisory scan of the `dev`, `otel`, build-system sets and of the installed environment", "`Unverifiable — no make target`", "`49` + `4` pins, build backend, installed set", "`make security-audit-all`", "TD-6"),
 ("CG-3", "Unused / undeclared dependency gate", "Inspection only (`S-2`); no gate", "`24` declared, `17` imported modules", "`make check-deps-usage`", "TD-10"),
 ("CG-4", "Wheel member listing, built `METADATA`, wheel-to-wheel comparison", "`Unverifiable — no make target`", "`338` expected members, metadata fields", "`make wheel-inventory`", "TD-8"),
 ("CG-5", "SBOM generation", "`Unverifiable — no make target`", "All shipped sets", "`make sbom`", "TD-5"),
 ("CG-6", "Installed environment matches lock", "`Unverifiable — no make target`; difference read from the `install` log instead", "`11` install paths", "`make check-install-lock`", "TD-3"),
 ("CG-7", "Advisory description / affected functions (plausible use)", "`unknown` for `27` IDs; graded plausible (refinement 4)", "`27` advisory IDs", "`security-audit` with descriptions", "TD-6"),
 ("CG-8", "Tool version report (`uv` on `PATH`, `pip`, `pip-audit`, `pip-licenses`)", "`Unverifiable — no make target`", "Local gate tools", "`make tool-versions`", "TD-9"),
]
for c in CG:
    w("| " + " | ".join(f"`{c[0]}`" if i == 0 else c[i] for i in range(6)) + " |")
w("")
w("`CG-1`–`CG-6` were seeded by the design; `CG-7` and `CG-8` were found during execution.\n")
w("### 17.3 Jira query ledger\n")
kinds = {}
for r in LED:
    kinds.setdefault(r[1], []).append(r[0])
w(f"`{len(LED)}` queries for the orchestrator, full table in appendix `I` with an empty Result column:\n")
w("| Kind | Rows |")
w("| --- | --- |")
for k, v in kinds.items():
    w(f"| {k} | `{v[0]}`–`{v[-1]}` (`{len(v)}`) |" if len(v) > 1 else f"| {k} | `{v[0]}` |")
w("")

# ---------------- 18
w("## 18. Tech-Debt Preview (`TD-n`)\n")
w("Proposed consolidation for Step 7; priority = highest member severity (P0 Highest, P1 High, P2 Medium, P3 Low). "
  "No Jira issue is created in Step 4.\n")
TD = [
 ("TD-1", "Upgrade vulnerable runtime packages and refresh the production lock", "certifi, cryptography, mcp, pyjwt, urllib3; assess the no-fix pyjwt ID"),
 ("TD-2", "Ship every runtime module and resource in the wheel", "styles, theme, qss, icons; entry-point import smoke from the wheel"),
 ("TD-3", "Make installs consume hashed, cross-consistent, per-Python locks", "constraints install, dev lock constrained by runtime, hashes, markers"),
 ("TD-4", "Redesign lock gates and the update path", "offline satisfiability vs scheduled currency, `--upgrade`, Dependabot grouping"),
 ("TD-5", "Lock-based license inventory covering every shipped set", "env-independent generator, otel rows, SPDX normalization, SBOM"),
 ("TD-6", "Advisory coverage for all sets with pinned tools and one suppression file", "dev/otel scan, scanner pin, descriptions, exception parity"),
 ("TD-7", "Harden CI inputs", "secret scope in `jira-mcp-live-smoke`, pinned pip/apt/runner, workflow permissions"),
 ("TD-8", "Complete and CI-run the wheel gate on a clean build", "full member model, entry points, METADATA, clean `build/`"),
 ("TD-9", "Run supply-chain gates through `make` in CI", "raw command parity, cache keys, tool version report"),
 ("TD-10", "Declare directly imported packages", "starlette, uvicorn, httpx, anyio, shiboken6; usage gate"),
 ("TD-11", "Correct supply-chain claims in licensing, setup, testing docs", "`28` Inaccurate claims from `E-6`"),
 ("TD-12", "Modernize packaging metadata", "PEP 639 license, bounded build backend"),
]
PRI = {"P0": "Highest", "P1": "High", "P2": "Medium", "P3": "Low"}
CGO = {c[5]: [] for c in CG}
for c in CG:
    CGO[c[5]].append(c[0])
w("| TD | Title | Priority | Findings | Capability gaps | Scope |")
w("| --- | --- | --- | --- | --- | --- |")
for t in TD:
    mem = [f for f in F if f[11] == t[0]]
    top = min(f[2] for f in mem)
    w(f"| `{t[0]}` | {t[1]} | {PRI[top]} | {', '.join('`'+f[0]+'`' for f in mem)} | {', '.join('`'+c+'`' for c in CGO.get(t[0], [])) or '—'} | {t[2]} |")
w("")
w("`F-P2-011` (`dependencies_audit.md`) is corrected by this task's Step 8 and needs no TD.\n")

# ---------------- 19 appendices
w("## 19. Appendices\n")
w("### Appendix G — Scanner and helper sources (verbatim)\n")
w("All files live under `/tmp/claude-501/s/111847176385/scratchpad/p1620/`. Each `scan/*.py` begins with the "
  "shared guard block (`scan/_guard_block.txt`, reproduced inside each file). Fixtures for `SC-3` and `SC-7` "
  "follow the scanners, then the report generators `gen/*.py` (data and renderers for `E-1`–`E-7` and § 16–19; "
  "`DV-7`). The renderers now start with the same guard block.\n")
files = [P / "scan/_guard_block.txt"] + sorted((P / "scan").glob("s[0-9]_*.py")) + [P / "scan/sc2_prod_names.py", P / "scan/sc6_required_members.py", P / "scan/guard_probe.py"] \
    + sorted((P / "bin").glob("*.sh")) + sorted((P / "out/fixtures").rglob("*.py")) \
    + [P / "gen/claims.py", P / "gen/findings.py", P / "gen/gen_evidence.py", P / "gen/gen_tail.py"]
for fp in files:
    rel = fp.relative_to(P)
    lang = "python" if fp.suffix == ".py" else ("bash" if fp.suffix == ".sh" else "python")
    w(f"#### `{rel}`\n")
    w("````" + lang)
    w(fp.read_text().rstrip("\n"))
    w("````\n")

w("### Appendix H — Commands, guard output, and self-check output\n")
w("#### H.1 `make` invocations\n")
w("Each run: `bin/guard.sh` (non-installing targets) then `bin/run.sh <label> <make args>`, which executes "
  "`td-log run test --task PYPOST-1620 -- make <args>` from `/home/src` and writes `logs/<label>.capture`.\n")
w("```text")
caps = sorted((P / "logs").glob("*.capture"), key=lambda c: next(x for x in c.read_text().splitlines() if x.startswith("start_utc:")))
for i, c in enumerate(caps, 1):
    t = c.read_text().splitlines()
    g = lambda k: next((x.split(": ", 1)[1] for x in t if x.startswith(k + ":")), "")
    w(f"{i:2d} {g('start_utc')} exit={g('exit')} G0={g('status_equals_G0')}  {g('command')}")
w("```\n")
w("#### H.2 Integrity\n")
w("```text")
w((P / "out/integrity-0.txt").read_text().rstrip("\n"))
w("```\n")
base = {l.split()[1]: l.split()[0] for l in (P / "out/integrity-0.txt").read_text().splitlines() if len(l.split()) == 2 and len(l.split()[0]) == 64}
w("End-of-step re-check (`hashlib.sha256` over the same files, read-only, from `gen/gen_tail.py`; `DV-7`):\n")
w("| File | `G-0` | Now | Equal |")
w("| --- | --- | --- | --- |")
for fn, h in base.items():
    now = hashlib.sha256((R / fn).read_bytes()).hexdigest()
    w(f"| `{fn}` | `{h[:12]}…` | `{now[:12]}…` | {'yes' if now == h else '**NO**'} |")
w("")
w("#### H.3 Stamp guard output\n")
for g in sorted((P / "logs").glob("*.guard")):
    w(f"`{g.name}`:\n")
    w("```text")
    w(g.read_text().rstrip("\n"))
    w("```\n")
w("The three `check-lock*` runs (`09:05:11`–`09:05:18`) were not preceded by their own `guard.sh` call; the "
  "nearest guard is `04-verify-ai-tasks.guard` (`09:05:05`, PASS). Nothing between them touches `.venv`, and "
  "`07-stamps-before.txt` (`09:05:4x`) shows the stamps still at `2026-12-04`. `M-2` does not require the guard "
  "for these targets (it names `test`, `lint`, `typecheck`, `verify-ai-tasks`, `check-package-data`); recorded as `DV-5`.\n")
w("`07-stamps-before.txt` (before the first installing target):\n")
w("```text")
w((P / "logs/07-stamps-before.txt").read_text().rstrip("\n"))
w("```\n")
w("#### H.4 Guard probe\n")
w("```text")
w((P / "out/guard-probe.txt").read_text().rstrip("\n"))
w("```\n")
w("#### H.5 Self-check output\n")
w("Scanners were run as `python3 -I -B /tmp/claude-501/s/111847176385/scratchpad/p1620/scan/<file>` from "
  "`/home/src` (fixtures: `s2_imports.py --fixture`, `s6_package.py --fixture`). Fixes before use: `S-2` "
  "sibling-module rule limited to `tests/` and `scripts/` (it hid `keyring`); `S-4` pattern extended to "
  "single-line `run: pip-audit`; `S-5` CSV writer set to `QUOTE_ALL` for the round trip.\n")
for n in range(1, 9):
    w(f"`out/sc{n}.txt`:\n")
    w("```text")
    w((P / f"out/sc{n}.txt").read_text().rstrip("\n"))
    w("```\n")
w("#### H.6 Re-run summary\n")
w("```text")
w((P / "logs/03-summary.txt").read_text().rstrip("\n"))
w("```\n")

w("#### H.7 Installed metadata read by `S-2` and the PySide6 module map\n")
s2s = json.load(open(P / "out/s2-summary.json"))
w(f"`S-2` read `{len(s2s['dist_info_read'])}` files under `.venv/lib/python3.13/site-packages/` (name and module maps only; "
  "never version or license evidence, per the scanner contract):\n")
w("```text")
for d in s2s["dist_info_read"]:
    w(d)
w("```\n")
w("`out/pyside6-module-map.txt` (PySide6 module → wheel, from the `RECORD` files):\n")
w("```text")
w((P / "out/pyside6-module-map.txt").read_text().rstrip("\n"))
w("```\n")
w("### Appendix I — Jira query ledger\n")
w("For the orchestrator. Step 4 made **no** Jira call; the Result column is intentionally empty.\n")
w("Each JQL cell is one complete query. Failing-test rows carry the `AC-13` node-ID query in its own column; "
  "run it first, then the query in the `JQL` column.\n")
w("| ID | Kind | Purpose | JQL (node ID) | JQL | Expected | Affects | Result |")
w("| --- | --- | --- | --- | --- | --- | --- | --- |")
for r in LED:
    w(f"| `{r[0]}` | {r[1]} | {r[2]} | {('`' + r[6] + '`') if r[6] else '—'} | `{r[3]}` | {r[4]} | {r[5]} |  |")
w("")
Path(P / "out/tail.md").write_text("\n".join(out) + "\n")
print(len(out), len(LED), kinds.keys())
````

### Appendix H — Commands, guard output, and self-check output

#### H.1 `make` invocations

Each run: `bin/guard.sh` (non-installing targets) then `bin/run.sh <label> <make args>`, which
executes `td-log run test --task PYPOST-1620 -- make <args>` from `/home/src` and writes
`logs/<label>.capture`.

```text
 1 2026-12-09T08:57:23Z exit=0 G0=yes  td-log run test --task PYPOST-1620 -- make help
 2 2026-12-09T08:57:31Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make test
 3 2026-12-09T09:03:54Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make test PYTEST_ARGS=tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples
 4 2026-12-09T09:03:58Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make test PYTEST_ARGS=tests/test_env_dialog.py
 5 2026-12-09T09:04:03Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make test PYTEST_ARGS=tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles tests/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip
 6 2026-12-09T09:04:07Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make test PYTEST_ARGS=tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift
 7 2026-12-09T09:04:11Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make test PYTEST_ARGS=tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory
 8 2026-12-09T09:04:14Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make test PYTEST_ARGS=tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart
 9 2026-12-09T09:04:18Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make test PYTEST_ARGS=tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates
10 2026-12-09T09:04:22Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make test PYTEST_ARGS=tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery
11 2026-12-09T09:04:26Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make test PYTEST_ARGS=tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_enter_key_finds_next_match tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_new_response_clears_search_via_display_response tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_type_and_next_button_updates_match_counter tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_typed_query_with_no_matches
12 2026-12-09T09:04:29Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make test PYTEST_ARGS=tests/test_solid_audit_baseline.py::TestSolidAuditBaseline::test_markdown_snapshot_matches_current_metrics
13 2026-12-09T09:04:33Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make test PYTEST_ARGS=tests/test_tabs_presenter_response_display.py
14 2026-12-09T09:04:54Z exit=0 G0=yes  td-log run test --task PYPOST-1620 -- make lint
15 2026-12-09T09:05:04Z exit=0 G0=yes  td-log run test --task PYPOST-1620 -- make typecheck
16 2026-12-09T09:05:05Z exit=0 G0=yes  td-log run test --task PYPOST-1620 -- make verify-ai-tasks
17 2026-12-09T09:05:11Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make check-lock
18 2026-12-09T09:05:16Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make check-lock-dev
19 2026-12-09T09:05:18Z exit=0 G0=yes  td-log run test --task PYPOST-1620 -- make check-lock-otel
20 2026-12-09T09:05:28Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make check-package-data
21 2026-12-09T09:05:43Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make security-audit
22 2026-12-09T09:06:50Z exit=2 G0=yes  td-log run test --task PYPOST-1620 -- make check-license-inventory
23 2026-12-09T09:27:42Z exit=0 G0=yes  td-log run test --task PYPOST-1620 -- make lint
24 2026-12-09T09:27:52Z exit=0 G0=yes  td-log run test --task PYPOST-1620 -- make verify-ai-tasks
25 2026-12-09T09:42:48Z exit=0 G0=yes  td-log run test --task PYPOST-1620 -- make lint
26 2026-12-09T09:42:58Z exit=0 G0=yes  td-log run test --task PYPOST-1620 -- make verify-ai-tasks
```

#### H.2 Integrity

```text
# G-0 integrity baseline 2026-12-09T08:57:07Z
HEAD 87155c138409e6ba91dc8ed1d91db48dd1d456e7
## porcelain
?? ai-tasks/PYPOST-1620/
?? ai-tasks/sprint-2129/
## diff --stat
## sha256
cc9dd57fd50425e785a9c2d4bd8f0f5f1b27f9351a4b77277cfa80f45f1e7281  ai-tasks-artifacts-baseline.json
10dcc2180f0c1a70663002090a51eaa037285cac2189a3d426ac13b130e63f27  requirements-dev.txt
ce5674c048017c16aad1f2a287b4597f0eef1f062a1b4f0b1883b0f2dd8b2d44  requirements-otel.txt
c2222bc32def2446d60f7c0fe04480a52d1e269904e1cfa1c454737c87bdebf5  requirements.txt
83014b6c31b4f7453a15be845b55f60c07d3ffb2cd4046d562ccba5c062585ef  requirements-dev.in
2704a87dc2f06415b15ec11aaa32cd16eaf2c70021a98ee9b62f603d5e26348e  requirements.in
e0b847d2499efacfbb7d7a7f267f60897e0785afdc568817485fb8a65499cd75  requirements-otel.in
132fd4a44aa361cc96487253035b55efc6f51d0e9043c9cf9f28faa06a0f23ee  pyproject.toml
4d6b1a236671744328566735861eea0922ea65967722e66d15f680354e7f8ba1  LICENSES/transitive.csv
## ignored (build/, egg-info)
!! build/
!! pypost.egg-info/
## ls build/lib/pypost/ui
total 236
drwxr-xr-x 25 il video   800 2026-12-06 10:32:13.906675015 +0000 .
drwxr-xr-x 13 il video   416 2026-12-06 10:32:13.860503794 +0000 ..
-rw-r--r--  1 il video 24596 2026-09-09 19:39:57.546598453 +0000 collection_item_dialogs.py
drwxr-xr-x  7 il video   224 2026-12-06 10:32:13.908482697 +0000 delegates
drwxr-xr-x 13 il video   416 2026-12-06 16:34:36.843124712 +0000 dialogs
-rw-r--r--  1 il video  8371 2026-10-05 07:31:30.136147611 +0000 hotkeys.py
-rw-r--r--  1 il video    35 2026-08-02 01:03:00.229097535 +0000 __init__.py
-rw-r--r--  1 il video  8917 2026-11-05 15:32:04.499713978 +0000 main_window_lifecycle.py
-rw-r--r--  1 il video  1975 2026-10-04 15:28:01.447617616 +0000 main_window_protocol_hotkeys.py
-rw-r--r--  1 il video 17927 2026-10-10 14:18:18.040626874 +0000 main_window.py
-rw-r--r--  1 il video  5061 2026-10-05 20:07:43.290751042 +0000 main_window_signals.py
-rw-r--r--  1 il video  3898 2026-10-10 14:17:59.458474968 +0000 mcp_builtin_collection_copy.py
-rw-r--r--  1 il video  8252 2026-08-31 09:00:31.046294312 +0000 mcp_client_save_orchestrator.py
-rw-r--r--  1 il video  6361 2026-09-09 19:39:57.549766741 +0000 mcp_library_source_picker.py
-rw-r--r--  1 il video 33837 2026-12-05 00:36:32.482693020 +0000 mcp_persistence_transaction.py
-rw-r--r--  1 il video  4267 2026-12-05 00:36:32.471945538 +0000 mcp_port_validation.py
-rw-r--r--  1 il video 21880 2026-12-05 00:36:32.522131477 +0000 mcp_server_controller.py
drwxr-xr-x 33 il video  1056 2026-12-06 16:34:36.854901507 +0000 presenters
-rw-r--r--  1 il video  8251 2026-08-31 09:00:27.598328322 +0000 request_save_orchestrator.py
drwxr-xr-x  5 il video   160 2026-10-09 23:13:37.732437746 +0000 styles
drwxr-xr-x  3 il video    96 2026-10-09 23:13:37.733088911 +0000 theme
-rw-r--r--  1 il video 15848 2026-10-15 13:13:52.476289105 +0000 variable_setup_wizard_dialog.py
-rw-r--r--  1 il video  8027 2026-08-31 09:00:29.653896076 +0000 websocket_save_orchestrator.py
-rw-r--r--  1 il video 19119 2026-11-08 12:01:04.935952568 +0000 widget_ids.py
drwxr-xr-x 29 il video   928 2026-12-06 16:34:36.869502512 +0000 widgets
## ls pypost.egg-info
total 60
drwxr-xr-x  8 il video   256 2026-12-06 20:58:31.381109116 +0000 .
drwxr-xr-x 41 il video  1312 2026-12-08 08:20:46.202610639 +0000 ..
-rw-r--r--  1 il video     1 2026-12-06 20:58:31.381506495 +0000 dependency_links.txt
-rw-r--r--  1 il video   134 2026-12-06 20:58:31.381885415 +0000 entry_points.txt
-rw-r--r--  1 il video  5410 2026-12-06 20:58:31.380807113 +0000 PKG-INFO
-rw-r--r--  1 il video   437 2026-12-06 20:58:31.382388045 +0000 requires.txt
-rw-r--r--  1 il video 33672 2026-12-06 20:58:31.400058512 +0000 SOURCES.txt
-rw-r--r--  1 il video     7 2026-12-06 20:58:31.382657423 +0000 top_level.txt
## leftovers
ls: cannot access 'requirements*.check': No such file or directory
ls: cannot access 'requirements*.body': No such file or directory
ls: cannot access 'requirements*.check.body': No such file or directory
```

End-of-step re-check (`hashlib.sha256` over the same files, read-only, from `gen/gen_tail.py`;
`DV-7`):

| File | `G-0` | Now | Equal |
| --- | --- | --- | --- |
| `ai-tasks-artifacts-baseline.json` | `cc9dd57fd504…` | `cc9dd57fd504…` | yes |
| `requirements-dev.txt` | `10dcc2180f0c…` | `10dcc2180f0c…` | yes |
| `requirements-otel.txt` | `ce5674c04801…` | `ce5674c04801…` | yes |
| `requirements.txt` | `c2222bc32def…` | `c2222bc32def…` | yes |
| `requirements-dev.in` | `83014b6c31b4…` | `83014b6c31b4…` | yes |
| `requirements.in` | `2704a87dc2f0…` | `2704a87dc2f0…` | yes |
| `requirements-otel.in` | `e0b847d2499e…` | `e0b847d2499e…` | yes |
| `pyproject.toml` | `132fd4a44aa3…` | `132fd4a44aa3…` | yes |
| `LICENSES/transitive.csv` | `4d6b1a236671…` | `4d6b1a236671…` | yes |

#### H.3 Stamp guard output

`02-test.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`03-autorestart.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`03-bundled.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`03-envdialog.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`03-hidden.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`03-lockfile.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`03-p1077.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`03-p1287.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`03-search.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`03-seed.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`03-solid.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`03-tabs.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`04-lint.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`04-typecheck.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`04-verify-ai-tasks.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`06-cpd.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:19.275613000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-04 14:39:13.600435000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`09-lint.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-09 09:06:55.178233000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-09 09:06:55.178114000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`09-verify.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-09 09:06:55.178233000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-09 09:06:55.178114000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`10-lint.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-09 09:06:55.178233000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-09 09:06:55.178114000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

`10-verify.guard`:

```text
Python 3.13.5
-rw-r--r-- 1 il video 3081 2026-10-15 13:13:52.527019112 +0000 pyproject.toml
-rw-r--r-- 1 il video    0 2026-10-10 13:28:53.941794000 +0000 .venv/.initialized-3.13
-rw-r--r-- 1 il video    0 2026-12-09 09:06:55.178233000 +0000 .venv/.venv-otel-3.13
-rw-r--r-- 1 il video    0 2026-12-09 09:06:55.178114000 +0000 .venv/.venv-test-3.13
GUARD PASS
```

The three `check-lock*` runs (`09:05:11`–`09:05:18`) were not preceded by their own `guard.sh` call;
the nearest guard is `04-verify-ai-tasks.guard` (`09:05:05`, PASS). Nothing between them touches
`.venv`, and `07-stamps-before.txt` (`09:05:4x`) shows the stamps still at `2026-12-04`. `M-2` does
not require the guard for these targets (it names `test`, `lint`, `typecheck`, `verify-ai-tasks`,
`check-package-data`); recorded as `DV-5`.

`07-stamps-before.txt` (before the first installing target):

```text
-rw-r--r-- 1 il video 0 2026-12-04 14:39:19.275613000 +0000 /home/src/.venv/.venv-otel-3.13
-rw-r--r-- 1 il video 0 2026-12-04 14:39:13.600435000 +0000 /home/src/.venv/.venv-test-3.13
```

#### H.4 Guard probe

```text
blocked: write /home/src/.p1620_probe (guard: write open blocked: '/home/src/.p1620_probe')
blocked: getaddrinfo pypi.org (guard: network blocked: socket.getaddrinfo)
blocked: subprocess ls (guard: subprocess blocked: ['ls'])
blocked: git status (write-capable, not allowlisted) (guard: subprocess blocked: ['git', '--no-optional-locks', 'status'])
blocked: os.remove /home/src/README.md (guard: os.remove blocked: ('/home/src/README.md', -1))
allowed: git rev-parse HEAD -> 87155c138409e6ba91dc8ed1d91db48dd1d456e7
```

#### H.5 Self-check output

Scanners were run as `python3 -I -B /tmp/claude-501/s/111847176385/scratchpad/p1620/scan/<file>`
from `/home/src` (fixtures: `s2_imports.py --fixture`, `s6_package.py --fixture`). Fixes before use:
`S-2` sibling-module rule limited to `tests/` and `scripts/` (it hid `keyring`); `S-4` pattern
extended to single-line `run: pip-audit`; `S-5` CSV writer set to `QUOTE_ALL` for the round trip.

`out/sc1.txt`:

```text
SC-1 requirements.txt pins=52 hashes=0
SC-1 requirements-dev.txt pins=49 hashes=0
SC-1 requirements-otel.txt pins=4 hashes=0
```

`out/sc2.txt`:

```text
SC-2 equal 52 52 []
```

`out/sc3.txt`:

```text
fx1.py [["a", "module"], ["c", "module"], ["e", "dynamic"], ["lazymod", "lazy"], ["maybe", "guarded"], ["tconly", "type_checking"]]
expected: a/module c/module tconly/type_checking maybe/guarded lazymod/lazy e/dynamic; no relative; typing+importlib stdlib
```

`out/sc4.txt`:

```text
SC-4 grep jobs=10
SC-4 grep uses (workflow)=28 (action)=0
```

`out/sc5.txt`:

```text
SC-5 wc-1=52
SC-5 roundtrip=True
```

`out/sc6.txt`:

```text
SC-6 required_members: 33
SC-6 required but not in S-6 model: ['pypost/ui/models/__init__.py', 'pypost/ui/views/__init__.py', 'pypost/ui/workers/__init__.py']
SC-6 holds (difference subset of PYPOST-1474 packages): True
SC-6 model members not required by check_package_data: 308
```

`out/sc7.txt`:

```text
{"file": "fx_res.py", "line": 11, "call": "QIcon", "args": "':/icons/app.svg'", "kind": "qt-resource"}
{"file": "fx_res.py", "line": 8, "call": "glob", "args": "'*.qss'", "kind": "file-api"}
{"file": "fx_res.py", "line": 9, "call": "open", "args": "BASE / 'data.json'", "kind": "file-api"}
{"file": "fx_res.py", "line": 4, "call": "__file__", "args": "", "kind": "file-relative"}
```

`out/sc8.txt`:

```text
SC-8 equal to Step 2 table (777-782,784-788 x1; 783 0; 805/809/810/927/984/997/998/1397 x1, 806 x2; 1474/1385/1567 0)
```

#### H.6 Re-run summary

```text
bundled exit=2 exit: 2 status_equals_G0: yes 
envdialog exit=2 exit: 2 status_equals_G0: yes 
hidden exit=2 exit: 2 status_equals_G0: yes 
lockfile exit=2 exit: 2 status_equals_G0: yes 
seed exit=2 exit: 2 status_equals_G0: yes 
autorestart exit=2 exit: 2 status_equals_G0: yes 
p1077 exit=2 exit: 2 status_equals_G0: yes 
p1287 exit=2 exit: 2 status_equals_G0: yes 
search exit=2 exit: 2 status_equals_G0: yes 
solid exit=2 exit: 2 status_equals_G0: yes 
tabs exit=2 exit: 2 status_equals_G0: yes 
```

#### H.7 Installed metadata read by `S-2` and the PySide6 module map

`S-2` read `96` files under `.venv/lib/python3.13/site-packages/` (name and module maps only; never
version or license evidence, per the scanner contract):

```text
annotated_types-0.8.0.dist-info/RECORD
anyio-4.15.1.dist-info/top_level.txt
attrs-26.1.0.dist-info/RECORD
boolean_py-5.0.dist-info/top_level.txt
cachecontrol-0.14.4.dist-info/RECORD
certifi-2026.7.22.dist-info/top_level.txt
cffi-2.1.1.dist-info/top_level.txt
charset_normalizer-3.5.2.dist-info/top_level.txt
click-8.5.0.dist-info/RECORD
coverage-7.16.2.dist-info/top_level.txt
cryptography-48.0.1.dist-info/RECORD
cyclonedx_python_lib-11.12.0.dist-info/RECORD
defusedxml-0.7.1.dist-info/top_level.txt
filelock-4.1.0.dist-info/RECORD
flake8-7.4.1.dist-info/top_level.txt
flake8_print-5.0.0.dist-info/RECORD
h11-0.16.0.dist-info/top_level.txt
httpcore-1.0.9.dist-info/RECORD
httpx-0.28.1.dist-info/RECORD
httpx_sse-0.4.3.dist-info/top_level.txt
idna-3.20.dist-info/RECORD
iniconfig-2.3.1.dist-info/top_level.txt
jaraco.classes-3.4.0.dist-info/top_level.txt
jaraco_context-6.1.2.dist-info/top_level.txt
jaraco_functools-4.6.0.dist-info/top_level.txt
jeepney-0.9.0.dist-info/RECORD
jinja2-3.1.6.dist-info/RECORD
jsonschema-4.26.0.dist-info/RECORD
jsonschema_specifications-2025.9.1.dist-info/RECORD
keyring-25.7.0.dist-info/top_level.txt
librt-0.16.0.dist-info/top_level.txt
license_expression-30.4.4.dist-info/top_level.txt
markdown_it_py-4.2.0.dist-info/RECORD
markupsafe-3.0.4.dist-info/top_level.txt
mccabe-0.7.0.dist-info/top_level.txt
mcp-1.30.0.dist-info/RECORD
mdurl-0.1.2.dist-info/RECORD
more_itertools-11.1.0.dist-info/RECORD
msgpack-1.2.3.dist-info/top_level.txt
mypy-1.20.2.dist-info/top_level.txt
mypy_extensions-1.1.0.dist-info/RECORD
opentelemetry_api-1.42.1.dist-info/RECORD
opentelemetry_sdk-1.42.1.dist-info/RECORD
opentelemetry_semantic_conventions-0.63b1.dist-info/RECORD
packageurl_python-0.17.6.dist-info/top_level.txt
packaging-26.3.dist-info/RECORD
pathspec-1.1.1.dist-info/RECORD
pip-26.2.1.dist-info/RECORD
pip_api-0.0.35.dist-info/top_level.txt
pip_audit-2.10.1.dist-info/RECORD
pip_licenses-5.5.5.dist-info/top_level.txt
pip_requirements_parser-32.0.1.dist-info/top_level.txt
platformdirs-4.10.0.dist-info/RECORD
pluggy-1.6.0.dist-info/top_level.txt
prettytable-3.18.0.dist-info/RECORD
prometheus_client-0.25.0.dist-info/top_level.txt
py_serializable-2.1.0.dist-info/RECORD
pycodestyle-2.15.0.dist-info/top_level.txt
pycparser-3.11.dist-info/top_level.txt
pydantic-2.14.0.dist-info/RECORD
pydantic_core-2.50.0.dist-info/RECORD
pydantic_settings-2.15.0.dist-info/RECORD
pyflakes-4.0.3.dist-info/top_level.txt
pygments-2.21.0.dist-info/RECORD
pyjwt-2.15.1.dist-info/top_level.txt
pyparsing-3.3.3.dist-info/RECORD
pypost-0.1.0.dist-info/top_level.txt
pyside6-6.11.1.dist-info/top_level.txt
pyside6_addons-6.11.1.dist-info/top_level.txt
pyside6_essentials-6.11.1.dist-info/top_level.txt
pytest-8.4.2.dist-info/top_level.txt
pytest_cov-6.3.0.dist-info/top_level.txt
pytest_timeout-2.4.0.dist-info/top_level.txt
python_dotenv-1.2.4.dist-info/top_level.txt
python_multipart-0.0.32.dist-info/RECORD
pyyaml-6.0.3.dist-info/top_level.txt
referencing-0.37.0.dist-info/RECORD
requests-2.34.2.dist-info/top_level.txt
rich-15.0.0.dist-info/RECORD
rpds_py-2026.9.1.dist-info/RECORD
secretstorage-3.5.0.dist-info/top_level.txt
shiboken6-6.11.1.dist-info/top_level.txt
sortedcontainers-2.4.0.dist-info/top_level.txt
sse_starlette-3.5.0.dist-info/top_level.txt
sseclient_py-1.9.0.dist-info/RECORD
starlette-1.7.0.dist-info/RECORD
tomli-2.5.0.dist-info/top_level.txt
tomli_w-1.2.0.dist-info/RECORD
types_pyside6-6.10.3.0.dist-info/RECORD
types_pyyaml-6.0.12.20260906.dist-info/top_level.txt
typing_extensions-4.16.0.dist-info/RECORD
typing_inspection-0.4.4.dist-info/RECORD
urllib3-2.8.0.dist-info/RECORD
uv-0.11.31.dist-info/RECORD
uvicorn-0.54.0.dist-info/RECORD
wcwidth-0.9.2.dist-info/top_level.txt
```

`out/pyside6-module-map.txt` (PySide6 module → wheel, from the `RECORD` files):

```text
QtCore -> pyside6_essentials-6.11.1.dist-info 
QtGui -> pyside6_essentials-6.11.1.dist-info 
QtWidgets -> pyside6_essentials-6.11.1.dist-info 
QtNetwork -> pyside6_essentials-6.11.1.dist-info 
QtWebSockets -> pyside6_addons-6.11.1.dist-info 
QtTest -> pyside6_essentials-6.11.1.dist-info 
```

### Appendix I — Jira query ledger

Step 4 made **no** Jira call. The orchestrator ran every row in Step 7 (`2026-12-09`; `107` JQL
executions, `0` invalid, `maxResults` `50`); "Result" records the outcome in short form (keys without
the `PYPOST-` prefix; To Do unless stated; "self" = `PYPOST-1620`). `J-15` was split by key
(redacted page token) and is complete at `84`; `J-45` is truncated at the `50`-result cap. Dedupe
decisions are in [60-tech-debt.md](60-tech-debt.md).

Each JQL cell is one complete query. Failing-test rows carry the `AC-13` node-ID query in its own
column; run it first, then the query in the `JQL` column.

| ID | Kind | Purpose | JQL (node ID) | JQL | Expected | Affects | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `J-1` | Failing test | `AC-13`: node ID query first, then the file query, for `tests/test_bundled_examples_packaging.py` | `project = PYPOST AND (text ~ "\"tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples\"")` | `project = PYPOST AND statusCategory != Done AND text ~ "\"test_bundled_examples_packaging.py\""` | `PYPOST-1474` open | § 3.3 | `1474` To Do; node and file queries also return the pre-existing-failure family `1556`, `1554`, `1553`; mapping confirmed |
| `J-2` | Failing test | `AC-13`: node ID query first, then the file query, for `tests/test_makefile_install_seed_contract.py` | `project = PYPOST AND (text ~ "\"tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory\"")` | `project = PYPOST AND statusCategory != Done AND text ~ "\"test_makefile_install_seed_contract.py\""` | `PYPOST-1474` open | § 3.3 | `1474` To Do (same `4`-key family); mapping confirmed |
| `J-3` | Failing test | `AC-13`: node ID query first, then the file query, for `tests/test_lockfile_verification.py` | `project = PYPOST AND (text ~ "\"tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift\"")` | `project = PYPOST AND statusCategory != Done AND text ~ "\"test_lockfile_verification.py\""` | `PYPOST-1567` open | § 3.3 | `1567` To Do (`check-lock-dev` drift); `1397` Done; file query adds `1640` (coordination); mapping confirmed |
| `J-4` | Failing test | `AC-13`: node ID query first, then the file query, for `tests/test_solid_audit_baseline.py` | `project = PYPOST AND (text ~ "\"tests/test_solid_audit_baseline.py::TestSolidAuditBaseline::test_markdown_snapshot_matches_current_metrics\"")` | `project = PYPOST AND statusCategory != Done AND text ~ "\"test_solid_audit_baseline.py\""` | `PYPOST-1554` open | § 3.3 | `1554` To Do (also `1556`, `1553`; Done `1492`, `1361`, `1261`, `1111`); mapping confirmed |
| `J-5` | Failing test | `AC-13`: node ID query first, then the file query, for `tests/test_pypost_1077_verification_artifacts.py` | `project = PYPOST AND (text ~ "\"tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates\"")` | `project = PYPOST AND statusCategory != Done AND text ~ "\"test_pypost_1077_verification_artifacts.py\""` | `PYPOST-1554` open | § 3.3 | `1554` To Do (also `1556`, `1553`; file query adds `1310`, `1308`, dialog-audit validator); mapping confirmed; `1475` not returned |
| `J-6` | Failing test | `AC-13`: node ID query first, then the file query, for `tests/test_pypost_1287_failing_repro.py` | `project = PYPOST AND (text ~ "\"tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery\"")` | `project = PYPOST AND statusCategory != Done AND text ~ "\"test_pypost_1287_failing_repro.py\""` | `PYPOST-1554` open | § 3.3 | `1554` To Do and **`1475` To Do** (dialog audit LOC inventory, `failing-test` label; closer owner); differs: cite both |
| `J-7` | Failing test | `AC-13`: file query for `tests/test_env_dialog.py` (file-level native crash, no node ID) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"test_env_dialog.py\""` | `PYPOST-1636` open | § 3.3 | `1636` To Do (native Qt crashes); mapping confirmed |
| `J-8` | Failing test | `AC-13`: file query for `tests/test_tabs_presenter_response_display.py` (file-level native crash, no node ID) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"test_tabs_presenter_response_display.py\""` | `PYPOST-1636` open | § 3.3 | `1636` To Do; `1687` unrelated; mapping confirmed |
| `J-9` | Failing test | `AC-13`: node ID query first, then the file query, for `tests/test_response_search_flow_integration.py` | `project = PYPOST AND (text ~ "\"tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_enter_key_finds_next_match\"" OR text ~ "\"tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_new_response_clears_search_via_display_response\"" OR text ~ "\"tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_type_and_next_button_updates_match_counter\"" OR text ~ "\"tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_typed_query_with_no_matches\"")` | `project = PYPOST AND statusCategory != Done AND text ~ "\"test_response_search_flow_integration.py\""` | `PYPOST-1636` open | § 3.3 | Node query `0`; file query `1636` To Do (`1687` unrelated); mapping confirmed by file |
| `J-10` | Failing test | `AC-13`: node ID query first, then the file query, for `tests/test_hidden_fields_syntax_validation_repro.py` | `project = PYPOST AND (text ~ "\"tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles\"" OR text ~ "\"tests/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip\"")` | `project = PYPOST AND statusCategory != Done AND text ~ "\"test_hidden_fields_syntax_validation_repro.py\""` | `PYPOST-1566` open | § 3.3 | `1566` To Do (`ToolTipRole` wording); mapping confirmed |
| `J-11` | Failing test | `AC-13`: node ID query first, then the file query, for `tests/test_mcp_process_autorestart_repro.py` | `project = PYPOST AND (text ~ "\"tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart\"")` | `project = PYPOST AND statusCategory != Done AND text ~ "\"test_mcp_process_autorestart_repro.py\""` | `PYPOST-1553` open | § 3.3 | `1553` To Do (autorestart port reservation; also `1556`, `1554`); mapping confirmed |
| `J-12` | Failing test (expected, passed) | Confirm keys of the `3` expected files that passed this run | — | `key in (PYPOST-1552, PYPOST-1639, PYPOST-1338, PYPOST-1318)` | Open (flaky record) | § 3.3 | `1552`, `1639`, `1338`, `1318` To Do (run as a superset with epic `1612`, To Do) |
| `J-13` | Status confirmation | Statuses of `PYPOST-691` follow-ups and later supply-chain keys | — | `key in (PYPOST-777, PYPOST-778, PYPOST-779, PYPOST-780, PYPOST-781, PYPOST-782, PYPOST-783, PYPOST-784, PYPOST-785, PYPOST-786, PYPOST-787, PYPOST-788, PYPOST-805, PYPOST-806, PYPOST-809, PYPOST-810, PYPOST-998)` | Recorded only; never decides a delta state | § 15, `C-047`–`C-057` | All `17` Done; recorded only |
| `J-14` | Open-key confirmation | Coordination and dedupe keys are still open | — | `key in (PYPOST-1474, PYPOST-1385, PYPOST-1567, PYPOST-1640, PYPOST-1635, PYPOST-1644, PYPOST-1667, PYPOST-1621, PYPOST-1270, PYPOST-1271, PYPOST-1272, PYPOST-1273, PYPOST-1274, PYPOST-1275, PYPOST-1276, PYPOST-1277, PYPOST-1307, PYPOST-1699, PYPOST-1698, PYPOST-1704, PYPOST-1554, PYPOST-1636, PYPOST-1566, PYPOST-1553, PYPOST-1552, PYPOST-1639, PYPOST-1338, PYPOST-1318) AND statusCategory != Done` | All `28` returned | § 2, § 17.1 | `27` of `28` To Do; **`1275` Done** (Google Drive resumable upload templates, not binary distribution); `1307` is a dialog-inventory `make` target; § 2, § 10.2, § 17.1 corrected |
| `J-15` | Sibling range | Open sibling-audit follow-ups that might already cover a finding | — | `key >= PYPOST-1621 AND key <= PYPOST-1704 AND statusCategory != Done` | Compare titles with § 16.1 | all | `84` open: every key `1621`–`1704` (two pages, split by key); no sibling owns a § 16.1 finding outright; relevant: `1635`, `1640`, `1667`, `1699`, `1704`, `1630`, `1621` |
| `J-16` | File dedupe | Open issues naming `pyproject.toml` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"pyproject.toml\""` | Compare scope | F-P0-006, F-P2-001, F-P2-010, F-P3-002, F-P3-003 | `1641`, `1635`, `1626`, `1385`, self: `1385` and `1635` coordination; `1641`, `1626` unrelated; no owner for `F-P2-010`, `F-P3-002`, `F-P3-003` |
| `J-17` | File dedupe | Open issues naming `requirements.txt` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"requirements.txt\""` | Compare scope | F-P1-003, F-P2-014, F-P2-016 | `0`; New |
| `J-18` | File dedupe | Open issues naming `requirements-dev.txt` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"requirements-dev.txt\""` | Compare scope | F-P2-003, F-P2-008 | `1567`: coordination (`F-P2-003`, `F-P2-008`) |
| `J-19` | File dedupe | Open issues naming `requirements-otel.txt` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"requirements-otel.txt\""` | Compare scope | F-P1-006 | `0`; New |
| `J-20` | File dedupe | Open issues naming `.github/workflows/test.yml` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\".github/workflows/test.yml\""` | Compare scope | F-P1-008, F-P2-004, F-P2-005, F-P2-006, F-P2-007, F-P3-004 | `1704`, `1699`, `1668`, `1667`, `1635`, `1326`: `1635` partly covers `F-P2-007`; rest coordination or unrelated |
| `J-21` | File dedupe | Open issues naming `dependabot.yml` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"dependabot.yml\""` | Compare scope | F-P2-014 | `0`; New |
| `J-22` | File dedupe | Open issues naming `install-qt-egl-runtime` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"install-qt-egl-runtime\""` | Compare scope | F-P1-008, F-P2-005 | `0` |
| `J-23` | File dedupe | Open issues naming `check_package_data.py` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"check_package_data.py\""` | Compare scope | F-P1-007 | `1385` (dynamic console scripts): partly covers `F-P1-007` |
| `J-24` | File dedupe | Open issues naming `generate_license_inventory.py` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"generate_license_inventory.py\""` | Compare scope | F-P1-005, F-P2-009 | `0` (`809`, `810` Done) |
| `J-25` | File dedupe | Open issues naming `transitive.csv` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"transitive.csv\""` | Compare scope | F-P1-005, F-P3-001 | `0` |
| `J-26` | File dedupe | Open issues naming `dependencies_audit.md` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"dependencies_audit.md\""` | Compare scope | F-P2-011, F-P3-005 | `0`; New |
| `J-27` | File dedupe | Open issues naming `licensing.md` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"licensing.md\""` | Compare scope | F-P2-012 | `1699` (Markdown link gates): coordination, links only |
| `J-28` | File dedupe | Open issues naming `setup.md` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"setup.md\""` | Compare scope | F-P2-012 | `1704`, `1698`: coordination (other `setup.md` lines) |
| `J-29` | File dedupe | Open issues naming `testing.md` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"testing.md\""` | Compare scope | F-P2-012 | `1704`, `1702`, `1698`, `1488`, `1307`: coordination (other `testing.md` passages) |
| `J-30` | File dedupe | Open issues naming the supported-Python declarations | — | `project = PYPOST AND statusCategory != Done AND (text ~ "\"requires-python\"" OR text ~ "\"LOCK_PYTHON_VERSION\"")` | Compare scope | F-P2-015 | `0`; New |
| `J-31` | Gate/tool dedupe | Open issues naming `check-lock` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"check-lock\""` | Compare scope | F-P1-004 | `1640`, `1567`, self: `1567` partly covers `F-P1-004`; `1640` coordination |
| `J-32` | Gate/tool dedupe | Open issues naming `check-package-data` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"check-package-data\""` | Compare scope | F-P1-007, F-P2-013 | `1667`, `1635`, `1385`, self: `1385` and `1635` partly cover `F-P1-007`; no owner for `F-P2-013` |
| `J-33` | Gate/tool dedupe | Open issues naming `pip-audit` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"pip-audit\""` | Compare scope | F-P1-006, F-P2-008, F-P2-010, F-P3-005 | Self only; New |
| `J-34` | Gate/tool dedupe | Open issues naming `security-audit` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"security-audit\""` | Compare scope | F-P1-006, F-P2-007 | `1702`: unrelated |
| `J-35` | Gate/tool dedupe | Open issues naming `check-license-inventory` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"check-license-inventory\""` | Compare scope | F-P1-005, F-P2-007 | `0` |
| `J-36` | Gate/tool dedupe | Open issues naming `pip-licenses` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"pip-licenses\""` | Compare scope | F-P1-005, F-P2-010 | `0` |
| `J-37` | Gate/tool dedupe | Open issues naming `lock-dev` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"lock-dev\""` | Compare scope | F-P1-004 | `1640`, `1567`: `1567` partly covers `F-P1-004`; `1640` coordination |
| `J-38` | Gate/tool dedupe | Open issues naming `uv pip compile` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"uv pip compile\""` | Compare scope | F-P1-004, F-P2-016 | `1640`, `1567`: coordination for `F-P2-016` (no hash work) |
| `J-39` | Gate/tool dedupe | Open issues naming `SBOM` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"SBOM\""` | Compare scope | F-P1-005 (CG-5) | `0` |
| `J-40` | Gate/tool dedupe | Open issues naming `hash` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"hash\""` | Compare scope | F-P2-016 | `0` |
| `J-41` | Gate/tool dedupe | Open issues naming `Dependabot` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"Dependabot\""` | Compare scope | F-P2-014 | `0` |
| `J-42` | Gate/tool dedupe | Open issues naming `license inventory` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"license inventory\""` | Compare scope | F-P1-005, F-P2-009, F-P3-001 | `0` |
| `J-43` | Package dedupe | Open issues naming package `certifi` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"certifi\""` | Compare scope | F-P0-001 | `0` |
| `J-44` | Package dedupe | Open issues naming package `cryptography` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"cryptography\""` | Compare scope | F-P0-002 | `0` |
| `J-45` | Package dedupe | Open issues naming package `mcp` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"mcp\""` | Compare scope | F-P0-003 | **`50`, truncated at the cap**: open MCP-subsystem issues in `1626`–`1704` (Epics `1648`, `1652`, `1655`, `1663`, `1670`); none owns the `mcp` version; `1630` coordination |
| `J-46` | Package dedupe | Open issues naming package `pyjwt` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"pyjwt\""` | Compare scope | F-P0-004, F-P1-001 | `0` |
| `J-47` | Package dedupe | Open issues naming package `urllib3` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"urllib3\""` | Compare scope | F-P0-005 | `1658` (mask WebSocket handshake URLs): unrelated |
| `J-48` | Package dedupe | Open issues naming package `starlette` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"starlette\""` | Compare scope | F-P2-002 | `1682`: unrelated |
| `J-49` | Package dedupe | Open issues naming package `uvicorn` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"uvicorn\""` | Compare scope | F-P2-002 | `1682`, `1578`, `1121`: unrelated |
| `J-50` | Package dedupe | Open issues naming package `httpx` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"httpx\""` | Compare scope | F-P2-002 | `1671`, `1580`, `1512`: unrelated |
| `J-51` | Package dedupe | Open issues naming package `anyio` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"anyio\""` | Compare scope | F-P2-002 | `0` |
| `J-52` | Package dedupe | Open issues naming package `shiboken6` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"shiboken6\""` | Compare scope | F-P2-002 | `1590`: unrelated |
| `J-53` | Package dedupe | Open issues naming package `platformdirs` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"platformdirs\""` | Compare scope | F-P2-003 | `0` |
| `J-54` | Package dedupe | Open issues naming package `opentelemetry` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"opentelemetry\""` | Compare scope | F-P1-006, F-P2-009 | `1695`, `1667`, self: coordination (`F-P1-006`, `F-P2-009`) |
| `J-55` | Package dedupe | Open issues naming package `setuptools` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"setuptools\""` | Compare scope | F-P0-006, F-P3-003 | `1474`: partly covers `F-P0-006`; unrelated to `F-P3-003` |
| `J-56` | Package dedupe | Open issues naming package `lazy-importer` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"lazy-importer\""` | Compare scope | F-P1-004 | `0` |
| `J-57` | Package dedupe | Open issues naming package `PySide6` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PySide6\""` | Compare scope | F-P2-002 (shiboken6), § 10.2 legal questions | `1651`, `1641`, `1621`, `1305`, `1274`, `1273`, `1271`, self: coordination (`1621`, binary builds); no `shiboken6` or legal owner |
| `J-58` | Resource dedupe | Open issues naming `pypost/ui/styles` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"pypost/ui/styles\""` | Compare scope | F-P0-006, F-P2-001 | `0` |
| `J-59` | Resource dedupe | Open issues naming `pypost/ui/theme` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"pypost/ui/theme\""` | Compare scope | F-P0-006 | `0` |
| `J-60` | Resource dedupe | Open issues naming `qss` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"qss\""` | Compare scope | F-P2-001 | `0` |
| `J-61` | Resource dedupe | Open issues naming `resources/icons` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"resources/icons\""` | Compare scope | F-P2-001 | `0` |
| `J-62` | Resource dedupe | Open issues naming `package-data` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"package-data\""` | Compare scope | F-P0-006, F-P2-001 | `1667`, `1635`, `1385`, self (tokenizer match): no owner for styles or icons package data |
| `J-63` | Resource dedupe | Open issues naming `build/lib` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"build/lib\""` | Compare scope | F-P2-013 | `0` |
| `J-64` | CI-input dedupe | Open issues naming `JIRA_CREDENTIALS` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"JIRA_CREDENTIALS\""` | Compare scope | F-P1-008 | `0` |
| `J-65` | CI-input dedupe | Open issues naming `jira-mcp-live-smoke` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"jira-mcp-live-smoke\""` | Compare scope | F-P1-008 | `0` |
| `J-66` | CI-input dedupe | Open issues naming `ubuntu-latest` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"ubuntu-latest\""` | Compare scope | F-P2-005 | `0` |
| `J-67` | CI-input dedupe | Open issues naming `apt-get` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"apt-get\""` | Compare scope | F-P2-005 | `0` |
| `J-68` | CI-input dedupe | Open issues naming `permissions` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"permissions\""` | Compare scope | F-P2-006 | `1688`, `1683`, `1680`, `1633`, `1630`, `1344`: unrelated (no Actions token permissions) |
| `J-69` | CI-input dedupe | Open issues naming `upgrade pip` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"upgrade pip\""` | Compare scope | F-P2-004 | `0` |
| `J-70` | CI-input dedupe | Open issues naming `cache-dependency-path` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"cache-dependency-path\""` | Compare scope | F-P3-004 | `0` |
| `J-71` | CI-input dedupe | Open issues naming `setup-uv` | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"setup-uv\""` | Compare scope | F-P1-004, F-P2-005 | `0` |
| `J-72` | Advisory dedupe | Open issues for `PYSEC-2026-4320` (`certifi`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4320\""` | None expected | F-P0-001 | `0` |
| `J-73` | Advisory dedupe | Open issues for `PYSEC-2026-3552` (`cryptography`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-3552\""` | None expected | F-P0-002 | `0` |
| `J-74` | Advisory dedupe | Open issues for `PYSEC-2026-3553` (`cryptography`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-3553\""` | None expected | F-P0-002 | `0` |
| `J-75` | Advisory dedupe | Open issues for `PYSEC-2026-3554` (`cryptography`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-3554\""` | None expected | F-P0-002 | `0` |
| `J-76` | Advisory dedupe | Open issues for `CVE-2026-59951` (`mcp`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"CVE-2026-59951\""` | None expected | F-P0-003 | `0` |
| `J-77` | Advisory dedupe | Open issues for `CVE-2026-115563` (`mcp`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"CVE-2026-115563\""` | None expected | F-P0-003 | `0` |
| `J-78` | Advisory dedupe | Open issues for `CVE-2026-116684` (`mcp`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"CVE-2026-116684\""` | None expected | F-P0-003 | `0` |
| `J-79` | Advisory dedupe | Open issues for `CVE-2026-116685` (`mcp`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"CVE-2026-116685\""` | None expected | F-P0-003 | `0` |
| `J-80` | Advisory dedupe | Open issues for `CVE-2026-116686` (`mcp`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"CVE-2026-116686\""` | None expected | F-P0-003 | `0` |
| `J-81` | Advisory dedupe | Open issues for `GHSA-pxh4-856f-4h89` (`pyjwt`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"GHSA-pxh4-856f-4h89\""` | None expected | F-P0-004 | `0` |
| `J-82` | Advisory dedupe | Open issues for `PYSEC-2026-4140` (`pyjwt`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4140\""` | None expected | F-P0-004 | `0` |
| `J-83` | Advisory dedupe | Open issues for `PYSEC-2026-4141` (`pyjwt`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4141\""` | None expected | F-P0-004 | `0` |
| `J-84` | Advisory dedupe | Open issues for `PYSEC-2026-4142` (`pyjwt`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4142\""` | None expected | F-P0-004 | `0` |
| `J-85` | Advisory dedupe | Open issues for `PYSEC-2026-4143` (`pyjwt`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4143\""` | None expected | F-P0-004 | `0` |
| `J-86` | Advisory dedupe | Open issues for `PYSEC-2026-4144` (`pyjwt`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4144\""` | None expected | F-P0-004 | `0` |
| `J-87` | Advisory dedupe | Open issues for `PYSEC-2026-4145` (`pyjwt`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4145\""` | None expected | F-P0-004 | `0` |
| `J-88` | Advisory dedupe | Open issues for `PYSEC-2026-4147` (`pyjwt`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4147\""` | None expected | F-P0-004 | `0` |
| `J-89` | Advisory dedupe | Open issues for `PYSEC-2026-4148` (`pyjwt`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4148\""` | None expected | F-P0-004 | `0` |
| `J-90` | Advisory dedupe | Open issues for `PYSEC-2026-4149` (`pyjwt`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4149\""` | None expected | F-P0-004 | `0` |
| `J-91` | Advisory dedupe | Open issues for `PYSEC-2026-4150` (`pyjwt`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4150\""` | None expected | F-P0-004 | `0` |
| `J-92` | Advisory dedupe | Open issues for `PYSEC-2026-4151` (`pyjwt`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4151\""` | None expected | F-P0-004 | `0` |
| `J-93` | Advisory dedupe | Open issues for `PYSEC-2026-4152` (`pyjwt`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4152\""` | None expected | F-P0-004 | `0` |
| `J-94` | Advisory dedupe | Open issues for `PYSEC-2026-4183` (`pyjwt`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4183\""` | None expected | F-P0-004 | `0` |
| `J-95` | Advisory dedupe | Open issues for `PYSEC-2026-4146` (`pyjwt`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4146\""` | None expected | F-P1-001 | `0` |
| `J-96` | Advisory dedupe | Open issues for `PYSEC-2026-4175` (`urllib3`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4175\""` | None expected | F-P0-005 | `0` |
| `J-97` | Advisory dedupe | Open issues for `PYSEC-2026-4176` (`urllib3`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4176\""` | None expected | F-P0-005 | `0` |
| `J-98` | Advisory dedupe | Open issues for `PYSEC-2026-4177` (`urllib3`) | — | `project = PYPOST AND statusCategory != Done AND text ~ "\"PYSEC-2026-4177\""` | None expected | F-P0-005 | `0` |
