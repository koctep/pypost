# PYPOST-1620: Observability Implementation

**Task type:** audit only. This task is the dependency and supply-chain audit. No file under
`pypost/`, `tests/`, `scripts/`, `doc/`, build files, lock files, `LICENSES/`, or `.github/` was
edited (`AC-15`, [10-requirements.md](10-requirements.md)). The structure follows the accepted
audit-only precedent [PYPOST-1619/50-observability.md](../PYPOST-1619/50-observability.md).

## Logging Implementation

### Added Logs

None (`N/A`). `AC-15` forbids changes to tracked files in Steps 1–7, and Step 8 edits only
`doc/dev/`. No runtime logging was added or changed. This task adds no operation and changes no
execution path, so there is nothing new to instrument. The deliverables are
[30-audit-report.md](30-audit-report.md) and [31-audit-evidence.md](31-audit-evidence.md).

For a supply-chain audit, the observability question is how maintainers find out that what is
declared, locked, scanned, licensed, built, and shipped has drifted. This file records four things
for Step 7 (`60-tech-debt.md`):

- the signals that detect dependency and supply-chain drift today (`make` gates, CI jobs, tests,
  Dependabot) and what each one reports;
- the blind spots, mapped to the capability gaps `CG-1`–`CG-8` of report § 17.2;
- a signal index: for each of the `34` active findings, the signal that exists today or `None`;
- notes on things Step 7 must handle: tests that pin the current defect, and CI job summaries that
  report success whatever the outcome.

### Log Structure

`N/A`: no new runtime logging. The supply-chain gates have their own "log", which is the only
thing a maintainer sees when one of them fails:

| Gate | Output on failure | What it does not say |
| --- | --- | --- |
| `make check-lock`, `check-lock-dev`, `check-lock-otel` | `check-lock: requirements.txt is stale relative to requirements.in (run 'make lock' and commit)` (`Makefile:80`–`85`, `:113`, `:145`) | Which pins changed (`diff -q`); whether the cause is the repository or the index. The fresh pins appear only in the `uv` resolution output (`DV-1`) |
| `make security-audit` / CI `security-audit` | `pip-audit` table: package, version, ID, fix versions; `Found 31 known vulnerabilities in 5 packages` | Description or affected functions (`CG-7`); scanner version (`CG-8`); the installed, `dev`, `otel`, and build sets (`CG-2`) |
| `make check-license-inventory` / CI license job | `Committed license inventory is out of date. Run make generate-license-inventory.` (`scripts/generate_license_inventory.py:150`), or `ValueError: requirements.txt lists 52 packages but inventory matched 49; missing: …` (`:106`) | Which rows differ; that the generator read the installed environment, not the lock |
| `make check-package-data` | `wheel missing required members: …` (`scripts/check_package_data.py:76`); on success one `verified: <member>` line per member (`:95`) | Anything outside the `33` modeled members: `__init__`-less directories, `.qss`, `.svg`, `METADATA` |

`make` exits `2` for every failing recipe, so the three lock-gate meanings (pass, stale `exit 1`,
compile failure `exit 2`) are distinguishable only from the message (report § 3.2, `F-P1-004`).

## Metrics Implementation

### Performance Metrics

`N/A`: no new production performance metrics (`AC-15`).

### Business Metrics

`N/A`: no new production business metrics (`AC-15`).

### System Health Metrics

`N/A`: no new production system health metrics (`AC-15`).

## Monitoring Integration

Production telemetry, dashboards, alerting rules, and log aggregation are **`N/A`** for this
audit-only task.

- [ ] Prometheus metrics (`N/A`: audit-only scope, `AC-15`)
- [ ] Grafana dashboards (`N/A`: audit-only scope, `AC-15`)
- [ ] Alerting rules (`N/A`: audit-only scope, `AC-15`)
- [ ] Log aggregation (`N/A`: audit-only scope, `AC-15`)

### Verified Supply-Chain Drift Signals Today

**Sources.** Findings, counts, and gate results come from [30-audit-report.md](30-audit-report.md).
Every file, target, job, script, and test name below was confirmed with a read-only `grep`,
`sed -n`, or `ls` at `87155c13` during Step 6. Paths are relative to the repository root;
`test.yml` is `.github/workflows/test.yml`.

1. **Advisory scan.** `make security-audit` (`Makefile:253`, after `install`) and the CI job
   `security-audit` (`test.yml:344`, raw `pip-audit -r requirements.txt` at `:369`) scan the `52`
   production-lock pins. It fires today: run 21 exit `2`, `27` IDs in `5` packages
   (`F-P0-001`–`F-P0-005`, `F-P1-001`). Limits:
   - the workflow triggers are `push`, `pull_request`, and `workflow_dispatch` (`test.yml:3`–`8`);
     there is no `schedule`, so an advisory published against an unchanged lock surfaces only at
     the next push;
   - it scans the lock, which no install path reads (`F-P1-003`), not the installed set;
   - the job summary (`test.yml:371`–`377`) is fixed text ("Scanned `requirements.txt` with
     pinned `pip-audit`"), with no counts, and calls a range-installed scanner "pinned"
     (`F-P2-010`).
2. **Lock gates.** `make check-lock`, `check-lock-dev`, `check-lock-otel` (`Makefile:59`, `:92`,
   `:124`; `check-lock-all` at `:153` adds the license gate) and the CI jobs `check-lock`,
   `check-lock-dev`, `check-lock-otel` (`test.yml:414`, `:436`, `:458`, `uv` pinned `0.11.31`).
   They compare the lock with a fresh resolution, so they measure index drift, not repository
   drift. Production and dev fire today (runs 17–18), `otel` passes. The signal is real but
   noisy and non-actionable: `make lock` cannot clear it (`F-P1-004`).
3. **Network lock check inside the fast suite.**
   `tests/test_lockfile_verification.py:36` (`test_repro_check_lock_dev_detects_no_drift`) runs
   `make check-lock-dev`, so `make test` and `make check` go red on upstream releases (fires
   today, `PYPOST-1567`; `uv` in the fast suite is `PYPOST-1640`).
4. **Lock-gate contract tests.** `tests/test_makefile_check_lock_retry.py:168`–`247` keep the
   retry and the distinct "compile failed" versus "stale" messages;
   `tests/test_ci_check_lock_job.py:23`–`88` keep the three CI lock jobs and their pinned
   `setup-uv` version. They guard the gates, not the dependencies.
5. **Declaration parity.** `tests/test_pyproject.py:61`, `:67`, `:76` fail when `pyproject.toml`
   and `requirements*.in` disagree (offline, in `make test`). This catches declaration drift; it
   says nothing about the locks or installs.
6. **License inventory.** `make check-license-inventory` (`Makefile:265`, after `install`) and the
   CI job `check-license-inventory` (`test.yml:379`, raw script at `:404`). It fires today on
   Python `3.13` for an environment reason (`3` markerless `keyring` dependencies not installed),
   not for the stale `uvicorn` row (`F-P1-005`). Its CI job summary prints "Verified
   `LICENSES/transitive.csv` matches `requirements.txt`" under `if: always()`
   (`test.yml:406`–`412`).
7. **Package data.** `make check-package-data` (`Makefile:175`) runs only as a prerequisite of
   `test-slow` (`:183`) and in the slow test `tests/test_package_data_wheel.py:112`. No CI job runs
   it (`grep check-package-data test.yml`: no match). It fires today for `PYPOST-1474` (run 20).
   The fast tests `tests/test_bundled_examples_packaging.py:62` and
   `tests/test_makefile_install_seed_contract.py:168` also fire for `PYPOST-1474`. None of the
   three can see `pypost/ui/styles`, `pypost/ui/theme`, or non-Python resources (`F-P0-006`,
   `F-P2-001`).
8. **Dependabot.** `.github/dependabot.yml` declares `pip` and `github-actions`, weekly, `5` open
   PRs. In the repository it has produced `0` commits (report § 6.5). A one-sided bump fails
   `tests/test_pyproject.py` (item 5), so the signal blocks itself (`F-P2-014`). Dependabot alerts
   and PR history are GitHub-side and out of scope.
9. **CI-input contract tests.** `tests/test_ci_make_install_smoke_qt_runtime.py` keeps the apt
   package list of the composite action in parity across jobs (names only, not versions). No test
   checks that `uses:` references are SHA-pinned; the `24` of `24` pins hold by convention and
   Dependabot.

### Blind Spots

No `make` target, test, or CI job detects these (capability gaps from report § 17.2 in brackets):

- **Installed versus locked** [`CG-6`]: the `16` runtime and `13` dev versions that differ from
  the locks (`E-2.1`) are visible only in an `install` log. `F-P1-003` and the `R-P2-001` and
  `R-P2-002` regressions (`021ae9a9`) passed every gate.
- **Advisories outside the production lock** [`CG-2`]: the shipped `otel` overlay, the `dev`
  set, the build backend, and the installed environment. Advisory detail for plausible use
  [`CG-7`].
- **Currency** [`CG-1`]: latest release and end-of-support. The only currency signal is the
  index drift reported, unasked, by the lock gates.
- **Undeclared or unused dependencies** [`CG-3`]: `starlette`, `uvicorn`, `httpx`, `anyio`,
  `shiboken6` (`F-P2-002`).
- **Wheel content and metadata** [`CG-4`]: members outside the `33`-member model, `METADATA`,
  wheel-to-wheel comparison, a stale `build/` tree (`F-P2-013`). The `eddb7198` regression
  (`R-P3-001`, `F-P0-006`) passed every gate.
- **SBOM** [`CG-5`] and **tool versions** [`CG-8`]: neither the local `uv` on `PATH` nor the
  `pip-audit` and `pip-licenses` versions are printed anywhere.
- **Cross-lock consistency and hashes**: `5` shared names disagree (`F-P2-003`); `0` of `105`
  pins carry hashes (`F-P2-016`).
- **CI hardening**: job-level secret scope (`F-P1-008`), unpinned `pip` upgrades (`F-P2-004`),
  apt versions and floating runner images (`F-P2-005`), default token permissions
  (`F-P2-006`), raw commands instead of `make` targets (`F-P2-007`), per-job cache keys
  (`F-P3-004`).
- **Supply-chain documents**: no test compares `dependencies_audit.md`, `licensing.md`,
  `setup.md`, or `testing.md` with the repository (`43` of `156` claims Inaccurate, § 14).
  `tests/test_websocket_docs.py:215` only checks that `licensing.md` contains a per-platform
  `wss://` smoke step.
- **Time**: no scheduled workflow. Every signal above runs on `push`, `pull_request`, or
  `workflow_dispatch` only (`test.yml:3`–`8`).

### Conventions for the Suggested Signals

These conventions keep Step 7 tickets short. All names are indicative; Step 7 fixes them.

- **Make-only.** Each check is a `make` target, as [AGENTS.md](../../AGENTS.md) requires, and CI
  calls the target, not the raw tool (the `F-P2-007` remediation).
- **Offline by default, network on a schedule.** Repository checks ("lock satisfies `.in`",
  "install matches lock", "wheel contains the model") run offline in `make check`; currency and
  advisory checks run on a scheduled CI job, so upstream events are reported without turning
  every push red (`F-P1-004` remediation direction).
- **Output that names the drift.** A failing gate prints the changed pins, rows, or members, and
  the tool versions it used, not only "stale" or "out of date".
- **Truthful job summaries.** A summary step that runs under `if: always()` reports the job
  outcome, not fixed success text.

## Validation Results

- [x] Confirmed the audit-only posture (`AC-15`). The only Step 6 edits are
  `ai-tasks/PYPOST-1620/50-observability.md` and the STEP 6 entry in
  [00-roadmap.md](00-roadmap.md). `ai-tasks/sprint-2129/` was not touched
- [x] Indexed all `34` active findings (`6` P0, `7` P1, `16` P2, `5` P3; `F-P1-002` withdrawn)
  with the owner recorded in report § 16.1 and § 18
- [x] Confirmed every file, `make` target, CI job, script, and test name cited here with a
  read-only `grep`, `sed -n`, or `ls`
- [x] Checked the coordination keys against report § 2 and § 17.1 (`PYPOST-1474`, `1567`, `1640`,
  `1385`, `1635`, `1667`, `1699`; `810` is Done) and referenced them rather than proposing their
  signals
- [x] Ran the quality gates last, wrapped with `td-log run test --task PYPOST-1620`, after a
  passing stamp guard:
  - `make lint`: exit `0`
  - `make verify-ai-tasks`: exit `0`
- [ ] Logs are correctly formatted (`N/A`: no new logs)
- [ ] Metrics are collected correctly (`N/A`: no new metrics)
- [ ] Logging works in error scenarios (`N/A`: no new logging)
- [ ] Large data structures are not logged (`N/A`: no new logging)
- [ ] Production logging or metrics instrumentation added (`N/A`: audit-only scope, `AC-15`)

## Signal Index: Findings to Signals

One row per active finding. "Signal today" is `Yes` (an existing gate or test fails on the
defect), `Partial` (a signal exists but fires for another reason, outside CI, or on part of the
defect), or `None`. The finding cards in § 16.2 hold the authoritative evidence. Step 6 adds no
finding and changes no severity.

| Finding | Sev | Owner | Signal today | Existing signal (verified) | Gap to close |
| --- | --- | --- | --- | --- | --- |
| `F-P0-001` | P0 | `TD-1` | Yes | `security-audit` (`Makefile:253`; CI `test.yml:344`): `PYSEC-2026-4320` | No schedule; installed set not scanned |
| `F-P0-002` | P0 | `TD-1` | Yes | `security-audit`: `3` `cryptography` IDs | No schedule |
| `F-P0-003` | P0 | `TD-1` | Yes | `security-audit`: `5` `mcp` IDs | No schedule; installed `1.30.0` not scanned |
| `F-P0-004` | P0 | `TD-1` | Yes | `security-audit`: `14` fixed `pyjwt` IDs | No schedule |
| `F-P0-005` | P0 | `TD-1` | Yes | `security-audit`: `3` `urllib3` IDs | No schedule |
| `F-P0-006` | P0 | `TD-2` | None | `check-package-data` and the two `PYPOST-1474` tests fire, but for `models`, `views`, `workers` only | Wheel entry-point import smoke; member model from the source tree (`CG-4`) |
| `F-P1-001` | P1 | `TD-1` | Yes | `security-audit` lists `PYSEC-2026-4146` with no fix | No recorded acceptance; it will fail every run until an exception exists (`F-P3-005`) |
| `F-P1-003` | P1 | `TD-3` | None | — (`install` log only) | Install-versus-lock check (`CG-6`) |
| `F-P1-004` | P1 | `TD-4` | Yes | Lock gates and `tests/test_lockfile_verification.py:36` fire on index drift | Signal measures the wrong thing; message names no pin; exit codes collapse |
| `F-P1-005` | P1 | `TD-5` | Partial | `check-license-inventory` fails on `3.13` for missing markerless packages | Lock-based generator; row-level diff in the output |
| `F-P1-006` | P1 | `TD-6` | None | — | `otel` advisory scan (`CG-2`) |
| `F-P1-007` | P1 | `TD-8` | Partial | `check-package-data` local only (`test-slow`, slow test `:112`) | CI job (`PYPOST-1635` AC); full member model; entry points (`PYPOST-1385`) |
| `F-P1-008` | P1 | `TD-7` | None | — | Workflow lint for secret scope and unpinned inputs in secret-bearing jobs |
| `F-P2-001` | P2 | `TD-2` | None | — | Resource members (`.qss`, `.svg`) in the wheel model |
| `F-P2-002` | P2 | `TD-10` | None | `tests/test_pyproject.py` checks declared lists only | Undeclared-import gate (`CG-3`) |
| `F-P2-003` | P2 | `TD-3` | None | — | Cross-lock consistency check |
| `F-P2-004` | P2 | `TD-7` | None | — | Workflow lint for unpinned `pip` |
| `F-P2-005` | P2 | `TD-7` | None | `tests/test_ci_make_install_smoke_qt_runtime.py` keeps apt names in parity, not versions | Pinned versions or image digests, checked by the workflow lint |
| `F-P2-006` | P2 | `TD-7` | None | — | Workflow lint: `permissions` per job or workflow |
| `F-P2-007` | P2 | `TD-9` | None | — | CI calls `make` targets (`PYPOST-1635` coordination) |
| `F-P2-008` | P2 | `TD-6` | None | — | `dev` advisory scan (`CG-2`) |
| `F-P2-009` | P2 | `TD-5` | None | — | `otel` rows in the inventory |
| `F-P2-010` | P2 | `TD-6` | None | — | Pinned gate tools; tool versions printed (`CG-8`) |
| `F-P2-011` | P2 | Step 8 | None | — | None mechanical; Step 8 rewrite with dated figures |
| `F-P2-012` | P2 | `TD-11` | None | `tests/test_websocket_docs.py:215` checks one `licensing.md` step only | None mechanical; re-read after `TD-3`–`TD-6` land |
| `F-P2-013` | P2 | `TD-8` | None | — | Clean-build wheel check (`CG-4`) |
| `F-P2-014` | P2 | `TD-4` | Partial | Dependabot config; `tests/test_pyproject.py` fails a one-sided bump | Grouped or scheduled re-lock; a visible "no update merged" signal |
| `F-P2-015` | P2 | `TD-3` | Partial | CI `test` matrix runs `3.13` (`test.yml:101`); lock and license jobs run `3.11` only | Per-Python lock or markers; `tests/test_pyproject.py:58` pins `>=3.11` (see Notes) |
| `F-P2-016` | P2 | `TD-3` | None | — | Hash presence check |
| `F-P3-001` | P3 | `TD-5` | Partial | License gate may catch version rows; nothing checks SPDX form | SPDX normalization check |
| `F-P3-002` | P3 | `TD-12` | None | `tests/test_pyproject.py:59` pins the legacy `{"text": "MIT"}` (see Notes) | Metadata check after the PEP 639 change |
| `F-P3-003` | P3 | `TD-12` | None | — | Bounded backend, checked with the metadata |
| `F-P3-004` | P3 | `TD-9` | None | — | One shared cache-key list, asserted by a CI contract test |
| `F-P3-005` | P3 | `TD-6` | None | — (`0` `--ignore-vuln` in `Makefile` or `test.yml`) | One suppression file read by both `make` and CI |

**Counts.** `34` rows: `7` Yes (`F-P0-001`–`F-P0-005`, `F-P1-001`, `F-P1-004`), `5` Partial
(`F-P1-005`, `F-P1-007`, `F-P2-014`, `F-P2-015`, `F-P3-001`), `22` None. Every P0 except
`F-P0-006` already has a firing signal; the wheel defect, the install-path defect, and all CI
hardening findings have none.

By owner: `TD-1` `6`, `TD-2` `2`, `TD-3` `4`, `TD-4` `2`, `TD-5` `3`, `TD-6` `4`, `TD-7` `4`,
`TD-8` `2`, `TD-9` `2`, `TD-10` `1`, `TD-11` `1`, `TD-12` `2`, Step 8 `1` (`34` in total).

## Coordination with Open Keys

Signals in these scopes are referenced above, not proposed again (scopes from report § 2 and
§ 17.1; open status is confirmed by the orchestrator through the § 17.3 ledger):

| Key | Owned signal | Referenced by |
| --- | --- | --- |
| `PYPOST-1474` | Package list versus `__init__.py` packages (the two fast tests and `check-package-data` fire today) | `F-P0-006` (Partly covered), `F-P1-007` |
| `PYPOST-1567` | Dev lock drift and its failing fast test | `F-P1-004` (Partly covered) |
| `PYPOST-1640` | `uv` in the fast suite | `F-P1-004` |
| `PYPOST-1385` | Entry-point parsing in `check_package_data.py` | `F-P1-007` (Partly covered) |
| `PYPOST-1635` | Local versus CI parity for lint and tests | `F-P2-007` (Partly covered), `F-P1-008` dedupe, `F-P1-007` (CI job) |
| `PYPOST-1667` | OTel wire-or-retire decision | `F-P1-006` (coordination; the scan is needed while the extra ships) |
| `PYPOST-1699` | Markdown gates, broken `licensing.md:5` link | `F-P2-012` (coordination) |

`PYPOST-810` (legal questions, § 10.2; `F-P2-009`, `F-P3-002`) is Done (ledger `J-13`); those
questions have no open owner, and Step 7 routes them.

## `PYPOST-691` Delta (Observability View)

States as § 15.1 scores them (`6` Resolved, `3` Partially resolved, `3` Regressed, `0` Not
addressed). Rows with a drift-detection aspect:

| Item | Delta state | Signal today (verified) | Observability residual |
| --- | --- | --- | --- |
| `R-P1-002` CVE scan (`PYPOST-778`) | Partially resolved | `security-audit` in `make` and CI; fires today | No schedule; lock-only scope (`TD-6`) |
| `R-P2-001` adopt a lock (`PYPOST-779`) | Regressed | None. `021ae9a9` moved every install to ranges and every gate stayed green | Install-versus-lock check (`TD-3`, `CG-6`) |
| `R-P2-002` pinned dev deps (`PYPOST-780`) | Regressed | None, same cause | Same check for the `dev` set (`TD-3`) |
| `R-P2-003` Dependabot (`PYPOST-781`) | Partially resolved | Config exists; `0` commits, and nothing reports that | Grouped or scheduled re-lock (`TD-4`) |
| `R-P2-006` SHA-pin actions (`PYPOST-784`) | Resolved | Holds by convention and Dependabot; no test checks it | Workflow lint (`TD-7`) |
| `R-P3-001` `pyproject.toml` (`PYPOST-785`) | Regressed | None. `eddb7198` dropped `styles` and `theme` and `check-package-data` stayed green on them | Wheel import smoke and resource model (`TD-2`, `TD-8`) |
| `R-P3-002` PySide6 LGPL doc (`PYPOST-786`) | Partially resolved | None for content | Re-read with `TD-11` |

All three Regressed rows regressed with no signal firing: none of the existing gates measures
what was regressed.

## Explicit Exclusions

- **No production change.** No logging, metrics, dashboards, alert rules, tests, scripts, docs,
  build files, locks, inventory, or workflows were added or changed (`AC-15`).
- **No new findings and no severity change.** The `34` findings and their severities are those of
  § 16. Suggested signals and the Notes below are inputs for Step 7, not findings.
- **Names are indicative.** Check, target, and job names are suggestions.
- **GitHub-side settings** (Dependabot alerts, branch protection, environment reviewers) are out
  of scope, as in the audit.
- **No network.** Step 6 ran no network query and no `make` target other than `lint` and
  `verify-ai-tasks`.

## Audit Reproducibility

Repository commands ran only through `make`, wrapped with `td-log`, as
[AGENTS.md](../../AGENTS.md) requires. No raw `pytest`, `flake8`, `mypy`, `pip`, or `uv` was
used.

| Command | Purpose | Step 6 exit |
| --- | --- | ---: |
| `td-log run test --task PYPOST-1620 -- make lint` | `flake8`, test-lint baseline, Markdown lint, relative-link check | `0` |
| `td-log run test --task PYPOST-1620 -- make verify-ai-tasks` | AI-task artifact integrity | `0` |

The signal inventory used only read-only `grep`, `sed -n`, and `ls` over tracked files (for
example `grep -n 'schedule\|cron' .github/`, `grep -n 'GITHUB_STEP_SUMMARY' test.yml`,
`grep -n 'diff -q' Makefile`, `grep -n 'requires-python\|"MIT"' tests/test_pyproject.py`).

## Completion Criteria

| Criterion | Status | Evidence |
| --- | --- | --- |
| Necessary logging added for key operations | `N/A` | No runtime code changed (`AC-15`); existing signals in "Verified Supply-Chain Drift Signals Today" |
| Metrics added for critical indicators (if applicable) | `N/A` | No runtime code changed; suggested checks in the signal index, for Step 7 |
| File `50-observability.md` created and filled | Met | This file; every template section is filled or marked `N/A` with a reason |
| Signals verified against the repository, with `file:line` | Met | Each cited name confirmed at `87155c13` |
| Signal index matches the report (`34`: `6` P0 / `7` P1 / `16` P2 / `5` P3) | Met | "Signal Index", against § 16.1 and § 18 |
| Open keys referenced, not re-proposed | Met | "Coordination with Open Keys" (`7` keys) |
| `PYPOST-691` delta matches § 15.1 | Met | "`PYPOST-691` Delta (Observability View)" |
| Quality gates run through `make` with `td-log` | Met | `make lint` `0`, `make verify-ai-tasks` `0` |
| `AC-15` holds | Met | Only `ai-tasks/PYPOST-1620/` changed |
| STEP 6 marked `[x]` by the acceptance gate owner | Pending | STEP 6 stays `[/]` until the review gate accepts it |

## Notes

- **For Step 7 (`TD-3`, `TD-12`): tests pin the current defects.**
  `tests/test_pyproject.py:58` asserts `requires-python == ">=3.11"` (`F-P2-015`) and `:59`
  asserts `license == {"text": "MIT"}` (`F-P3-002`). The remediation must update the test in the
  same change; the tickets should name it in their affected files.
- **For Step 7 (`TD-9`, or `TD-4`/`TD-5`/`TD-6`): job summaries report success unconditionally.**
  The summary steps of `security-audit`, `check-license-inventory`, `check-lock`,
  `check-lock-dev`, and `check-lock-otel` run under `if: always()` and print fixed text
  (`test.yml:371`–`377`, `:406`–`412`, `:429`–`434`, `:451`–`456`, `:473`–`478`); four of them
  say "Verified … matches" even when the gate failed. This is not a report finding; Step 7 should
  decide whether it joins `TD-9` (CI gate parity) or gets its own Debt item.
- **For Step 7 (`TD-4`, `TD-6`): no scheduled workflow.** Moving currency and advisory checks
  off `push` (the `F-P1-004` remediation direction) needs a `schedule` trigger that does not exist
  today (`test.yml:3`–`8`); without one, removing network from `make test` would leave advisories
  detected only on push.
- **For Step 7 (`F-P1-001`).** `PYSEC-2026-4146` has no fix, so `security-audit` stays red after
  `TD-1` unless an exception is recorded; the `F-P3-005` single suppression file is the
  prerequisite. Order `TD-6` before or with `TD-1`.
- **For Step 7 (`F-P1-004`).** Fixing the lock gates also changes `make test`: the fast test at
  `tests/test_lockfile_verification.py:36` is the network dependency (`PYPOST-1567`,
  `PYPOST-1640`).
- The cross-cutting gap is the same as in the sibling audits: one summary line per gate, with no
  statement of what was not checked. The output conventions above close it for every new check.
