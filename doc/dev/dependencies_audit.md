# Dependencies and Supply Chain Audit

This document summarizes the PyPost dependencies and supply-chain audits: the current
**PYPOST-1620** re-audit (2026-12-09) and the prior **PYPOST-691** baseline (2026-06-12). It
covers dependency declarations, locks and pinning, install paths, security advisories, optional
dependency groups, licenses, CI and GitHub Actions inputs, packaging and wheel content, build
reproducibility, and the accuracy of the supply-chain documents. It complements the security
audit in [security_audit.md](security_audit.md) with a dependency-management lens.

## Audit Reports

- **Current audit (PYPOST-1620):**
  [ai-tasks/PYPOST-1620/30-audit-report.md](../../ai-tasks/PYPOST-1620/30-audit-report.md)
  | **Evidence:**
  [ai-tasks/PYPOST-1620/31-audit-evidence.md](../../ai-tasks/PYPOST-1620/31-audit-evidence.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-1620/60-tech-debt.md](../../ai-tasks/PYPOST-1620/60-tech-debt.md)
  | **Signals:**
  [ai-tasks/PYPOST-1620/50-observability.md](../../ai-tasks/PYPOST-1620/50-observability.md)
- **Historical baseline (PYPOST-691):**
  [ai-tasks/PYPOST-691/30-audit-report.md](../../ai-tasks/PYPOST-691/30-audit-report.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-691/60-tech-debt.md](../../ai-tasks/PYPOST-691/60-tech-debt.md)

**Audit date:** 2026-12-09 | **Audit commit:** `87155c13` | **Epic:** `PYPOST-1612` |
**Scope:** `pyproject.toml`, the three `requirements*.in` files and their locks,
`LICENSES/transitive.csv`, `.github/` (workflow, composite action, Dependabot), the `Makefile`
supply-chain targets, the wheel content model, and the supply-chain documents

Every count on this page that can change with the repository, the package index, or the advisory
service is a snapshot **as of `87155c13`** (2026-12-09) unless marked otherwise.

## Executive Summary (PYPOST-1620)

**Verdict: the supply chain is not under control as of `87155c13`.** The `PYPOST-691` follow-ups
added the right artifacts: pins, three locks, a CVE gate, a license inventory, Dependabot,
SHA-pinned actions, and `pyproject.toml`. But several of them no longer govern what is installed,
tested, or shipped. Every supply-chain gate that `make` offers failed in the audit run, except
`check-lock-otel` (report § 1).

The audit recorded **`34` active findings (`6` P0, `7` P1, `16` P2, `5` P3)**, plus `F-P1-002`,
withdrawn in review (report § 16.1).

### Gate Results

One run each on 2026-12-09, as of `87155c13` (report § 1, § 3.2):

| Gate | Exit | Result |
| --- | ---: | --- |
| `make security-audit` | `2` | `31` advisory rows, `27` distinct IDs, `5` packages |
| `make check-lock` | `2` | Stale: fresh resolution `53` vs `52` packages, `24` pins changed |
| `make check-lock-dev` | `2` | Stale: `14` pins changed (`PYPOST-1567`) |
| `make check-lock-otel` | `0` | Pass |
| `make check-package-data` | `2` | Wheel lacks `pypost/ui/{models,views,workers}/__init__.py` |
| `make check-license-inventory` | `2` | `3` locked packages not installed on Python `3.13` |
| `make test` | `2` | `513` files: `495` passed, `11` failed, `7` skipped; `0` new |
| `make lint`, `typecheck`, `verify-ai-tasks`, `help` | `0` | Pass |

All `11` failing test files belong to the expected pre-existing set recorded by `PYPOST-1619`
and are linked to open keys (report § 3.3). `make` exits `2` for both a stale lock and a failed
compile, so the `check-lock*` result is read from the message (report § 3.2).

### Results at a Glance

- **Inventory:** `24` declared packages: runtime `11` (`9` exact `==`, `2` bounded ranges),
  `dev` `10` (all ranges), `otel` `2` (exact), and the build backend `setuptools>=64` (no upper
  bound). Declarations in `pyproject.toml` and the `.in` files agree (`0` mismatches). `0` of the
  `24` are unused (report § 5, § 7.2).
- **Locks:** `requirements.txt` `52` pins, `requirements-dev.txt` `49`, `requirements-otel.txt`
  `4` (`105` pins, `97` distinct names). `0` of `105` pins carry a hash. All three locks are
  compiled for Python `3.11` only. `5` of the `7` names shared between locks disagree
  (report § 5, § 6.4).
- **Install paths:** **`0` of `11`** install paths read a lock (`3` `make`, `7` CI, `1` end
  user). The audit install kept `16` runtime and `13` dev versions that differ from the locks, so
  the tested, scanned, and shipped versions are three different sets (report § 6.3).
- **Lock drift:** the `check-lock*` gates compare the committed lock with a fresh resolution
  against the live index, so they go red when upstream publishes a release. The production
  resolution adds a new package, `lazy-importer 0.1.0`. `make lock` and `make lock-otel` run
  without `--upgrade` and cannot clear the drift (report § 6.1, § 6.2).
- **Advisories:** `31` rows, `27` distinct IDs, `5` production-lock packages (`certifi`,
  `cryptography`, `mcp`, `pyjwt`, `urllib3`), `0` suppressions. `26` IDs have a fixed version;
  `PYSEC-2026-4146` (`pyjwt`) has none. Only the production lock is scanned (report § 8).
- **Licenses:** `LICENSES/transitive.csv` has `52` rows: `46` permissive, `1` weak copyleft
  (`certifi`, MPL-2.0), `4` PySide6-family rows with a choice license, `1` dual permissive; `0`
  strong-copyleft-only, `0` unknown. The `otel` extra is not inventoried, and the committed
  `uvicorn` row (`0.52.3`) differs from the lock (`0.52.4`) (report § 10.1).
- **CI:** `10` jobs, `65` steps; `24` of `24` third-party `uses:` refs SHA-pinned; `1` of `10`
  jobs declares `permissions`; `6` jobs upgrade `pip` unpinned; `8` unversioned `apt` packages;
  floating runner images (report § 11).
- **Packaging:** the explicit setuptools list names `19` packages and misses `6` of the `24`
  `pypost/` directories with tracked files. `check-package-data` checks `33` of `338` expected
  members and runs in no CI job (report § 12).
- **Reproducibility:** `5` of the `6` assessed paths are not reproducible; the CI lock check
  is reproducible for the resolver version only (report § 13).
- **Documentation:** `43` of `156` supply-chain claims (`28%`) were Inaccurate, `15` of them on
  this page before this refresh (report § 14).

### Top Findings

1. **Known vulnerabilities with published fixes in shipped runtime packages**
   (`F-P0-001`–`F-P0-005`). `cryptography==48.0.1` is an exact direct pin, so every install gets
   it.
2. **The installed GUI cannot start from a wheel** (`F-P0-006`). `pypost/ui/styles/` and
   `pypost/ui/theme/` have no `__init__.py`, and the explicit package list leaves them out, so
   `pypost` and `pypost-agent-ui-mcp` fail at import. This is in addition to `PYPOST-1474`.
   Editable installs, the only documented path, are not affected.
3. **No install path uses a lock** (`F-P1-003`). The advisory scan and the license inventory
   describe a lock that nothing installs.
4. **The lock gates check upstream state, not the repository** (`F-P1-004`, delta to
   `PYPOST-1567`).
5. **The license gate measures the local environment** (`F-P1-005`). It is red on Python `3.13`.
6. **A CI job with a secret runs unpinned inputs** (`F-P1-008`). `jira-mcp-live-smoke` exposes
   `JIRA_CREDENTIALS` in the job environment to a range-based `pip install` and unversioned
   `apt-get` packages.
7. **Supply-chain documents drift** (`F-P2-011`, `F-P2-012`); see
   [Documentation Accuracy](#documentation-accuracy).

**Verified positive controls:** test tooling stays out of `requirements.txt` (`0` dev packages
in the production lock); the declaration parity is enforced by `tests/test_pyproject.py`; all
third-party actions are SHA-pinned and kept updatable by Dependabot; CI pins `uv` `0.11.31` in
the three lock jobs; the `otel` lock is current (report § 5, § 11.2, § 15.2).

## Dependency Inventory

As of `87155c13` (report § 5, `E-1`):

| Set | Direct | Exact `==` | Range | Lock | Locked pins |
| --- | ---: | ---: | ---: | --- | ---: |
| runtime | `11` | `9` | `2` | `requirements.txt` | `52` |
| `dev` | `10` | `0` | `10` | `requirements-dev.txt` | `49` |
| `otel` | `2` | `2` | `0` | `requirements-otel.txt` | `4` |
| build system | `1` | `0` | `1` (unbounded) | none | — |

### Production Dependencies

The `11` direct runtime dependencies (`pyproject.toml:15`–`27`, mirrored in `requirements.in`):

| Package | Constraint | Primary role |
| --- | --- | --- |
| PySide6 | `==6.11.1` | Qt GUI |
| requests | `==2.34.2` | Outbound HTTP |
| PyYAML | `==6.0.3` | YAML parsing |
| jinja2 | `==3.1.6` | Request templating |
| pydantic | `>=2.11,<3` | Models / settings |
| platformdirs | `==4.10.0` | Config paths |
| mcp | `>=1.27,<2` | MCP server SDK (pulls `starlette`, `uvicorn`, `httpx`, `pyjwt`, `jsonschema`, `sse-starlette`) |
| prometheus_client | `==0.25.0` | Default metrics |
| sseclient-py | `==1.9.0` | SSE response probe |
| cryptography | `==48.0.1` | Encryption at rest |
| keyring | `==25.7.0` | OS key store |

The `dev` extra declares `10` packages: `pytest`, `pytest-cov`, `pytest-timeout`, `flake8`,
`flake8-print`, `mypy`, `types-PyYAML`, `types-PySide6`, `pip-audit`, and `pip-licenses`. The
`otel` extra declares `opentelemetry-api` and `opentelemetry-sdk` (report § 7.2, § 9).

**Undeclared direct imports** (`F-P2-002`): `5` third-party modules are imported by `pypost/` at
module level but arrive only transitively: `starlette` (`6` files), `shiboken6` (`5`), `uvicorn`
(`4`), `httpx` (`3`), and `anyio` (`1`). An `mcp` release can therefore change the inbound HTTP
server without any line in this repository changing (report § 7.3). See
[mcp_integration.md](mcp_integration.md) for the MCP runtime architecture.

## Install Paths and Locks

Every install path resolves the `pyproject.toml` ranges; none reads a lock (report § 6.3):

| Path | Command | Reads a lock |
| --- | --- | --- |
| `make install` | `pip install -e ".[dev,otel]"` | no |
| `make venv-test` / `make venv-otel` | `pip install -e ".[dev]"` / `".[otel]"` | no |
| `7` CI install steps | `pip install -e ".[...]"` or `make install` | no |
| End user | `pip install -e ".[dev,otel]"` or a wheel | no |

The three locks are consumed only by the `check-lock*` gates, by `pip-audit -r requirements.txt`,
and by the license inventory name filter. No `make` target compares the installed environment
with a lock (`CG-6`).

Further lock facts as of `87155c13` (report § 6.1, § 6.4, § 6.5):

- The production lock gate is red as well as the dev gate (`PYPOST-1567` records only the dev
  gate). `make lock-dev` already uses `--upgrade`; `make lock` and `make lock-otel` do not.
- `tests/test_lockfile_verification.py` runs `make check-lock-dev`, so `make test` and
  `make check` need the network and go red whenever upstream moves.
- `platformdirs` is pinned `4.10.0` at runtime and `4.14.5` in the dev lock, so the two locks
  cannot be installed together; `certifi`, `charset-normalizer`, `idna`, and `urllib3` also
  differ.
- `backports-tarfile`, `importlib-metadata`, and `zipp` are needed only on older Pythons and carry
  no environment marker; `requires-python = ">=3.11"` has no upper bound.
- `.github/dependabot.yml` declares weekly `pip` and `github-actions` updates, but history shows
  `0` Dependabot-authored commits. The production lock was last refreshed manually in `2f713d72`
  (2026-08-19). A Dependabot bump of one side of the `pyproject.toml` / `requirements*` pair
  cannot merge alone (`F-P2-014`).

## Security Advisories

`make security-audit` scanned the `52` production-lock pins (report § 8, run on 2026-12-09):

| Package | Locked | Advisory IDs | Fix |
| --- | --- | ---: | --- |
| `certifi` | `2026.7.22` | `1` | `2026.10.18` |
| `cryptography` (direct `==`) | `48.0.1` | `3` | `49.0.0` / `50.0.0` |
| `mcp` | `1.29.0` | `5` | `1.30.0` / `2.2.0` |
| `pyjwt` (via `mcp`) | `2.13.0` | `15` | `2.14.0` / `2.15.0`; `PYSEC-2026-4146` none |
| `urllib3` (via `requests`) | `2.7.0` | `3` | `2.8.0` |

The full ID list is in report § 8. The `make` target prints no advisory description, so plausible
use in PyPost is unknown for all `27` IDs and they are graded as plausible (`CG-7`). Every
affected package is on a shipped runtime path.

**How the scan runs:**

| Context | Command |
| --- | --- |
| Local | `make security-audit` (runs its `install` prerequisite itself) |
| CI | Job `security-audit` in `.github/workflows/test.yml`: raw `pip-audit -r requirements.txt` |

The scanner is declared as `pip-audit>=2,<4` in the `dev` extra, a range that spans two majors,
and every install resolves that range. So local and CI runs can use different scanner versions;
`requirements-dev.txt` pins a version, but no install reads it (`F-P2-010`). The job fails when
known vulnerabilities are reported. Only the production lock is scanned: the `otel` overlay
(`4` pins), the `dev` set (`49`), the build backend, and the installed environment are not
(`F-P1-006`, `F-P2-008`, `CG-2`).

**Temporary exceptions (current process):** if an advisory has no fixed release, add
`pip-audit --ignore-vuln <ID>` to the CI step and document the rationale here; remove the ignore
when a patched version is available. There are `0` suppressions today. This process covers the
CI step only, because `make security-audit` takes no arguments (`F-P3-005`). `TD-6` replaces it
with one suppression file shared by `make` and CI and must update this paragraph when it lands.

## Optional Dependency Groups

As of `87155c13` (report § 9):

| Check | `otel` (user-installable) | `dev` (contributors and CI) |
| --- | --- | --- |
| Lock, gate exit | `requirements-otel.txt` (`4`), `0` | `requirements-dev.txt` (`49`), `2` |
| Installed from the lock | No | No |
| Advisory scan | None (`F-P1-006`) | None (`F-P2-008`) |
| License inventory | Not inventoried (`F-P2-009`) | Not inventoried (contributor-only) |

`opentelemetry-api` and `opentelemetry-sdk` are imported only behind a guard
(`pypost/core/metrics_otel.py`); whether OTel stays is decided in `PYPOST-1667`.

## License Notes

- **PyPost:** MIT (`LICENSE`). `pyproject.toml` uses the legacy `license = {text = "MIT"}` table,
  with no PEP 639 expression, `license-files`, classifiers, or project URLs (`F-P3-002`).
- **PySide6 family** (`PySide6`, `PySide6_Addons`, `PySide6_Essentials`, `shiboken6`): the
  package metadata states `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`. PyPost imports
  `QtWebSockets` from `PySide6_Addons` as well as modules from `PySide6_Essentials`.
- **`certifi`:** MPL-2.0 (weak, file-level copyleft).
- **Other dependencies:** permissive (`46` of `52` rows), with `1` dual permissive
  (`cryptography`).

Transitive license inventory: [`LICENSES/transitive.csv`](../../LICENSES/transitive.csv)
(PYPOST-809). Regenerate with `make generate-license-inventory`; `make check-license-inventory`
and the CI job `check-license-inventory` check it. The generator reads the **installed**
environment, so the gate fails on Python `3.13` (`backports-tarfile`, `importlib-metadata`, and
`zipp` are not installed there) and checks whatever versions the environment holds, not the lock
(`F-P1-005`). `10` rows use classifier text instead of SPDX identifiers (`F-P3-001`).

Distributor guidance for PySide6 is in [licensing.md](licensing.md), including its
[legal review gate](licensing.md#pre-binary-release-legal-review-gate-pypost-810) (PYPOST-810).
That page has its own open corrections, owned by `TD-11`, including the PySide6 license
expression and `PySide6_Addons`. The audit gives no legal opinion; its four open questions
(report § 10.2) are routed to `TD-11` (Q1, Q2), `TD-5` (Q3), and `TD-12` (Q4).

## CI and GitHub Actions

As of `87155c13` (report § 11):

- **Actions:** `28` `uses:` lines; all `24` third-party refs are pinned to full commit SHAs with
  version comments; `4` refer to the local composite action.
- **Lock jobs:** `check-lock`, `check-lock-dev`, and `check-lock-otel` run the `make` targets in
  CI with `uv` pinned to `0.11.31`. Production lock checking is not local-only.
- **Raw gate commands:** the `security-audit` and `check-license-inventory` jobs run raw
  commands after a `.[dev]` install on Python `3.11`, not the `make` targets; locally the license
  result differs (`F-P2-007`).
- **Token scope:** `1` of `10` jobs declares `permissions` (`contents: read`), and there is no
  workflow-level block (`F-P2-006`).
- **Unpinned inputs:** `pip install --upgrade pip` in `6` jobs and in the local `venv` recipe
  (`F-P2-004`); `8` unversioned `apt` packages in the composite action; `ubuntu-latest` ×`9` and
  `windows-latest` ×`1` runner images (`F-P2-005`).
- **Secret-bearing job:** `jira-mcp-live-smoke` sets `JIRA_CREDENTIALS` in the job-level `env`,
  so the range install and the `apt-get` step see it (`F-P1-008`).
- **Cache keys:** `cache-dependency-path` covers `pyproject.toml` and the requirement files, but
  the file list differs per job (`F-P3-004`).
- **Package data:** no CI job runs `make check-package-data` (`F-P1-007`; `PYPOST-1635` adds it).

## Packaging and Wheel Content

As of `87155c13` (report § 12):

- `[project.scripts]` defines `pypost`, `pypost-agent-ui-mcp`, and `pypost-daemon`.
- The explicit `packages` list has `19` entries. Of the `24` `pypost/` directories with tracked
  files, `6` are not listed: `ui/models`, `ui/views`, `ui/workers` (`PYPOST-1474`), and the
  `__init__`-less `ui/styles`, `ui/theme`, `ui/resources/icons`.
- From a clean wheel, `pypost` and `pypost-agent-ui-mcp` raise `ModuleNotFoundError` at start
  (`F-P0-006`); `pypost-daemon` is unaffected. The `.qss` stylesheets and the `10` icons are not
  package data either (`F-P2-001`).
- `check-package-data` checks `33` of `338` expected members, cannot see `__init__`-less
  directories or resources, and hard-codes `2` of `3` console scripts (`F-P1-007`).
- A local build reuses the git-ignored `build/` and `pypost.egg-info/` trees, which can put the
  missing modules into a local wheel that a clean build omits (`F-P2-013`).

## Build Reproducibility

Verdicts per path as of `87155c13` (report § 13):

| Path | Reproducible |
| --- | --- |
| Lock regeneration | No (index drift) |
| Developer install | No (ranges plus whatever `.venv` holds) |
| CI install | No (ranges resolved per run) |
| End-user install | No (ranges) |
| Local wheel build | No (unbounded `setuptools>=64`, stale `build/`) |
| Lock check in CI | For the resolver version only |

## Documentation Accuracy

`156` supply-chain claims were checked against the repository (report § 14, `E-6`):

| Document | Claims | Accurate | Inaccurate | Unverifiable | Owner |
| --- | ---: | ---: | ---: | ---: | --- |
| `doc/dev/dependencies_audit.md` | `57` | `32` | `15` | `10` | this refresh |
| `doc/dev/licensing.md` | `23` | `13` | `8` | `2` | `TD-11` |
| `doc/dev/setup.md` | `46` | `37` | `8` | `1` | `TD-11` |
| `doc/dev/testing.md` | `20` | `8` | `12` | `0` | `TD-11` |
| `README.md` | `3` | `3` | `0` | `0` | — |
| `requirements*.in` headers | `7` | `7` | `0` | `0` | — |

Until `TD-11` lands, the code, `Makefile`, and workflow are authoritative where `licensing.md`,
`setup.md`, or `testing.md` disagree with this page.

**Corrected on this page** (`F-P2-011`, claims `C-001`–`C-057`): the previous version said
`13` direct production dependencies (there are `11`); one unpinned direct dependency
`pydantic>=2.0` (there are `0` unbounded and `2` bounded ranges); direct dependencies pinned to
CI-tested versions (CI installs ranges); production lock verification "remains local-only" (CI
runs `make check-lock`); `make security-audit` "requires `make install` first" (it runs
`install` itself); `pip-audit` pinned in the `dev` extra and the same scanner version locally and
in CI (a range resolved at each install); runtime and dev dependencies installed from the locks
(no install reads a lock); a `dev` extra of `7` packages (it has `10`); PySide6 "LGPL-3.0" (the
metadata states a choice expression); `R-P3-005` presented as a `PYPOST-691` recommendation;
priority counts that did not match its own table; and "no Jira links" for the follow-ups. It also
gave no status for `R-P1-001` and `R-P2-004`–`R-P2-006`. The
[historical baseline](#historical-baseline-pypost-691) now scores all `12` follow-ups.

## Remediation Map

All items below are open. Each of the `34` active findings has exactly one owner: one of the
twelve Debt issues, or this Step 8 refresh (`F-P2-011`). Priorities follow the highest owned
severity (P0 Highest, P1 High, P2 Medium, P3 Low). Full scope and acceptance criteria are in
[ai-tasks/PYPOST-1620/60-tech-debt.md](../../ai-tasks/PYPOST-1620/60-tech-debt.md).

### Debt Issues

| Debt | Jira | Priority | SP | Findings |
| --- | --- | --- | ---: | ---: |
| `TD-1` | [PYPOST-1705](https://pypost.atlassian.net/browse/PYPOST-1705) | Highest | 5 | 6 |
| `TD-2` | [PYPOST-1706](https://pypost.atlassian.net/browse/PYPOST-1706) | Highest | 5 | 2 |
| `TD-3` | [PYPOST-1707](https://pypost.atlassian.net/browse/PYPOST-1707) | High | 13 | 4 |
| `TD-4` | [PYPOST-1708](https://pypost.atlassian.net/browse/PYPOST-1708) | High | 13 | 2 |
| `TD-5` | [PYPOST-1709](https://pypost.atlassian.net/browse/PYPOST-1709) | High | 8 | 3 |
| `TD-6` | [PYPOST-1710](https://pypost.atlassian.net/browse/PYPOST-1710) | High | 5 | 4 |
| `TD-7` | [PYPOST-1711](https://pypost.atlassian.net/browse/PYPOST-1711) | High | 5 | 4 |
| `TD-8` | [PYPOST-1712](https://pypost.atlassian.net/browse/PYPOST-1712) | High | 8 | 2 |
| `TD-9` | [PYPOST-1713](https://pypost.atlassian.net/browse/PYPOST-1713) | Medium | 5 | 2 |
| `TD-10` | [PYPOST-1714](https://pypost.atlassian.net/browse/PYPOST-1714) | Medium | 5 | 1 |
| `TD-11` | [PYPOST-1715](https://pypost.atlassian.net/browse/PYPOST-1715) | Medium | 5 | 1 |
| `TD-12` | [PYPOST-1716](https://pypost.atlassian.net/browse/PYPOST-1716) | Low | 2 | 2 |
| **Total** | `12` issues (`2` Highest, `6` High, `3` Medium, `1` Low) | | **79** | **33** |

`TD-3` (`PYPOST-1707`) and `TD-4` (`PYPOST-1708`), `13` SP each, are split candidates. `TD-3`:
lock-consuming installs with the cross-lock and install-matches-lock checks (about `8` SP), then
per-Python locks, `requires-python`, and hashes (about `5` SP). `TD-4`: offline lock gates with
`--upgrade` semantics and no network in `make test` (about `8` SP), then the scheduled currency
job with `deps-outdated` and Dependabot grouping (about `5` SP).

### Scope and Owned Findings

- `TD-1`, upgrade vulnerable runtime packages and refresh the production lock: `F-P0-001`–
  `F-P0-005`, `F-P1-001`.
- `TD-2`, ship every runtime module and resource in the wheel: `F-P0-006`, `F-P2-001`.
- `TD-3`, installs consume hashed, cross-consistent, per-Python locks: `F-P1-003`, `F-P2-003`,
  `F-P2-015`, `F-P2-016`.
- `TD-4`, redesign the lock gates and the update path: `F-P1-004`, `F-P2-014`.
- `TD-5`, lock-based license inventory for every shipped set: `F-P1-005`, `F-P2-009`,
  `F-P3-001`.
- `TD-6`, advisory coverage for every set, a pinned scanner, one suppression file: `F-P1-006`,
  `F-P2-008`, `F-P2-010`, `F-P3-005`.
- `TD-7`, harden CI inputs: `F-P1-008`, `F-P2-004`, `F-P2-005`, `F-P2-006`.
- `TD-8`, complete the wheel gate on a clean build: `F-P1-007`, `F-P2-013`.
- `TD-9`, run the supply-chain gates through `make` in CI: `F-P2-007`, `F-P3-004`.
- `TD-10`, declare the directly imported packages: `F-P2-002`.
- `TD-11`, correct the claims in `licensing.md`, `setup.md`, and `testing.md`: `F-P2-012`.
- `TD-12`, modernize the packaging metadata: `F-P3-002`, `F-P3-003`.
- **Step 8 refresh of this page:** `F-P2-011`, resolved by this version.

**Suggested order:** the `TD-6` suppression file (its first deliverable) together with `TD-1`,
which needs it for `PYSEC-2026-4146`; `TD-2` with or right after `PYPOST-1474`, then `TD-8`;
`TD-4`, then `TD-3`; `TD-7`; the rest of `TD-6`, `TD-5`, then `TD-9`; `TD-10`, `TD-12`, and
`TD-11` last (`60-tech-debt.md`).

**Cross-referenced existing keys** (not re-ticketed): `PYPOST-1474`, `PYPOST-1567`,
`PYPOST-1385`, and `PYPOST-1635` partly cover `F-P0-006`, `F-P1-004`, `F-P1-007`, and
`F-P2-007`; the `TD-*` items cover only the delta. Jira links on this page are limited to the
table above, matching the open audit-summary link convention (`PYPOST-1702`).

### Capability Gaps

No `make` target exists for these checks, so the audit recorded them as
`Unverifiable — no make target`, except `CG-3` (inspection only) and `CG-7` (`unknown`, graded
plausible) (report § 17.2). Target names are indicative.

| Gap | Missing check | Proposed target | Owner |
| --- | --- | --- | --- |
| `CG-1` | Latest release and end of support per package | `make deps-outdated` | `TD-4` |
| `CG-2` | Scan of `dev`, `otel`, build backend, install | `make security-audit-all` | `TD-6` |
| `CG-3` | Unused and undeclared dependency gate | `make check-deps-usage` | `TD-10` |
| `CG-4` | Wheel member list, built `METADATA`, wheel comparison | `make wheel-inventory` | `TD-8` |
| `CG-5` | SBOM generation | `make sbom` | `TD-5` |
| `CG-6` | Installed environment matches the lock | `make check-install-lock` | `TD-3` |
| `CG-7` | Advisory description and affected functions | `security-audit` detail | `TD-6` |
| `CG-8` | Versions of `uv`, `pip`, `pip-audit`, `pip-licenses` | `make tool-versions` | `TD-9` |

## How to Re-run the Audit

The method is written down in
[ai-tasks/PYPOST-1620/20-architecture.md](../../ai-tasks/PYPOST-1620/20-architecture.md) and
report § 4. Run every repository command through `make` (`AGENTS.md`):

```bash
# Offline (no install beyond the existing .venv stamps)
make help                     # real target list
make lint                     # test lint, flake8, gated Markdown checks
make typecheck                # mypy baseline gate
make verify-ai-tasks          # ai-tasks artifact baseline

# Network: package index (check-lock* also need uv on PATH)
make test                     # fast suite; its lock test runs make check-lock-dev
make check-lock               # fresh resolution of requirements.in vs requirements.txt
make check-lock-dev
make check-lock-otel
make check-package-data       # builds a wheel with isolated build dependencies

# Network and install: these run their make install prerequisite
make security-audit           # package index and advisory service
make check-license-inventory  # passes only where every lock entry installs (CI Python 3.11)
```

Notes for a re-run:

- `test`, `lint`, `typecheck`, and `check-package-data` install only when the `.venv` stamps are
  older than `pyproject.toml`; the audit ran them while the stamps were current.
- Read the `check-lock*` message, not the exit code: `make` returns `2` both for a stale lock and
  for a failed compile.
- `check-package-data` reuses the git-ignored `build/` tree, so its result describes a clean
  build only when that tree is absent (`F-P2-013`).
- Do not run the regeneration targets (`lock`, `lock-dev`, `lock-otel`,
  `generate-license-inventory`) during an audit; they rewrite tracked files.
  `check-lock-all` only chains four of the targets above.
- The checks in [Capability Gaps](#capability-gaps) have no target. Record them as
  `Unverifiable — no make target`, never replace them with a raw tool or a direct query to PyPI or
  OSV. The audit scanners `S-1`–`S-8` are not repository tooling; their sources are kept verbatim
  in report appendix `G`.

After a re-run, score each open item with the four-state delta rubric (Resolved, Partially
resolved, Regressed, Not addressed) from the current repository, not from Jira status, and refresh
this page.

## Historical Baseline (PYPOST-691)

**This section is a point-in-time record.** The `PYPOST-691` figures below are the values of
2026-06-12. They do not describe the current repository; the right-hand column gives the
`PYPOST-1620` value as of `87155c13` (report § 15.3).

| Measure | `PYPOST-691` | As of `87155c13` |
| --- | --- | --- |
| Direct runtime dependencies | `15` | `11` |
| Pinned direct (exact or bounded) | `1` (`pydantic>=2.0`, lower bound only) | `11` (`9` exact, `2` bounded ranges) |
| Dev packages declared | `4` (unpinned, in Makefile and CI) | `10` (ranges, one declaration) |
| Optional extras | `0` | `2` (`dev`, `otel`) |
| Lock files / pins | `0` | `3` / `105` |
| `pyproject.toml` | No | Yes (setuptools, `3` scripts) |
| CI jobs | `2` | `10` |
| Supply-chain CI gates | `0` | `5` |
| Advisory scanners | `0` | `1` (production lock only) |
| Dependabot ecosystems | `0` | `2` |
| SHA-pinned `uses:` | `0` | `24` of `24` third-party |
| License inventory rows | `0` | `52` |

In June 2026, `PYPOST-691` found an unlocked dependency set with `14` of `15` direct
dependencies unpinned (only `pydantic>=2.0` had a lower bound), no CVE scanning, no Dependabot,
unpinned GitHub Actions, and no `pyproject.toml`. It recommended bounding `mcp<2` before a
deliberate SDK v2 migration; that bound now exists. It raised twelve follow-ups (`2` P1, `6` P2,
`4` P3), tracked as `PYPOST-777`–`PYPOST-788`. `PYPOST-809` (transitive license inventory)
handled the unticketed finding `L-003`; it was not a `PYPOST-691` recommendation.

### PYPOST-691 Follow-up Scorecard

States were decided by current repository evidence, not by Jira status; all `12` keys are Done in
Jira (report § 15.1).

| Item | Jira | Topic | State | Residual owner |
| --- | --- | --- | --- | --- |
| `R-P1-001` | `PYPOST-777` | Pin direct deps, `mcp<2` | Resolved | — |
| `R-P1-002` | `PYPOST-778` | CVE scan in CI | Partially resolved | `TD-1`, `TD-6` |
| `R-P2-001` | `PYPOST-779` | Adopt a lock | Regressed | `TD-3` |
| `R-P2-002` | `PYPOST-780` | Pinned dev deps | Regressed | `TD-3`, `TD-6` |
| `R-P2-003` | `PYPOST-781` | Dependabot | Partially resolved | `TD-4` |
| `R-P2-004` | `PYPOST-782` | Align `pydantic` | Resolved | — |
| `R-P2-005` | `PYPOST-783` | Drop redundant `starlette`/`uvicorn` | Resolved | (`TD-10`, new) |
| `R-P2-006` | `PYPOST-784` | SHA-pin actions | Resolved | — |
| `R-P3-001` | `PYPOST-785` | `pyproject.toml` | Regressed | `TD-2` |
| `R-P3-002` | `PYPOST-786` | Document PySide6 LGPL | Partially resolved | `TD-11` |
| `R-P3-003` | `PYPOST-787` | OTel optional extra | Resolved | — |
| `R-P3-004` | `PYPOST-788` | Refresh `setup.md` list | Resolved | — |

Tally: `6` Resolved, `3` Partially resolved, `3` Regressed, `0` Not addressed.

Regressions: `R-P2-001` and `R-P2-002` regressed when `021ae9a9` (`PYPOST-806`) switched every
install from the locks to `pyproject.toml` ranges. `R-P3-001` regressed when `eddb7198`
(`PYPOST-1348`) replaced namespace package discovery with an explicit list that drops
`pypost/ui/styles` and `pypost/ui/theme`. `R-P2-005` is resolved as written, but the code still
imports `starlette` and `uvicorn` directly (`F-P2-002`).

Re-checked `PYPOST-691` findings (report § 15.2): `D-003` and `V-003` are Resolved; `V-002`,
`L-003`, and `M-002` are Partially resolved (the `cryptography` pin is now vulnerable, the
inventory gate is red on `3.13`, and `pyjwt` arrives through `mcp`); `D-001`, `M-003`, `L-001`,
`A-003`, and `A-004` still hold.

## Related Work

- [PYPOST-89](../../ai-tasks/PYPOST-89/60-review.md) — CI workflow; Actions SHA pinning note
- [PYPOST-311](../../ai-tasks/PYPOST-311/) — Pip cache keyed on `requirements.txt`
- [PYPOST-434](../../ai-tasks/PYPOST-434/10-requirements.md) — No `pyproject.toml` at the time
- [PYPOST-579](../../ai-tasks/PYPOST-579/00-roadmap.md) — OpenTelemetry deps added

## Related Audits

Sibling Code Audit summaries — hub:
[documentation_audit.md § Code Audit Hub](documentation_audit.md#code-audit-hub).

- [Architecture and Package Boundary Audit (PYPOST-684 / PYPOST-1613)](architecture_audit.md)
- [Security and Secrets Handling Audit (PYPOST-685 / PYPOST-1614)](security_audit.md)
- [Test Coverage and Quality Audit (PYPOST-686 / PYPOST-1615)](test_audit.md)
- [Code Quality and Maintainability Audit (PYPOST-687 / PYPOST-1616)](maintainability_audit.md)
- [Observability and Logging Audit (PYPOST-688 / PYPOST-1617)](observability_audit.md)
- [Performance and Scalability Audit (PYPOST-689 / PYPOST-1618)](performance_audit.md)
- [Documentation and ADR Alignment Audit (PYPOST-690 / PYPOST-1619)](documentation_audit.md)
