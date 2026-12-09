# PYPOST-1620: Audit — dependencies and supply chain

## Research

### Audit scope and authoritative baselines

`PYPOST-1620` is a **strictly read-only, evidence-based audit** of PyPost's dependency
declarations, locks, advisories, licenses, packaging, build reproducibility, CI supply-chain
hygiene, and supply-chain documents, measured against `PYPOST-691`. Per
[10-requirements.md](10-requirements.md) (`AC-15`, Explicit Non-Goals), no file under `pypost/`,
`examples/`, `tests/`, `scripts/`, `Makefile`, `pyproject.toml`, `requirements*.in`,
`requirements*.txt`, `LICENSES/`, `LICENSE`, `.github/`, `ai-tasks-artifacts-baseline.json`, or any
other `ai-tasks/` folder is modified, and `doc/` is edited only in Step 8 (three named documents).

This document is the "architecture" of the audit: phases, the ordered `make` run plan, read-only
scanners, record schemas, the verdict vocabulary, the severity and delta rubrics, the capability
gap ledger, the dedupe and Jira query ledger, the report layout, and an explicit Step 3 decision.
It mirrors the accepted [PYPOST-1619/20-architecture.md](../PYPOST-1619/20-architecture.md) and
[PYPOST-1618/20-architecture.md](../PYPOST-1618/20-architecture.md): numbered phases, numbered
methods `M-n`, guarded scanners outside the repository pasted verbatim into the report appendix,
a criteria-only severity rubric with tie rules, a four-state delta rubric with precedence, and a
Jira query ledger that the orchestrator runs (Step 4 makes no Jira calls).

The difference from the siblings: this story **does** run network and `install`-dependent
supply-chain targets (`check-lock*`, `check-package-data`, `security-audit`,
`check-license-inventory`), because the Jira description names them. Their side effects are
contained by the run order, the stamp guard, and a `git status` capture around every one of them
(`AC-12`).

| Reference | Role in `PYPOST-1620` |
| --- | --- |
| [10-requirements.md](10-requirements.md) | Approved requirements (`FR-1`–`FR-14`, `AC-1`–`AC-15`); the only design input |
| [ai-tasks/PYPOST-691/30-audit-report.md](../PYPOST-691/30-audit-report.md) | Historical snapshot (`2026-06-12`, `350` lines): findings `P-001`–`P-005`, `D-001`–`D-003`, `M-001`–`M-003`, `V-001`–`V-003`, `L-001`–`L-003`, `A-001`–`A-004`, `O-001`; recommendations table `:310`–`:323` |
| [ai-tasks/PYPOST-691/20-architecture.md](../PYPOST-691/20-architecture.md) | Its rubric (`:116`): "P1 = breaking upgrades or missing CVE gate; P2 = reproducibility/automation; P3 = hygiene/docs" |
| [ai-tasks/PYPOST-691/60-tech-debt.md](../PYPOST-691/60-tech-debt.md) | `12` follow-ups `R-P1-001`–`R-P3-004`; the key mapping used here is the one in [10-requirements.md](10-requirements.md) (`Jira:` lines of `R-P1-002`, `R-P2-006` sit under the next heading) |
| [doc/dev/dependencies_audit.md](../../doc/dev/dependencies_audit.md) | Living summary (`151` lines, last changed `2026-07-15`); `FR-10` target and Step 8 rewrite |
| `Makefile` | Install, lock, gate recipes (line numbers below) |
| `.github/workflows/test.yml`, `.github/actions/install-qt-egl-runtime/action.yml`, `.github/dependabot.yml` | CI surface for `FR-7` |
| `scripts/check_package_data.py`, `scripts/generate_license_inventory.py` | Gate implementations for `FR-8` and `FR-6` |
| `ai-tasks/PYPOST-1613/`–`ai-tasks/PYPOST-1619/` | Sibling findings and key boundary |
| `/home/.claude/skills/_shared/failing-tests-triage.md` | Failing-test triage rule (`AC-13`) |

### Cross-audit coordination boundaries (`PYPOST-1612`)

Every key below comes from the coordination table of [10-requirements.md](10-requirements.md).
Step 4 re-reads the sibling `60-tech-debt.md` files locally; open-issue status is confirmed only by
the orchestrator through the Jira query ledger.

| Source | Keys (cross-reference only) | Owned by `PYPOST-1620` | Phase |
| --- | --- | --- | --- |
| `PYPOST-1613` (architecture) | `PYPOST-1621`–`PYPOST-1626`; `PYPOST-1621` decouples non-Qt `pypost/core` from PySide6 | Dependency footprint of the daemon only as context | 3, 14 |
| `PYPOST-1614` (security) | `PYPOST-1627`–`PYPOST-1634`; excluded third-party CVE and license scanning | **All** advisory and license scanning (`FR-4`, `FR-6`) | 6, 8 |
| `PYPOST-1615` (testing) | `PYPOST-1635`–`PYPOST-1645`; `PYPOST-1635` (broken `make-install-smoke`, local vs CI gaps), `PYPOST-1640` (`uv pip compile` in the fast suite), `PYPOST-1644` (suite bloat) | Supply-chain gate parity not named in `PYPOST-1635` | 0, 9 |
| `PYPOST-1616` (code quality) | `PYPOST-1646`–`PYPOST-1657` | Nothing deferred | 14 |
| `PYPOST-1617` (observability) | `PYPOST-1658`–`PYPOST-1669`; `PYPOST-1667` wire or retire the OTel backend | `otel` extra lock, advisory, license coverage | 7 |
| `PYPOST-1618` (performance) | `PYPOST-1678`–`PYPOST-1693` | Nothing deferred | 14 |
| `PYPOST-1619` (documentation) | `PYPOST-1694`–`PYPOST-1704`; `PYPOST-1699` Markdown link and format gates, `PYPOST-1698` contributor workflow, `PYPOST-1704` artifact verifier | **Content accuracy** of the supply-chain documents (`FR-10`) | 12 |
| Open issues | `PYPOST-1474` (setuptools packages `models`, `views`, `workers`), `PYPOST-1385` (dynamic console-script parsing), `PYPOST-1567` (`check-lock-dev` drift), `PYPOST-1270`–`PYPOST-1277` (binary distribution), `PYPOST-1307` (raw script calls in docs) | Different defects only (different file, set, gate, or failure mode) | 4, 8, 10, 12 |

### Verified repository and tooling inventory (Step 2 snapshot, `2026-12-09`)

Every number below was produced in this step at commit `87155c13` with read-only commands
(`git ls-files`, `git log`, `git check-ignore`, `grep`, `sed`, `wc`, `ls`), with `python3 -I`
one-liners that only read `pyproject.toml`, `requirements*.in`, and `LICENSES/transitive.csv`
(`tomllib`, `csv`), and with one throwaway probe run as `timeout 60 python3 -I -B import_probe.py
/home/src` from `/tmp/claude-501/s/111847176385/scratchpad/p1620/probe/` (top-level third-party
imports per tree, `ast` only, no network). No `make` target was run in Step 2 except the
end-of-step gates. The numbers are prototypes, not evidence: Step 4 recounts them with the
scanners `S-1`–`S-8` and reports its own values; Step 2 to Step 4 drift is reported, not hidden.

#### 1. Declarations

| Set | Declared in | Entries | Pin style | Notes |
| --- | --- | ---: | --- | --- |
| Runtime | `pyproject.toml:15`–`27` = `requirements.in` | 11 | `9` exact, `2` compatible ranges (`pydantic>=2.11,<3`, `mcp>=1.27,<2`) | `requirements.in:12` comments that `starlette` and `uvicorn` come transitively through `mcp` |
| `dev` extra | `pyproject.toml:30`–`41` = `requirements-dev.in` | 10 | All compatible ranges (`pip-audit>=2,<4` spans two majors) | |
| `otel` extra | `pyproject.toml:42`–`45` = `requirements-otel.in` | 2 | Exact | |
| Build system | `pyproject.toml:2` | 1 | Open range `setuptools>=64` | No lock, no inventory, no scan |
| Python | `pyproject.toml:11` | — | `requires-python = ">=3.11"` (no upper bound) | `[tool.mypy] python_version = "3.11"` (`:75`) |

The three `requirements*.in` files list exactly the `pyproject.toml` entries in the same order
(`tomllib` comparison: `True`, `True`, `True`). Project license: `pyproject.toml:10`
`license = { text = "MIT" }`; version is dynamic from `pypost.version.__version__` (`:72`).

#### 2. Locks

| Lock | Header command | Pins | Hashes | Last change |
| --- | --- | ---: | ---: | --- |
| `requirements.txt` | `uv pip compile requirements.in -o requirements.txt --python-version 3.11` | 52 | 0 | `2f713d72` `2026-08-19` |
| `requirements-dev.txt` | `uv pip compile requirements-dev.in -o requirements-dev.txt --python-version 3.11` | 49 | 0 | `801d2803` `2026-11-09` |
| `requirements-otel.txt` | `uv pip compile requirements-otel.in -o requirements-otel.txt --python-version 3.11` | 4 | 0 | `3bb6daad` `2026-07-14` |

- `97` distinct normalized package names across the three locks (`52 + 49 + 4 = 105` pins).
- Production and dev locks share `7` packages; `5` disagree: `certifi` `2026.7.22` / `2026.10.23`,
  `charset-normalizer` `3.5.1` / `3.5.2`, `idna` `3.19` / `3.20`, `platformdirs` `4.10.0` /
  `4.14.5`, `urllib3` `2.7.0` / `2.8.0`. The OTel lock shares `typing-extensions` `4.16.0` with the
  production lock, same version.
- `platformdirs` is a **direct exact pin** (`==4.10.0`) of the runtime set, but the dev lock pins
  `4.14.5`. Every install of `.[dev]` installs the runtime pins too, so the dev lock describes an
  environment that no install path can produce (candidate `FR-1` / `FR-2` finding).

#### 3. `make` recipes that matter

| Target | `Makefile` | What it does | Network | Writes |
| --- | --- | --- | --- | --- |
| venv marker | `:34`–`38` | `python -m venv`, `ensurepip --upgrade`, **`pip install --upgrade pip`** (unpinned) | Yes | `.venv/` |
| `venv-test`, `venv-otel` | `:40`–`50` | `pip install -e ".[dev]"` / `".[otel]"` when the stamp is older than `pyproject.toml` or `.venv/.initialized-3.13` (`:44`, `:48`) | Yes, only when stale | `.venv/`, stamps |
| `install` | `:52`–`54` | `pip install -e ".[dev,otel]"` from **ranges**, touches both stamps | Yes | `.venv/`, `pypost.egg-info/` |
| `lock`, `lock-otel` | `:56`–`57`, `:121`–`122` | `uv pip compile` into the committed lock (existing pins used as preferences) | Yes | Tracked lock (**never run**) |
| `lock-dev` | `:88`–`90` | Same, **with `--upgrade`** | Yes | Tracked lock (**never run**) |
| `check-lock`, `check-lock-dev`, `check-lock-otel` | `:59`–`86`, `:92`–`119`, `:124`–`151` | Compile into `requirements*.txt.check` (a **new** file, so no preferences: a fresh resolution), retry `3` times, compare bodies after the `2`-line header; exit `2` = compile failed after `3` attempts, exit `1` = stale | Yes | `*.check`, `*.body` in the repository root, deleted on exit |
| `check-lock-all` | `:153` | Chains the three checks and `check-license-inventory` | Yes | **Not run** (`AC-12`) |
| `test` | `:164`–`173` | Parallel runner, `-m "not slow"`; `tests/test_lockfile_verification.py:46`–`49` runs `make check-lock-dev` in the repository root with a `45` s timeout | Yes (that test) | `*.check`, `*.body` (transient) |
| `check-package-data` | `:175`–`181` | `pip wheel --no-deps` into a `mktemp -d` directory deleted by `trap`, then `scripts/check_package_data.py` | Yes (isolated build fetches `setuptools>=64`) | `build/`, `pypost.egg-info/` |
| `security-audit` | `:253`–`254` | `install`, then `.venv/bin/pip-audit -r requirements.txt` | Yes (install + advisory service) | `.venv/` |
| `check-license-inventory` | `:265`–`266` | `install`, then `scripts/generate_license_inventory.py --check` | Yes (install) | `.venv/` |

`*.check` and `*.body` are **not** git-ignored, so a leftover shows up in `git status`; `build/`,
`*.egg-info/`, `.venv`, and `/core` are ignored (`.gitignore:7`, `:20`, `:39`, `:70`).

Gate semantics found by reading the code:

- `check-lock*` compare the committed lock with a **fresh** resolution. Per the uv documentation
  (External guidance) an existing output file supplies preferences, but the check writes to a new
  `.check` file, so any new upstream release inside a range or of a transitive package makes the
  check fail with exit `1` until someone re-locks. This is the cause class behind `PYPOST-1567`;
  whether it affects more than the dev lock is a Phase 4 question.
- `generate_license_inventory.py --check` runs `pip-licenses` over the **installed** `.venv`
  (`:56`–`71`), keeps the rows whose names are in `requirements.txt` (`:74`–`91`), and compares
  the text with the committed CSV (`:112`–`118`). Its `Version` column is the installed version,
  so the gate measures the environment that `install` produced from ranges on the local Python, not
  the lock.
- `check_package_data.py` requires every `pypost/**/__init__.py` plus the bundled example files
  (`:13`–`34`) and the two hard-coded console scripts `pypost`, `pypost-daemon` (`:57`–`60`). It
  never checks directories without `__init__.py`, non-Python resources under `pypost/`,
  `pypost-agent-ui-mcp`, or `METADATA`. Because `pypost/ui/models/__init__.py`,
  `views/__init__.py`, and `workers/__init__.py` exist but their packages are not listed, the gate
  is expected to **fail** at `87155c13` (`PYPOST-1474`); Step 4 records the real result.
- `security-audit` scans only `requirements.txt` (the lock), not the installed environment and
  not the dev or OTel lock.

#### 4. CI (`.github/workflows/test.yml`, `521` lines, last change `bb629de7` `2026-11-08`)

Triggers: `push` and `pull_request` on all branches, `workflow_dispatch` (`:3`–`8`). No
workflow-level `permissions`, no `concurrency`, no `pull_request_target`.

| Job | Line | Runner | `permissions` | Install source | Supply-chain gate | Secrets |
| --- | ---: | --- | --- | --- | --- | --- |
| `jira-mcp-live-smoke` | 11 | `ubuntu-latest` | `contents: read` | `pip install -e ".[dev,otel]"` (`:43`) | — | `JIRA_CREDENTIALS`, environment `jira-live-smoke` (dispatch on `master` only) |
| `test` (3.11, 3.13) | 95 | `ubuntu-latest` | — | upgrade pip (`:127`), `.[dev,otel]` (`:130`) | Raw `flake8` and doc scripts (`:132`–`136`), raw `pytest` (`:138`–`148`) | — |
| `make-install-smoke` | 250 | `ubuntu-latest` | — | upgrade pip (`:277`), `.[dev]` (`:280`) | Raw `pytest tests/test_makefile.py -m slow` | — |
| `agent-e2e` | 286 | `ubuntu-latest` | — | upgrade pip (`:311`), `make install` (`:315`) | — | — |
| `security-audit` | 344 | `ubuntu-latest` | — | upgrade pip (`:363`), `.[dev]` (`:366`) | **Raw** `pip-audit -r requirements.txt` (`:369`) | — |
| `check-license-inventory` | 379 | `ubuntu-latest` | — | upgrade pip (`:398`), `.[dev]` (`:401`) | **Raw** `python scripts/generate_license_inventory.py --check` (`:404`) | — |
| `check-lock` | 414 | `ubuntu-latest` | — | `setup-uv` `0.11.31` (`:424`) | `make check-lock` (`:427`) | — |
| `check-lock-dev` | 436 | `ubuntu-latest` | — | `setup-uv` `0.11.31` (`:446`) | `make check-lock-dev` (`:449`) | — |
| `check-lock-otel` | 458 | `ubuntu-latest` | — | `setup-uv` `0.11.31` (`:468`) | `make check-lock-otel` (`:471`) | — |
| `windows-process-stop` | 480 | `windows-latest` | — | upgrade pip (`:504`), `.[dev,otel]` (`:507`) | — | — |

- Third-party actions: `actions/checkout@11bd7190… # v4.2.2`, `actions/setup-python@0b93645e… #
  v5.3.0`, `actions/upload-artifact@ea165f8d… # v4.6.2`, `astral-sh/setup-uv@11f9893b… # v8.3.2`;
  all full SHAs with version comments. Local composite action `install-qt-egl-runtime` runs
  `sudo apt-get update` and installs `8` unversioned apt packages.
- `cache: pip` keyed on `pyproject.toml` and all six requirement files (for example `:117`–`124`).
- **No CI job runs `check-package-data`** (`grep -c` = `0`), and none runs `test-slow`.
- `.github/dependabot.yml`: `pip` and `github-actions`, directory `/`, weekly, limit `5`, label
  `dependencies`, no `groups`, no `ignore`.

#### 5. License inventory (`LICENSES/transitive.csv`)

Header `Name,Version,License,URL`; `52` rows, last change `2f713d72` `2026-08-19`. License strings:
`MIT` `22`, `BSD-3-Clause` `10`, `MIT License` `5`, `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`
`4` (`PySide6`, `PySide6_Addons`, `PySide6_Essentials`, `shiboken6`), `BSD License` `2`,
`Apache-2.0` `2`, `Mozilla Public License 2.0 (MPL 2.0)` `1` (`certifi`), `MIT-0` `1`,
`Apache-2.0 OR BSD-3-Clause` `1`, `Apache-2.0 AND BSD-2-Clause` `1`, `Apache Software License`
`1`, `Apache Software License v2` `1`, `PSF-2.0` `1`. Classifier-style values (`MIT License`,
`BSD License`, `Apache Software License`, the MPL text) are the data-quality candidates for `FR-6`.

#### 6. Usage (`import_probe.py`, top-level third-party imports)

| Tree | Third-party top-level modules (files) |
| --- | --- |
| `pypost/` | `PySide6` 137, `pydantic` 17, `yaml` 12, `mcp` 9, `platformdirs` 6, `starlette` 6, `shiboken6` 5, `requests` 4, `uvicorn` 4, `httpx` 3, `jinja2` 3, `cryptography` 2, `prometheus_client` 2, `anyio` 1, `keyring` 1, `opentelemetry` 1, `sseclient` 1 |
| `scripts/` | `PySide6`, `_pytest`, `cryptography`, `requests`, `yaml` |
| `tests/` | `pytest` 523, `PySide6` 182, plus the runtime modules |

All `11` runtime dependencies are imported by `pypost/` (`yaml` → `PyYAML`, `sseclient` →
`sseclient-py`). The `5` undeclared direct uses (`anyio`, `httpx`, `starlette`, `uvicorn`,
`shiboken6`) match Step 1. `PySide6` submodules imported by `pypost/`: `QtCore`, `QtGui`,
`QtWidgets`, `QtNetwork`, `QtWebSockets`, `QtTest`.

#### 7. Packaging surface

| Directory under `pypost/` | `__init__.py` | Tracked files | In `packages` | Runtime use |
| --- | --- | ---: | --- | --- |
| `pypost/ui/models` | Yes | 3 | No (`PYPOST-1474`) | Imported |
| `pypost/ui/views` | Yes | 2 | No (`PYPOST-1474`) | Imported |
| `pypost/ui/workers` | Yes | 3 | No (`PYPOST-1474`) | Imported |
| `pypost/ui/styles` | No | 5 (`3` `.py`, `main.qss`, `ui_tokens.qss`) | No | `main_window.py:31` imports `style_manager`; `style_manager.py:49`, `:62` glob `*.qss`; `ui_tokens` imported by `8` modules |
| `pypost/ui/theme` | No | 1 (`json_syntax_theme.py`) | No | `tabs_presenter.py:78`, `json_highlighter.py:7` |
| `pypost/ui/resources/icons` | No | 10 `.svg` | No | `main_window.py:188`, `style_manager.py:50`, `:85`–`86` |

`[tool.setuptools] packages` lists `19` packages (`pyproject.toml:53`–`60`); `24` directories under
`pypost/` hold tracked files; `package-data` exists only for `pypost.bundled_examples`
(`:65`–`69`, `17` tracked files under `examples/`). `[project.scripts]` has `3` entry points
(`:47`–`50`).

#### 8. `PYPOST-691` landed-fix evidence (`git log --grep`)

| Key | Commits | First commit | Note |
| --- | ---: | --- | --- |
| `PYPOST-777`–`PYPOST-782`, `PYPOST-784`–`PYPOST-788` | 1 each | `2026-07-14` (`3efd15f9`, `2add0665`, `155e6c98`, `3ec1c6a5`, `9a8c0447`, `d6b2e9c0`, `dceb4df7`, `cc61bbf3`, `1b0db1b4`, `3bb6daad`, `3069090c`) | |
| `PYPOST-783` | 0 | — | The `starlette`/`uvicorn` comment entered with `155e6c98` (`PYPOST-779`) (`git log -S`); the delta method must allow landed evidence under another key |
| `PYPOST-805`, `806`, `809`, `810`, `927`, `984`, `997`, `998`, `1397` | 1–2 each | `2026-07-14` to `2026-11-09` | Later supply-chain keys |
| `PYPOST-1474`, `1385`, `1567` | 0 | — | Open |

#### 9. Tooling and environment

| Item | Verified state |
| --- | --- |
| `td-log` | `/usr/local/bin/td-log` |
| Python | System `python3` `3.13.5` → stamp names `*-3.13` (`Makefile:13`, `:19`–`21`); locks target `3.11` (`LOCK_PYTHON_VERSION ?= 3.11`, `:14`) |
| Venv stamps | `.venv/.initialized-3.13` `2026-10-10`; `.venv/.venv-test-3.13` and `.venv/.venv-otel-3.13` `2026-12-04`; `pyproject.toml` `2026-10-15` → the stamp guard holds, so `test`, `lint`, `typecheck`, `verify-ai-tasks`, `check-package-data` install nothing |
| `uv` | `Makefile:16` prefers `uv` on `PATH` (`/usr/local/bin/uv`) over `.venv/bin/uv`; `.venv` has `uv-0.11.31.dist-info`. The version of `/usr/local/bin/uv` is not known: reading it needs a raw `uv --version` call, which `AC-12` forbids (CI pins `0.11.31`) |
| Installed tools (`ls .venv/lib/python3.13/site-packages`) | `pip-26.2.1`, `pip_audit-2.10.1`, `pip_licenses-5.5.5`, `uv-0.11.31` dist-info directories |
| Working tree | Untracked `ai-tasks/PYPOST-1620/` and `ai-tasks/sprint-2129/` only |
| Last baseline run (`PYPOST-1619`, `4727e37c`) | `make test` exit `2`; `14` failing files; `test_lockfile_verification.py` failed because `make check-lock-dev` exited **`2`** (compile failed), not `1` (drift) — `ai-tasks/PYPOST-1619/60-tech-debt.md` "Pre-Existing Test Failures" |

#### 10. Step 1 indicator reconciliation

| Step 1 indicator | Step 2 verified | Note |
| --- | --- | --- |
| `11` runtime (`9` exact, `2` ranges), `10` dev ranges, `2` OTel exact | Same | Exact; build system `setuptools>=64` added |
| Locks `52` / `49` / `4`, `0` hashes | Same | Exact; `97` distinct names |
| `5` packages disagree between production and dev locks | Same `5` | `platformdirs` is a direct exact pin (new observation) |
| `7` CI install steps, all from ranges | `6` `pip install -e` + `make install` | Exact |
| `10` jobs, `4` SHA-pinned actions, `1` job with `permissions`, `6` unpinned `pip` upgrades | Same | Exact |
| `52` license rows, `4` PySide6-family, `1` MPL-2.0, `MIT` vs `MIT License` | Same | Exact; `13` distinct license strings |
| `5` undeclared direct imports | Same | Exact |
| `19` listed packages; `models`, `views`, `workers`, `styles`, `theme`, `resources/icons` missing | Same | Exact |
| `check-package-data` checks only examples and entry points | It also requires every `pypost/**/__init__.py` | Refined: it should catch `PYPOST-1474`; it cannot see `__init__`-less directories |

### External guidance (web research)

- **uv preferences and hashes.** uv honors versions pinned in an existing output file unless
  `--upgrade` is given; `--upgrade-package` upgrades one package; `--generate-hashes` writes
  hashes. A check that writes to a new file therefore performs a fresh resolution. Sources:
  [uv pip compile documentation](https://docs.astral.sh/uv/pip/compile/),
  [pip-tools pip-compile reference](https://pip-tools.readthedocs.io/en/stable/reference/pip-compile/).
- **Token permissions.** `permissions` can be set at workflow level for all jobs and overridden
  per job; the default token scope is a repository or organization setting (permissive or
  restricted), which is not visible from the tree. Sources:
  [GitHub: controlling permissions for GITHUB_TOKEN](https://docs.github.com/en/enterprise-server@3.13/actions/how-tos/writing-workflows/choosing-what-your-workflow-does/controlling-permissions-for-github_token),
  [GitHub Well-Architected: securing Actions workflows](https://wellarchitected.github.com/library/application-security/recommendations/actions-security/).
- **pip-audit.** `-r` audits a requirements file; `--require-hashes` is implied when the file
  has hashes; `--ignore-vuln <id>` is the suppression mechanism (repeatable), so suppressions are
  found by searching for `--ignore-vuln` in the `Makefile` and CI. Sources:
  [pip-audit on PyPI](https://pypi.org/project/pip-audit/),
  [pip-audit changelog](https://www.github.com/pypa/pip-audit/blob/main/CHANGELOG.md).
- **Qt for Python LGPL.** Qt states that LGPLv3 use is allowed when all LGPLv3 requirements are
  met (notices, license texts, corresponding source, and the user's ability to replace the Qt
  libraries); community threads note that single-file frozen bundles make replacement hard and
  that some Qt modules are not LGPL. The audit records such questions for the `PYPOST-810` gate
  instead of deciding them. Sources:
  [Qt: obligations of the LGPL](https://qt.io/licensing/open-source-lgpl-obligations),
  [Qt for Python and PyInstaller](https://doc.qt.io/qtforpython-6.11/deployment/deployment-pyinstaller.html),
  [Qt forum on PySide6 bundle obligations](https://forum.qt.io/post/841115).

### Supply-chain audit topology

```mermaid
flowchart TB
    subgraph inputs ["Repository inputs (read-only)"]
        DECL["pyproject.toml, requirements*.in"]
        LOCK["requirements.txt / -dev / -otel (52 / 49 / 4)"]
        CODE["pypost/, scripts/, tests/ imports; runtime resource loads"]
        CI[".github/workflows/test.yml, composite action, dependabot.yml"]
        LIC["LICENSE, LICENSES/transitive.csv, doc/dev/licensing.md"]
        DOCS["dependencies_audit.md, setup.md, testing.md, README.md, *.in headers"]
        BASE["PYPOST-691 artifacts, sibling 1613-1619 keys, git history"]
    end

    subgraph tools ["Instruments"]
        MK["make (AC-12 allowlist, via td-log)"]
        SC["Scanners S-1..S-8 (python3 -I -B, outside repo, stdlib, guarded)"]
        RD["Full reading (recipes, workflow, docs)"]
        GIT["git ls-files / log / show (read-only)"]
    end

    subgraph phases ["Audit phases"]
        P0["0 Preflight + offline gates + test"] --> P1["1 Lock + package gates"]
        P1 --> P2["2 Install gates"]
        P2 --> P3["3 Inventory"]
        P3 --> P4["4 Pinning + locks"]
        P3 --> P5["5 Outdated + unused"]
        P3 --> P6["6 Advisories"]
        P3 --> P8["8 Licenses"]
        P4 --> P7["7 Optional groups"]
        P6 --> P7
        P8 --> P7
        P3 --> P9["9 CI"]
        P1 --> P10["10 Packaging"]
        P4 --> P11["11 Reproducibility"]
        P9 --> P11
        P10 --> P11
        P3 --> P12["12 Docs"]
        P4 --> P13["13 691 delta"]
        P6 --> P13
        P8 --> P13
        P9 --> P13
        P12 --> P13
        P13 --> P14["14 Dedupe + capability gaps"] --> P15["15 Synthesis"]
    end

    inputs --> tools --> phases
    P15 --> RPT["30-audit-report.md + 31-audit-evidence.md"]
```

---

## Implementation Plan

### Phase-to-requirement traceability matrix

Report section numbers refer to the outline under `Architecture`.

| Requirement | Phase | Methods | Report section |
| --- | --- | --- | --- |
| `FR-1` Dependency inventory; `AC-2` | 3 | `M-3`, `M-4` | 5; evidence `E-1` |
| `FR-2` Pinning and lock integrity; `AC-3` | 1, 4 | `M-5`, `M-6`, `M-7`, `M-8` | 6; `E-2` |
| `FR-3` Outdated and unused; `AC-4` | 5 | `M-9`, `M-10` | 7 |
| `FR-4` Advisories; `AC-5` | 2, 6 | `M-11` | 8 |
| `FR-5` Optional groups; `AC-6` | 7 | `M-12` | 9 |
| `FR-6` Licenses; `AC-7` | 2, 8 | `M-13`, `M-14` | 10; `E-4` |
| `FR-7` CI hygiene; `AC-8` | 9 | `M-15`, `M-16` | 11; `E-3` |
| `FR-8` Packaging; `AC-9` | 1, 10 | `M-17`, `M-18` | 12; `E-5` |
| `FR-9` Reproducibility; `AC-10` | 11 | `M-19` | 13 |
| `FR-10` Documentation accuracy; `AC-11` (first part) | 12 | `M-20` | 14; `E-6` |
| `FR-11` `PYPOST-691` delta; `AC-11` (second part) | 13 | `M-21` | 15 |
| `FR-12` Deduplicated follow-ups; `AC-14` | 14, Step 7 / Phase D | `M-22`, `M-23` | 17, 18 |
| `FR-13` Severity and cards; `AC-14` | 15 | `M-23` | 16 |
| `FR-14` Evidence, network, capability gaps; `AC-12`, `AC-13` | 0–2, 14, all | `M-1`, `M-2`, `M-22`, scanner contract | 3, 4, 17, appendices |
| `AC-1` Report structure | 15 | Report outline | 1–19 |
| `AC-15` Audit-only discipline | 0, every phase gate | Integrity controls | 3 |

### Jira scope coverage

One row per row of the Jira scope coverage map in [10-requirements.md](10-requirements.md).

| Jira item | Jira phrase | Requirement | Phase | Report section |
| --- | --- | --- | --- | --- |
| Scope (1) | `pyproject.toml`, `requirements*.txt` / lockfiles | `FR-1` | 3 | 5 |
| Scope (1) | lockfiles (`make check-lock`), version pinning | `FR-2` | 1, 4 | 6 |
| Scope (1) | outdated or unused packages | `FR-3` | 5 | 7 |
| Scope (2) | Security advisories (`pip-audit`) | `FR-4` | 2, 6 | 8 |
| Scope (2) | optional dependency groups (OpenTelemetry, dev) | `FR-5` | 7 | 9 |
| Scope (2) | license compliance (including PySide6 LGPL) | `FR-6` | 2, 8 | 10 |
| Scope (3) | GitHub Actions / CI pinning | `FR-7` | 9 | 11 |
| Scope (3) | packaging metadata (`check-package-data` wheel inventory) | `FR-8` | 1, 10 | 12 |
| Scope (3) | build reproducibility | `FR-9` | 11 | 13 |
| Context | Supply-chain documentation accuracy | `FR-10` | 12 | 14 |
| Context | `PYPOST-691` baseline delta | `FR-11` | 13 | 15 |
| Deliverable 1 | Findings in `ai-tasks/PYPOST-1620/` | `FR-13`, `FR-14` | 15 | 1–16, 19 |
| Deliverable 2 | Follow-up Jira issues for remediation | `FR-12` | 14, Step 7 / Phase D | 17, 18 |

### Exhaustive coverage contract

Nothing enumerable is sampled. Each set below is enumerated by a named method, and Step 4 reports
"`n` of `n` covered" for each, or names every uncovered member with its reason.

| Set | Step 2 size | Enumerator | Phase |
| --- | ---: | --- | --- |
| Declared dependencies (runtime, `dev`, `otel`, build system) | 24 | `S-1` over `pyproject.toml` and `requirements*.in` | 3 |
| Lock pins (three locks) | 105 pins, 97 names | `S-1` over `requirements*.txt` | 3, 4 |
| Install paths (`make` recipes and CI install steps) | 3 `make` + 7 CI | `M-7` | 4 |
| CI jobs | 10 | `S-4` over `test.yml` | 9 |
| CI steps (every `uses:` and `run:` step, all jobs, plus the composite action step) | Step 4 count | `S-4` | 9 |
| Action references | Every `uses:` line | `S-4` | 9 |
| Apt packages in the composite action | 8 | `S-4` | 9, 11 |
| License inventory rows | 52 | `S-5` | 8 |
| Shipped packages not inventoried | Step 4 count | `S-5` set difference | 8 |
| `pypost/` directories with tracked files, and every non-`.py` file under `pypost/` | 24 directories, 12 resources | `S-6` | 10 |
| Runtime resource loads (`Path(__file__)`, `glob`, `open`, `QIcon`, `QFile` patterns) | Step 4 count | `S-6` | 10 |
| `package-data` entries and `[project.scripts]` entries | 5 patterns, 3 scripts | `S-6` | 10 |
| Third-party imports per tree | 17 in `pypost/` | `S-2` | 5 |
| Supply-chain claims in the `FR-10` documents | Step 4 count | `S-7` plus full reading | 12 |
| `PYPOST-691` follow-ups and re-checked findings | 12 + 4 + 6 | `M-21` | 13 |
| Failing test node IDs of the Phase 0 run | Step 4 count | `M-1` | 0 |
| Capability gaps | 6 seeded (`CG-1`–`CG-6`) | Capability gap ledger | 14 |

### Detailed inspection phases

Phases 0–2 are the only phases that run `make` targets (besides the end-of-step gates). Every
phase from 3 on works from their logs, from read-only inspection, and from the scanners.

#### Phase 0 — Preflight, baseline test run, offline gates (`AC-12`, `AC-13`, `AC-15`)

1. **Audit commit:** `git rev-parse HEAD`. If it differs from `87155c13`, the Step 1 and Step 2
   numbers are compared and every difference is explained (`git log --name-status
   87155c13..HEAD`).
2. **Integrity baseline (`G-0`):** `git --no-optional-locks status --porcelain`, `git diff
   --stat`, and `sha256sum` of `ai-tasks-artifacts-baseline.json`, `requirements*.txt`,
   `requirements*.in`, `pyproject.toml`, `LICENSES/transitive.csv`, saved to
   `/tmp/claude-501/s/111847176385/scratchpad/p1620/out/integrity-0.txt`. Expected porcelain:
   only `?? ai-tasks/PYPOST-1620/` and `?? ai-tasks/sprint-2129/`. G-0 also lists the git-ignored
   `build/` and `pypost.egg-info/` (`git status --porcelain --ignored`, `ls -la
   --time-style=full-iso build/lib/pypost/ui`). At Step 2, `build/lib/pypost/ui/styles/*.py` and
   `build/lib/pypost/ui/theme/` exist from `2026-10-09`, so setuptools can package stale
   `build/lib` files into a local wheel. The same listing is repeated before and after
   `check-package-data`; a run on a pre-populated `build/` is recorded as not a clean build.
3. **Stamp guard (`M-2`):** `python3 -V && ls -l --time-style=full-iso .venv/.initialized-3.13
   .venv/.venv-*-3.13 pyproject.toml`. Stop and report if Python is not `3.13`, the marker is
   missing, or a stamp is not newer than both `pyproject.toml` and `.venv/.initialized-3.13`
   (`Makefile:44`, `:48`: both stamp rules depend on `$(VENV_MARKER)` and `pyproject.toml`).
4. **`make help`** (`td-log run test --task PYPOST-1620 -- make help`): the oracle for target
   existence and for the capability gap ledger.
5. **Baseline `make test`, once,** on the unmodified tree, before any target that runs `install`:
   `git status` capture (`G-1a`), `td-log run test --task PYPOST-1620 -- make test`, capture
   (`G-1b`). Record exit code, duration, pass, fail, and skip counts, every failing node ID, the
   start and end time (UTC), and the `check-lock-dev` exit code seen by
   `tests/test_lockfile_verification.py` (evidence for Phase 4).
6. **Flake check:** each failing node ID at most once with `make test PYTEST_ARGS="<node id>"`,
   each with its own before and after capture. `tests/test_lockfile_verification.py` is re-run
   only if the first run left no `*.check` or `*.body` file; its re-run is network evidence too.
7. **Triage (`M-1`):** per `AC-13`; the expected set is the `14` files of
   `ai-tasks/PYPOST-1619/60-tech-debt.md` "Pre-Existing Test Failures". A failing packaging or lock
   test is also evidence for Phases 4 and 10.
8. **Offline gates, once each:** re-run the stamp guard, then `make lint`, `make typecheck`,
   `make verify-ai-tasks` (exit codes into report section 3; `typecheck` only proves the
   environment still imports the declared packages and is not graded).

#### Phase 1 — Lock and packaging gates (network, no install) (`FR-2`, `FR-8`, `AC-12`)

For each target in this order, take a `git status` capture before and after and stamp the run
with its UTC start time: `make check-lock`, `make check-lock-dev`, `make check-lock-otel`, then
(after the stamp guard) `make check-package-data`.

1. Classify each `check-lock*` result (`M-5`): `Pass` (exit `0`), `Drift` (exit `1`, "stale"
   message), `Resolver or network failure` (exit `2`, "failed after 3 attempts", with the uv error
   text), `Python-version mismatch` (resolver error naming `requires-python` or a marker), or
   `Not run — network unavailable` (exit `2` with a network error in all `3` attempts).
2. A leftover `requirements*.txt.check` or `.body` after a run is a recorded defect. It is removed
   only when the target's own cleanup failed, with the removal logged (`AC-12`). A leftover from
   Phase 0 (for example from the `45` s test timeout) is removed and logged before the target that
   writes the same path runs. Removal applies only to untracked check artifacts named
   `requirements*.txt.check`, `requirements*.txt.body`, or `requirements*.txt.check.body` that
   `git status --porcelain` lists as `??` and `git ls-files --error-unmatch` confirms are not
   tracked; each removal is logged with path, size, and time, and never touches a tracked file.
3. `check-package-data`: record the exit code and the full `verified:` / error output, plus the
   G-0 `build/` and `pypost.egg-info/` listing before and after the run (a run on a pre-populated
   `build/` is recorded as not a clean build).
4. If every network target in this phase ends `Not run — network unavailable`, Phase 2 is still
   attempted once (the advisory and index services differ); each dependent verdict becomes
   `Unverifiable` (`FR-14`).

#### Phase 2 — Install-dependent gates (`FR-4`, `FR-6`, `AC-12`)

1. `git status` capture, `make security-audit`, capture; then the same for
   `make check-license-inventory`. Both run their `install` prerequisite.
2. From each log keep: the `pip install -e ".[dev,otel]"` output (every `Requirement already
   satisfied … (<version>)`, `Collecting`, and `Successfully installed` line — evidence of the
   versions an incremental install into the existing `.venv` kept or changed; pip keeps
   already-satisfying versions, so this is not a fresh resolution from ranges), the scanner
   output, and the exit code.
3. `security-audit`: every advisory row (package, version, ID, fix versions, aliases) and the
   summary line. `check-license-inventory`: the log message and, on failure, nothing else (the
   script prints no diff; the difference is not reconstructed by other means).
4. After Phase 2 the venv may differ from the Phase 0 state. The stamps are touched by `install`,
   so later `lint` and `verify-ai-tasks` runs still install nothing; the changed versions are
   recorded from the install log.

#### Phase 3 — Dependency inventory and declaration consistency (`FR-1`, `AC-2`)

1. Run `S-1` (`M-3`): one record per (package, set, lock) with constraint per declaration,
   version per lock, direct or transitive, and the "via" parents from the lock comments.
2. Add purpose (one line; from the importing modules found by `S-2`, or from the lock "via" chain
   for transitive packages) and license (from `S-5`, by normalized name) (`M-4`).
3. List every `pyproject.toml` versus `requirements*.in` mismatch (missing package, different
   constraint, different extra) and every cross-lock version disagreement, with the reason class
   (direct pin vs transitive, different resolution date).
4. Output: inventory summary (report section 5), full table `E-1`.

#### Phase 4 — Version pinning and lock integrity (`FR-2`, `AC-3`)

1. Pin style per set and every constraint that admits a new major version (`M-6`).
2. The Phase 1 classification of each `check-lock*` result, plus the gate reliability analysis
   (`M-5`): fresh versus preference resolution, the `--upgrade` asymmetry of `lock-dev`, uv
   version source (PATH `uv` locally, `0.11.31` in CI), retry and exit-code semantics, and the
   `45` s timeout in the fast-suite test.
3. Install-source matrix (`M-7`): every install path, its source (ranges or lock), its extras, and
   what it means for what is tested, scanned, inventoried, and shipped.
4. Hash coverage per lock (`--hash` count).
5. Python-version matrix (`M-8`): `requires-python`, lock target, CI matrix and single-version
   jobs, local `3.13.5`, `mypy` target, and every mismatch.
6. Dependabot and lock interaction: what a `pip` update PR can change (`pyproject.toml`,
   `requirements*.in`, `requirements*.txt`), whether it keeps the `.in` files and
   `pyproject.toml` in step, and whether the `check-lock*` jobs would accept it. Stated from the
   configuration and the documented Dependabot behavior; actual PR history is "not visible from
   the repository".
7. Output: report section 6, lock matrix `E-2`.

#### Phase 5 — Outdated and unused packages (`FR-3`, `AC-4`)

1. **Outdated:** no allowed target reports latest releases (`CG-1`). Every direct dependency in
   every set gets the row "locked version — latest `Unverifiable — no make target` (`CG-1`)". The
   only exception is a version that an allowed target's output names as newer (for example a
   `check-lock*` drift diff is not printed, so none is expected); such a row cites the log line.
   Upstream support status is `Unverifiable — no make target` as well.
2. **Unused (`M-9`):** a declared package is unused when no tracked `pypost/`, `scripts/`, or
   `tests/` module imports any of its top-level modules **and** no `Makefile` recipe, CI step, or
   `pyproject.toml` tool section invokes it (for example `pytest-cov` through `--cov`,
   `flake8-print` as a plugin, `types-*` through `mypy`). The import-name map comes from the
   `top_level.txt` or `RECORD` files of the installed `.venv` dist-info directories (read-only),
   with a recorded manual map for the rest.
3. **Undeclared direct use (`M-10`):** a third-party top-level module imported by `pypost/` whose
   distribution is not declared in the runtime set (or the `otel` extra for `opentelemetry`), with
   the providing distribution and its declared parent from the lock "via" comments.
4. Coverage column per row: `make`, read-only inspection, or `Unverifiable — no make target`.
5. Output: report section 7.

#### Phase 6 — Security advisories (`FR-4`, `AC-5`)

1. Every advisory of the Phase 2 `make security-audit` run, with plausible use by code reading
   (`M-11`).
2. Dev lock, OTel lock, and build-system requirement: `Unverifiable — no make target` (`CG-2`),
   each owned by a follow-up item.
3. CI job comparison: file scanned, scanner version source (`pip-audit>=2,<4` range resolved at
   job time, not the dev lock pin), trigger, blocking status (no required-check data in the tree:
   "not visible from the repository"), raw command versus the `make` target, and what each
   installs first.
4. Suppressions: `grep -n -- '--ignore-vuln\|PIP_AUDIT' Makefile .github/ pyproject.toml`; the
   documented exception process in `doc/dev/dependencies_audit.md` and `doc/dev/setup.md` is
   checked for a rationale field and a removal condition.
5. Output: report section 8.

#### Phase 7 — Optional dependency groups (`FR-5`, `AC-6`)

1. For `dev` and `otel` (`M-12`): declaration, lock, install paths, CI use, consumers in code
   (`opentelemetry` import site and its guard), and every inconsistency between them.
2. Whether default or production installs pull either group: the `[project]` dependencies,
   `make install` (`.[dev,otel]`), and an end-user `pip install pypost` (no extras).
3. Need for coverage: `otel` is user-installable (shipped extra) → needs advisory and license
   coverage; `dev` is contributor-only → needs advisory coverage at the `P2` level of the rubric.
   Presence comes from Phases 6 and 8.
4. Cross-reference `PYPOST-1667`: the coverage gap is a separate defect unless that key's text
   names the lock, advisory, or license coverage of the extra.
5. Output: report section 9.

#### Phase 8 — License compliance (`FR-6`, `AC-7`)

1. Project license in `LICENSE` (first lines), `pyproject.toml:10`, and the expected wheel
   metadata derived from `pyproject.toml` (the built `METADATA` is `Unverifiable — no make target`,
   `CG-4`). Note the `license = { text = … }` form against the PEP 639 `license` expression form.
2. The Phase 2 `check-license-inventory` result and the gate semantics (installed environment,
   not lock).
3. Run `S-5` (`M-13`): categorize all `52` rows; list every shipped package not inventoried
   (`otel` lock packages; the build system is not shipped but is recorded); list data-quality
   issues (classifier-style values, spelling variants, `UNKNOWN`, empty, version mismatch against
   `requirements.txt`).
4. Obligations (`M-14`): PySide6 family and `certifi` (MPL-2.0) against today's forms (source
   repository, sdist, wheel) and planned forms (`PYPOST-1270`–`PYPOST-1277`), compared with the
   checklists in `doc/dev/licensing.md` (`:44`–`75`, `:86`–`98`, `:155`–`167`) and the
   `PYPOST-810` gate. The `PySide6` submodules that `pypost/` imports are mapped to their
   distribution (`PySide6_Essentials` or `PySide6_Addons`) from the installed `RECORD` files; a
   question whether a module carries a different license than its distribution row is recorded as
   a `PYPOST-810` legal question, not answered.
5. Output: report section 10, rows `E-4`.

#### Phase 9 — CI and automation supply-chain hygiene (`FR-7`, `AC-8`)

1. Run `S-4` (`M-15`): one record per job and per step, including the composite action.
2. Per job: action references (SHA plus comment, tag, branch, local), Dependabot updatability,
   unpinned inputs (`pip` upgrade, runner label, apt packages, `setup-python` resolved patch
   version, tool ranges installed from `pyproject.toml`), effective token permissions (workflow
   level absent → repository default, "not visible from the repository"), secrets and
   environments, install source, cache key inputs, supply-chain gates run.
3. Parity matrix (`M-16`): every supply-chain gate × {`make` target, CI job, CI runs `make` or a
   raw command}. The `PYPOST-1635` parity items are matched first.
4. Dependabot coverage: ecosystems and directories against the dependency files in the tree
   (`pyproject.toml`, three `.in`, three `.txt`, workflow, composite action), schedule, limits,
   grouping.
5. Output: report section 11, step table `E-3`.

#### Phase 10 — Packaging metadata and wheel inventory (`FR-8`, `AC-9`)

1. Phase 1 `check-package-data` exit code and output; the scope of `check_package_data.py` stated
   as "checks" and "does not check" lists from the code.
2. Run `S-6` (`M-17`): expected wheel content derived from `[tool.setuptools]` versus the source
   tree; every runtime import or resource load that the configuration leaves out, with the effect
   on an installed application (by code reading: the first importer on the start path of each
   entry point decides "fails to start" versus "loses a feature").
3. Metadata (`M-18`): name, version source (the attribute exists), `requires-python`, license,
   readme, dependencies, extras, entry points (each `[project.scripts]` target resolves to a
   `def main` in the named module), classifiers and URLs (present or absent). The built
   `METADATA` and the wheel member list are `Unverifiable — no make target` (`CG-4`).
4. Overlap with `PYPOST-1474` (three packages, install seed) and `PYPOST-1385` (entry-point
   parsing); anything else is a candidate new finding.
5. Output: report section 12, matrix `E-5`.

#### Phase 11 — Build reproducibility (`FR-9`, `AC-10`)

1. Input register (`M-19`): every install or build input not fixed by the commit, where it enters
   (recipe or step line), and who is affected (user install, contributor `make`, CI).
2. Network needs of `make install`, `make venv-test`, `check-package-data`, and an end-user
   install, from the recipes and the Phase 1 and 2 logs.
3. Verdict per path: `Reproducible`, `Not reproducible` (an unfixed input that changes resolved
   versions or build output is proven by recipe and lock evidence, or by two allowed runs that
   differ), or `Unverifiable` with the reason. Two builds are never compared by raw tools; a
   wheel hash comparison is `Unverifiable — no make target` (`CG-4`).
4. Output: report section 13.

#### Phase 12 — Supply-chain documentation accuracy (`FR-10`, `AC-11`)

1. Run `S-7` over the `FR-10` document set (`M-20`) to propose claim candidates; read every
   in-scope section in full; accept, reject (with reason), or add claims until every line is
   considered.
2. Verify each claim against its oracle and give exactly one verdict: Accurate, Inaccurate, or
   Unverifiable.
3. Formatting and link defects are listed with `Cross-reference PYPOST-1699` and are not graded.
4. Output: claim counts per document and per type, Inaccurate share, findings; ledger `E-6`.

#### Phase 13 — `PYPOST-691` baseline delta (`FR-11`, `AC-11`)

1. Score each of `R-P1-001`–`R-P3-004` with the delta rubric (`M-21`), using landed-fix evidence
   and current `path:line` evidence from Phases 3–12.
2. Re-check `D-003`, `V-002`, `V-003`, `L-003` and the `PASS` findings `D-001`, `M-002`, `M-003`,
   `L-001`, `A-003`, `A-004` for regression with the same states.
3. Growth table: every `PYPOST-691` figure against the Step 4 value with the same definition, or
   both definitions.
4. New surfaces list.
5. Output: report section 15.

#### Phase 14 — Capability gaps, dedupe, and Jira query ledger (`FR-12`, `FR-14`, `AC-14`)

1. Finalize the capability gap ledger (`M-22`): every `Unverifiable — no make target` result
   points to one `CG-n`, and every `CG-n` has a proposed owner.
2. Run every candidate finding through the matcher (`M-22`): coordination table, sibling
   `60-tech-debt.md` files, `PYPOST-691` follow-ups, and open issues through the Jira query ledger.
3. Output: report section 17 (dedupe table, capability gap ledger, Jira query ledger state).

#### Phase 15 — Synthesis, severity, consolidation, and report (`FR-13`, `AC-1`, `AC-14`)

1. Apply the severity rubric and write a finding card for every confirmed gap (`M-23`).
2. Propose consolidated follow-up items `TD-n` so that each finding has exactly one owner.
3. Write `30-audit-report.md` and `31-audit-evidence.md`.
4. Final integrity check and `make lint` / `make verify-ai-tasks` through `td-log`, both exit `0`.

### Mandatory — Failing Repro (next Step 3)

**Step 3: N/A — no behavioral change (audit/analysis only).**

`PYPOST-1620` is a read-only dependency and supply-chain audit. Per
[10-requirements.md](10-requirements.md) (`AC-15`, Explicit Non-Goals), it changes no production
code, tests, scripts, build files, lock files, the license inventory, CI, or (before Step 8)
`doc/`. There is no runtime behavior to change, so there is no desired behavior for a red test to
assert. Adding a test under `tests/` (for example a wheel-content test for `pypost/ui/styles/`)
would itself break `AC-15`, and adding or changing a gate is remediation for follow-up issues. The
scratch scanners live outside the repository and are evidence, not tests. Every actionable finding
becomes a follow-up `Debt` issue in Step 7 / Phase D, and each of those tickets runs its own
Top-Down Step 3 (for example a red packaging test for missing resources, or a red advisory gate on
the dev lock) before changing anything.

### Step 4 `make` runs

All runs use `td-log run test --task PYPOST-1620 -- make <target>`, in this order, with a
`git status --porcelain` capture before and after every `test`, network, and install run.

| Order | Target | Runs | Network | Installs | Purpose |
| ---: | --- | --- | --- | --- | --- |
| 1 | `help` | 1 | No | No | Target oracle; capability gaps |
| 2 | `test` | 1 | Yes (`check-lock-dev` inside one test) | No (stamp guard) | Baseline on the unmodified base commit (`AC-13`) |
| 3 | `test PYTEST_ARGS="<node id>"` | ≤ 1 per failing node ID | Only for the lock test | No | Flake classification |
| 4 | `lint`, `typecheck`, `verify-ai-tasks` | 1 each | No | No | Offline gate results |
| 5 | `check-lock`, `check-lock-dev`, `check-lock-otel` | 1 each | Yes | No | `FR-2` |
| 6 | `check-package-data` | 1 | Yes (build isolation) | No (stamp guard) | `FR-8`, `FR-9` |
| 7 | `security-audit` | 1 | Yes | Yes (`install`) | `FR-4`; install log for `FR-2`, `FR-9` |
| 8 | `check-license-inventory` | 1 | Yes | Yes (`install`) | `FR-6` |
| 9 | `lint`, `verify-ai-tasks` | 1 each at the end of Step 4 | No | No | `AC-15` end-of-step check |

No other target runs. In particular `install` alone, `lock*`, `generate-*`, `check-lock-all`,
`test-slow`, `test-*-e2e`, `test-jira-mcp-live`, `baseline-metrics`, `lint-tests-prune`,
`refresh-ci-duration-evidence`, `clean`, and `run*` are never run, and no `scripts/*.py`, `pip`,
`pip-audit`, `pip-licenses`, `uv`, `pytest`, `flake8`, `mypy`, or `python -m build` is invoked
directly. A target that fails is recorded with its exit code; it is not retried with other
arguments and not replaced.

### Steps 5–8 expectations

| Step | Artifact | Expected content |
| --- | --- | --- |
| 5 Code Cleanup | `40-code-cleanup.md` | No code to clean. Markdown hygiene of `ai-tasks/PYPOST-1620/*.md` (line length, headings, tables, fences), `make lint` and `make verify-ai-tasks` results, integrity check (no `*.check`/`*.body` leftovers, no tracked change) |
| 6 Observability | `50-observability.md` | No logging or metrics are added. Records the observability of the supply-chain gates as inputs to Step 7 (for example `check-license-inventory` prints no diff, `check-lock*` print no drift detail, `check-package-data` reports the first missing class only), and confirms the audit left nothing outside the scratch directory |
| 7 Technical Debt | `60-tech-debt.md` | Consolidated `TD-n` items with acceptance criteria and priority, each owning findings and capability gaps; `PYPOST-691` residual items citing the original key; failing-test `NON-BLOCKER — pre-existing` rows; the dedupe ledger; the completed Jira query ledger. Keys are written back after Phase D |
| 8 Dev Docs | `doc/dev/dependencies_audit.md`, `doc/dev/README.md` Audits entry, `doc/dev/documentation_audit.md` hub | Per the "Workflow Notes for Later Steps" in [10-requirements.md](10-requirements.md); changes recorded in `70-dev-docs.md` |

---

## Architecture

### Audit execution pipeline

```mermaid
flowchart LR
    P0["Phase 0<br/>Preflight, test, offline gates"] --> P1["Phase 1<br/>Lock + package gates"]
    P1 --> P2["Phase 2<br/>security-audit, check-license-inventory"]
    P2 --> P3["Phase 3<br/>Inventory"]
    P3 --> P4["Phase 4<br/>Pinning + locks"]
    P3 --> P5["Phase 5<br/>Outdated + unused"]
    P3 --> P6["Phase 6<br/>Advisories"]
    P3 --> P8["Phase 8<br/>Licenses"]
    P3 --> P9["Phase 9<br/>CI"]
    P3 --> P10["Phase 10<br/>Packaging"]
    P3 --> P12["Phase 12<br/>Docs"]
    P4 --> P7["Phase 7<br/>Optional groups"]
    P6 --> P7
    P8 --> P7
    P4 --> P11["Phase 11<br/>Reproducibility"]
    P9 --> P11
    P10 --> P11
    P4 --> P13["Phase 13<br/>691 delta"]
    P6 --> P13
    P7 --> P13
    P8 --> P13
    P9 --> P13
    P11 --> P13
    P12 --> P13
    P13 --> P14["Phase 14<br/>Gaps + dedupe"]
    P14 --> P15["Phase 15<br/>Synthesis"]
    P15 --> RPT["30-audit-report.md<br/>31-audit-evidence.md"]
    RPT --> TD["60-tech-debt.md + Jira (Phase D)"]
    RPT --> DOC["doc/dev/dependencies_audit.md (Step 8)"]
```

Phases 0–2 run serially in one agent because they share the working tree and the venv and their
order is an `AC-12` rule. Phases 3–12 only read the repository, the logs, and the scanner
outputs; after Phase 3, Phases 4, 5, 6, 8, 9, 10, and 12 are independent and may run in parallel
subagents (read-only, no `make`, no Jira). Phase 7 needs 4, 6, 8; Phase 11 needs 4, 9, 10;
Phase 13 needs all of them; Phase 15 needs everything.

### Audit modules and interfaces

| Module | Phase | Responsibility | Inputs | Outputs (interface) |
| --- | --- | --- | --- | --- |
| Gate Runner | 0–2 | Ordered `make` runs, stamp guard, `git status` captures, network classification, triage (`M-1`, `M-2`, `M-5`) | `Makefile`, `td-log` | Gate run records, failing node IDs, triage rows, install log extract |
| Inventory Builder | 3 | `M-3`, `M-4` (`S-1`) | Declarations, locks, `S-2`, `S-5` | Dependency records, mismatch list |
| Lock Analyst | 4 | `M-5`–`M-8` | Gate run records, recipes, locks, CI | Pin style table, lock gate verdicts, install-source matrix, Python matrix |
| Usage Analyst | 5 | `M-9`, `M-10` (`S-2`) | Code, recipes, dist-info name maps | Unused list, undeclared list, outdated rows |
| Advisory Analyst | 6 | `M-11` | `security-audit` log, code | Advisory records, CI comparison, suppression check |
| Group Analyst | 7 | `M-12` | Phases 4, 6, 8 | Per-extra assessment |
| License Analyst | 8 | `M-13`, `M-14` (`S-5`) | CSV, `LICENSE`, `licensing.md`, gate log | License rows, uninventoried list, obligation matrix, legal questions |
| CI Analyst | 9 | `M-15`, `M-16` (`S-4`) | Workflow, composite action, Dependabot | CI step records, parity matrix, Dependabot coverage |
| Packaging Analyst | 10 | `M-17`, `M-18` (`S-6`) | `pyproject.toml`, `pypost/`, gate log | Package-data records, metadata checks |
| Reproducibility Analyst | 11 | `M-19` | Phases 4, 9, 10 | Input register, verdicts |
| Claim Verifier | 12 | `M-20` (`S-7`) | `FR-10` documents and oracles | Claim records |
| Delta Reconciler | 13 | `M-21` (`S-8`) | `PYPOST-691` artifacts, git history, Phases 3–12 | Scorecard, re-check rows, growth table, new surfaces |
| Dedupe Matcher | 14 | `M-22` | Candidates, sibling files, ledger | Coverage state per candidate, capability gap ledger, Jira query rows |
| Synthesis Engine | 15 | `M-23` | Everything | Finding cards, `TD-n` proposals, report |

### Record schemas (interfaces between phases)

Scanner outputs are JSON lines in `.../p1620/out/`; every record carries `commit`.

| Record | Fields |
| --- | --- |
| Gate run | `target`, `args`, `start_utc`, `end_utc`, `exit`, `class` (`M-5` class or `Pass`/`Fail`), `network` (`available`, `unavailable`, `not needed`), `status_before`, `status_after`, `leftovers`, `log_ref` |
| Dependency | `name` (normalized), `display_name`, `set`, `direct` (bool), `via` (list), `pyproject_constraint`, `in_constraint`, `decl_match`, `prod_lock`, `dev_lock`, `otel_lock`, `lock_disagreement`, `purpose`, `license`, `major_open` |
| Install path | `id`, `kind` (`make`/`ci`), `location`, `command`, `source` (`ranges`/`lock`), `extras`, `python`, `pip_pinned` (bool) |
| Advisory | `package`, `version`, `id`, `aliases`, `fix_versions`, `set`, `feature`, `plausible_use` (`yes`/`no`/`unknown`), `evidence` |
| License row | `name`, `version`, `license_raw`, `category`, `spdx_normalized`, `quality_issue`, `lock_version_match` |
| CI step | `job`, `step_index`, `line`, `kind` (`uses`/`run`), `ref`, `ref_style`, `dependabot_updatable`, `unpinned_inputs`, `install_source`, `gate`, `make_or_raw`, `secrets`, `permissions` |
| Package-data | `path`, `kind` (`package`/`module`/`resource`), `has_init`, `in_config` (bool), `loaded_by` (`path:line` list), `effect` (`start fails`/`feature lost`/`none`) |
| Claim | `id`, `doc`, `line`, `type`, `text`, `verdict`, `evidence`, `reason` |
| Capability gap | `id`, `capability`, `dependent_results`, `requirement`, `owner` |
| Delta row | `follow_up`, `jira`, `finding`, `691_level`, `landed_commits`, `state`, `evidence`, `residual_finding` |

### Scanner contract

| Aspect | Contract |
| --- | --- |
| Scanners | `S-1` declarations and locks, `S-2` imports and invocations, `S-3` (reserved: install-log parser for Phase 2 logs), `S-4` CI steps, `S-5` license rows, `S-6` package-data and resource loads, `S-7` documentation claim candidates, `S-8` history (landed-fix search) |
| Location | Sources in `/tmp/claude-501/s/111847176385/scratchpad/p1620/scan/`, outputs in `.../p1620/out/`. Nothing is written inside `/home/src` |
| Interpreter | System `python3 -I -B`, standard library only (`ast`, `tomllib`, `csv`, `re`, `json`, `pathlib`); YAML is parsed by a minimal line-based reader written for `test.yml` and `action.yml` (no `yaml` import, so nothing from the repository or the venv is imported). Run from the scratch directory with the repository path as an argument, under `timeout 120` |
| Code analysis | `ast.parse` of source text. `pypost` is never imported |
| Allowed reads | Tracked files; `.venv/lib/python3.13/site-packages/*.dist-info/{top_level.txt,RECORD,METADATA}` (name maps and module-to-distribution maps only, never as a substitute for a missing gate; the `Version`, `License`, `License-Expression`, `Classifier`, and `Requires-Dist` fields are never evidence (installed versions, licenses of uninventoried packages); the dist-info names read are listed in appendix `H`); the `td-log` output files of Phases 0–2 |
| Subprocess | Only `git` with read-only subcommands (`ls-files`, `log`, `show`, `rev-parse`, `cat-file`, `ls-tree`, `check-ignore`, `grep`), always with `--no-optional-locks` |
| Guard | Each scanner installs `sys.addaudithook` before any work. It raises on: `open` with a write, append, create, or update mode (or `O_WRONLY`, `O_RDWR`, `O_CREAT`, `O_TRUNC`, `O_APPEND`) outside `.../p1620/out/`; `os.remove`, `os.rename`, `os.mkdir`, `os.rmdir`, `os.chmod`, `shutil.rmtree` outside `.../p1620/out/`; `socket.connect`, `socket.getaddrinfo`; `subprocess.Popen` whose executable is not `git` or whose subcommand is not listed |
| Network | None. URLs in the CSV, docs, and workflow are classified, never fetched |
| Reproducibility | Sources pasted verbatim into report appendix `G`, exact command lines into appendix `H` |
| Integrity | `git status --porcelain` before and after each scanner session equals the Phase 0 baseline |

### Scanner self-checks

A scanner number is used only after every check passes.

| ID | Scanner | Check | Expected |
| --- | --- | --- | --- |
| `SC-1` | `S-1` | Pin counts and hash counts per lock against `grep -cE '^[A-Za-z0-9_.-]+=='` and `grep -c -- '--hash'` | Equal (`52`/`49`/`4`, `0` at Step 2) |
| `SC-2` | `S-1` | Verbatim copy of `_production_package_names` and `_normalize_package_name` (`generate_license_inventory.py:29`–`46`) applied to `requirements.txt` | Same name set as `S-1` for the production lock |
| `SC-3` | `S-2` | Seeded fixture modules under `.../p1620/out/fixtures/imports/` with `import a.b`, `from c import d`, relative imports, a `TYPE_CHECKING` block, and `importlib.import_module("e")` | Exactly the expected top-level set; dynamic imports reported separately |
| `SC-4` | `S-4` | Job count and `uses:` count against `grep -cE '^  [a-z0-9_-]+:$'` (under `jobs:`) and `grep -c 'uses:'` | Equal |
| `SC-5` | `S-5` | Row count against `wc -l` minus header; `csv` round-trip of every row | `52`; identical text |
| `SC-6` | `S-6` | Verbatim copy of `required_members` (`check_package_data.py:13`–`34`) run on the tree; its member set must be a subset of `S-6`'s expected-content model plus the `PYPOST-1474` packages | Holds; every difference listed |
| `SC-7` | `S-6` | Seeded fixtures: a `Path(__file__).parent / "x"` load, a `glob("*.qss")`, an `open()` of a package file, a `QIcon(":/…")` resource path | One record each, with the right kind |
| `SC-8` | `S-8` | `git log --grep=PYPOST-<n>` counts against the Step 2 table (section 8) | Equal unless `HEAD` moved |

Fixtures live only under the scratch `out/` directory, are listed in appendix `G`, and are deleted
with the scratch directory after Step 4. Self-check results go into report section 4 and appendix
`H`.

### Deterministic method definitions

- **`M-1` Failing-test triage:** a failure is **reproducible** if its single re-run fails,
  **flaky** if it passes (rate `1/2`). A Jira issue **matches** only if it is open and its text
  names the same node ID or test file (JQL rows in the ledger). One issue per cluster: failures in
  one test file, or sharing one exception type and top frame. Every non-matching failure becomes a
  `NON-BLOCKER — pre-existing` row with the `AC-13` fields; nothing is fixed, skipped, or marked
  `xfail`.
- **`M-2` Stamp guard and capture:** before `test`, `lint`, `typecheck`, `verify-ai-tasks`, and
  `check-package-data`, every `.venv/.venv-*-3.13` stamp must be newer than both `pyproject.toml`
  and `.venv/.initialized-3.13` (`Makefile:44`, `:48`), and the marker must exist; otherwise
  stop and report. Before and after every `test`, network, and install run:
  `git --no-optional-locks status --porcelain`; the "after" must equal the Phase 0 baseline
  (any extra line is a recorded defect and stops the phase until explained).
- **`M-3` Inventory build:** names normalized per PEP 503 (`[-_.]+` → `-`, lowercase). Declared
  constraints come from `tomllib` and from the `.in` files (comments and blank lines ignored).
  Lock pins come from `^name==version` lines; "via" parents from the following `# via` comment
  block; a package is **direct** in a set when it appears in that set's declaration, otherwise
  **transitive** with its direct ancestors found by walking "via" up to `-r <file>.in`.
- **`M-4` Purpose and license join:** purpose is the role of the importing modules for direct
  packages (one line, from module docstrings or names), or "required by `<direct parent>`" for
  transitive ones; license by normalized name from `S-5`, else `not inventoried`.
- **`M-5` Lock gate classification and reliability:** the class table of Phase 1 applies to the
  exit code and the log text. Reliability is judged on four questions, each answered from
  `Makefile` lines: (a) fresh versus preference resolution; (b) uv version fixed or not; (c) target
  Python fixed or not; (d) does the regeneration target produce what the check expects
  (`lock-dev --upgrade` vs `check-lock-dev` without it). A gate that turns red on an upstream
  release with no repository change "does not check what it claims" (it checks upstream state)
  and is graded under the `P1` gate row.
- **`M-6` Pin style:** **exact** (`==`), **compatible range** (lower and upper bound with the
  upper bound at the next major or below), **open range** (no upper bound or `>=` only).
  `major_open` is true when the range admits a version whose major component is higher than the
  locked major (for example `pip-audit>=2,<4` locked at `2.x`).
- **`M-7` Install-source matrix:** each recipe or CI step that runs `pip install` or `make
  install` is one install path; its source is **lock** only when the command passes a lock file
  (`-r requirements*.txt` or `-c`), otherwise **ranges**. The end-user `pip install pypost` path is
  added as a row by definition (ranges from `[project]`).
- **`M-8` Python matrix:** rows `requires-python`, `LOCK_PYTHON_VERSION`, lock headers, CI matrix
  and single-version jobs (`python-version` values), local `python3 -V`, `mypy` `python_version`.
  A **mismatch** is any lock or gate that resolves for a Python version other than one the
  installs use.
- **`M-9` Unused:** as defined in Phase 5. The import-name map uses `top_level.txt`, else the
  top-level directories in `RECORD`; tool packages count as used when a recipe, CI step, or tool
  configuration invokes them (`python -m <tool>`, `.venv/bin/<tool>`, pytest plugin options,
  `mypy` stub use).
- **`M-10` Undeclared direct use:** a top-level import in `pypost/` (runtime and lazy imports
  included, `TYPE_CHECKING`-only imports reported separately) whose distribution is not declared
  in the matching set.
- **`M-11` Advisory plausible use:** **yes** when `pypost/` calls the affected module, function,
  or feature named in the advisory text; **no** when the affected feature is not imported or
  configured; **unknown** when the advisory does not name a feature. Exploitability is never
  tested.
- **`M-12` Optional group assessment:** the fixed checklist of Phase 7 per extra; "needs advisory
  coverage" is true for every set that a user or contributor installs; "needs license coverage"
  is true for every set an end user installs (runtime and `otel`).
- **`M-13` License category:** **permissive** (MIT, MIT-0, BSD-2/3-Clause, Apache-2.0, PSF-2.0,
  ISC and their classifier spellings); **weak copyleft** (MPL-2.0, LGPL-*); **strong copyleft**
  (GPL-*, AGPL-*); **dual or choice** (an `OR` expression; categorized by its least restrictive
  option, with the full expression kept); **unknown** (`UNKNOWN`, empty, or text not mapping to an
  SPDX identifier). A `quality_issue` is any non-SPDX spelling, a duplicate spelling of the same
  license, or a version that differs from `requirements.txt`.
- **`M-14` Obligation matrix:** rows = weak and strong copyleft or choice packages; columns =
  distribution form (source repository, sdist, wheel on an index, planned frozen or installer
  builds); cell = whether PyPost redistributes the package's files in that form (wheel and sdist
  carry only PyPost code; dependencies are fetched by the installer) and which `licensing.md`
  checklist item covers it. Cells that need legal judgment are "`PYPOST-810` question".
- **`M-15` CI step enumeration:** jobs under `jobs:`; steps in order; `uses:` refs classified
  **SHA** (`@` + 40 hex) with or without a version comment, **tag**, **branch**, **local**
  (`./`). Unpinned inputs: runner labels ending in `-latest`, `pip install --upgrade pip`, `apt-get
  install` without `=version`, tools installed from ranges, `setup-python` minor-only versions.
  Dependabot updatability: SHA or tag refs under the `github-actions` ecosystem are updatable;
  local actions and `run:` commands are not.
- **`M-16` Gate parity:** gates = `check-lock`, `check-lock-dev`, `check-lock-otel`,
  `security-audit`, `check-license-inventory`, `check-package-data`, `lint`, `test`. For each:
  `make` target exists; CI job exists; CI runs the `make` target or a raw equivalent; the CI
  install differs from the `make` prerequisite. Every "raw" or "missing" cell is a parity gap.
- **`M-17` Expected wheel content:** packages = the explicit `packages` list mapped through
  `package-dir`; modules = every `*.py` directly in a listed package; resources = `package-data`
  globs plus, for setuptools defaults, nothing else (no `include-package-data` and no
  `MANIFEST.in`, which Step 4 confirms). A tracked file under `pypost/` outside this model is
  **excluded**. An excluded file that is imported or loaded at runtime (`S-6`) is a gap; its effect
  is **start fails** when the first import chain from an entry point reaches it, **feature lost**
  when it is loaded lazily or guarded, **none** otherwise.
- **`M-18` Metadata check:** each `[project]` field against the code: version attribute exists;
  readme file exists; each entry point's module and function exist (`ast`); license field form;
  `requires-python` versus the CI matrix.
- **`M-19` Reproducibility register:** inputs = build-system requirement, `pip` version,
  `setuptools` version, uv version, runner image, apt packages, Python patch version, index state
  for ranges and transitive packages, and untracked `build/lib` state reused by local wheel
  builds. Each row: where it enters, fixed or not, affects resolved
  versions or build output or neither.
- **`M-20` Claim extraction:** the document set is `doc/dev/dependencies_audit.md` (whole),
  `doc/dev/licensing.md` (whole), `doc/dev/setup.md` sections "2. Install Dependencies" through
  "Project metadata" and "OpenTelemetry optional overlay" (`:18`–`249`) plus "Makefile Behavior
  Notes" (`:309`–`328`), every `doc/dev/testing.md` paragraph that mentions a lock, a requirements
  file, `uv`, `pip-audit`, a license, or a supply-chain `make` target (`grep -niE
  'lock|requirements|uv |pip-audit|licen|check-package-data'`, about `120` lines at Step 2, each
  hit read with its paragraph), the header comments of the three `.in` files, and every dependency,
  Python-version, or install statement in `README.md`. `S-7` proposes candidates by pattern: a
  number next to "dependenc", "package", "row", "job"; a package name with a version; a backticked
  `make` target or CI job; a `PYPOST-<n>` with a status word; a license identifier; a Python
  version. One claim = one checkable statement; a table row with several facts is one claim per
  fact. Oracles: `pyproject.toml`, locks, `Makefile` (`make help` for target existence), the
  workflow, the CSV, git history, Phase 1–2 logs. Verdicts: **Accurate**, **Inaccurate** (with the
  correct value), **Unverifiable** (the oracle is not in the repository or needs a target that
  does not exist; reason recorded). A Jira status claim is Unverifiable in Step 4 and confirmed
  through the ledger.
- **`M-21` Delta scoring:** the delta-status rubric below. Landed-fix search: `git log
  --grep=PYPOST-<n>`, then `git log -S'<distinctive string>'` on the original scope files when the
  key has no commit (for example `PYPOST-783`).
- **`M-22` Dedupe and capability gaps:** the coverage states, matching order, and ledgers below.
- **`M-23` Severity and consolidation:** the rubric, tie rules, granularity, and consolidation
  rules below.

### Verdict vocabulary and coverage states

| Term | Used for | Meaning |
| --- | --- | --- |
| `Pass` / `Fail` | Gate runs | Exit `0` / non-zero with the target's own failure message |
| `Not run — network unavailable` | Network targets | The target ran but could not reach its upstream in every attempt; its dependent verdicts are `Unverifiable` |
| `Unverifiable — no make target` | `FR-3`, `FR-4`, `FR-6`, `FR-8`, `FR-9` results | No allowed target produces the evidence; the result points to a `CG-n` |
| `Unverifiable` (with reason) | Claims, reproducibility, metadata | Evidence not obtainable for another stated reason (for example "not visible from the repository") |
| Accurate / Inaccurate | Claims (`FR-10`) | As in `M-20` |
| Resolved / Partially resolved / Regressed / Not addressed | Delta (`FR-11`) | As in the delta rubric |
| New / Covered / Partly covered / Coordination only | Dedupe (`FR-12`) | As in the coverage states |

Coverage honesty: the report's coverage table has one row per `FR-1`–`FR-11` check with the
columns "via `make` target", "via read-only inspection", "`Unverifiable — no make target`",
"`Not run — network unavailable`", and the counts per column.

### Capability gap ledger (`FR-14`)

Seeded from [10-requirements.md](10-requirements.md); Step 4 adds a row, with the same treatment,
for any further capability it needs that `make help` does not offer.

| ID | Capability with no `make` target | Dependent results (`Unverifiable — no make target`) | Requirement |
| --- | --- | --- | --- |
| `CG-1` | Outdated report (latest release, upstream support) | Locked-versus-latest gap for every direct dependency; end-of-support status | `FR-3` |
| `CG-2` | Advisory scan of the dev lock, the OTel lock, and the build-system requirement | Advisory status of those three sets | `FR-4`, `FR-5` |
| `CG-3` | Unused or undeclared dependency check | No gate result; Phase 5 lists are from read-only inspection and stay findings | `FR-3` |
| `CG-4` | Wheel member listing and built `METADATA` | Wheel members beyond `check_package_data.py`'s set; built metadata; wheel-to-wheel comparison | `FR-6`, `FR-8`, `FR-9` |
| `CG-5` | Software bill of materials | SBOM-based inventory and distribution evidence | `FR-6`, `FR-9` |
| `CG-6` | Check that an install matches a lock | Gate-level proof that installed versions equal locked versions (the Phase 2 install log is evidence for one run only) | `FR-2`, `FR-9` |

Each `CG-n` is owned by exactly one `TD-n` (or an existing key found by the ledger) whose
acceptance criteria ask for the target. Grouping several gaps into one item is allowed when one
tool closes them (for example `CG-4` and `CG-5`).

### Severity rubric (`P0`–`P3`)

#### Base rubric and definitions

The rubric is the `FR-13` table in [10-requirements.md](10-requirements.md). Step 2 fixes these
terms:

- **Shipped dependency set:** a set an end user can install with PyPost: the runtime set and the
  `otel` extra. The `dev` extra and the build-system requirement are **contributor-only** sets.
- **Distributes today:** the source repository, an sdist, or a wheel built from it. No PyPost
  artifact on the tree bundles third-party files (`licensing.md:181`–`192` states the same; Step 4
  verifies). Planned distribution: `PYPOST-1270`–`PYPOST-1277`.
- **Primary feature:** starting the GUI, starting the daemon, sending a request, the MCP server,
  the metrics endpoint.
- **Supply-chain gate:** the gates in `M-16` that check locks, advisories, licenses, or packaging.
- **CI input that can change code executed with secrets or write access:** an unpinned input of a
  job that has a secret, a protected environment, or (by repository default, unknown) a write
  token.

#### Refinements (recorded reasons)

1. **Unknown default token scope.** A job without `permissions` gets the repository default,
   which is not visible from the tree. Missing least-privilege settings are graded `P2` (the `P2`
   row). An unpinned input in such a job is `P1` only when the job also has a secret or protected
   environment. *Reason:* grading every job `P1` on an unknown default would rank a configuration
   gap above shipped-code defects; the report states the assumption.
2. **Lock gates that track upstream.** A `check-lock*` gate that fails without any repository
   change (`M-5`) is graded under the `P1` row "a supply-chain gate that … does not check what it
   claims", one finding for the gate design across all three locks. The dev lock drift itself
   stays `Covered by PYPOST-1567`. *Reason:* the requirements Q&A allows a new finding for "a gate
   design that makes all lock checks fail when upstream publishes a release".
3. **Resources excluded from the wheel.** A missing module or resource is `P0` only when the
   effect (`M-17`) is "start fails" or "feature lost" for a primary feature in an installed
   application; otherwise `P1` (the gate does not check what it claims) or `P2`. The three
   `PYPOST-1474` packages are `Covered by PYPOST-1474`.
4. **Advisories with plausible use `unknown`.** Graded as if the use were plausible (`P0` when a
   fix is published, shipped set), with the uncertainty stated. *Reason:* the cost of a false
   negative is a shipped vulnerability.
5. **Outdated rows.** With `CG-1`, no outdated finding can be graded from version data; the gap
   itself is graded through `CG-1`'s owner (`P2`: a gate available in neither CI nor `make`).

#### Tie and evidence rules

1. **Highest row wins.** One finding, one severity.
2. **Evidence over inference:** a severity needs `path:line`, a named `make` output, or git
   evidence. An `Unverifiable` result is never a finding; it appears in the coverage table and,
   for missing targets, in the capability gap ledger.
3. **Time stamp:** a severity that rests on upstream state (advisory, lock drift) cites the UTC
   time of its `make` run.
4. **Sibling coverage:** a covered candidate gets no severity of its own (`Covered by <key>`); a
   partly covered one is graded on its residual.
5. **`PYPOST-691` residuals:** a residual of a Partially resolved or Regressed follow-up is a new
   finding graded from scratch, citing the original key.
6. **Category:** exactly one per finding, from the `FR-13` list. When several fit: Advisory over
   Optional group; Lock for lock-file and lock-gate defects, Pinning for constraint defects;
   Packaging for wheel content; Reproducibility only when no other category describes the input;
   Documentation only for document claims.

#### Finding granularity

- Declaration and lock: one finding per root cause per set (for example "dev lock pins a version
  the runtime pin excludes" covers every such package).
- Advisory: one finding per advisory ID per package; advisories fixed by the same upgrade may share
  one card with all IDs.
- License: one finding per obligation gap; data-quality issues are one aggregated finding.
- CI: one finding per input class across jobs (for example "unpinned `pip` upgrade in `6` jobs"),
  with every location; permissions one finding.
- Packaging: one finding per excluded directory class (modules without `__init__.py`, non-Python
  resources), plus one for the scope of `check_package_data.py`.
- Documentation: one finding per defect per document.
- Capability gaps: not findings themselves; each is owned in the ledger. A missing gate that is
  also a coverage defect (for example no advisory scan of a shipped set) is a finding under its
  own row.

#### Mapping from the `PYPOST-691` P1–P3 scale

`PYPOST-691` defined its scale in one line (`20-architecture.md:116`). Its ratings are shown next
to the new ones for comparison only and **are not converted**: every re-checked item is rated from
scratch.

| `PYPOST-691` level | Definition | Comparable `PYPOST-1620` level | Notes |
| --- | --- | --- | --- |
| — | No `P0` level | `P0` | Only from the new `P0` row |
| P1 | Breaking upgrades or missing CVE gate | `P1` (shipped set with no advisory scan; installs that can resolve untested runtime versions) or `P0` (a known advisory with a fix that PyPost plausibly uses) | `V-001` and `P-003`/`P-004` map to the `P1` rows |
| P2 | Reproducibility or automation gap | `P1` (installs differ from tested and scanned versions) or `P2` (unpinned CI tools, missing automation) | `P-001` (no lock) would now be `P1` if no install uses the lock |
| P3 | Hygiene or documentation | `P2` (wrong statement on a primary supply-chain document; missing obligation documentation) or `P3` | `L-002`, `L-003`, the `setup.md` gap |

### Delta-status rubric against `PYPOST-691`

`FR-11` requires exactly one state for each of the `12` follow-ups; the re-checked findings
(`D-003`, `V-002`, `V-003`, `L-003`, and the six `PASS` findings) use the same states. New
surfaces are a separate list, not a fifth state.

**Target state** of a follow-up: the outcome its recommendation names, read as the risk it
addresses (for example `R-P2-001` "adopt a lock file" targets installs reproducible from a
committed lock, not merely the presence of a file). Both readings are recorded: the literal
deliverable and the risk.

**Original scope:** the files and sets named in the finding and recommendation as they were when
the fix landed. **Current scope:** the original scope plus items of the same class added since
(for example every current lock for `R-P1-002`; every current workflow job for `R-P2-006`; every
current extra for `R-P3-003`).

**Landed-fix evidence:** a commit found by `M-21` whose `git show --stat` touches the original
scope. A task folder or a Jira `Done` alone is not evidence.

| State | Definition | Verification rule |
| --- | --- | --- |
| **Resolved** | The literal deliverable exists **and** the target risk is controlled for the whole current scope | Current `path:line` (or `make` output) for every item of the current scope |
| **Partially resolved** | The literal deliverable exists for the original scope or part of it (a fix only partly implemented), or exists but the target risk is not controlled for the whole current scope (a later item lacks it, or the deliverable is not used by the paths that matter) | What holds, plus at least one gap, each with evidence |
| **Regressed** | Landed-fix evidence exists, the target state held at the landed commit (`git show <commit>:<path>`), and the original scope is now worse (a pin removed, a job deleted, a statement reverted) | Landed commit, the state at that commit, and the current `path:line` |
| **Not addressed** | No landed fix touched the original scope, and the target state does not hold | Original location, unchanged in effect |

**Precedence:** Regressed over Partially resolved over Not addressed. Example: `R-P2-001`
(`PYPOST-779`) committed `requirements.txt`, but no install path installs from it (`M-7`); unless
an install used the lock at the landed commit and stopped later (then Regressed), it is Partially
resolved. Jira status is recorded next to the state but never decides it. For findings without a
follow-up, "landed fix" means any commit that changed the original scope.

### Dedupe, Jira query ledger, and ticket consolidation (`M-22`, `M-23`)

#### Coverage states

| State | Rule | Effect |
| --- | --- | --- |
| **Covered** | An existing open key owns the same defect: same file, same dependency set, same gate, and same failure mode, stated in its summary, description, or acceptance criteria | No severity; `Covered by <key>`; the card quotes what the key says |
| **Partly covered** | A key owns some instances (for example `PYPOST-1474` owns `models`, `views`, `workers` but not `styles`, `theme`, `resources/icons`) | Graded on the residual; cross-reference |
| **Coordination only** | A key touches the same file or gate but a different defect | New finding naming the key and the difference |
| **New** | No key matches | New finding |

#### Matching order

1. The coordination table and the sibling `60-tech-debt.md` files (local `grep` by file path,
   package name, gate name, and job name).
2. The `PYPOST-691` follow-ups: a defect a follow-up targeted is scored in the delta and, when
   Partially resolved or Regressed, becomes a new item citing the original key.
3. Open Jira issues through the Jira query ledger.

#### Jira query ledger

Step 4 subagents make **no Jira calls**. Every query is written as a ledger row (ID `J-n`, query,
purpose, candidate or failure IDs, result). The orchestrator runs the rows through the Jira MCP
server before Step 7 completes (before Phase D) and fills the result column. Results that depend
on an unrun row are marked **provisional**. If the Jira MCP server is down or fails
authentication, the orchestrator stops and reports (`AGENTS.md` hardstop); Step 4 does not work
around it.

Queries the orchestrator will run (all with `project = PYPOST`):

| Kind | Query template | Purpose |
| --- | --- | --- |
| Failing tests | `text ~ "<node id>"`, then `text ~ "<test file>"` | `AC-13` triage |
| Status confirmation | `key in (PYPOST-777, …, PYPOST-788, PYPOST-805, PYPOST-806, PYPOST-809, PYPOST-810, PYPOST-998)` | Delta table Jira column |
| Open-key confirmation | `key in (PYPOST-1474, PYPOST-1385, PYPOST-1567, PYPOST-1640, PYPOST-1635, PYPOST-1644, PYPOST-1667, PYPOST-1621, PYPOST-1270, …, PYPOST-1277, PYPOST-1307, PYPOST-1699, PYPOST-1698, PYPOST-1704, PYPOST-1554, PYPOST-1636, PYPOST-1566, PYPOST-1553, PYPOST-1552, PYPOST-1639, PYPOST-1338, PYPOST-1318)` | Coverage states and the `AC-13` expected failing-test set rely on open keys |
| Sibling ranges | `key >= PYPOST-1621 AND key <= PYPOST-1704 AND statusCategory != Done` | Boundary check |
| File dedupe | `statusCategory != Done AND text ~ "<file>"` for `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `requirements-otel.txt`, `transitive.csv`, `check_package_data.py`, `generate_license_inventory.py`, `test.yml`, `dependabot.yml`, `install-qt-egl-runtime`, `dependencies_audit.md`, `licensing.md` | Candidate dedupe |
| Gate and tool dedupe | `statusCategory != Done AND (text ~ "pip-audit" OR text ~ "check-lock" OR text ~ "check-package-data" OR text ~ "license inventory" OR text ~ "Dependabot" OR text ~ "permissions" OR text ~ "SBOM" OR text ~ "hash")` | Candidate dedupe |
| Package dedupe | `statusCategory != Done AND text ~ "<package>"` for every package named by a candidate (for example `platformdirs`, `setuptools`, `PySide6`, `certifi`, `opentelemetry`) | Candidate dedupe |
| Resource dedupe | `statusCategory != Done AND (text ~ "styles" OR text ~ "qss" OR text ~ "icons" OR text ~ "package-data")` | Packaging candidates |
| CI-input dedupe | `statusCategory != Done AND (text ~ "upgrade pip" OR text ~ "ubuntu-latest" OR text ~ "apt-get" OR text ~ "setup-uv")` | `FR-7`, `FR-9` candidates |
| Advisory dedupe | `statusCategory != Done AND text ~ "<advisory id>"` per advisory | `FR-4` |

#### Consolidation into follow-up items (`FR-12`)

1. Group findings by **root cause** first (one gate design, one install path decision, one
   packaging configuration), then by **dependency set** or **CI surface**.
2. Each finding has exactly one owner: one `TD-n`, an existing key (`Covered by`), or the Step 8
   refresh. Step 8 may own only findings about `doc/dev/dependencies_audit.md` and the two index
   entries; every other document defect goes to a `TD-n`.
3. Each `TD-n` has: title, priority (highest owned severity: `P0` Highest, `P1` High, `P2`
   Medium, `P3` Low), owned finding and `CG-n` IDs, affected files, checkable acceptance criteria
   (for example "`make` target scans `requirements-dev.txt` and `requirements-otel.txt`; CI runs
   it"), a distinct-from note for every touched key, and the original key for `PYPOST-691`
   residuals.
4. Split a `TD-n` that spans unrelated surfaces or more than about one sprint; merge items closed
   by the same change.
5. The orchestrator creates the `Debt` issues under epic `PYPOST-1612` in Phase D and writes the
   keys back into `60-tech-debt.md`; the report's finding rows link them.

### Target `30-audit-report.md` structure (Step 4)

Bulky generated tables go to `ai-tasks/PYPOST-1620/31-audit-evidence.md` (sections `E-1`–`E-7`):
`E-1` dependency inventory (every declared and locked package), `E-2` lock matrix (every pin
across the three locks, disagreements marked), `E-3` CI step table (every job and step), `E-4`
license rows (all `52` plus uninventoried shipped packages), `E-5` package-data matrix (every
`pypost/` directory and resource, every runtime load), `E-6` documentation claim ledger, `E-7`
gate run digest (every `make` run with times, exit codes, `git status` captures, install log
extract). The report summarizes each and links to it.

1. **Header and executive summary (`AC-1`):** audit commit, date, scale, gate results, top
   findings, `PYPOST-691` scorecard summary, verdict, and the **Jira scope coverage map** (one row
   per row of the map in [10-requirements.md](10-requirements.md)).
2. **Scope, non-goals, and boundaries (`AC-1`):** coordination table, read-only rules.
3. **Gate results, network, triage, and integrity (`AC-12`, `AC-13`, `AC-15`):** every `make` run,
   network availability per target, failing node IDs, flake classification, triage verdicts,
   `git status` capture results, leftovers.
4. **Methodology and coverage honesty (`AC-1`):** methods `M-1`–`M-23`, scanners and self-check
   results, the coverage table, the exhaustive-coverage contract with "`n` of `n`" per set.
5. **Dependency inventory (`FR-1`, `AC-2`).**
6. **Pinning and lock integrity (`FR-2`, `AC-3`).**
7. **Outdated and unused packages (`FR-3`, `AC-4`).**
8. **Security advisories (`FR-4`, `AC-5`).**
9. **Optional dependency groups (`FR-5`, `AC-6`).**
10. **License compliance (`FR-6`, `AC-7`):** including the legal question list for `PYPOST-810`.
11. **CI and automation (`FR-7`, `AC-8`):** per-job table, parity matrix, Dependabot coverage.
12. **Packaging and wheel inventory (`FR-8`, `AC-9`).**
13. **Build reproducibility (`FR-9`, `AC-10`).**
14. **Supply-chain documentation accuracy (`FR-10`, `AC-11`):** counts per document, findings.
15. **`PYPOST-691` delta (`FR-11`, `AC-11`):** scorecard, re-check rows, growth table, new
    surfaces.
16. **Prioritized findings (`FR-13`):** summary table, then finding cards by severity.
17. **Dedupe, capability gaps, and Jira query ledger (`FR-12`, `FR-14`).**
18. **Remediation directions and proposed follow-up items (`FR-12`):** `TD-n` preview with owned
    findings and gaps.
19. **Appendix:** `G` scanner sources verbatim, `H` exact commands and self-check output, `I` Jira
    query ledger.

#### Finding card template

```markdown
#### F-P<n>-<NNN> — <one-line title>

| Field | Content |
| --- | --- |
| ID | F-P<n>-<NNN> |
| Title | <one line> |
| Severity | P<n> (rubric row; refinement or tie rule used, if any) |
| Category | Declaration / Pinning / Lock / Outdated / Unused / Advisory / Optional group / License / CI / Packaging / Reproducibility / Documentation |
| Location | `<path>:<line>` (all locations, or path and section, or job and step) |
| Observation | <what the repository or the make output shows> |
| Evidence | <`path:line`, `make <target>` output with UTC time, or git history> |
| Audience and impact | <user / distributor / contributor / CI, and what goes wrong> |
| Remediation direction | <high-level, enough to scope a ticket, no patch text> |
| Cross-reference | <PYPOST-691 item and delta state / sibling finding or key and what differs / —> |
| Owner | <TD-n (Step 7) and Jira key after Phase D / existing key / Step 8 refresh> |
```

`NNN` is sequential within each severity, assigned when the severity is final. Sibling finding IDs
are always written with their task key.

#### `PYPOST-691` scorecard template

| Follow-up | Jira | Finding | `PYPOST-691` level | Jira status | Landed fix | Delta state | Current evidence | Residual finding |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `R-P1-001` | `PYPOST-777` | `P-003`, `P-004` | P1 | Step 7 (ledger) | Step 4 | Step 4 | Step 4 | Step 4 |

All `12` rows are present, followed by rows for `D-003`, `V-002`, `V-003`, `L-003`, `D-001`,
`M-002`, `M-003`, `L-001`, `A-003`, `A-004`.

### Non-intrusiveness and audit integrity controls

- **Make-only for repository operations:** `td-log run test --task PYPOST-1620 -- make <target>`,
  allowlisted targets only, in the Step 4 order. No raw `pytest`, `flake8`, `mypy`, `pip`,
  `pip-audit`, `pip-licenses`, `uv`, `python -m build`, or `scripts/*.py`. Read-only `git`, `grep`,
  `sed`, `wc`, `ls`, full reading, and the guarded scanners are inspection.
- **No network outside `make`:** no HTTP or API query to PyPI, OSV, GitHub, or any other service;
  no scanner opens a socket; web research happens only in Step 2 and never as audit evidence.
- **Side-effect containment:** stamp guard before every non-installing target; `git status`
  capture before and after every `test`, network, and install run; leftover `*.check` / `*.body`
  handling per `AC-12`; `/home/src/core` is neither read nor deleted.
- **Writes:** Steps 2–7 write only under `ai-tasks/PYPOST-1620/`; scanners write only under
  `/tmp/claude-501/s/111847176385/scratchpad/p1620/out/`; the git-ignored `.venv/`, `build/`, and
  `pypost.egg-info/` change only through the allowed targets. Step 8 writes only the three named
  documents.
- **Integrity check at every phase gate and step end:** `git --no-optional-locks status
  --porcelain` shows nothing but `?? ai-tasks/PYPOST-1620/` and `?? ai-tasks/sprint-2129/`;
  `git diff --stat` is empty (through Step 7); the Phase 0 `sha256sum` values match.
- **End of every step:** `make lint` and `make verify-ai-tasks` through `td-log`, both exit `0`
  (`AC-15`).

### Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| The fast-suite lock test is killed by its `45` s timeout and leaves `requirements-dev.txt.check` / `.body` | Untracked files in the repository (`AC-12`) | Capture after `make test`; record the leftover as a defect; remove only if the target's cleanup failed, logged |
| Network unavailable or flaky | Gate results missing | `M-5` classification; `Not run — network unavailable`; dependent verdicts `Unverifiable`; no substitute |
| `install` upgrades packages in `.venv` during Phase 2 | Later local runs see a different environment | Phase 2 runs after every non-installing target; install log extracted; the end-of-step gates do not depend on versions |
| `install` fails midway and leaves `.venv` partly upgraded | Later `lint` / `verify-ai-tasks` fail | Record exit and log; stop and report; no `make install` repair (not allowlisted) |
| Stamps become stale (for example `pyproject.toml` touched) | `test` or `lint` would install from the network | Stamp guard before each run; stop and report |
| Local `uv` version differs from CI `0.11.31` | Lock check results differ between local and CI | Recorded as an unfixed input (`M-19`); local results stamped as "PATH `uv`, version not known" |
| Advisory results change with time | Non-reproducible findings | UTC time stamp per run; findings cite it |
| A scanner writes into the repository or opens a socket | Breaks `AC-12`, `AC-15` | Audit-hook guard; integrity captures around scanner sessions |
| Reading `.venv` dist-info is mistaken for a gate substitute | Evidence-discipline dispute | Used only for import-name and module-to-distribution maps; capability gaps stay `Unverifiable — no make target` |
| Overlap with sibling or open keys | Duplicate tickets | Coverage states, matching order, Jira query ledger, distinct-from notes |
| Jira unavailable | Dedupe and triage incomplete | Provisional marks; orchestrator completes in Step 7; hardstop if the MCP server fails |
| `HEAD` moves before Step 4 | Numbers differ | Audit commit recorded; differences explained |
| This task's folder affects `make verify-ai-tasks` | Unexpected failure when all steps are `[x]` | `40`, `50`, `60` exist before Steps 5–7 close; `PYPOST-1620` is not in `CODE_AUDIT_TASKS`, so `30` is not required by the verifier |

---

## Q&A

There was no user available during Step 2. Each answer is a documented default decision.

| Question | Answer |
| --- | --- |
| Why is Step 3 `N/A — no behavioral change (audit/analysis only)`? | The task changes no runtime behavior, and `AC-15` forbids edits to `tests/`. Each follow-up ticket writes its own failing repro. |
| In which order do the `make` targets run? | `help`; `test` (baseline) and its re-runs; `lint`, `typecheck`, `verify-ai-tasks`; `check-lock`, `check-lock-dev`, `check-lock-otel`; `check-package-data`; `security-audit`; `check-license-inventory`; end-of-step `lint`, `verify-ai-tasks`. This puts the baseline test first and every `install`-dependent target last (`AC-12`). |
| Why does `test` count as a network target? | `tests/test_lockfile_verification.py:46`–`49` runs `make check-lock-dev` in the repository root, which resolves packages and writes transient files. It gets the same `git status` captures as the other network targets. |
| Is anything sampled? | No. The exhaustive coverage contract lists every enumerable set and its enumerator; Step 4 reports "`n` of `n`" per set. |
| How is "installed versus locked" shown without a `make` target for it? | Gate-level proof is `CG-6` (`Unverifiable — no make target`). The install-source matrix (`M-7`) proves from the recipes that no path installs from a lock, and the `pip` output inside the `make security-audit` and `make check-license-inventory` logs shows the versions an incremental install into the existing `.venv` kept or changed (pip keeps already-satisfying versions; this is not a fresh resolution from ranges). That is evidence from an allowed target's output, not a substitute check. |
| May Step 4 read `.venv` dist-info files? | Only `top_level.txt`, `RECORD`, and `METADATA`, to map import names and `PySide6` modules to distributions. Reading files changes nothing and is allowed by the constraints; they are never used to replace a missing gate (outdated, advisory, SBOM, or install-matches-lock results stay `Unverifiable — no make target`). |
| How are the wheel's runtime-loaded modules and resources found without a wheel member listing? | `M-17`: expected content from `[tool.setuptools]` versus the tracked tree, joined with `S-6` runtime loads (imports, `Path(__file__)`, `glob`, `open`, Qt resource paths). The real member list is `CG-4`. |
| Why is `check-package-data` expected to fail? | `check_package_data.py:25`–`28` requires every `pypost/**/__init__.py`, including those of `pypost/ui/models`, `views`, `workers`, which the package list omits (`PYPOST-1474`). Step 4 records the actual result; a failure is evidence for `FR-8` and covered by `PYPOST-1474`. |
| Is a red `check-lock*` a new finding? | The dev lock drift is `Covered by PYPOST-1567`. The gate design (fresh resolution against a moving index, `M-5`) is a candidate new finding under refinement 2 if it affects more than the dev lock or makes the gate check upstream state rather than the repository. |
| How do `PYPOST-691` ratings map onto the new rubric? | Shown for comparison, not converted (table under the rubric). |
| What separates Partially resolved from Resolved for `R-P2-001`? | The target risk: a committed lock that no install uses does not make installs reproducible, so it is Partially resolved unless every install path uses it. |
| Why is the `dev` extra not license-inventoried by design? | It is contributor-only (`M-12`); license coverage is required for sets an end user installs (runtime and `otel`). The audit still records the dev set's state. |
| Who creates the follow-up Jira issues? | The orchestrator, in Phase D after Step 7, as consolidated `Debt` issues under epic `PYPOST-1612`. Keys are written back into `60-tech-debt.md` and linked from the finding rows. |
| Ambiguity: the requirements say Step 4 and Step 7 confirm Jira statuses, but Step 4 makes no Jira calls. | Every status-dependent result in Step 4 is provisional; the orchestrator's run of the Jira query ledger confirms it before Phase D. Delta states never depend on Jira status. |
| Ambiguity: the build-system requirement is in `FR-1` and `FR-4` but has no lock. | It is a fourth set in the inventory (constraint only, no lock version); its advisory status is `CG-2` and its reproducibility effect is a `M-19` row. |
