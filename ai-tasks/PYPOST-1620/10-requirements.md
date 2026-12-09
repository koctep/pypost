# PYPOST-1620: Audit — dependencies and supply chain

## Goals

The last dependencies and supply chain audit (`PYPOST-691`, 2026-06-12) found a project with
`15` direct production dependencies in a single `requirements.txt`, `14` of them unpinned, no
`pyproject.toml`, no lock file, no vulnerability scan in CI, no Dependabot, and GitHub Actions on
floating major tags. It recorded its findings (`P-001`–`P-005`, `D-001`–`D-003`, `M-001`–`M-003`,
`V-001`–`V-003`, `L-001`–`L-003`, `A-001`–`A-004`, `O-001`) with a P1–P3 rubric and filed `12`
follow-ups (`R-P1-001`–`R-P3-004`, Jira `PYPOST-777`–`PYPOST-788`). Its local `pip-audit` run did
not finish, so no advisory was ever enumerated.

Since then the supply chain was rebuilt piece by piece. A quick Step 1 count at `87155c13` finds:

- `pyproject.toml` (PEP 621) with `11` direct runtime dependencies (`9` exact pins, `2` ranges:
  `pydantic>=2.11,<3`, `mcp>=1.27,<2`), a `dev` extra of `10` packages (all ranges, for example
  `pytest>=8,<9`, `pip-audit>=2,<4`), and an `otel` extra of `2` exact pins;
- three two-file locks compiled by `uv pip compile` for Python `3.11`: `requirements.txt` (`52`
  pinned packages), `requirements-dev.txt` (`49`), and `requirements-otel.txt` (`4`), with `0`
  hash entries; `5` packages shared by the production and dev locks are pinned at different
  versions (`certifi`, `charset-normalizer`, `idna`, `platformdirs`, `urllib3`);
- every install path (`make install`, `make venv-test`, `make venv-otel`, and all `7` CI install
  steps: `6` `pip install -e` steps plus `make install` in `agent-e2e`) installs from the
  `pyproject.toml` ranges, not from the locks; the locks feed only the
  `check-lock*` freshness checks, `pip-audit`, the license inventory, and the CI cache key;
- `pip-audit` (CI job `security-audit`, `make security-audit`) scans only `requirements.txt`; the
  dev and OTel locks have no advisory scan;
- one workflow (`.github/workflows/test.yml`) with `10` jobs and one local composite action; the
  `4` third-party actions (`actions/checkout`, `actions/setup-python`, `actions/upload-artifact`,
  `astral-sh/setup-uv`) are pinned to full commit SHAs with version comments; `1` of `10` jobs
  declares `permissions`, and there is no workflow-level `permissions` block; `6` jobs run an
  unpinned `pip install --upgrade pip`;
- `.github/dependabot.yml` with weekly `pip` and `github-actions` updates;
- `LICENSES/transitive.csv` with `52` rows (matching the `52` production lock entries): `4`
  PySide6-family rows under `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`, `1` MPL-2.0 row
  (`certifi`), and permissive licenses for the rest, spelled inconsistently (`MIT` and
  `MIT License`); the `otel` extra is not inventoried;
- `5` third-party modules imported by `pypost/` but declared only transitively (`anyio`, `httpx`,
  `starlette`, `uvicorn`, `shiboken6`);
- the setuptools `packages` list names `19` packages; it omits `pypost.ui.models`,
  `pypost.ui.views`, and `pypost.ui.workers` (open `PYPOST-1474`) and the directories without
  `__init__.py` that `pypost/ui/main_window.py` and others import or load (`pypost/ui/styles/`,
  `pypost/ui/theme/`, `pypost/ui/resources/icons/`), while `make check-package-data` checks only
  the bundled examples and the console-script entry points.

These numbers are indicators only, and Step 4 recounts them.

The living summary `doc/dev/dependencies_audit.md` has drifted from this state. For example, it
says `13` direct production dependencies but its table lists `11`; it says production lock
verification "remains local-only" although CI has a `check-lock` job; it says its follow-ups have
"no Jira links"; and its recommendation table leaves `R-P1-001` and `R-P2-004`–`R-P2-006` without
a status although Jira shows all `12` follow-up keys as Done.

Without a refreshed audit, these risks stay invisible:

- A known vulnerability in a dependency PyPost ships, or in the tooling it builds with, reaches
  users or contributors unnoticed because no gate covers that dependency set.
- Two installs of the same commit get different dependency versions, so a bug or a fix cannot be
  reproduced and the advisory scan does not describe what is actually installed.
- An installed package (wheel) is missing modules or resources the application needs, and no gate
  notices.
- PyPost is redistributed, now or after the planned binary builds (`PYPOST-1270`), without meeting
  the license obligations of PySide6 and other dependencies.
- A compromised or mutable CI input (action, tool, or runner package) runs with more access than
  it needs.
- Maintainers act on a dependency summary that no longer matches the repository.

This audit gives maintainers, release owners, security reviewers, and contributors an
evidence-based, current view of dependency declarations, pinning and reproducibility, advisories,
licenses, packaging, and CI supply-chain hygiene, measured against `PYPOST-691`. The result is
prioritized follow-up Jira issues that do not duplicate work already ticketed by the sibling
audits under epic `PYPOST-1612` or other open issues.

## Programming Language

The codebase is Python, and the audited artifacts are Python packaging metadata, requirement and
lock files, the license inventory, CI workflow YAML, `Makefile` targets, and the supply-chain
documents. This is a strictly read-only audit and analysis task. No production, test, script,
build, lock, CI, or runtime configuration changes are in scope. The deliverables are:

- structured Markdown findings under `ai-tasks/PYPOST-1620/`;
- a refreshed `doc/dev/dependencies_audit.md` summary plus the index and hub updates (Step 8);
- follow-up Jira issues for remediation (Step 7 / closeout).

## User Stories

- As a **maintainer**, I want every dependency PyPost declares or relies on listed with its
  constraint, its locked version, its purpose, and whether the code still uses it, so that I can
  upgrade or remove packages with confidence.
- As a **release owner**, I want two installs and two wheel builds of the same commit to contain
  the same dependency versions and the same files, so that what we test is what we ship.
- As a **security reviewer**, I want every dependency set that reaches users or contributors
  checked against known advisories, with a documented exception process, so that a vulnerable
  version cannot ship silently.
- As a **distributor** (including the future binary builds of `PYPOST-1270`), I want a current
  license inventory and clear PySide6 LGPL obligations, so that redistribution stays compliant.
- As a **CI owner**, I want every external input of the workflow (actions, tools, runner
  packages) pinned or consciously accepted, with least-privilege tokens, so that a compromised
  upstream cannot change our builds unnoticed.
- As a **user installing the package**, I want the installed application to contain every module,
  resource, and entry point it needs, so that it starts after installation.
- As a **tech-debt owner**, I want a measurable delta against `PYPOST-691` and prioritized,
  deduplicated follow-up Jira issues, so that I can schedule supply-chain work.

## Definition of Done

- [ ] Structured audit findings are recorded under `ai-tasks/PYPOST-1620/`. They contain an
  executive summary, explicit scope and non-goals, a methodology summary, the dependency
  inventory, the advisory results, the license assessment, the CI and packaging assessment, a
  `PYPOST-691` delta, prioritized findings, and remediation directions. A reader can follow them
  without local repository context.
- [ ] Every scope item of the Jira description is assessed. Each one maps to at least one
  functional requirement below and to at least one section of the audit report.
- [ ] Each of the `12` `PYPOST-691` follow-ups (`PYPOST-777`–`PYPOST-788`) is scored Resolved,
  Partially resolved, Regressed, or Not addressed, with repository evidence.
- [ ] Every required check that could not run (for example because the network was unavailable or
  no `make` target exists) is listed with its reason and the verdict `Unverifiable`; no raw tool
  was run in its place.
- [ ] Actionable remediation items are tracked as follow-up Jira `Debt` issues linked from the
  audit deliverables. They do not duplicate tickets created by `PYPOST-1613`–`PYPOST-1619` or
  other open Jira issues.
- [ ] Every test failure seen in the Step 4 `make test` run on the unmodified tree is triaged per
  `AC-13`.
- [ ] Production code (`pypost/`), `examples/`, automated tests (`tests/`), helper scripts
  (`scripts/`), `Makefile`, `pyproject.toml`, `requirements*.in`, `requirements*.txt`,
  `LICENSES/`, `LICENSE`, `.github/`, `ai-tasks-artifacts-baseline.json`, and every `ai-tasks/`
  folder other than `ai-tasks/PYPOST-1620/` stay unmodified for the whole task. `doc/` stays
  unmodified through Step 7 and only the three Step 8 documents change in Step 8.

## Task Description

**Problem:** The supply chain was fixed by a series of small tickets (`PYPOST-777`–`PYPOST-788`,
`PYPOST-805`, `PYPOST-806`, `PYPOST-809`, `PYPOST-810`, `PYPOST-927`, `PYPOST-984`,
`PYPOST-997`, `PYPOST-998`, `PYPOST-1397`, and others). Each one solved its own gap, but no one
has checked the result as a whole: whether the locks govern what is installed, whether every
dependency set is scanned and licensed, whether the wheel is complete, and whether CI inputs are
controlled. One of the locks has been drifting for weeks (`make check-lock-dev`, `PYPOST-1567`),
and the packaging gate passes while the package list misses modules (`PYPOST-1474`).

**Business intent:** Make PyPost's dependencies and build trustworthy. What is tested should be
what is installed and shipped; known vulnerabilities and license obligations should be visible
before release; CI should not trust mutable inputs more than it must. Remaining gaps should become
prioritized, schedulable, non-duplicated backlog work.

### Jira Scope Coverage Map

The Jira description has three scope bullets and two deliverables. Each phrase maps to a
requirement.

| Jira item | Jira phrase | Requirement |
| --- | --- | --- |
| Scope (1) | `pyproject.toml`, `requirements*.txt` / lockfiles | `FR-1` |
| Scope (1) | lockfiles (`make check-lock`), version pinning | `FR-2` |
| Scope (1) | outdated or unused packages | `FR-3` |
| Scope (2) | Security advisories (`pip-audit`) | `FR-4` |
| Scope (2) | optional dependency groups (OpenTelemetry, dev) | `FR-5` |
| Scope (2) | license compliance (including PySide6 LGPL) | `FR-6` |
| Scope (3) | GitHub Actions / CI pinning | `FR-7` |
| Scope (3) | packaging metadata (`check-package-data` wheel inventory) | `FR-8` |
| Scope (3) | build reproducibility | `FR-9` |
| Context | Supply-chain documentation accuracy (living summary and related guides) | `FR-10` |
| Context | `PYPOST-691` baseline delta | `FR-11` |
| Deliverable 1 | Findings in `ai-tasks/PYPOST-1620/` | `FR-13`, `FR-14` |
| Deliverable 2 | Follow-up Jira issues for remediation | `FR-12` |

### In Scope

- **Dependency declarations:** `pyproject.toml` (`[build-system]`, `[project]` dependencies,
  `requires-python`, `[project.optional-dependencies]`, `[project.scripts]`, `[tool.setuptools]`
  package and package-data settings), `requirements.in`, `requirements-dev.in`,
  `requirements-otel.in`, and their consistency with each other.
- **Locks:** `requirements.txt`, `requirements-dev.txt`, `requirements-otel.txt`; their freshness
  (`make check-lock`, `make check-lock-dev`, `make check-lock-otel`), target Python version,
  hash coverage, cross-lock consistency, and whether any install path uses them.
- **Usage:** third-party imports in `pypost/` (and the modules the `dev` tools are used for in
  `Makefile` targets) compared with what is declared.
- **Advisories:** `make security-audit` on the production lock, the advisory status of the dev and
  OTel locks, the CI `security-audit` job, and the documented exception process.
- **Licenses:** `LICENSE`, the `pyproject.toml` license metadata, `LICENSES/transitive.csv`
  (`make check-license-inventory`), `doc/dev/licensing.md`, and the PySide6 LGPL obligations
  against what PyPost distributes today and plans to distribute (`PYPOST-1270`–`PYPOST-1277`).
- **CI and automation:** `.github/workflows/test.yml`, `.github/actions/install-qt-egl-runtime/`,
  `.github/dependabot.yml`: action pinning, tool and runner pinning, token permissions, secret
  exposure, install sources, cache keys, and the parity between CI supply-chain gates and `make`
  targets.
- **Packaging:** `make check-package-data`, `scripts/check_package_data.py`, the wheel's module,
  resource, metadata, and entry-point inventory against the source tree.
- **Build reproducibility:** pinned and unpinned build inputs (`setuptools>=64`, `pip`, `uv`,
  runner images, apt packages), network dependence of builds, and the Python versions the locks,
  CI, and `requires-python` target.
- **Supply-chain documents:** `doc/dev/dependencies_audit.md`, `doc/dev/licensing.md`, the
  dependency, lock, and install sections of `doc/dev/setup.md`, the lock-related passages of
  `doc/dev/testing.md`, the header comments of the `requirements*.in` files, and the dependency
  statements in `README.md`. `PYPOST-1619` deferred the content of these documents to this story.
- **Baseline delta against `PYPOST-691`:** every follow-up, the unticketed findings, growth, and
  new surfaces.
- **Deliverables:** structured findings in `ai-tasks/PYPOST-1620/`, prioritized follow-up Jira
  issues (Step 7 / closeout), and the Step 8 documentation refresh.

### Delta Context vs `PYPOST-691`

`PYPOST-691` (summarized in `doc/dev/dependencies_audit.md`, full report
`ai-tasks/PYPOST-691/30-audit-report.md`) recorded:

- `15` direct production dependencies (`14` fully unpinned; only `pydantic>=2.0` has a lower
  bound), `4` dev-only packages, `0` Dependabot configurations, `0` CI vulnerability scanners, no
  lock file, no `pyproject.toml`.
- Findings `P-001`–`P-005`, `D-001`–`D-003`, `M-001`–`M-003`, `V-001`–`V-003`, `L-001`–`L-003`,
  `A-001`–`A-004`, and `O-001`, rated P1–P3 or PASS (P1 breaking-upgrade or missing CVE gate, P2
  reproducibility and automation gap, P3 hygiene and documentation).
- `12` follow-ups in `ai-tasks/PYPOST-691/60-tech-debt.md`:

| Follow-up | Finding | Topic | Jira | Jira status at Step 1 |
| --- | --- | --- | --- | --- |
| `R-P1-001` | `P-003`, `P-004` | Pin direct dependencies; bound `mcp` below v2 | `PYPOST-777` | Done |
| `R-P1-002` | `V-001` | Add `pip-audit` to CI | `PYPOST-778` | Done |
| `R-P2-001` | `P-001` | Commit a lock file | `PYPOST-779` | Done |
| `R-P2-002` | `D-002` | Consolidate dev dependencies | `PYPOST-780` | Done |
| `R-P2-003` | `A-001` | Add Dependabot for pip and Actions | `PYPOST-781` | Done |
| `R-P2-004` | `P-005` | Align the `pydantic` constraint with the MCP SDK | `PYPOST-782` | Done |
| `R-P2-005` | `M-001` | Reconcile `starlette` and `uvicorn` declarations | `PYPOST-783` | Done |
| `R-P2-006` | `A-002` | Pin GitHub Actions to commit SHAs | `PYPOST-784` | Done |
| `R-P3-001` | `P-002` | Introduce `pyproject.toml` | `PYPOST-785` | Done |
| `R-P3-002` | `L-002` | Document PySide6 LGPL obligations | `PYPOST-786` | Done |
| `R-P3-003` | `O-001` | Optional OpenTelemetry dependency group | `PYPOST-787` | Done |
| `R-P3-004` | setup.md gap | Refresh the `setup.md` dependency list | `PYPOST-788` | Done |

- In `ai-tasks/PYPOST-691/60-tech-debt.md` the `Jira:` lines for `R-P1-002` and `R-P2-006` sit
  under the next priority heading. The mapping above comes from the order of the items and the
  Jira summaries (checked at Step 1).
- Findings without a follow-up: `D-003` (flake8 installed in CI but not run), `V-002`
  (high-risk packages unpinned, overlaps `P-003`), `V-003` (incomplete local `pip-audit`), and
  `L-003` (no transitive license inventory). `L-003` was later handled by `PYPOST-809`, which
  `doc/dev/dependencies_audit.md` lists as `R-P3-005` although `60-tech-debt.md` has no such item.
- Later keys in the same area: `PYPOST-805` (`pip-audit` in the dev lock), `PYPOST-806`
  (`pip install -e .` in `Makefile`), `PYPOST-809` (transitive license inventory), `PYPOST-810`
  (legal review before the first binary release), `PYPOST-998` (`check-lock-all`); all Done at
  Step 1.
- A Jira status of `Done` is not evidence that a fix is complete or still holds. For example,
  `PYPOST-779` committed a lock, but no install path installs from it.

`PYPOST-1620` re-measures every dimension that continues from `PYPOST-691`, scores each follow-up,
and extends the scope to dev and OTel advisory coverage, outdated and unused packages, the wheel
inventory, build reproducibility, CI token permissions and unpinned inputs, and documentation
accuracy.

### Cross-Boundary Coordination with Sibling Audits and Open Issues

This task is the last story of Code Audit epic `PYPOST-1612`. The sibling audits created `Debt`
keys in these ranges: `PYPOST-1613` → `PYPOST-1621`–`PYPOST-1626`, `PYPOST-1614` →
`PYPOST-1627`–`PYPOST-1634`, `PYPOST-1615` → `PYPOST-1635`–`PYPOST-1645`, `PYPOST-1616` →
`PYPOST-1646`–`PYPOST-1657`, `PYPOST-1617` → `PYPOST-1658`–`PYPOST-1669`, `PYPOST-1618` →
`PYPOST-1678`–`PYPOST-1693`, and `PYPOST-1619` → `PYPOST-1694`–`PYPOST-1704`. A Step 1 JQL search
of open issues for dependency, lock, license, wheel, packaging, and CI terms found the keys below
(statuses at Step 1: all To Do).

| Source | Item | Handling in `PYPOST-1620` |
| --- | --- | --- |
| `PYPOST-1614` (security) | Excluded third-party CVE and license supply-chain scanning (`make security-audit`) from its scope | **Owned here** (`FR-4`, `FR-6`). |
| `PYPOST-1474` | Declare `pypost.ui` `models`, `views`, `workers` packages in setuptools and the install seed (failing tests) | Covered for those three packages; cross-reference only. Other missing modules or resources (for example `pypost/ui/styles/`, `theme/`, `resources/icons/`) are a different defect unless `PYPOST-1474` already names them (`FR-8`). |
| `PYPOST-1385` | Parse expected console scripts dynamically in `check_package_data.py` | Covered for entry-point parsing; other gaps of the wheel check are new (`FR-8`). |
| `PYPOST-1567` | `check-lock-dev` drift failure in `test_lockfile_verification.py` | Covered for the dev lock drift; the cause class (fresh resolve against moving upstream, Python-version targeting) may be a new finding only if it affects more than the dev lock (`FR-2`). |
| `PYPOST-1640` (`PYPOST-1615` `TD-6`) | Fast-suite `uv pip compile` coupling in `test_lockfile_verification.py` | Covered; cross-reference only. |
| `PYPOST-1635` (`PYPOST-1615`) | Broken CI `make-install-smoke` job and local-versus-CI gaps | Covered for that job and the listed parity gaps; supply-chain gate parity not named there is new (`FR-7`). |
| `PYPOST-1644` (epic) | Test-suite runtime bloat including doc-lock sprawl | Coordination only. |
| `PYPOST-1667` (`PYPOST-1617` `TD-10`) | Wire or retire the OTel backend | Covered for the decision about the backend; the `otel` extra's lock, advisory, and license coverage is assessed here and cross-references `PYPOST-1667` (`FR-5`). |
| `PYPOST-1621` (`PYPOST-1613`) | Decouple non-Qt `pypost/core` from PySide6 | Coordination only (affects the dependency footprint of the headless daemon). |
| `PYPOST-1270`–`PYPOST-1277` | Multi-platform distribution and builds epic and stories | Coordination only: they define when binary distribution, and so the LGPL distributor obligations, start (`FR-6`). |
| `PYPOST-1619` | Deferred the content of `dependencies_audit.md`, `licensing.md`, and the lock and license inventory documents to this story; `PYPOST-1699` owns Markdown link and format gates, `PYPOST-1698` the contributor workflow, `PYPOST-1704` the artifact verifier | Content accuracy owned here (`FR-10`); formatting, links, and gates are cross-referenced to `PYPOST-1699`. |
| `PYPOST-1307` | `make` target for the dialog inventory script; repoint docs away from raw script calls | Coordination only (the same "raw command in docs" pattern may appear in supply-chain docs). |

A new finding in an area that an open key already covers is allowed only when it describes a
different defect (a different file, dependency set, gate, or failure mode).

### Explicit Non-Goals (Out of Scope)

- **No code, build, lock, or CI changes:** no edits to `pypost/`, `examples/`, `tests/`,
  `scripts/`, `Makefile`, `pyproject.toml`, `requirements*.in`, `requirements*.txt`, `LICENSES/`,
  `LICENSE`, `.github/`, or `ai-tasks-artifacts-baseline.json`. Upgrading, pinning, re-locking,
  removing a package, adding a gate, or changing a workflow is remediation for follow-up issues.
- **No regeneration:** `make lock`, `make lock-dev`, `make lock-otel`, and
  `make generate-license-inventory` are never run, even when a check reports drift.
- **No documentation fixes before Step 8:** `doc/` and `README.md` are not edited in Steps 1–7;
  in Step 8 only the three documents named in "Workflow Notes for Later Steps" change.
- **No edits to other task folders:** `ai-tasks/sprint-2129/`, `ai-tasks/PYPOST-*` folders other
  than `ai-tasks/PYPOST-1620/`, `ai-tasks/_audit/`, and `ai-sprints/` are read only.
- **No legal opinion:** the audit compares license data and documented obligations with what is
  distributed; it does not give legal advice. Questions that need a lawyer are recorded as such
  and point to the `PYPOST-810` review gate.
- **No exploitability research:** advisories are reported with their published data and whether
  the affected code path is plausibly used by PyPost from code reading; no exploit is attempted.
- **No re-audit of sibling content:** application security, test quality, code quality,
  observability, performance, and documentation-wide topics stay with their sibling audits and
  keys (see the coordination table).
- **No binary distribution work:** building installers, AppImages, or bundles is
  `PYPOST-1270`–`PYPOST-1277` scope; this audit covers the Python wheel and the obligations that
  future binary builds will inherit.
- **No GitHub-side settings audit:** repository settings that are not in the tree (branch
  protection, Dependabot security alerts, secret scanning, environment reviewers) are recorded as
  "not visible from the repository" unless a tracked file states them.
- **Historical records are not graded:** `ai-tasks/PYPOST-*/` artifacts are point-in-time records
  and are used only as evidence of what was decided.

## Functional Requirements

- **FR-1 (Dependency Inventory):** The audit must list every package that PyPost declares or
  locks, and for each one give:
  - the dependency set it belongs to (runtime, `dev` extra, `otel` extra, build system), and
    whether it is direct or transitive (with the direct package that pulls it in);
  - its constraint in `pyproject.toml` and in the matching `requirements*.in`, and whether the two
    agree;
  - its version in each lock that contains it, and any version disagreement between locks;
  - its purpose in PyPost (one line) and its license from the inventory where one exists.

  It must also report every declaration mismatch between `pyproject.toml` and the
  `requirements*.in` files (missing package, different constraint, different extra).
- **FR-2 (Version Pinning and Lock Integrity):** The audit must report:
  - the pin style of each dependency set (exact, compatible range, open range) and the packages
    whose constraint allows a new major version;
  - the result and exit code of `make check-lock`, `make check-lock-dev`, and
    `make check-lock-otel`, and, for a failure, whether it is drift of the committed lock, a
    resolver or network failure, or a Python-version mismatch;
  - whether each check compares against a reproducible resolution or a fresh resolution that
    changes when upstream publishes a release, and what that means for the reliability of the
    gate;
  - which install paths (`make install`, `make venv-test`, `make venv-otel`, every CI install
    step) install from a lock and which install from ranges, and the consequence for what is
    tested, scanned, and shipped;
  - hash coverage of the locks;
  - the Python versions that `requires-python`, the locks, the CI matrix, and the local
    environment target, and every mismatch;
  - how the Dependabot `pip` updates interact with the two-file locks and the `check-lock*`
    gates.
- **FR-3 (Outdated and Unused Packages):** The audit must report:
  - for every direct dependency in every set, the locked version, the latest release, and the gap
    (major, minor, patch, or current), plus every package whose locked version is no longer
    supported upstream, where an allowed `make` target shows it; otherwise the result is
    `Unverifiable — no make target` (no `make` target reports outdated packages at Step 1);
  - declared dependencies that no module, script, or `make` target uses (unused);
  - third-party modules imported by `pypost/` that are not declared directly (undeclared direct
    use; `5` at Step 1), with the package that provides them transitively;
  - which of these results came from a `make` target, which from read-only repository
    inspection, and which are `Unverifiable — no make target` (see `FR-14`).
- **FR-4 (Security Advisories):** The audit must report:
  - the exit code and every advisory of `make security-audit` (production lock), with package,
    locked version, advisory ID, fixed version, and whether PyPost plausibly uses the affected
    feature (by code reading);
  - the advisory status of the dev and OTel locks and of the build-system requirement as
    `Unverifiable — no make target` (no `make` target scans these sets), each gap owned by a
    follow-up (`FR-12`);
  - the CI `security-audit` job: which file it scans, which scanner version it uses, when it runs,
    whether it blocks merges, and every difference from `make security-audit`;
  - whether any advisory is suppressed, and whether the documented exception process is followed
    (rationale recorded, removal condition stated).
- **FR-5 (Optional Dependency Groups):** For the `dev` and `otel` extras the audit must report:
  - their declaration, lock, install path, and CI usage, and every inconsistency between them;
  - whether each group is installed only where it is needed (for example whether default or
    production installs pull `dev` or `otel` packages);
  - whether each group has advisory coverage (`FR-4`) and license coverage (`FR-6`), and whether
    it needs it (shipped to users or used only by contributors);
  - the dependency on the decision in `PYPOST-1667` (wire or retire the OTel backend), as a
    cross-reference.
- **FR-6 (License Compliance):** The audit must report:
  - the project license as stated in `LICENSE`, `pyproject.toml`, and the wheel metadata (from
    `pyproject.toml` by inspection; the built `METADATA` is `Unverifiable — no make target`), and
    every mismatch;
  - the result of `make check-license-inventory`, the license category of every inventory row
    (permissive, weak copyleft, strong copyleft, dual or choice, unknown), and every package that
    is shipped but not inventoried (for example the `otel` extra);
  - the PySide6 obligations (`LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`) and other weak
    copyleft packages (for example `certifi`, MPL-2.0) against what PyPost distributes today
    (source, wheel) and what `PYPOST-1270`–`PYPOST-1277` plan to distribute, compared with the
    checklists in `doc/dev/licensing.md` and the `PYPOST-810` review gate;
  - license data quality problems that would hide a real license change (inconsistent spelling,
    `UNKNOWN`, classifier-only values).
- **FR-7 (CI and Automation Supply-Chain Hygiene):** The audit must report, per job and step of
  `.github/workflows/test.yml` and for the local composite action:
  - how each external action is referenced (full SHA with version comment, tag, branch) and
    whether Dependabot can update it;
  - every tool, package, or image the job takes without a pin (for example `pip install
    --upgrade pip`, apt packages in `install-qt-egl-runtime`, `ubuntu-latest`,
    `windows-latest`), with what could change under PyPost;
  - token permissions (workflow and job level) against what each job needs, and where secrets and
    protected environments are exposed;
  - the install source of each job (ranges or locks) and its cache key inputs;
  - which supply-chain checks run in CI, which run only through `make`, and every case where CI
    runs a raw command instead of the `make` target that developers run;
  - the Dependabot configuration (ecosystems, directories, schedule, limits, grouping) against
    the dependency files in the tree.
- **FR-8 (Packaging Metadata and Wheel Inventory):** The audit must report:
  - the exit code and output of `make check-package-data`, and exactly what
    `scripts/check_package_data.py` verifies and what it does not (modules, resources, metadata);
  - every Python package, module, and resource under `pypost/` that the application imports or
    loads at runtime but that the packaging configuration does not include, with the effect on an
    installed application (by code reading where the wheel's member list cannot be produced by an
    allowed target);
  - the wheel metadata (name, version source, `requires-python`, license, readme, dependencies,
    extras, entry points) against `pyproject.toml` and the code (for example that every
    `[project.scripts]` target exists) (from `pyproject.toml` by inspection; the built `METADATA`
    is `Unverifiable — no make target`, because `make check-package-data` builds the wheel in a
    temporary directory it deletes and `scripts/check_package_data.py` reads only file members
    and `entry_points.txt`);
  - the overlap with `PYPOST-1474` and `PYPOST-1385`.
- **FR-9 (Build Reproducibility):** The audit must report:
  - every input of an install or a wheel build that is not fixed by the commit (unbounded
    build-system requirement, unpinned `pip`, tool versions, runner image, apt packages,
    upstream index state) and where it enters;
  - whether an install or a wheel build of the same commit needs network access, and what it
    downloads;
  - whether two builds or installs of the same commit can differ, judged from the inputs above
    and from evidence produced by allowed targets; where no allowed target can show it, the
    verdict is `Unverifiable` with the reason.
- **FR-10 (Supply-Chain Documentation Accuracy):** For the documents listed under "Supply-chain
  documents" in In Scope, the audit must check every supply-chain claim (package lists and counts,
  pins and versions, `make` targets, CI jobs, gate behavior, follow-up status, license
  statements, Python versions) against the repository at the audit commit and record each as
  Accurate, Inaccurate, or Unverifiable. Markdown formatting and link defects are cross-referenced
  to `PYPOST-1699`, not re-ticketed.
- **FR-11 (`PYPOST-691` Baseline Delta):** The audit must:
  - score each of the `12` follow-ups `R-P1-001`–`R-P3-004` (`PYPOST-777`–`PYPOST-788`) as exactly
    one of **Resolved**, **Partially resolved**, **Regressed**, or **Not addressed**, with
    repository evidence of the current state (`path:line`, `make` output, or git history);
  - re-check the findings without a follow-up (`D-003`, `V-002`, `V-003`, `L-003`) and the
    `PASS` findings (`D-001`, `M-002`, `M-003`, `L-001`, `A-003`, `A-004`) for regression;
  - report growth against the `PYPOST-691` figures (direct and transitive packages per set, pins,
    locks, scanners, Dependabot configurations, CI jobs and supply-chain gates, license inventory
    rows);
  - name the new surfaces that `PYPOST-691` did not cover.
- **FR-12 (Deduplicated Follow-Ups):** The audit must check each candidate finding against the
  coordination table, the sibling key ranges, and open Jira issues (JQL on the file, package, or
  gate name), and record the result (new, covered, partly covered, or coordination only). It must
  define actionable items for follow-up Jira `Debt` issues only where the item is not already
  ticketed. Items are consolidated by root cause or dependency set so that each finding is owned
  by exactly one ticket. Partially resolved or Regressed `PYPOST-691` follow-ups become new items
  that cite the original key. Each item has acceptance criteria and a priority. Every missing
  capability recorded under `FR-14` (no `make` target) is owned by an item or by an existing key.
- **FR-13 (Severity and Finding Cards):** Every finding uses the severity rubric and the finding
  card below. The rubric judges what happens to users, contributors, or releases if the gap is
  left as it is.

  | Severity | Definition for dependencies and supply chain |
  | --- | --- |
  | `P0` | A known vulnerability with a published fix in a dependency that PyPost ships, where PyPost plausibly uses the affected feature; the installed application fails to start or loses a primary feature because the package omits modules or resources; or what PyPost distributes today breaks a license obligation. |
  | `P1` | Any other advisory in a shipped dependency set; a shipped dependency set with no advisory scan; installs or builds of the same commit that can resolve different runtime versions than the ones tested and scanned; a supply-chain gate that is red, cannot fail, or does not check what it claims; an obligation that the planned binary distribution would break without a documented control; a CI input that can change code executed with secrets or write access. |
  | `P2` | Advisory in contributor-only tooling; a direct dependency one or more major versions behind or out of upstream support; unused or undeclared direct dependencies; cross-lock or declaration inconsistencies; unpinned CI tools, images, or build inputs without secret or write access; missing least-privilege token settings; a wrong statement on a primary supply-chain document; a gate available in only one of CI and `make`. |
  | `P3` | Hygiene: license spelling, cache keys, comments, minor version lag, outdated counts with no effect on a decision, duplicated or misplaced documentation. |

  When more than one row applies, the highest severity applies. Step 2 maps the `PYPOST-691`
  P1–P3 ratings onto this rubric and may refine a definition with a recorded reason.

  Each finding card gives:

  | Field | Content |
  | --- | --- |
  | ID | `F-P<n>-<NNN>` |
  | Title | One line |
  | Severity | `P0`–`P3` per the rubric |
  | Category | Declaration, Pinning, Lock, Outdated, Unused, Advisory, Optional group, License, CI, Packaging, Reproducibility, or Documentation |
  | Location | `path:line` (or path and section, job and step) |
  | Observation | What the repository or the `make` output shows |
  | Evidence | `path:line`, `make` target output, or git history |
  | Audience and impact | Who is affected (user, distributor, contributor, CI) and what goes wrong |
  | Remediation direction | High-level, enough to scope a ticket, no patch text |
  | Cross-reference | `PYPOST-691` item, sibling finding or key, open issue, or `—` |
  | Owner | `TD-<n>` follow-up, existing key, or Step 8 refresh |

- **FR-14 (Evidence, Network, and Capability-Gap Discipline):** Every count, inventory row,
  verdict, and delta score comes from repeatable repository inspection, git history, or an
  allowed `make` target, as set out in `AC-12`. The audit must:
  - record whether network access was available for each network-dependent target, and treat a
    target that cannot reach its upstream as `Not run — network unavailable` with every dependent
    verdict `Unverifiable`;
  - never replace a missing or failing `make` target with a raw tool (`pip`, `pip-audit`,
    `pip-licenses`, `uv`, `python -m build`, `pytest`);
  - list every capability the scope needs that has no `make` target (Step 1 list: an outdated
    report, an advisory scan of the dev and OTel locks, an unused or undeclared dependency check,
    a wheel member listing, a software bill of materials, a check that installs match the locks),
    each recorded with its dependent results `Unverifiable — no make target` and owned by a
    follow-up item that asks for the target (`FR-12`);
  - handle every pre-existing test failure by the triage rule in `AC-13`.

## Non-Functional Requirements

- **Evidence-based accuracy:** every verdict cites the file location and the `make` output, code,
  or git evidence it rests on. The Step 1 indicator counts are recounted in Step 4.
- **Coverage honesty:** the report states which checks ran through `make`, which by read-only
  repository inspection, and which did not run and why (`Unverifiable — no make target` or
  `Not run — network unavailable`).
- **Time-stamped results:** advisory and lock-check results depend on upstream state; each is
  stamped with the date and time of the `make` run that produced it.
- **Impact first:** severity follows what happens to users, distributors, contributors, or CI,
  not the size of a version gap.
- **Clarity and self-containment:** a contributor who does not know Python packaging can follow
  the findings. Each finding separates a confirmed gap from compliant practice.
- **Traceability:** every finding names its file, its `PYPOST-691` delta status where one applies,
  any sibling or open-issue cross-reference, and its follow-up Jira issue or existing ticket.
- **No duplication:** no follow-up repeats a defect already ticketed by `PYPOST-1613`–`PYPOST-1619`,
  by a `PYPOST-691` follow-up, or by another open Jira issue.
- **Strict non-intrusiveness:** the audit leaves code, tests, scripts, build files, locks, the
  license inventory, CI, other task folders, and `doc/` unmodified until Step 8. No command leaves
  a tracked-file change or a new untracked file in the repository outside `ai-tasks/PYPOST-1620/`.
- **Proportionality:** review depth follows impact. Shipped runtime dependencies, the wheel, and
  jobs with secrets get the most attention.

## Constraints and Assumptions

- This is a dependency and supply-chain audit under epic `PYPOST-1612` (Story, `5` SP, sprint
  `2129` Code Audit, label `audit`). No fixes, test edits, re-locks, or tooling changes are
  allowed within `PYPOST-1620`.
- `PYPOST-691` (`ai-tasks/PYPOST-691/` and `doc/dev/dependencies_audit.md`) is the historical
  baseline.
- The sibling audit artifacts under `ai-tasks/PYPOST-1613/`–`ai-tasks/PYPOST-1619/` and their Jira
  keys define the boundary of what is already found or ticketed.
- The working tree is a detached `HEAD` at `87155c13`. No branch is created or switched and no
  git write happens before the commit procedure.
- All repository commands run through `make` targets on the `AC-12` allowlist, wrapped as
  `td-log run test --task PYPOST-1620 -- make <target>`. `pytest`, `flake8`, `mypy`, `pip`,
  `pip-audit`, `pip-licenses`, and `uv` are never invoked directly (`AGENTS.md`). Reading files,
  `git log`, `git show`, `git status`, and text search are allowed because they change nothing.
- **Network:** at Step 1 the network was available on the audit host, and `uv`,
  `.venv/bin/pip-audit`, and `.venv/bin/pip-licenses` are present. Network access is needed by
  `test` (`tests/test_lockfile_verification.py:46`–`49` runs `make check-lock-dev` in the
  repository root, which resolves packages and briefly creates `requirements-dev.txt.check` and
  `.body` files), `check-lock`, `check-lock-dev`, `check-lock-otel` (package resolution),
  `check-package-data` (isolated build requirements), and `security-audit` and
  `check-license-inventory` (through their `install` prerequisite, and the advisory service that
  `pip-audit` itself queries). Step 4 records network availability from the outcome of these
  targets; if the network is unavailable, `FR-14` applies.
- **Environment side effects:** `security-audit` and `check-license-inventory` depend on
  `install`, which re-installs the `dev` and `otel` extras into the git-ignored `.venv/` and
  writes the git-ignored `pypost.egg-info/`; `check-package-data` writes the git-ignored `build/`
  and `pypost.egg-info/`; `check-lock*` create `requirements*.txt.check` and `.body` files in the
  repository root and delete them on exit. These are accepted only under the ordering and cleanup
  rules of `AC-12`.
- `make check-lock-dev` is expected to fail at Step 4 (`PYPOST-1567`); the failure is recorded and
  triaged, not fixed.
- The git-ignored file `/home/src/core` (a core dump that `make test` crashes may overwrite) is
  left alone: not read for evidence, not deleted, not committed.
- Jira statuses quoted here were read at Step 1 (`2026-12-08`). Step 7 re-confirms every
  referenced key before relying on it.
- Step 1 defines goals, requirements, scope boundaries, and acceptance criteria only. Step 2 owns
  the inspection method, the order of `make` targets, the `PYPOST-691` rating mapping, and the
  delta rubric definitions.

## Main Entities and Interactions (Business View)

| Entity | Description |
| --- | --- |
| Dependency | A third-party package PyPost declares or locks, with a set, a constraint, a locked version, a purpose, and a license. |
| Dependency set | A group installed together: runtime, `dev` extra, `otel` extra, build system. |
| Declaration | Where a dependency is stated: `pyproject.toml` or a `requirements*.in` file. |
| Lock | A committed, fully resolved list of versions for one dependency set. |
| Install path | A way PyPost gets installed: a `make` target, a CI step, or an end-user install. |
| Advisory | A published vulnerability record for a package version, with a fix version where one exists. |
| License obligation | What a dependency's license requires when PyPost is redistributed in a given form. |
| CI input | Anything a workflow job takes from outside the commit: action, tool, runner image, system package. |
| Supply-chain gate | A `make` target or CI job that checks locks, advisories, licenses, or packaging. |
| Wheel | The built Python package that users install, with its modules, resources, metadata, and entry points. |
| `PYPOST-691` baseline and delta | The historical audit and the four-state score for each of its follow-ups. |
| Sibling audit ticket or open issue | Remediation already tracked in Jira; cross-referenced, not duplicated. |
| Audit finding and follow-up Jira issue | A prioritized supply-chain gap with its impact, plus the `Debt` ticket that tracks it. |

**Interaction overview (business):**

1. Declarations state what PyPost needs; locks fix exact versions; install paths decide which of
   the two is actually installed, tested, and shipped.
2. Gates check locks, advisories, licenses, and the wheel; CI inputs decide what runs those gates
   and with which access.
3. Comparing the observed state with `PYPOST-691`, and setting aside sibling tickets and open
   issues, gives prioritized findings and non-duplicated follow-up Jira issues.

## Acceptance Criteria (Audit Deliverables)

| ID | Criterion |
| --- | --- |
| AC-1 | Structured audit artifacts exist under `ai-tasks/PYPOST-1620/`. They contain an executive summary, explicit scope and non-goals, a methodology overview with a coverage table (`make` target, read-only repository inspection, `Unverifiable — no make target`, `Not run — network unavailable`), the dependency inventory, the lock, advisory, license, CI, packaging, and reproducibility assessments, the documentation verdicts, the `PYPOST-691` delta, prioritized findings, and remediation recommendations. Every row of the Jira scope coverage map points to at least one report section. |
| AC-2 | The inventory lists every declared and locked package across the runtime, `dev`, `otel`, and build-system sets with set, direct or transitive, constraint per declaration, version per lock, purpose, and license where inventoried; every `pyproject.toml` versus `requirements*.in` mismatch and every cross-lock version disagreement is listed (`FR-1`). |
| AC-3 | Pin style per set, the exit code and classified result of each `check-lock*` target, the reliability of each lock gate, the install source of every install path, hash coverage, the Python-version targets and mismatches, and the Dependabot and lock interaction are reported (`FR-2`). |
| AC-4 | Every direct dependency has a locked-versus-latest gap with the `make` output it comes from, or `Unverifiable — no make target`; unused and undeclared direct dependencies are listed with evidence (`FR-3`). |
| AC-5 | The `make security-audit` exit code and every advisory are reported with package, version, advisory ID, fix version, and plausible use; dev, OTel, and build-system advisory status is reported with its source or `Unverifiable`; the CI job is compared with the `make` target; suppressions and the exception process are checked (`FR-4`). |
| AC-6 | The `dev` and `otel` extras are each assessed for declaration, lock, install path, CI use, need for and presence of advisory and license coverage, and `PYPOST-1667` is cross-referenced (`FR-5`). |
| AC-7 | The license section gives the project license in all three places, the `make check-license-inventory` result, every inventory row categorized, every shipped but uninventoried package, the PySide6 and other weak-copyleft obligations against today's and planned distribution forms and `doc/dev/licensing.md`, and license data quality issues; anything needing legal judgement is marked for `PYPOST-810` (`FR-6`). |
| AC-8 | A per-job CI table gives action references, unpinned inputs, token permissions, secret exposure, install source, cache key inputs, and supply-chain checks run; CI-versus-`make` parity gaps and the Dependabot coverage are listed (`FR-7`). |
| AC-9 | The `make check-package-data` exit code is recorded; the scope of `check_package_data.py` is stated; every runtime-imported or loaded package, module, or resource missing from the packaging configuration is listed with its effect; wheel metadata and entry points are checked; overlap with `PYPOST-1474` and `PYPOST-1385` is stated (`FR-8`). |
| AC-10 | Every unfixed install or build input is listed with where it enters, network needs of install and build are stated, and the reproducibility verdict is given with evidence or `Unverifiable` (`FR-9`). |
| AC-11 | Every supply-chain claim in the `FR-10` documents is listed with its verdict and evidence, with counts per document; the delta scores each of `PYPOST-777`–`PYPOST-788` as exactly one of the four states with evidence, re-checks `D-003`, `V-002`, `V-003`, `L-003` and the `PASS` findings, reports growth against the `PYPOST-691` figures, and names new surfaces (`FR-10`, `FR-11`). |
| AC-12 | Evidence discipline holds. Each claim cites `path:line`, git history, or a named `make` output. Repository commands use only this allowlist of existing `make` targets, through `td-log`: `help`, `test`, `lint`, `verify-ai-tasks`, `typecheck`, `check-lock`, `check-lock-dev`, `check-lock-otel`, `check-package-data`, `security-audit`, and `check-license-inventory` (the last two run their `install` prerequisite; `install` is not run on its own). `test`, `lint`, `typecheck`, `verify-ai-tasks`, and `check-package-data` run only while the `.venv/.venv-test-*` and `.venv/.venv-otel-*` stamps are newer than both `pyproject.toml` and the `.venv/.initialized-3.13` marker (true at Step 1: `.venv/.venv-test-3.13` and `.venv/.venv-otel-3.13` 2026-12-04, `pyproject.toml` 2026-10-15); only `security-audit` and `check-license-inventory` install. `make test` runs first, on the unmodified tree, before any target that runs `install`; `git status --porcelain` is captured before and after every `make test` run (including `PYTEST_ARGS` re-runs) and every network or install target and must show no tracked-file change and no new untracked file outside `ai-tasks/PYPOST-1620/` (leftover `*.check` or `*.body` files are a recorded defect, removed only if the target's own cleanup failed and the removal is logged). Targets that write tracked files, regenerate locks or inventories, start the app, run slow or live suites, or call external services other than the package index and advisory service are not used, for example `lock*`, `generate-*`, `baseline-metrics`, `lint-tests-prune`, `clean`, `test-slow`, `test-*-e2e`, `test-jira-mcp-live`, `refresh-ci-duration-evidence`, `check-lock-all` (it duplicates allowed targets), and `run*`. Where no target exists, the check is not done by any other means (no raw tool, no HTTP or API query to PyPI, OSV, or any other service, no scratch script that uses the network). The dependent `FR-3`, `FR-4`, `FR-6`, `FR-8`, or `FR-9` result is `Unverifiable — no make target`. The missing target is recorded under `FR-14` and owned by a follow-up item that asks for the target (`FR-12`). Any scratch script lives outside the repository, only reads it, makes no network calls, and has its source in the report appendix. |
| AC-13 | Failing-test triage follows `failing-tests-triage.md`. `make test` runs once in Step 4 through `td-log` on the unmodified tree, which is the task base commit and therefore the baseline run. Its exit code and failing node IDs are recorded. Each failing node ID may be re-run once with `make test PYTEST_ARGS="<node id>"` to tell flaky from reproducible failures; a flaky failure records its observed pass/fail rate. The `14` failing files recorded by `PYPOST-1619` (mapped to `PYPOST-1474`, `1567`, `1554`, `1636`, `1566`, `1553`, `1552`, `1639`, `1338`, `1318`) are the expected set. A failure is linked to an existing open Jira issue (JQL `text ~ "<node id>"`) only if that issue names the same node ID or file. Every other failure is recorded in `60-tech-debt.md` as `NON-BLOCKER — pre-existing` and filed in Phase D as a `Debt` issue (labels `tech-debt`, `failing-test`) with the full node IDs (one per line), the repro command as run, the base commit, a per-test failure excerpt (assertion or exception plus the last ~15 lines of output), the suspected cause in one line or `root cause not investigated`, and the task key `PYPOST-1620`; one issue per failure cluster, priority from impact. No failure is fixed, skipped, or marked `xfail`. A failing packaging or lock test is also evidence for `FR-2` or `FR-8`. |
| AC-14 | Every finding uses the `FR-13` rubric and finding card. Every candidate finding has a recorded dedupe result (new, covered, partly covered, coordination only). Actionable items that are not already ticketed are consolidated into follow-up `Debt` items, each finding owned by exactly one item, none duplicating a sibling key, a `PYPOST-691` follow-up, or an open Jira issue found by JQL. Each item is created as a Jira `Debt` issue under epic `PYPOST-1612` (Phase D), and its key is written back into `60-tech-debt.md` and linked from the report's finding rows. Every `FR-14` capability gap is owned (`FR-12`). |
| AC-15 | Audit-only discipline holds. `pypost/`, `examples/`, `tests/`, `scripts/`, `Makefile`, `pyproject.toml`, `requirements*.in`, `requirements*.txt`, `LICENSES/`, `LICENSE`, `.github/`, `ai-tasks-artifacts-baseline.json`, and every `ai-tasks/` folder other than `ai-tasks/PYPOST-1620/` stay unmodified for the whole task. `doc/` is edited only in Step 8, and only `doc/dev/dependencies_audit.md`, the `doc/dev/README.md` Audits entry, and the `doc/dev/documentation_audit.md` hub. Apart from files that were already untracked before the task started (`ai-tasks/sprint-2129/`), `git status` at each step shows changes only under `ai-tasks/PYPOST-1620/` (and the three Step 8 documents). `make lint` and `make verify-ai-tasks` exit `0` at the end of every step. |

## Workflow Notes for Later Steps

- **Step 2 (Architecture)** must define:
  - the order of `make` targets per phase (baseline `make test` and the offline gates first, then
    the lock checks and the package-data check, then the `install`-dependent targets), and the
    before-and-after `git status` capture;
  - the method for each `FR-1`–`FR-9` check, and how each check without a `make` target is
    recorded `Unverifiable`;
  - the method for listing runtime-imported modules and resources for `FR-8` without a wheel
    member listing target;
  - how the `PYPOST-691` P1–P3 ratings map onto the `FR-13` rubric;
  - exact definitions of the four delta states;
  - the claim extraction method for `FR-10`.
- **Step 3 (Failing Repro):** prepared rationale: `Step 3: N/A — no behavioral change (audit/
  analysis only)`. The task changes no runtime behavior, and `AC-15` forbids edits to `tests/`.
  Each follow-up ticket runs its own Top-Down Step 3.
- **Step 7 (Technical Debt):** consolidated `Debt` items with acceptance criteria, Jira statuses
  re-confirmed. The orchestrator creates the Jira issues in Phase D and writes the keys back into
  `60-tech-debt.md`.
- **Step 8 (Dev Docs):**
  - refresh `doc/dev/dependencies_audit.md` as the living `PYPOST-1620` summary: current
    inventory and gate figures, the follow-up map `TD-n` → Jira keys, and the `PYPOST-691` figures
    relabelled as the historical baseline (correcting the stale statements found under `FR-10`
    for this page only);
  - update the `doc/dev/README.md` Audits entry to
    `Dependencies and Supply Chain Audit (PYPOST-691 / PYPOST-1620)`;
  - in `doc/dev/documentation_audit.md` (the Code Audit hub; line numbers at `87155c13`), change
    `:126` (`Current: PYPOST-1620 (pending; no report yet)`) to a completed entry with a link to
    `ai-tasks/PYPOST-1620/30-audit-report.md`, refresh "Status as of" (`:100`–`101`), and amend
    `:259` only by noting that `PYPOST-1620` is now completed; no other content of that page
    changes;
  - record the changes in `ai-tasks/PYPOST-1620/70-dev-docs.md`.

## Q&A

There was no user available during Step 1. Each answer below is a documented default decision
that later steps may revisit only with recorded justification.

| Question | Answer |
| --- | --- |
| Is there a prior dependencies audit? | Yes: `PYPOST-691` (2026-06-12), summarized in `doc/dev/dependencies_audit.md`. It is the baseline for `FR-11`. The sibling audits under `PYPOST-1612` excluded supply-chain scanning (`PYPOST-1614`) or touched it only through failing tests (`PYPOST-1615`). |
| Why re-audit after `PYPOST-691`? | All `12` follow-ups are Done in Jira, but the result was never checked as a whole: installs do not use the locks, only one of three locks is scanned, the dev lock drifts (`PYPOST-1567`), the package list misses modules (`PYPOST-1474`), and the summary document is stale. |
| Is network access needed and available? | Needed for `test` (through `tests/test_lockfile_verification.py`, which runs `make check-lock-dev`), `check-lock*`, `check-package-data`, `security-audit`, and `check-license-inventory`. Available at Step 1. If unavailable at Step 4, those checks are recorded `Not run — network unavailable` and their verdicts `Unverifiable` (`FR-14`); no raw tool or cached substitute is used. |
| Which `make` targets may be used? | Only the `AC-12` allowlist. Unlike the sibling audits, this story allows the network and `install`-dependent supply-chain targets, because the Jira description names them (`make check-lock`, `pip-audit`, `check-package-data`); they change no tracked file, and the ordering and `git status` rules contain their side effects. |
| Is there a `make` target for outdated packages, dev or OTel advisories, unused dependencies, a wheel member list, an SBOM, or a check that installs match the locks? | No (`make help` at Step 1). These are capability gaps (`FR-14`). The affected `FR-3`, `FR-4`, `FR-6`, `FR-8`, or `FR-9` results are `Unverifiable — no make target`, each gap owned by a follow-up (`FR-12`); no HTTP or API query to PyPI, OSV, or any other service replaces them, and running `pip list --outdated`, `pip-audit -r requirements-dev.txt`, `pip-licenses`, or `uv` directly is not allowed. |
| May `make check-lock-all` run? | No. It only chains `check-lock`, `check-lock-dev`, `check-lock-otel`, and `check-license-inventory`, which run individually so that each exit code is recorded. |
| Will `PYPOST-1620` fix, upgrade, or re-lock anything? | No. Every fix goes to a follow-up Jira issue (`AC-15`). Lock and inventory regeneration targets are never run. |
| Is a failing `check-lock-dev` a new finding? | No for the dev lock drift itself (`PYPOST-1567`). A new finding is allowed only for a different defect, for example a gate design that makes all lock checks fail when upstream publishes a release. |
| Are the missing `pypost.ui.models`, `views`, `workers` packages a new finding? | No; they are covered by `PYPOST-1474`. Missing resources or `__init__`-less directories (`styles`, `theme`, `resources/icons`) and the limited scope of `check-package-data` are assessed as possible new findings unless `PYPOST-1474` or `PYPOST-1385` already names them. |
| Does the audit give legal advice on PySide6 LGPL? | No. It compares the license data and the documented obligations with what is distributed, and marks open legal questions for the `PYPOST-810` review gate. |
| Does Jira `Done` count as Resolved for a `PYPOST-691` follow-up? | No. Each score comes from the current repository state. A fix that landed but does not hold (for example a lock that installs never use) is scored Partially resolved or Regressed. |
| What happens to failing tests? | They are triaged per `AC-13` and `failing-tests-triage.md`. The expected set is the `14` files recorded in `ai-tasks/PYPOST-1619/60-tech-debt.md` "Pre-Existing Test Failures". Nothing is fixed. |
| What about `/home/src/core`? | It is a git-ignored core dump that `make test` crashes may overwrite. It is left alone: not used as evidence, not deleted, not committed. |
| Who creates the follow-up Jira issues? | The orchestrator, in Phase D after Step 7, as consolidated `Debt` issues under epic `PYPOST-1612`. Keys are written back into `60-tech-debt.md`. |
| Why is Step 3 `N/A`? | The task changes no runtime behavior, and `AC-15` forbids edits to `tests/`. Each follow-up ticket writes its own failing repro where one applies. |
