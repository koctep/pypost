# PYPOST-1620: Audit Evidence (dependencies and supply chain)

Generated evidence tables for [30-audit-report.md](30-audit-report.md). Audit commit `87155c13`, run
date `2026-12-09` (UTC). Every row comes from the guarded scanners `S-1`–`S-8` (report appendix `G`)
or from the `make` logs of Phases 0–2 (`E-7`). Nothing here was produced by a raw tool or a network
query.

## Contents

- [E-1 Dependency inventory](#e-1-dependency-inventory)
- [E-2 Lock matrix](#e-2-lock-matrix)
- [E-3 CI step table](#e-3-ci-step-table)
- [E-4 License rows](#e-4-license-rows)
- [E-5 Package-data matrix](#e-5-package-data-matrix)
- [E-6 Documentation claim ledger](#e-6-documentation-claim-ledger)
- [E-7 Gate run digest](#e-7-gate-run-digest)

## E-1 Dependency inventory

One row per (package, set). `Direct` rows carry both declarations; transitive rows carry their
direct ancestors from the lock `# via` chains. `Locked` is the version in the set's own lock;
`Other locks` lists the same package in another lock. `Fresh` is the version the Phase 1
`check-lock*` run resolved at `2026-12-09T09:05Z` (allowed-target output, `E-7`); `Installed` is the
version the Phase 2 `install` kept (`Requirement already satisfied` lines, `E-7`). License comes
from `LICENSES/transitive.csv` by normalized name, else `not inventoried`.

### E-1.1 Set `runtime` (11 direct, 41 transitive)

| Package | Direct | `pyproject.toml` | `.in` | Match | Pin style | Locked | Other locks | Fresh | Installed | Purpose / via | License |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `cryptography` | yes | `==48.0.1` | `==48.0.1` | yes | exact | `48.0.1` | — | `48.0.1` | `48.0.1` | Encryption at rest (`2` modules) | Apache-2.0 OR BSD-3-Clause |
| `jinja2` | yes | `==3.1.6` | `==3.1.6` | yes | exact | `3.1.6` | — | `3.1.6` | `3.1.6` | Request templating (`3` modules) | BSD License |
| `keyring` | yes | `==25.7.0` | `==25.7.0` | yes | exact | `25.7.0` | — | `25.7.0` | `25.7.0` | OS key store (`1` module, lazy import) | MIT |
| `mcp` | yes | `>=1.27,<2` | `>=1.27,<2` | yes | compatible range | `1.29.0` | — | `1.30.0` | `1.30.0` | MCP server and client SDK (`9` modules) | MIT License |
| `platformdirs` | yes | `==4.10.0` | `==4.10.0` | yes | exact | `4.10.0` | dev `4.14.5` | `4.10.0` | `4.10.0` | Config and data paths (`6` modules) | MIT |
| `prometheus_client` | yes | `==0.25.0` | `==0.25.0` | yes | exact | `0.25.0` | — | `0.25.0` | `0.25.0` | Default metrics backend (`2` modules) | Apache-2.0 AND BSD-2-Clause |
| `pydantic` | yes | `>=2.11,<3` | `>=2.11,<3` | yes | compatible range | `2.13.4` | — | `2.14.4` | `2.14.0` | Models and settings (`17` modules) | MIT |
| `PySide6` | yes | `==6.11.1` | `==6.11.1` | yes | exact | `6.11.1` | — | `6.11.1` | `6.11.1` | Qt GUI toolkit (`137` `pypost/` modules) | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only |
| `PyYAML` | yes | `==6.0.3` | `==6.0.3` | yes | exact | `6.0.3` | — | `6.0.3` | `6.0.3` | YAML collections and manifests (`yaml`, `12` modules) | MIT License |
| `requests` | yes | `==2.34.2` | `==2.34.2` | yes | exact | `2.34.2` | dev `2.34.2` | `2.34.2` | `2.34.2` | Outbound HTTP client (`4` modules) | Apache Software License |
| `sseclient-py` | yes | `==1.9.0` | `==1.9.0` | yes | exact | `1.9.0` | — | `1.9.0` | `1.9.0` | SSE response probe (`sseclient`, `1` module) | Apache Software License v2 |
| `annotated-types` | no | — | — | — | — | `0.8.0` | — | `0.8.0` | `0.8.0` | required by `pydantic` | MIT |
| `anyio` | no | — | — | — | — | `4.14.2` | — | `4.16.0` | `4.15.1` | required by `mcp` | MIT |
| `attrs` | no | — | — | — | — | `26.1.0` | — | `26.1.0` | `26.1.0` | required by `mcp` | MIT |
| `backports-tarfile` | no | — | — | — | — | `1.2.0` | — | `1.2.0` | `not installed` | required by `keyring` | MIT License |
| `certifi` | no | — | — | — | — | `2026.7.22` | dev `2026.10.23` | `2026.11.20` | `2026.7.22` | required by `mcp`, `requests` | Mozilla Public License 2.0 (MPL 2.0) |
| `cffi` | no | — | — | — | — | `2.1.1` | — | `2.1.1` | `2.1.1` | required by `cryptography` | MIT-0 |
| `charset-normalizer` | no | — | — | — | — | `3.5.1` | dev `3.5.2` | `3.5.3` | `3.5.2` | required by `requests` | MIT |
| `click` | no | — | — | — | — | `8.4.2` | — | `8.5.1` | `8.5.0` | required by `mcp` | BSD-3-Clause |
| `h11` | no | — | — | — | — | `0.16.0` | — | `0.16.0` | `0.16.0` | required by `mcp` | MIT License |
| `httpcore` | no | — | — | — | — | `1.0.9` | — | `1.0.9` | `1.0.9` | required by `mcp` | BSD-3-Clause |
| `httpx` | no | — | — | — | — | `0.28.1` | — | `0.29.0` | `0.28.1` | required by `mcp` | BSD License |
| `httpx-sse` | no | — | — | — | — | `0.4.3` | — | `0.4.3` | `0.4.3` | required by `mcp` | MIT |
| `idna` | no | — | — | — | — | `3.19` | dev `3.20` | `3.21` | `3.20` | required by `mcp`, `requests` | BSD-3-Clause |
| `importlib-metadata` | no | — | — | — | — | `9.0.0` | — | `10.2.0` | `not installed` | required by `keyring` | Apache-2.0 |
| `jaraco-classes` | no | — | — | — | — | `3.4.0` | — | `3.4.0` | `3.4.0` | required by `keyring` | MIT License |
| `jaraco-context` | no | — | — | — | — | `6.1.2` | — | `6.1.2` | `6.1.2` | required by `keyring` | MIT |
| `jaraco-functools` | no | — | — | — | — | `4.6.0` | — | `4.6.0` | `4.6.0` | required by `keyring` | MIT |
| `jeepney` | no | — | — | — | — | `0.9.0` | — | `0.9.0` | `0.9.0` | required by `keyring` | MIT |
| `jsonschema` | no | — | — | — | — | `4.26.0` | — | `4.26.0` | `4.26.0` | required by `mcp` | MIT |
| `jsonschema-specifications` | no | — | — | — | — | `2025.9.1` | — | `2025.9.1` | `2025.9.1` | required by `mcp` | MIT |
| `markupsafe` | no | — | — | — | — | `3.0.3` | — | `3.0.4` | `3.0.4` | required by `jinja2` | BSD-3-Clause |
| `more-itertools` | no | — | — | — | — | `11.1.0` | — | `11.2.1` | `11.1.0` | required by `keyring` | MIT |
| `pycparser` | no | — | — | — | — | `3.0` | — | `3.12` | `3.11` | required by `cryptography` | BSD-3-Clause |
| `pydantic-core` | no | — | — | — | — | `2.46.4` | — | `2.50.5` | `2.50.0` | required by `pydantic` | MIT |
| `pydantic-settings` | no | — | — | — | — | `2.15.0` | — | `2.16.4` | `2.15.0` | required by `mcp` | MIT |
| `pyjwt` | no | — | — | — | — | `2.13.0` | — | `2.15.1` | `2.15.1` | required by `mcp` | MIT |
| `pyside6-addons` | no | — | — | — | — | `6.11.1` | — | `6.11.1` | `6.11.1` | required by `pyside6` | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only |
| `pyside6-essentials` | no | — | — | — | — | `6.11.1` | — | `6.11.1` | `6.11.1` | required by `pyside6` | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only |
| `python-dotenv` | no | — | — | — | — | `1.2.3` | — | `1.2.4` | `1.2.4` | required by `mcp` | BSD-3-Clause |
| `python-multipart` | no | — | — | — | — | `0.0.32` | — | `0.0.34` | `0.0.32` | required by `mcp` | Apache-2.0 |
| `referencing` | no | — | — | — | — | `0.37.0` | — | `0.37.0` | `0.37.0` | required by `mcp` | MIT |
| `rpds-py` | no | — | — | — | — | `2026.6.3` | — | `2026.9.1` | `2026.9.1` | required by `mcp` | MIT |
| `secretstorage` | no | — | — | — | — | `3.5.0` | — | `3.5.0` | `3.5.0` | required by `keyring` | BSD-3-Clause |
| `shiboken6` | no | — | — | — | — | `6.11.1` | — | `6.11.1` | `6.11.1` | required by `pyside6` | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only |
| `sse-starlette` | no | — | — | — | — | `3.4.8` | — | `3.7.1` | `3.5.0` | required by `mcp` | BSD-3-Clause |
| `starlette` | no | — | — | — | — | `1.6.0` | — | `1.10.0` | `1.7.0` | required by `mcp` | BSD-3-Clause |
| `typing-extensions` | no | — | — | — | — | `4.16.0` | dev `4.16.0`, otel `4.16.0` | `4.16.0` | `4.16.0` | required by `mcp`, `pydantic` | PSF-2.0 |
| `typing-inspection` | no | — | — | — | — | `0.4.4` | — | `0.4.5` | `0.4.4` | required by `mcp`, `pydantic` | MIT |
| `urllib3` | no | — | — | — | — | `2.7.0` | dev `2.8.0` | `2.8.0` | `2.8.0` | required by `requests` | MIT |
| `uvicorn` | no | — | — | — | — | `0.52.4` | — | `0.56.0` | `0.54.0` | required by `mcp` | BSD-3-Clause |
| `zipp` | no | — | — | — | — | `4.1.0` | — | `4.1.2` | `not installed` | required by `keyring` | MIT |

### E-1.2 Set `dev` (10 direct, 39 transitive)

| Package | Direct | `pyproject.toml` | `.in` | Match | Pin style | Locked | Other locks | Fresh | Installed | Purpose / via | License |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `flake8` | yes | `>=7,<8` | `>=7,<8` | yes | compatible range | `7.5.0` | — | `7.5.0` | `7.4.1` | Lint (`Makefile:241`, CI `:134`) | not inventoried |
| `flake8-print` | yes | `>=5,<6` | `>=5,<6` | yes | compatible range | `5.0.0` | — | `5.0.0` | `5.0.0` | `T201` plugin (`.flake8:3`, `check_test_lint_baseline.py:132`) | not inventoried |
| `mypy` | yes | `>=1.15,<2` | `>=1.15,<2` | yes | compatible range | `1.20.2` | — | `1.20.2` | `1.20.2` | Type check (`make typecheck`) | not inventoried |
| `pip-audit` | yes | `>=2,<4` | `>=2,<4` | yes | compatible range (new major allowed) | `2.10.1` | — | `2.10.1` | `2.10.1` | CVE scan (`Makefile:254`, CI `:369`) | not inventoried |
| `pip-licenses` | yes | `>=5,<6` | `>=5,<6` | yes | compatible range | `5.5.5` | — | `5.5.5` | `5.5.5` | License inventory (`generate_license_inventory.py:56`) | not inventoried |
| `pytest` | yes | `>=8,<9` | `>=8,<9` | yes | compatible range | `8.4.2` | — | `8.4.2` | `8.4.2` | Test runner (`523` test files) | not inventoried |
| `pytest-cov` | yes | `>=6,<7` | `>=6,<7` | yes | compatible range | `6.3.0` | — | `6.3.0` | `6.3.0` | Coverage (`make test-cov`, CI `--cov`) | not inventoried |
| `pytest-timeout` | yes | `>=2,<3` | `>=2,<3` | yes | compatible range | `2.4.0` | — | `2.4.0` | `2.4.0` | Per-test timeouts (`timeout` marker, `pyproject.toml:102`) | not inventoried |
| `types-PySide6` | yes | `>=6.10,<7` | `>=6.10,<7` | yes | compatible range | `6.10.3.0` | — | `6.10.3.0` | `6.10.3.0` | Stubs for `mypy` | not inventoried |
| `types-PyYAML` | yes | `>=6,<7` | `>=6,<7` | yes | compatible range | `6.0.12.20261103` | — | `6.0.12.20261206` | `6.0.12.20260906` | Stubs for `mypy` | not inventoried |
| `boolean-py` | no | — | — | — | — | `5.0` | — | `5.0` | `5.0` | required by `pip-audit` | not inventoried |
| `cachecontrol` | no | — | — | — | — | `0.14.4` | — | `0.15.0` | `0.14.4` | required by `pip-audit` | not inventoried |
| `certifi` | no | — | — | — | — | `2026.10.23` | prod `2026.7.22` | `2026.11.20` | `2026.7.22` | required by `pip-audit` | Mozilla Public License 2.0 (MPL 2.0) |
| `charset-normalizer` | no | — | — | — | — | `3.5.2` | prod `3.5.1` | `3.5.3` | `3.5.2` | required by `pip-audit` | MIT |
| `coverage` | no | — | — | — | — | `7.17.2` | — | `7.18.0` | `7.16.2` | required by `pytest-cov` | not inventoried |
| `cyclonedx-python-lib` | no | — | — | — | — | `11.12.0` | — | `11.14.0` | `11.12.0` | required by `pip-audit` | not inventoried |
| `defusedxml` | no | — | — | — | — | `0.7.1` | — | `0.7.1` | `0.7.1` | required by `pip-audit` | not inventoried |
| `filelock` | no | — | — | — | — | `4.2.9` | — | `4.4.1` | `4.1.0` | required by `pip-audit` | not inventoried |
| `idna` | no | — | — | — | — | `3.20` | prod `3.19` | `3.21` | `3.20` | required by `pip-audit` | BSD-3-Clause |
| `iniconfig` | no | — | — | — | — | `2.3.1` | — | `2.3.1` | `2.3.1` | required by `pytest` | not inventoried |
| `librt` | no | — | — | — | — | `0.16.0` | — | `0.17.0` | `0.16.0` | required by `mypy` | not inventoried |
| `license-expression` | no | — | — | — | — | `30.4.4` | — | `30.4.4` | `30.4.4` | required by `pip-audit` | not inventoried |
| `markdown-it-py` | no | — | — | — | — | `4.2.0` | — | `4.3.0` | `4.2.0` | required by `pip-audit` | not inventoried |
| `mccabe` | no | — | — | — | — | `0.7.0` | — | `0.7.0` | `0.7.0` | required by `flake8` | not inventoried |
| `mdurl` | no | — | — | — | — | `0.1.2` | — | `0.1.2` | `0.1.2` | required by `pip-audit` | not inventoried |
| `msgpack` | no | — | — | — | — | `1.2.4` | — | `1.2.4` | `1.2.3` | required by `pip-audit` | not inventoried |
| `mypy-extensions` | no | — | — | — | — | `1.2.0` | — | `1.2.0` | `1.1.0` | required by `mypy` | not inventoried |
| `packageurl-python` | no | — | — | — | — | `0.17.6` | — | `0.17.6` | `0.17.6` | required by `pip-audit` | not inventoried |
| `packaging` | no | — | — | — | — | `26.3` | — | `26.4` | `26.3` | required by `pip-audit`, `pytest` | not inventoried |
| `pathspec` | no | — | — | — | — | `1.1.1` | — | `1.1.1` | `1.1.1` | required by `mypy` | not inventoried |
| `pip` | no | — | — | — | — | `26.3` | — | `26.3` | `26.2.1` | required by `pip-audit` | not inventoried |
| `pip-api` | no | — | — | — | — | `0.0.35` | — | `0.0.35` | `0.0.35` | required by `pip-audit` | not inventoried |
| `pip-requirements-parser` | no | — | — | — | — | `32.0.1` | — | `32.0.1` | `32.0.1` | required by `pip-audit` | not inventoried |
| `platformdirs` | no | — | — | — | — | `4.14.5` | prod `4.10.0` | `4.14.10` | `4.10.0` | required by `pip-audit` | MIT |
| `pluggy` | no | — | — | — | — | `1.7.0` | — | `1.7.0` | `1.6.0` | required by `pytest`, `pytest-cov` | not inventoried |
| `prettytable` | no | — | — | — | — | `3.18.0` | — | `3.19.0` | `3.18.0` | required by `pip-licenses` | not inventoried |
| `py-serializable` | no | — | — | — | — | `2.2.0` | — | `2.2.0` | `2.1.0` | required by `pip-audit` | not inventoried |
| `pycodestyle` | no | — | — | — | — | `2.15.0` | — | `2.15.0` | `2.15.0` | required by `flake8`, `flake8-print` | not inventoried |
| `pyflakes` | no | — | — | — | — | `4.1.0` | — | `4.1.0` | `4.0.3` | required by `flake8` | not inventoried |
| `pygments` | no | — | — | — | — | `2.21.0` | — | `2.21.0` | `2.21.0` | required by `pip-audit`, `pytest` | not inventoried |
| `pyparsing` | no | — | — | — | — | `3.3.3` | — | `3.3.3` | `3.3.3` | required by `pip-audit` | not inventoried |
| `requests` | no | — | — | — | — | `2.34.2` | prod `2.34.2` | `2.34.2` | `2.34.2` | required by `pip-audit` | Apache Software License |
| `rich` | no | — | — | — | — | `15.0.0` | — | `15.0.0` | `15.0.0` | required by `pip-audit` | not inventoried |
| `sortedcontainers` | no | — | — | — | — | `2.4.0` | — | `2.4.0` | `2.4.0` | required by `pip-audit` | not inventoried |
| `tomli` | no | — | — | — | — | `2.5.0` | — | `2.5.0` | `2.5.0` | required by `pip-audit` | not inventoried |
| `tomli-w` | no | — | — | — | — | `1.2.0` | — | `1.2.0` | `1.2.0` | required by `pip-audit` | not inventoried |
| `typing-extensions` | no | — | — | — | — | `4.16.0` | otel `4.16.0`, prod `4.16.0` | `4.16.0` | `4.16.0` | required by `mypy`, `pip-audit` | PSF-2.0 |
| `urllib3` | no | — | — | — | — | `2.8.0` | prod `2.7.0` | `2.8.0` | `2.8.0` | required by `pip-audit` | MIT |
| `wcwidth` | no | — | — | — | — | `0.9.4` | — | `0.9.6` | `0.9.2` | required by `pip-licenses` | not inventoried |

### E-1.3 Set `otel` (2 direct, 2 transitive)

| Package | Direct | `pyproject.toml` | `.in` | Match | Pin style | Locked | Other locks | Fresh | Installed | Purpose / via | License |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `opentelemetry-api` | yes | `==1.42.1` | `==1.42.1` | yes | exact | `1.42.1` | — | `1.42.1` | `1.42.1` | Optional OTel metrics backend (`metrics_otel.py:9`, guarded) | not inventoried |
| `opentelemetry-sdk` | yes | `==1.42.1` | `==1.42.1` | yes | exact | `1.42.1` | — | `1.42.1` | `1.42.1` | Optional OTel SDK (`metrics_otel.py:11`, guarded) | not inventoried |
| `opentelemetry-semantic-conventions` | no | — | — | — | — | `0.63b1` | — | `0.63b1` | `0.63b1` | required by `opentelemetry-sdk` | not inventoried |
| `typing-extensions` | no | — | — | — | — | `4.16.0` | dev `4.16.0`, prod `4.16.0` | `4.16.0` | `4.16.0` | required by `opentelemetry-api`, `opentelemetry-sdk` | PSF-2.0 |

### E-1.4 Set `build-system` (1 direct, 0 transitive)

| Package | Direct | `pyproject.toml` | `.in` | Match | Pin style | Locked | Other locks | Fresh | Installed | Purpose / via | License |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `setuptools` | yes | `>=64` | `—` | yes | open range | `—` | — | `—` | `—` | Build backend | not inventoried |

Declaration mismatches between `pyproject.toml` and `requirements*.in`: `0`; entry order equal in
all three pairs (`order_equal_*` = `True`).

## E-2 Lock matrix

Every pin across the three locks (`105` pins, `97` names). `≠` marks a cross-lock disagreement.
`Fresh` = version resolved by the Phase 1 `check-lock*` run for that lock; `drift` marks a
difference from the committed pin.

| Package | `requirements.txt` | `requirements-dev.txt` | `requirements-otel.txt` | Cross-lock | Fresh (prod / dev / otel) |
| --- | --- | --- | --- | --- | --- |
| `annotated-types` | `0.8.0` | — | — | — | `0.8.0` / — / — |
| `anyio` | `4.14.2` | — | — | — | `4.16.0` drift / — / — |
| `attrs` | `26.1.0` | — | — | — | `26.1.0` / — / — |
| `backports-tarfile` | `1.2.0` | — | — | — | `1.2.0` / — / — |
| `boolean-py` | — | `5.0` | — | — | — / `5.0` / — |
| `cachecontrol` | — | `0.14.4` | — | — | — / `0.15.0` drift / — |
| `certifi` | `2026.7.22` | `2026.10.23` | — | ≠ | `2026.11.20` drift / `2026.11.20` drift / — |
| `cffi` | `2.1.1` | — | — | — | `2.1.1` / — / — |
| `charset-normalizer` | `3.5.1` | `3.5.2` | — | ≠ | `3.5.3` drift / `3.5.3` drift / — |
| `click` | `8.4.2` | — | — | — | `8.5.1` drift / — / — |
| `coverage` | — | `7.17.2` | — | — | — / `7.18.0` drift / — |
| `cryptography` | `48.0.1` | — | — | — | `48.0.1` / — / — |
| `cyclonedx-python-lib` | — | `11.12.0` | — | — | — / `11.14.0` drift / — |
| `defusedxml` | — | `0.7.1` | — | — | — / `0.7.1` / — |
| `filelock` | — | `4.2.9` | — | — | — / `4.4.1` drift / — |
| `flake8` | — | `7.5.0` | — | — | — / `7.5.0` / — |
| `flake8-print` | — | `5.0.0` | — | — | — / `5.0.0` / — |
| `h11` | `0.16.0` | — | — | — | `0.16.0` / — / — |
| `httpcore` | `1.0.9` | — | — | — | `1.0.9` / — / — |
| `httpx` | `0.28.1` | — | — | — | `0.29.0` drift / — / — |
| `httpx-sse` | `0.4.3` | — | — | — | `0.4.3` / — / — |
| `idna` | `3.19` | `3.20` | — | ≠ | `3.21` drift / `3.21` drift / — |
| `importlib-metadata` | `9.0.0` | — | — | — | `10.2.0` drift / — / — |
| `iniconfig` | — | `2.3.1` | — | — | — / `2.3.1` / — |
| `jaraco-classes` | `3.4.0` | — | — | — | `3.4.0` / — / — |
| `jaraco-context` | `6.1.2` | — | — | — | `6.1.2` / — / — |
| `jaraco-functools` | `4.6.0` | — | — | — | `4.6.0` / — / — |
| `jeepney` | `0.9.0` | — | — | — | `0.9.0` / — / — |
| `jinja2` | `3.1.6` | — | — | — | `3.1.6` / — / — |
| `jsonschema` | `4.26.0` | — | — | — | `4.26.0` / — / — |
| `jsonschema-specifications` | `2025.9.1` | — | — | — | `2025.9.1` / — / — |
| `keyring` | `25.7.0` | — | — | — | `25.7.0` / — / — |
| `lazy-importer` | — | — | — | — | `0.1.0` added / — / — |
| `librt` | — | `0.16.0` | — | — | — / `0.17.0` drift / — |
| `license-expression` | — | `30.4.4` | — | — | — / `30.4.4` / — |
| `markdown-it-py` | — | `4.2.0` | — | — | — / `4.3.0` drift / — |
| `markupsafe` | `3.0.3` | — | — | — | `3.0.4` drift / — / — |
| `mccabe` | — | `0.7.0` | — | — | — / `0.7.0` / — |
| `mcp` | `1.29.0` | — | — | — | `1.30.0` drift / — / — |
| `mdurl` | — | `0.1.2` | — | — | — / `0.1.2` / — |
| `more-itertools` | `11.1.0` | — | — | — | `11.2.1` drift / — / — |
| `msgpack` | — | `1.2.4` | — | — | — / `1.2.4` / — |
| `mypy` | — | `1.20.2` | — | — | — / `1.20.2` / — |
| `mypy-extensions` | — | `1.2.0` | — | — | — / `1.2.0` / — |
| `opentelemetry-api` | — | — | `1.42.1` | — | — / — / `1.42.1` |
| `opentelemetry-sdk` | — | — | `1.42.1` | — | — / — / `1.42.1` |
| `opentelemetry-semantic-conventions` | — | — | `0.63b1` | — | — / — / `0.63b1` |
| `packageurl-python` | — | `0.17.6` | — | — | — / `0.17.6` / — |
| `packaging` | — | `26.3` | — | — | — / `26.4` drift / — |
| `pathspec` | — | `1.1.1` | — | — | — / `1.1.1` / — |
| `pip` | — | `26.3` | — | — | — / `26.3` / — |
| `pip-api` | — | `0.0.35` | — | — | — / `0.0.35` / — |
| `pip-audit` | — | `2.10.1` | — | — | — / `2.10.1` / — |
| `pip-licenses` | — | `5.5.5` | — | — | — / `5.5.5` / — |
| `pip-requirements-parser` | — | `32.0.1` | — | — | — / `32.0.1` / — |
| `platformdirs` | `4.10.0` | `4.14.5` | — | ≠ | `4.10.0` / `4.14.10` drift / — |
| `pluggy` | — | `1.7.0` | — | — | — / `1.7.0` / — |
| `prettytable` | — | `3.18.0` | — | — | — / `3.19.0` drift / — |
| `prometheus-client` | `0.25.0` | — | — | — | `0.25.0` / — / — |
| `py-serializable` | — | `2.2.0` | — | — | — / `2.2.0` / — |
| `pycodestyle` | — | `2.15.0` | — | — | — / `2.15.0` / — |
| `pycparser` | `3.0` | — | — | — | `3.12` drift / — / — |
| `pydantic` | `2.13.4` | — | — | — | `2.14.4` drift / — / — |
| `pydantic-core` | `2.46.4` | — | — | — | `2.50.5` drift / — / — |
| `pydantic-settings` | `2.15.0` | — | — | — | `2.16.4` drift / — / — |
| `pyflakes` | — | `4.1.0` | — | — | — / `4.1.0` / — |
| `pygments` | — | `2.21.0` | — | — | — / `2.21.0` / — |
| `pyjwt` | `2.13.0` | — | — | — | `2.15.1` drift / — / — |
| `pyparsing` | — | `3.3.3` | — | — | — / `3.3.3` / — |
| `pyside6` | `6.11.1` | — | — | — | `6.11.1` / — / — |
| `pyside6-addons` | `6.11.1` | — | — | — | `6.11.1` / — / — |
| `pyside6-essentials` | `6.11.1` | — | — | — | `6.11.1` / — / — |
| `pytest` | — | `8.4.2` | — | — | — / `8.4.2` / — |
| `pytest-cov` | — | `6.3.0` | — | — | — / `6.3.0` / — |
| `pytest-timeout` | — | `2.4.0` | — | — | — / `2.4.0` / — |
| `python-dotenv` | `1.2.3` | — | — | — | `1.2.4` drift / — / — |
| `python-multipart` | `0.0.32` | — | — | — | `0.0.34` drift / — / — |
| `pyyaml` | `6.0.3` | — | — | — | `6.0.3` / — / — |
| `referencing` | `0.37.0` | — | — | — | `0.37.0` / — / — |
| `requests` | `2.34.2` | `2.34.2` | — | = | `2.34.2` / `2.34.2` / — |
| `rich` | — | `15.0.0` | — | — | — / `15.0.0` / — |
| `rpds-py` | `2026.6.3` | — | — | — | `2026.9.1` drift / — / — |
| `secretstorage` | `3.5.0` | — | — | — | `3.5.0` / — / — |
| `shiboken6` | `6.11.1` | — | — | — | `6.11.1` / — / — |
| `sortedcontainers` | — | `2.4.0` | — | — | — / `2.4.0` / — |
| `sse-starlette` | `3.4.8` | — | — | — | `3.7.1` drift / — / — |
| `sseclient-py` | `1.9.0` | — | — | — | `1.9.0` / — / — |
| `starlette` | `1.6.0` | — | — | — | `1.10.0` drift / — / — |
| `tomli` | — | `2.5.0` | — | — | — / `2.5.0` / — |
| `tomli-w` | — | `1.2.0` | — | — | — / `1.2.0` / — |
| `types-pyside6` | — | `6.10.3.0` | — | — | — / `6.10.3.0` / — |
| `types-pyyaml` | — | `6.0.12.20261103` | — | — | — / `6.0.12.20261206` drift / — |
| `typing-extensions` | `4.16.0` | `4.16.0` | `4.16.0` | = | `4.16.0` / `4.16.0` / `4.16.0` |
| `typing-inspection` | `0.4.4` | — | — | — | `0.4.5` drift / — / — |
| `urllib3` | `2.7.0` | `2.8.0` | — | ≠ | `2.8.0` drift / `2.8.0` / — |
| `uvicorn` | `0.52.4` | — | — | — | `0.56.0` drift / — / — |
| `wcwidth` | — | `0.9.4` | — | — | — / `0.9.6` drift / — |
| `zipp` | `4.1.0` | — | — | — | `4.1.2` drift / — / — |

Summary: hashes `0` / `0` / `0`; fresh resolution prod `53` vs committed `52` (`24` changed, added
`lazy-importer`); dev `14` changed; otel `0` changed. Installed (Phase 2 log) versus lock: prod `16`
differ and `3` locked packages are not installed on Python 3.13 (`backports-tarfile`,
`importlib-metadata`, `zipp`); dev `13` differ; otel `0` differ.

### E-2.1 Installed versus locked (Phase 2 `install` log)

| Lock | Package | Locked | Installed (kept by `pip install -e .[dev,otel]`) |
| --- | --- | --- | --- |
| `prod` | `anyio` | `4.14.2` | `4.15.1` |
| `prod` | `charset-normalizer` | `3.5.1` | `3.5.2` |
| `prod` | `click` | `8.4.2` | `8.5.0` |
| `prod` | `idna` | `3.19` | `3.20` |
| `prod` | `markupsafe` | `3.0.3` | `3.0.4` |
| `prod` | `mcp` | `1.29.0` | `1.30.0` |
| `prod` | `pycparser` | `3.0` | `3.11` |
| `prod` | `pydantic` | `2.13.4` | `2.14.0` |
| `prod` | `pydantic-core` | `2.46.4` | `2.50.0` |
| `prod` | `pyjwt` | `2.13.0` | `2.15.1` |
| `prod` | `python-dotenv` | `1.2.3` | `1.2.4` |
| `prod` | `rpds-py` | `2026.6.3` | `2026.9.1` |
| `prod` | `sse-starlette` | `3.4.8` | `3.5.0` |
| `prod` | `starlette` | `1.6.0` | `1.7.0` |
| `prod` | `urllib3` | `2.7.0` | `2.8.0` |
| `prod` | `uvicorn` | `0.52.4` | `0.54.0` |
| `dev` | `certifi` | `2026.10.23` | `2026.7.22` |
| `dev` | `coverage` | `7.17.2` | `7.16.2` |
| `dev` | `filelock` | `4.2.9` | `4.1.0` |
| `dev` | `flake8` | `7.5.0` | `7.4.1` |
| `dev` | `msgpack` | `1.2.4` | `1.2.3` |
| `dev` | `mypy-extensions` | `1.2.0` | `1.1.0` |
| `dev` | `pip` | `26.3` | `26.2.1` |
| `dev` | `platformdirs` | `4.14.5` | `4.10.0` |
| `dev` | `pluggy` | `1.7.0` | `1.6.0` |
| `dev` | `py-serializable` | `2.2.0` | `2.1.0` |
| `dev` | `pyflakes` | `4.1.0` | `4.0.3` |
| `dev` | `types-pyyaml` | `6.0.12.20261103` | `6.0.12.20260906` |
| `dev` | `wcwidth` | `0.9.4` | `0.9.2` |

## E-3 CI step table

`10` jobs, `64` workflow steps plus `1` composite step; `28` `uses:` lines (`24` third-party refs,
all SHA-pinned, plus `4` local composite refs at `test.yml:27`, `:110`, `:260`, `:295`).
Workflow-level `permissions`: none; `concurrency`: none; `pull_request_target`: none; triggers
`push`, `pull_request` (all branches), `workflow_dispatch` (`test.yml:3`–`8`).

### E-3.1 Jobs

| Job | Line | Runner | `permissions` | Environment / secrets | Install steps | `pip` upgrade | Supply-chain gate (make or raw) |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| `jira-mcp-live-smoke` | 11 | `ubuntu-latest` | `contents: read` | env `jira-live-smoke`, `JIRA_CREDENTIALS` (job env) | :42 | — | — |
| `test` | 95 | `ubuntu-latest` | none (repository default) | — | :129 | :126 | lint (raw flake8 + doc scripts); test (raw pytest) |
| `make-install-smoke` | 250 | `ubuntu-latest` | none (repository default) | — | :279 | :276 | — |
| `agent-e2e` | 286 | `ubuntu-latest` | none (repository default) | — | :314 | :310 | — |
| `security-audit` | 344 | `ubuntu-latest` | none (repository default) | — | :365 | :362 | security-audit (raw pip-audit) |
| `check-license-inventory` | 379 | `ubuntu-latest` | none (repository default) | — | :400 | :397 | check-license-inventory (raw script) |
| `check-lock` | 414 | `ubuntu-latest` | none (repository default) | — | — | — | check-lock |
| `check-lock-dev` | 436 | `ubuntu-latest` | none (repository default) | — | — | — | check-lock-dev |
| `check-lock-otel` | 458 | `ubuntu-latest` | none (repository default) | — | — | — | check-lock-otel |
| `windows-process-stop` | 480 | `windows-latest` | none (repository default) | — | :506 | :503 | — |

### E-3.2 Steps

| Source | Job | # | Line | Kind | Name / ref | Ref style | Dependabot | Unpinned inputs | Gate | Secrets |
| --- | --- | ---: | ---: | --- | --- | --- | --- | --- | --- | --- |
| workflow | `jira-mcp-live-smoke` | 1 | 25 | uses | `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` `# v4.2.2` | SHA + version comment | yes | — | — | — |
| workflow | `jira-mcp-live-smoke` | 2 | 27 | uses | `./.github/actions/install-qt-egl-runtime` | local | no | — | — | — |
| workflow | `jira-mcp-live-smoke` | 3 | 29 | uses | `actions/setup-python@0b93645e9fea7318ecaed2b359559ac225c90a2b` `# v5.3.0` | SHA + version comment | yes | python `"3.11"`; cache key `7` files | — | — |
| workflow | `jira-mcp-live-smoke` | 4 | 42 | run | Install test tooling | — | no | tools and dependencies from pyproject.toml ranges | — | — |
| workflow | `jira-mcp-live-smoke` | 5 | 45 | run | Run protected read-only smoke | — | no | — | — | — |
| workflow | `jira-mcp-live-smoke` | 6 | 51 | run | Write job summary | — | no | — | — | — |
| workflow | `test` | 1 | 106 | uses | `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` `# v4.2.2` | SHA + version comment | yes | — | — | — |
| workflow | `test` | 2 | 110 | uses | `./.github/actions/install-qt-egl-runtime` | local | no | — | — | — |
| workflow | `test` | 3 | 113 | uses | `actions/setup-python@0b93645e9fea7318ecaed2b359559ac225c90a2b` `# v5.3.0` | SHA + version comment | yes | python `${{ matrix.python-version }}`; cache key `7` files | — | — |
| workflow | `test` | 4 | 126 | run | Upgrade pip | — | no | pip install --upgrade pip (unpinned pip) | — | — |
| workflow | `test` | 5 | 129 | run | Install package and dependencies | — | no | tools and dependencies from pyproject.toml ranges | — | — |
| workflow | `test` | 6 | 132 | run | Run lint | — | no | — | lint (raw flake8 + doc scripts) (raw) | — |
| workflow | `test` | 7 | 138 | run | Run tests | — | no | — | test (raw pytest) (raw) | — |
| workflow | `test` | 8 | 150 | run | Verify bounded GUI batch isolation | — | no | — | — | — |
| workflow | `test` | 9 | 153 | run | Verify test log guardrails | — | no | — | — | — |
| workflow | `test` | 10 | 157 | run | Audit test duration budgets | — | no | — | — | — |
| workflow | `test` | 11 | 161 | run | Write job summary | — | no | — | — | — |
| workflow | `test` | 12 | 223 | uses | `actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02` `# v4.6.2` | SHA + version comment | yes | — | — | — |
| workflow | `test` | 13 | 231 | uses | `actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02` `# v4.6.2` | SHA + version comment | yes | — | — | — |
| workflow | `test` | 14 | 241 | uses | `actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02` `# v4.6.2` | SHA + version comment | yes | — | — | — |
| workflow | `make-install-smoke` | 1 | 257 | uses | `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` `# v4.2.2` | SHA + version comment | yes | — | — | — |
| workflow | `make-install-smoke` | 2 | 260 | uses | `./.github/actions/install-qt-egl-runtime` | local | no | — | — | — |
| workflow | `make-install-smoke` | 3 | 263 | uses | `actions/setup-python@0b93645e9fea7318ecaed2b359559ac225c90a2b` `# v5.3.0` | SHA + version comment | yes | python `"3.11"`; cache key `7` files | — | — |
| workflow | `make-install-smoke` | 4 | 276 | run | Upgrade pip | — | no | pip install --upgrade pip (unpinned pip) | — | — |
| workflow | `make-install-smoke` | 5 | 279 | run | Install test tooling | — | no | tools and dependencies from pyproject.toml ranges | — | — |
| workflow | `make-install-smoke` | 6 | 282 | run | Run slow Makefile install smoke | — | no | — | — | — |
| workflow | `agent-e2e` | 1 | 293 | uses | `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` `# v4.2.2` | SHA + version comment | yes | — | — | — |
| workflow | `agent-e2e` | 2 | 295 | uses | `./.github/actions/install-qt-egl-runtime` | local | no | — | — | — |
| workflow | `agent-e2e` | 3 | 297 | uses | `actions/setup-python@0b93645e9fea7318ecaed2b359559ac225c90a2b` `# v5.3.0` | SHA + version comment | yes | python `"3.11"`; cache key `7` files | — | — |
| workflow | `agent-e2e` | 4 | 310 | run | Upgrade pip | — | no | pip install --upgrade pip (unpinned pip) | — | — |
| workflow | `agent-e2e` | 5 | 314 | run | make install | — | no | tools and dependencies from pyproject.toml ranges | — | — |
| workflow | `agent-e2e` | 6 | 318 | run | Run agent e2e env pack via make | — | no | — | — | — |
| workflow | `agent-e2e` | 7 | 321 | run | Write job summary | — | no | — | — | — |
| workflow | `agent-e2e` | 8 | 335 | uses | `actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02` `# v4.6.2` | SHA + version comment | yes | — | — | — |
| workflow | `security-audit` | 1 | 349 | uses | `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` `# v4.2.2` | SHA + version comment | yes | — | — | — |
| workflow | `security-audit` | 2 | 351 | uses | `actions/setup-python@0b93645e9fea7318ecaed2b359559ac225c90a2b` `# v5.3.0` | SHA + version comment | yes | python `"3.11"`; cache key `5` files | — | — |
| workflow | `security-audit` | 3 | 362 | run | Upgrade pip | — | no | pip install --upgrade pip (unpinned pip) | — | — |
| workflow | `security-audit` | 4 | 365 | run | Install dev tooling (pip-audit) | — | no | tools and dependencies from pyproject.toml ranges | — | — |
| workflow | `security-audit` | 5 | 368 | run | Audit dependencies for known CVEs | — | no | — | security-audit (raw pip-audit) (raw) | — |
| workflow | `security-audit` | 6 | 371 | run | Write job summary | — | no | — | — | — |
| workflow | `check-license-inventory` | 1 | 384 | uses | `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` `# v4.2.2` | SHA + version comment | yes | — | — | — |
| workflow | `check-license-inventory` | 2 | 386 | uses | `actions/setup-python@0b93645e9fea7318ecaed2b359559ac225c90a2b` `# v5.3.0` | SHA + version comment | yes | python `"3.11"`; cache key `5` files | — | — |
| workflow | `check-license-inventory` | 3 | 397 | run | Upgrade pip | — | no | pip install --upgrade pip (unpinned pip) | — | — |
| workflow | `check-license-inventory` | 4 | 400 | run | Install dev tooling (pip-licenses) | — | no | tools and dependencies from pyproject.toml ranges | — | — |
| workflow | `check-license-inventory` | 5 | 403 | run | Verify transitive license inventory | — | no | — | check-license-inventory (raw script) (raw) | — |
| workflow | `check-license-inventory` | 6 | 406 | run | Write job summary | — | no | — | — | — |
| workflow | `check-lock` | 1 | 419 | uses | `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` `# v4.2.2` | SHA + version comment | yes | — | — | — |
| workflow | `check-lock` | 2 | 421 | uses | `astral-sh/setup-uv@11f9893b081a58869d3b5fccaea48c9e9e46f990` `# v8.3.2` | SHA + version comment | yes | uv `0.11.31` | — | — |
| workflow | `check-lock` | 3 | 426 | run | Verify production lock file matches source | — | no | — | check-lock (make) | — |
| workflow | `check-lock` | 4 | 429 | run | Write job summary | — | no | — | check-lock (make) | — |
| workflow | `check-lock-dev` | 1 | 441 | uses | `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` `# v4.2.2` | SHA + version comment | yes | — | — | — |
| workflow | `check-lock-dev` | 2 | 443 | uses | `astral-sh/setup-uv@11f9893b081a58869d3b5fccaea48c9e9e46f990` `# v8.3.2` | SHA + version comment | yes | uv `0.11.31` | — | — |
| workflow | `check-lock-dev` | 3 | 448 | run | Verify dev lock file matches source | — | no | — | check-lock-dev (make) | — |
| workflow | `check-lock-dev` | 4 | 451 | run | Write job summary | — | no | — | check-lock-dev (make) | — |
| workflow | `check-lock-otel` | 1 | 463 | uses | `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` `# v4.2.2` | SHA + version comment | yes | — | — | — |
| workflow | `check-lock-otel` | 2 | 465 | uses | `astral-sh/setup-uv@11f9893b081a58869d3b5fccaea48c9e9e46f990` `# v8.3.2` | SHA + version comment | yes | uv `0.11.31` | — | — |
| workflow | `check-lock-otel` | 3 | 470 | run | Verify otel lock file matches source | — | no | — | check-lock-otel (make) | — |
| workflow | `check-lock-otel` | 4 | 473 | run | Write job summary | — | no | — | check-lock-otel (make) | — |
| workflow | `windows-process-stop` | 1 | 488 | uses | `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` `# v4.2.2` | SHA + version comment | yes | — | — | — |
| workflow | `windows-process-stop` | 2 | 490 | uses | `actions/setup-python@0b93645e9fea7318ecaed2b359559ac225c90a2b` `# v5.3.0` | SHA + version comment | yes | python `"3.11"`; cache key `7` files | — | — |
| workflow | `windows-process-stop` | 3 | 503 | run | Upgrade pip | — | no | pip install --upgrade pip (unpinned pip) | — | — |
| workflow | `windows-process-stop` | 4 | 506 | run | Install test dependencies | — | no | tools and dependencies from pyproject.toml ranges | — | — |
| workflow | `windows-process-stop` | 5 | 509 | run | Run Windows process stop escalation & stress suite | — | no | — | — | — |
| workflow | `windows-process-stop` | 6 | 514 | run | Write job summary | — | no | — | — | — |
| composite | `(composite) install-qt-egl-runtime` | 1 | 6 | run | Install Qt / EGL runtime (PySide6 headless) | — | no | apt-get install of 8 unversioned packages: libdbus-1-3, libegl1, libfontconfig1, libfreetype6, libglib2.0-0, libgl1, libxcb-cursor0, libxkbcommon0; apt-get update (live Ubuntu archive state) | — | — |

## E-4 License rows

All `52` rows of `LICENSES/transitive.csv` (`S-5`, categories per `M-13`), then every shipped
package that is not inventoried. `Lock` = version in `requirements.txt`.

| # | Name | Version | Lock | License (raw) | Category | SPDX (normalized) | Quality issue |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 1 | `Jinja2` | `3.1.6` | `3.1.6` | BSD License | permissive | BSD-? (variant not stated) | non-SPDX spelling |
| 2 | `MarkupSafe` | `3.0.3` | `3.0.3` | BSD-3-Clause | permissive | BSD-3-Clause | — |
| 3 | `PyJWT` | `2.13.0` | `2.13.0` | MIT | permissive | MIT | — |
| 4 | `PySide6` | `6.11.1` | `6.11.1` | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | dual or choice (least restrictive: weak copyleft) | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | — |
| 5 | `PySide6_Addons` | `6.11.1` | `6.11.1` | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | dual or choice (least restrictive: weak copyleft) | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | — |
| 6 | `PySide6_Essentials` | `6.11.1` | `6.11.1` | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | dual or choice (least restrictive: weak copyleft) | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | — |
| 7 | `PyYAML` | `6.0.3` | `6.0.3` | MIT License | permissive | MIT | non-SPDX spelling |
| 8 | `SecretStorage` | `3.5.0` | `3.5.0` | BSD-3-Clause | permissive | BSD-3-Clause | — |
| 9 | `annotated-types` | `0.8.0` | `0.8.0` | MIT | permissive | MIT | — |
| 10 | `anyio` | `4.14.2` | `4.14.2` | MIT | permissive | MIT | — |
| 11 | `attrs` | `26.1.0` | `26.1.0` | MIT | permissive | MIT | — |
| 12 | `backports.tarfile` | `1.2.0` | `1.2.0` | MIT License | permissive | MIT | non-SPDX spelling |
| 13 | `certifi` | `2026.7.22` | `2026.7.22` | Mozilla Public License 2.0 (MPL 2.0) | weak copyleft | MPL-2.0 | non-SPDX spelling |
| 14 | `cffi` | `2.1.1` | `2.1.1` | MIT-0 | permissive | MIT-0 | — |
| 15 | `charset-normalizer` | `3.5.1` | `3.5.1` | MIT | permissive | MIT | — |
| 16 | `click` | `8.4.2` | `8.4.2` | BSD-3-Clause | permissive | BSD-3-Clause | — |
| 17 | `cryptography` | `48.0.1` | `48.0.1` | Apache-2.0 OR BSD-3-Clause | dual or choice (least restrictive: permissive) | Apache-2.0 OR BSD-3-Clause | — |
| 18 | `h11` | `0.16.0` | `0.16.0` | MIT License | permissive | MIT | non-SPDX spelling |
| 19 | `httpcore` | `1.0.9` | `1.0.9` | BSD-3-Clause | permissive | BSD-3-Clause | — |
| 20 | `httpx` | `0.28.1` | `0.28.1` | BSD License | permissive | BSD-? (variant not stated) | non-SPDX spelling |
| 21 | `httpx-sse` | `0.4.3` | `0.4.3` | MIT | permissive | MIT | — |
| 22 | `idna` | `3.19` | `3.19` | BSD-3-Clause | permissive | BSD-3-Clause | — |
| 23 | `importlib_metadata` | `9.0.0` | `9.0.0` | Apache-2.0 | permissive | Apache-2.0 | — |
| 24 | `jaraco.classes` | `3.4.0` | `3.4.0` | MIT License | permissive | MIT | non-SPDX spelling |
| 25 | `jaraco.context` | `6.1.2` | `6.1.2` | MIT | permissive | MIT | — |
| 26 | `jaraco.functools` | `4.6.0` | `4.6.0` | MIT | permissive | MIT | — |
| 27 | `jeepney` | `0.9.0` | `0.9.0` | MIT | permissive | MIT | — |
| 28 | `jsonschema` | `4.26.0` | `4.26.0` | MIT | permissive | MIT | — |
| 29 | `jsonschema-specifications` | `2025.9.1` | `2025.9.1` | MIT | permissive | MIT | — |
| 30 | `keyring` | `25.7.0` | `25.7.0` | MIT | permissive | MIT | — |
| 31 | `mcp` | `1.29.0` | `1.29.0` | MIT License | permissive | MIT | non-SPDX spelling |
| 32 | `more-itertools` | `11.1.0` | `11.1.0` | MIT | permissive | MIT | — |
| 33 | `platformdirs` | `4.10.0` | `4.10.0` | MIT | permissive | MIT | — |
| 34 | `prometheus_client` | `0.25.0` | `0.25.0` | Apache-2.0 AND BSD-2-Clause | permissive | Apache-2.0 AND BSD-2-Clause | — |
| 35 | `pycparser` | `3.0` | `3.0` | BSD-3-Clause | permissive | BSD-3-Clause | — |
| 36 | `pydantic` | `2.13.4` | `2.13.4` | MIT | permissive | MIT | — |
| 37 | `pydantic-settings` | `2.15.0` | `2.15.0` | MIT | permissive | MIT | — |
| 38 | `pydantic_core` | `2.46.4` | `2.46.4` | MIT | permissive | MIT | — |
| 39 | `python-dotenv` | `1.2.3` | `1.2.3` | BSD-3-Clause | permissive | BSD-3-Clause | — |
| 40 | `python-multipart` | `0.0.32` | `0.0.32` | Apache-2.0 | permissive | Apache-2.0 | — |
| 41 | `referencing` | `0.37.0` | `0.37.0` | MIT | permissive | MIT | — |
| 42 | `requests` | `2.34.2` | `2.34.2` | Apache Software License | permissive | Apache-2.0 (version not stated) | non-SPDX spelling |
| 43 | `rpds-py` | `2026.6.3` | `2026.6.3` | MIT | permissive | MIT | — |
| 44 | `shiboken6` | `6.11.1` | `6.11.1` | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | dual or choice (least restrictive: weak copyleft) | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | — |
| 45 | `sse-starlette` | `3.4.8` | `3.4.8` | BSD-3-Clause | permissive | BSD-3-Clause | — |
| 46 | `sseclient-py` | `1.9.0` | `1.9.0` | Apache Software License v2 | permissive | Apache-2.0 | non-SPDX spelling; URL `UNKNOWN` |
| 47 | `starlette` | `1.6.0` | `1.6.0` | BSD-3-Clause | permissive | BSD-3-Clause | — |
| 48 | `typing-inspection` | `0.4.4` | `0.4.4` | MIT | permissive | MIT | — |
| 49 | `typing_extensions` | `4.16.0` | `4.16.0` | PSF-2.0 | permissive | PSF-2.0 | — |
| 50 | `urllib3` | `2.7.0` | `2.7.0` | MIT | permissive | MIT | — |
| 51 | `uvicorn` | `0.52.3` | `0.52.4` | BSD-3-Clause | permissive | BSD-3-Clause | version 0.52.3 != requirements.txt 0.52.4 |
| 52 | `zipp` | `4.1.0` | `4.1.0` | MIT | permissive | MIT | — |

### E-4.1 Shipped but not inventoried

| Package | Set | Locked | Reason |
| --- | --- | --- | --- |
| `opentelemetry-api` | `otel` extra (user-installable) | `1.42.1` | Inventory filters to `requirements.txt` names (`generate_license_inventory.py:74`–`91`) |
| `opentelemetry-sdk` | `otel` extra (user-installable) | `1.42.1` | Inventory filters to `requirements.txt` names (`generate_license_inventory.py:74`–`91`) |
| `opentelemetry-semantic-conventions` | `otel` extra (user-installable) | `0.63b1` | Inventory filters to `requirements.txt` names (`generate_license_inventory.py:74`–`91`) |
| `lazy-importer` | runtime (fresh resolution only) | — (not in the committed lock) | Added by the Phase 1 fresh resolution of `requirements.in`; any install from ranges can ship it before the lock or the inventory knows it |
| `setuptools` | build system (not shipped) | — (no lock) | Recorded only; build-time dependency |

## E-5 Package-data matrix

`19` listed packages; `24` `pypost/` directories with tracked files; `345` tracked files under
`pypost/`; expected wheel members (`M-17`) `338`; excluded files `24` (`12` `.py`, `12` resources).
`MANIFEST.in`: absent; `include-package-data`: not set, so the setuptools default for
`pyproject.toml` projects (`true`) applies with no SCM plugin; the file list then comes from the
existing git-ignored `pypost.egg-info/SOURCES.txt`, which still lists the `styles` and `theme`
modules (`:282`–`285`), so a wheel built on local state can carry them while a clean build omits
them (report § 12, `F-P2-013`).

### E-5.1 Directories

| Directory | `__init__.py` | Tracked files | Listed in `packages` | Non-Python files |
| --- | --- | ---: | --- | --- |
| `pypost` | yes | 5 | yes | — |
| `pypost/agent` | yes | 11 | yes | — |
| `pypost/core` | yes | 126 | yes | — |
| `pypost/core/key_sources` | yes | 10 | yes | — |
| `pypost/core/qt` | yes | 22 | yes | — |
| `pypost/fixtures` | yes | 5 | yes | — |
| `pypost/models` | yes | 12 | yes | — |
| `pypost/ui` | yes | 17 | yes | — |
| `pypost/ui/delegates` | yes | 5 | yes | — |
| `pypost/ui/dialogs` | yes | 11 | yes | — |
| `pypost/ui/models` | yes | 3 | **no** | — |
| `pypost/ui/presenters` | yes | 31 | yes | — |
| `pypost/ui/resources/icons` | no | 10 | **no** | `branch-closed.svg`, `branch-open.svg`, `close-hover.svg`, `close.svg`, `collection.svg`, `method-delete.svg`, `method-get.svg`, `method-patch.svg`, `method-post.svg`, `method-put.svg` |
| `pypost/ui/styles` | no | 5 | **no** | `main.qss`, `ui_tokens.qss` |
| `pypost/ui/theme` | no | 1 | **no** | — |
| `pypost/ui/views` | yes | 2 | **no** | — |
| `pypost/ui/widgets` | yes | 21 | yes | — |
| `pypost/ui/widgets/environments` | yes | 3 | yes | — |
| `pypost/ui/widgets/fold` | yes | 10 | yes | — |
| `pypost/ui/widgets/mcp_client` | yes | 7 | yes | — |
| `pypost/ui/widgets/settings` | yes | 10 | yes | — |
| `pypost/ui/widgets/validate` | yes | 7 | yes | — |
| `pypost/ui/widgets/websocket` | yes | 8 | yes | — |
| `pypost/ui/workers` | yes | 3 | **no** | — |

### E-5.2 Excluded files and their runtime use

| File | Kind | Loaded or imported by | Start path of | Effect (`M-17`) | Owner |
| --- | --- | --- | --- | --- | --- |
| `pypost/ui/models/__init__.py` | module | package `__init__` | `pypost`, `pypost-agent-ui-mcp` | start fails | `PYPOST-1474` |
| `pypost/ui/models/collection_variables_table_model.py` | module | `pypost/ui/delegates/conflict_strategy_delegate.py:22`, `pypost/ui/dialogs/import_collection_variables_dialog.py:27`, `pypost/ui/views/collection_variables_table_view.py:8` | `pypost`, `pypost-agent-ui-mcp` | start fails | `PYPOST-1474` |
| `pypost/ui/models/hidden_fields_table_model.py` | module | `pypost/ui/widgets/hidden_fields_table.py:15` | `pypost`, `pypost-agent-ui-mcp` | start fails | `PYPOST-1474` |
| `pypost/ui/resources/icons/branch-closed.svg` | resource | `%ICONS_DIR%` in `.qss` (`style_manager.py:85`–`86`) | — | feature lost (unstyled UI or blank icon) | `F-P2-001` |
| `pypost/ui/resources/icons/branch-open.svg` | resource | `%ICONS_DIR%` in `.qss` (`style_manager.py:85`–`86`) | — | feature lost (unstyled UI or blank icon) | `F-P2-001` |
| `pypost/ui/resources/icons/close-hover.svg` | resource | `%ICONS_DIR%` in `.qss` (`style_manager.py:85`–`86`) | — | feature lost (unstyled UI or blank icon) | `F-P2-001` |
| `pypost/ui/resources/icons/close.svg` | resource | `%ICONS_DIR%` in `.qss` (`style_manager.py:85`–`86`) | — | feature lost (unstyled UI or blank icon) | `F-P2-001` |
| `pypost/ui/resources/icons/collection.svg` | resource | `main_window.py:188`–`195` `QIcon` | — | feature lost (unstyled UI or blank icon) | `F-P2-001` |
| `pypost/ui/resources/icons/method-delete.svg` | resource | `main_window.py:188`–`195` `QIcon` | — | feature lost (unstyled UI or blank icon) | `F-P2-001` |
| `pypost/ui/resources/icons/method-get.svg` | resource | `main_window.py:188`–`195` `QIcon` | — | feature lost (unstyled UI or blank icon) | `F-P2-001` |
| `pypost/ui/resources/icons/method-patch.svg` | resource | `main_window.py:188`–`195` `QIcon` | — | feature lost (unstyled UI or blank icon) | `F-P2-001` |
| `pypost/ui/resources/icons/method-post.svg` | resource | `main_window.py:188`–`195` `QIcon` | — | feature lost (unstyled UI or blank icon) | `F-P2-001` |
| `pypost/ui/resources/icons/method-put.svg` | resource | `main_window.py:188`–`195` `QIcon` | — | feature lost (unstyled UI or blank icon) | `F-P2-001` |
| `pypost/ui/styles/custom_style.py` | module | `pypost/ui/styles/style_manager.py:10` | `pypost`, `pypost-agent-ui-mcp` | start fails | `F-P0-006` |
| `pypost/ui/styles/main.qss` | resource | `style_manager.py:62` glob `*.qss`, `:66` open | — | feature lost (unstyled UI or blank icon) | `F-P2-001` |
| `pypost/ui/styles/style_manager.py` | module | `pypost/ui/main_window.py:31` | `pypost`, `pypost-agent-ui-mcp` | start fails | `F-P0-006` |
| `pypost/ui/styles/ui_tokens.py` | module | `pypost/ui/delegates/field_selector_delegate.py:14`, `pypost/ui/models/hidden_fields_table_model.py:23`, `pypost/ui/styles/style_manager.py:11`, `pypost/ui/widgets/code_editor.py:18`, `pypost/ui/widgets/mcp_server_headers_table.py:36`, `pypost/ui/widgets/validate/validation_controller.py:13`, `pypost/ui/widgets/variable_autocomplete_line_edit.py:20`, `pypost/ui/widgets/variable_aware_widgets.py:11` | `pypost`, `pypost-agent-ui-mcp` | start fails | `F-P0-006` |
| `pypost/ui/styles/ui_tokens.qss` | resource | `style_manager.py:62` glob `*.qss`, `:66` open | — | feature lost (unstyled UI or blank icon) | `F-P2-001` |
| `pypost/ui/theme/json_syntax_theme.py` | module | `pypost/ui/presenters/tabs_presenter.py:78`, `pypost/ui/widgets/json_highlighter.py:7` | `pypost`, `pypost-agent-ui-mcp` | start fails | `F-P0-006` |
| `pypost/ui/views/__init__.py` | module | package `__init__` | `pypost`, `pypost-agent-ui-mcp` | start fails | `PYPOST-1474` |
| `pypost/ui/views/collection_variables_table_view.py` | module | `pypost/ui/dialogs/import_collection_variables_dialog.py:41` | `pypost`, `pypost-agent-ui-mcp` | start fails | `PYPOST-1474` |
| `pypost/ui/workers/__init__.py` | module | package `__init__` | `pypost`, `pypost-agent-ui-mcp` | start fails | `PYPOST-1474` |
| `pypost/ui/workers/collection_fetch_worker.py` | module | `pypost/ui/dialogs/import_collection_variables_dialog.py:69` | `pypost`, `pypost-agent-ui-mcp` | start fails | `PYPOST-1474` |
| `pypost/ui/workers/manifest_discovery_worker.py` | module | `pypost/ui/dialogs/import_collection_variables_dialog.py:70` | `pypost`, `pypost-agent-ui-mcp` | start fails | `PYPOST-1474` |

### E-5.3 Runtime resource-load sites (`S-6`)

| File | Line | Call | Arguments | Kind |
| --- | ---: | --- | --- | --- |
| `pypost/agent/seed_loader.py` | 58 | `read_text` | — | file-api |
| `pypost/core/builtin_collections.py` | 95 | `read_text` | — | file-api |
| `pypost/core/builtin_collections.py` | 164 | `read_text` | — | file-api |
| `pypost/core/builtin_collections.py` | 204 | `read_text` | — | file-api |
| `pypost/core/builtin_collections.py` | 220 | `read_text` | — | file-api |
| `pypost/core/bundled_resources.py` | 27 | `read_text` | — | file-api |
| `pypost/core/bundled_resources.py` | 73 | `files` | `BUNDLED_EXAMPLES_PACKAGE` | file-api |
| `pypost/core/collection_import_decode.py` | 118 | `open` | — | file-api |
| `pypost/core/collection_import_decode.py` | 429 | `read_text` | — | file-api |
| `pypost/core/collection_serializer.py` | 125 | `read_text` | — | file-api |
| `pypost/core/config_manager.py` | 50 | `open` | `self.config_path, 'r'` | file-api |
| `pypost/core/config_manager.py` | 61 | `open` | `self.config_path, 'r'` | file-api |
| `pypost/core/config_manager.py` | 85 | `open` | `temporary_path, 'w'` | file-api |
| `pypost/core/config_manager.py` | 115 | `open` | `directory, os.O_RDONLY` | file-api |
| `pypost/core/daemon_storage.py` | 78 | `glob` | `'*.json'` | file-api |
| `pypost/core/daemon_storage.py` | 84 | `read_text` | — | file-api |
| `pypost/core/daemon_storage.py` | 131 | `read_text` | — | file-api |
| `pypost/core/encryption_migration.py` | 602 | `open` | `path` | file-api |
| `pypost/core/environment_import.py` | 67 | `read_text` | — | file-api |
| `pypost/core/history_manager.py` | 265 | `open` | `self._history_path, 'r'` | file-api |
| `pypost/core/history_manager.py` | 295 | `open` | `self._history_path, 'w'` | file-api |
| `pypost/core/key_sources/env.py` | 35 | `open` | `path` | file-api |
| `pypost/core/key_sources/file_cache.py` | 21 | `read_bytes` | — | file-api |
| `pypost/core/key_sources/secret_store.py` | 50 | `open` | `path` | file-api |
| `pypost/core/key_sources/secret_store.py` | 197 | `open` | `path` | file-api |
| `pypost/core/library_connection_store.py` | 35 | `read_text` | — | file-api |
| `pypost/core/library_manager_service.py` | 307 | `rglob` | `'*'` | file-api |
| `pypost/core/library_manifest.py` | 243 | `read_text` | — | file-api |
| `pypost/core/local_overlay_manager.py` | 66 | `read_text` | — | file-api |
| `pypost/core/local_overlay_manager.py` | 173 | `open` | `tmp_file, flags, 384` | file-api |
| `pypost/core/local_overlay_manager.py` | 174 | `open` | `fd, 'w'` | file-api |
| `pypost/core/local_overlay_manager.py` | 180 | `open` | `tmp_file, 'w'` | file-api |
| `pypost/core/local_overlay_manager.py` | 190 | `open` | `target_dir, os.O_RDONLY` | file-api |
| `pypost/core/mcp_process_supervisor.py` | 42 | `open` | `f'/proc/{pid}/status', 'r'` | file-api |
| `pypost/core/qt/websocket_probe_runner.py` | 274 | `open` | `self.config.target` | file-api |
| `pypost/core/qt/websocket_session.py` | 157 | `open` | `effective_target` | file-api |
| `pypost/core/qt/websocket_session.py` | 515 | `open` | `self._target` | file-api |
| `pypost/core/qt/websocket_transport.py` | 187 | `open` | `request, options` | file-api |
| `pypost/core/qt/websocket_transport.py` | 189 | `open` | `request` | file-api |
| `pypost/core/storage.py` | 90 | `open` | `self.environments_file, 'w'` | file-api |
| `pypost/core/storage.py` | 112 | `open` | `file_path, 'w'` | file-api |
| `pypost/core/storage.py` | 138 | `open` | `id_path, 'w'` | file-api |
| `pypost/core/storage.py` | 156 | `open` | `self.collections_path / filename, 'r'` | file-api |
| `pypost/core/storage.py` | 193 | `open` | `tmp_file, 'w'` | file-api |
| `pypost/core/storage.py` | 236 | `open` | `self.environments_file, 'r'` | file-api |
| `pypost/fixtures/mcp_test_fixtures.py` | 11 | `__file__` | — | file-relative |
| `pypost/fixtures/mcp_test_fixtures.py` | 74 | `read_text` | — | file-api |
| `pypost/fixtures/mcp_test_fixtures.py` | 78 | `read_text` | — | file-api |
| `pypost/ui/main_window.py` | 188 | `__file__` | — | file-relative |
| `pypost/ui/main_window.py` | 190 | `QIcon` | `str(d / 'collection.svg')` | file-api |
| `pypost/ui/main_window.py` | 191 | `QIcon` | `str(d / 'method-get.svg')` | file-api |
| `pypost/ui/main_window.py` | 192 | `QIcon` | `str(d / 'method-post.svg')` | file-api |
| `pypost/ui/main_window.py` | 193 | `QIcon` | `str(d / 'method-put.svg')` | file-api |
| `pypost/ui/main_window.py` | 194 | `QIcon` | `str(d / 'method-delete.svg')` | file-api |
| `pypost/ui/main_window.py` | 195 | `QIcon` | `str(d / 'method-patch.svg')` | file-api |
| `pypost/ui/mcp_persistence_transaction.py` | 552 | `read_bytes` | — | file-api |
| `pypost/ui/mcp_persistence_transaction.py` | 591 | `read_text` | — | file-api |
| `pypost/ui/mcp_persistence_transaction.py` | 623 | `read_bytes` | — | file-api |
| `pypost/ui/mcp_persistence_transaction.py` | 632 | `open` | `path, 'wb'` | file-api |
| `pypost/ui/mcp_persistence_transaction.py` | 643 | `open` | `directory, os.O_RDONLY` | file-api |
| `pypost/ui/presenters/websocket_presenter.py` | 300 | `open` | `target` | file-api |
| `pypost/ui/styles/style_manager.py` | 49 | `__file__` | — | file-relative |
| `pypost/ui/styles/style_manager.py` | 50 | `__file__` | — | file-relative |
| `pypost/ui/styles/style_manager.py` | 62 | `glob` | `'*.qss'` | file-api |
| `pypost/ui/styles/style_manager.py` | 66 | `open` | `file_path, 'r'` | file-api |

Of these, the load sites that read files shipped inside `pypost/` are `main_window.py:188`–`195`
(icons) and `style_manager.py:49`–`66` (stylesheets), both outside the packaging model, and
`bundled_resources.py:27`, `:73` (`pypost.bundled_examples`, packaged). The remaining sites read
user data, temporary files, `/proc`, or WebSocket targets.

## E-6 Documentation claim ledger

| Document | Claims | Accurate | Inaccurate | Unverifiable | Inaccurate share |
| --- | ---: | ---: | ---: | ---: | ---: |
| `doc/dev/dependencies_audit.md` | 57 | 32 | 15 | 10 | 26% |
| `doc/dev/licensing.md` | 23 | 13 | 8 | 2 | 35% |
| `doc/dev/setup.md` | 46 | 37 | 8 | 1 | 17% |
| `doc/dev/testing.md` | 20 | 8 | 12 | 0 | 60% |
| `README.md` | 3 | 3 | 0 | 0 | 0% |
| `requirements*.in headers` | 7 | 7 | 0 | 0 | 0% |
| **Total** | 156 | 100 | 43 | 13 | 28% |

`S-7` proposed `198` candidate lines; `96` claims sit on a candidate line; the other `60` claims
were added by full reading (statements without a pattern hit, or a second claim on the same line).
Rejected candidate classes: test-contract wording ("locked by", "lock test", `fcntl.flock`) in
`testing.md`, historical or related-work references (`dependencies_audit.md:135`–`151`), headings
and links without a checkable statement, platform guidance in `licensing.md:116`–`166` (no
repository oracle), and fenced commands already covered by a claim.

| ID | Document | Line | Type | Claim | Verdict | Evidence or correct value |
| --- | --- | --- | --- | --- | --- | --- |
| `C-001` | `doc/dev/dependencies_audit.md` | 13 | count | Scope: 13 direct production dependencies | Inaccurate | `11` today (`pyproject.toml:15`–`27`); `15` at the `PYPOST-691` date |
| `C-002` | `doc/dev/dependencies_audit.md` | 19 | count | Direct production deps = 13 | Inaccurate | `11`; the page's own table (`:60`–`70`) lists `11` |
| `C-003` | `doc/dev/dependencies_audit.md` | 20 | pin | Unpinned direct deps = 1 (`pydantic>=2.0` lower bound only) | Inaccurate | `0` unbounded; `2` compatible ranges `pydantic>=2.11,<3`, `mcp>=1.27,<2` (`pyproject.toml:20`, `:22`) |
| `C-004` | `doc/dev/dependencies_audit.md` | 21 | path | Lock file `requirements.txt` compiled by `uv pip compile` from `requirements.in` | Accurate | `requirements.txt:1`–`2` |
| `C-005` | `doc/dev/dependencies_audit.md` | 22 | path | `pyproject.toml` has PEP 621 metadata and `dev` / `otel` extras | Accurate | `pyproject.toml:5`–`45` |
| `C-006` | `doc/dev/dependencies_audit.md` | 23 | ci-job | CI scanner: `pip-audit` job in `test.yml` | Accurate | `test.yml:344`–`369` |
| `C-007` | `doc/dev/dependencies_audit.md` | 24 | ci-job | Dependabot: pip + GitHub Actions, weekly | Accurate | `dependabot.yml:3`–`16` |
| `C-008` | `doc/dev/dependencies_audit.md` | 28 | pin | Direct deps pinned to CI-tested versions | Inaccurate | `9` of `11` exact; CI installs ranges (`test.yml:130`), so tested versions float (`E-7` install extract) |
| `C-009` | `doc/dev/dependencies_audit.md` | 28 | pin | `mcp>=1.27,<2` blocks accidental v2 installs | Accurate | `pyproject.toml:22` |
| `C-010` | `doc/dev/dependencies_audit.md` | 30 | ci-job | `security-audit` job runs `pip-audit -r requirements.txt` on every push/PR | Accurate | `test.yml:3`–`8`, `:369` |
| `C-011` | `doc/dev/dependencies_audit.md` | 32 | pin | `pip-audit` is pinned in `requirements-dev.txt` (PYPOST-805) | Accurate | `requirements-dev.txt` pins `pip-audit==2.10.1`; note no install reads it (`C-020`) |
| `C-012` | `doc/dev/dependencies_audit.md` | 33 | ci-job | Production lock CI verification remains local-only | Inaccurate | CI job `check-lock` runs `make check-lock` (`test.yml:414`–`427`, PYPOST-927) |
| `C-013` | `doc/dev/dependencies_audit.md` | 35 | count | Test tooling is excluded from `requirements.txt` | Accurate | No `dev` package in `requirements.txt` (`S-1`) |
| `C-014` | `doc/dev/dependencies_audit.md` | 35 | ci-job | CI pip cache invalidates when `requirements.in` or `requirements.txt` changes | Accurate | `cache-dependency-path` (`test.yml:117`–`124` and `6` other jobs) |
| `C-015` | `doc/dev/dependencies_audit.md` | 36 | ci-job | Dependabot opens weekly dependency PRs | Unverifiable | PR history not visible from the repository; `0` Dependabot-authored commits in `git log` |
| `C-016` | `doc/dev/dependencies_audit.md` | 37 | path | Transitive production graph is locked via `uv pip compile` (PYPOST-779) | Accurate | `requirements.txt` (`52` pins); no install reads it (`M-7`) |
| `C-017` | `doc/dev/dependencies_audit.md` | 43 | ci-job | CI context: job `security-audit` in `test.yml` | Accurate | `test.yml:344` |
| `C-018` | `doc/dev/dependencies_audit.md` | 44 | make-target | `make security-audit` requires `make install` first | Inaccurate | `security-audit` depends on `install` itself (`Makefile:253`) |
| `C-019` | `doc/dev/dependencies_audit.md` | 46 | make-target | The scan runs `pip-audit -r requirements.txt` against the committed lock | Accurate | `Makefile:254`, `test.yml:369` |
| `C-020` | `doc/dev/dependencies_audit.md` | 46 | pin | `pip-audit` is pinned in the `pyproject.toml` `[dev]` extra | Inaccurate | `pip-audit>=2,<4` (`pyproject.toml:39`), a range spanning two majors |
| `C-021` | `doc/dev/dependencies_audit.md` | 48 | pin | Local and CI share the same scanner version via `make install` / `pip install -e .[dev]` | Inaccurate | Both resolve the range at install time; CI on fresh `3.11` runners, local keeps what `.venv` has (`Makefile:53`, `test.yml:366`) |
| `C-022` | `doc/dev/dependencies_audit.md` | 49 | ci-job | The job fails when known vulnerabilities are reported | Accurate | `make security-audit` exit `2` with `31` rows at `2026-12-09T09:05:43Z` (`E-7`) |
| `C-023` | `doc/dev/dependencies_audit.md` | 52 | process | Exceptions: add `--ignore-vuln <CVE-ID>` to the CI step, document the rationale here, remove when patched | Accurate | No `--ignore-vuln` anywhere (`grep` of `Makefile`, `.github/`, `pyproject.toml`); the process names the CI step only (see `F-P3-005`) |
| `C-024` | `doc/dev/dependencies_audit.md` | 60 | version | PySide6 `==6.11.1` | Accurate | `pyproject.toml:16` |
| `C-025` | `doc/dev/dependencies_audit.md` | 61 | version | requests `==2.34.2` | Accurate | `pyproject.toml:17` |
| `C-026` | `doc/dev/dependencies_audit.md` | 62 | version | PyYAML `==6.0.3` | Accurate | `pyproject.toml:18` |
| `C-027` | `doc/dev/dependencies_audit.md` | 63 | version | jinja2 `==3.1.6` | Accurate | `pyproject.toml:19` |
| `C-028` | `doc/dev/dependencies_audit.md` | 64 | version | pydantic `>=2.11,<3` | Accurate | `pyproject.toml:20` |
| `C-029` | `doc/dev/dependencies_audit.md` | 65 | version | platformdirs `==4.10.0` | Accurate | `pyproject.toml:21` |
| `C-030` | `doc/dev/dependencies_audit.md` | 66 | version | mcp `>=1.27,<2` (pulls starlette/uvicorn) | Accurate | `pyproject.toml:22`; `requirements.txt` `# via mcp` |
| `C-031` | `doc/dev/dependencies_audit.md` | 67 | version | prometheus_client `==0.25.0` | Accurate | `pyproject.toml:23` |
| `C-032` | `doc/dev/dependencies_audit.md` | 68 | version | sseclient-py `==1.9.0` | Accurate | `pyproject.toml:24` |
| `C-033` | `doc/dev/dependencies_audit.md` | 69 | version | cryptography `==48.0.1` | Accurate | `pyproject.toml:25` |
| `C-034` | `doc/dev/dependencies_audit.md` | 70 | version | keyring `==25.7.0` | Accurate | `pyproject.toml:26` |
| `C-035` | `doc/dev/dependencies_audit.md` | 76 | install | Production: runtime deps installed with direct pins; transitive via lock files | Inaccurate | `make install` runs `pip install -e ".[dev,otel]"` (`Makefile:53`); no lock is read; `16` installed versions differ from `requirements.txt` (`E-7`) |
| `C-036` | `doc/dev/dependencies_audit.md` | 77 | count | Dev extra = pytest, pytest-cov, pytest-timeout, flake8, flake8-print, mypy, pip-audit | Inaccurate | `10` packages; omits `types-PyYAML`, `types-PySide6`, `pip-licenses` (`pyproject.toml:30`–`41`) |
| `C-037` | `doc/dev/dependencies_audit.md` | 78 | install | OTel overlay = opentelemetry-api, opentelemetry-sdk via `venv-otel` / `install` | Accurate | `pyproject.toml:42`–`45`, `Makefile:48`–`54` |
| `C-038` | `doc/dev/dependencies_audit.md` | 80 | count | Dev packages are not in `requirements.txt` | Accurate | `S-1` |
| `C-039` | `doc/dev/dependencies_audit.md` | 80 | pin | Dev versions are pinned in `requirements-dev.in` / `requirements-dev.txt` (PYPOST-780) | Inaccurate | `requirements-dev.in:5`–`14` are all ranges; the `.txt` pins are not installed by any path |
| `C-040` | `doc/dev/dependencies_audit.md` | 85 | usage | Inbound MCP uses `mcp` plus direct `starlette` and `uvicorn` | Accurate | `starlette` imported in `6`, `uvicorn` in `4` `pypost/` modules (`S-2`) |
| `C-041` | `doc/dev/dependencies_audit.md` | 86 | usage | SDK depends on httpx, jsonschema, pyjwt[crypto], sse-starlette | Accurate | `requirements.txt` `# via mcp` blocks |
| `C-042` | `doc/dev/dependencies_audit.md` | 88 | version | As of June 2026 MCP SDK v2.0.0a1 is on PyPI; PyPost should bound `mcp<2` | Unverifiable | Index state is not in the repository (no `make` target); the bound now exists (`pyproject.toml:22`), so the advice is stale |
| `C-043` | `doc/dev/dependencies_audit.md` | 95 | license | PyPost: MIT (`LICENSE`) | Accurate | `LICENSE:1`; `pyproject.toml:10` |
| `C-044` | `doc/dev/dependencies_audit.md` | 96 | license | PySide6: LGPL-3.0 | Inaccurate | Inventory: `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` (`LICENSES/transitive.csv:5`) |
| `C-045` | `doc/dev/dependencies_audit.md` | 98 | license | Most Python deps are MIT / Apache / BSD | Accurate | `46` of `52` rows permissive (`S-5`) |
| `C-046` | `doc/dev/dependencies_audit.md` | 100 | make-target | Inventory `LICENSES/transitive.csv`; regenerate with `make generate-license-inventory`; CI `check-license-inventory` verifies drift | Accurate | `Makefile:262`–`266`; `test.yml:379`–`404` |
| `C-047` | `doc/dev/dependencies_audit.md` | 111 | jira-status | R-P1-002 Done (PYPOST-778) | Unverifiable | Jira status; ledger `J-13` |
| `C-048` | `doc/dev/dependencies_audit.md` | 112 | jira-status | R-P2-001 Done (PYPOST-779) | Unverifiable | Jira status; ledger `J-13` (delta: Regressed) |
| `C-049` | `doc/dev/dependencies_audit.md` | 113 | jira-status | R-P2-002 Done (PYPOST-780) | Unverifiable | Jira status; ledger `J-13` (delta: Regressed) |
| `C-050` | `doc/dev/dependencies_audit.md` | 114 | jira-status | R-P2-003 Done | Unverifiable | Jira status; ledger `J-13` |
| `C-051` | `doc/dev/dependencies_audit.md` | 118 | jira-status | R-P3-001 Done (PYPOST-785) | Unverifiable | Jira status; ledger `J-13` (delta: Regressed) |
| `C-052` | `doc/dev/dependencies_audit.md` | 119 | jira-status | R-P3-002 Done (PYPOST-786) | Unverifiable | Jira status; ledger `J-13` |
| `C-053` | `doc/dev/dependencies_audit.md` | 120 | jira-status | R-P3-003 Done (PYPOST-787) | Unverifiable | Jira status; ledger `J-13` |
| `C-054` | `doc/dev/dependencies_audit.md` | 121 | jira-status | R-P3-004 Done (PYPOST-788) | Unverifiable | Jira status; ledger `J-13` |
| `C-055` | `doc/dev/dependencies_audit.md` | 122 | jira-status | R-P3-005 is a PYPOST-691 recommendation, Done (PYPOST-809) | Inaccurate | `ai-tasks/PYPOST-691/60-tech-debt.md` has no `R-P3-005`; `PYPOST-809` handled the unticketed `L-003` |
| `C-056` | `doc/dev/dependencies_audit.md` | 124 | count | Priority counts P1 2, P2 6, P3 4 | Inaccurate | The table above lists `5` P3 rows (`:118`–`122`) |
| `C-057` | `doc/dev/dependencies_audit.md` | 130 | jira-status | Follow-ups have no Jira links | Inaccurate | Keys `PYPOST-777`–`PYPOST-788` exist (`git log --grep`, `S-8`) |
| `C-058` | `doc/dev/licensing.md` | 5 | license | PyPost is released under the MIT License (`LICENSE`) | Accurate | `LICENSE:1`; the link `../LICENSE` resolves to `doc/LICENSE`, which does not exist (link defect, `PYPOST-1699`) |
| `C-059` | `doc/dev/licensing.md` | 6 | license | PySide6 is licensed under GNU LGPL-3.0 | Inaccurate | `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` (`LICENSES/transitive.csv:5`–`7`, `:45`) |
| `C-060` | `doc/dev/licensing.md` | 9 | license | Most other dependencies are permissive | Accurate | `S-5` |
| `C-061` | `doc/dev/licensing.md` | 23 | usage | Run from source with `python -m pypost` | Accurate | `pypost/__main__.py` exists |
| `C-062` | `doc/dev/licensing.md` | 24 | install | `pip install` / `make install` installs PySide6 from PyPI | Accurate | `Makefile:53`; `pyproject.toml:16` |
| `C-063` | `doc/dev/licensing.md` | 37 | license | PyPI PySide6 wheels ship Qt as dynamic libraries | Unverifiable | Wheel internals are not in the repository |
| `C-064` | `doc/dev/licensing.md` | 72 | make-target | Inventory in `LICENSES/transitive.csv`; regenerate with `make generate-license-inventory` | Accurate | `Makefile:262` |
| `C-065` | `doc/dev/licensing.md` | 78 | distribution | PyPost has not published official frozen binaries or installers | Accurate | No freeze or installer configuration in the tree; `PYPOST-1270`–`1274`, `1276`, `1277` open (`1275` is Done and unrelated; Step 7, ledger `J-14`) |
| `C-066` | `doc/dev/licensing.md` | 172 | count | `LICENSES/transitive.csv` has 50 packages from `requirements.txt` | Inaccurate | `52` rows (`S-5`, `SC-5`) |
| `C-067` | `doc/dev/licensing.md` | 173 | make-target | `make generate-license-inventory` requires `make install` | Inaccurate | The target depends on `install` itself (`Makefile:262`) |
| `C-068` | `doc/dev/licensing.md` | 174 | make-target | Verify with `make check-license-inventory` | Accurate | `Makefile:265`; it exited `2` locally (`F-P1-005`) |
| `C-069` | `doc/dev/licensing.md` | 175 | ci-job | CI job `check-license-inventory` | Accurate | `test.yml:379` |
| `C-070` | `doc/dev/licensing.md` | 177 | pin | Inventory built with pinned `pip-licenses` from the dev lock | Inaccurate | Installed from `pip-licenses>=5,<6` via `.[dev]` (`pyproject.toml:40`, `test.yml:401`); the dev lock is not installed |
| `C-071` | `doc/dev/licensing.md` | 177 | gate | The script filters `pip-licenses --format=csv --with-urls` output to packages in the production lock | Accurate | `generate_license_inventory.py:56`–`91` |
| `C-072` | `doc/dev/licensing.md` | 185 | distribution | Upstream distributes MIT source and the root `LICENSE` | Accurate | `LICENSE` |
| `C-073` | `doc/dev/licensing.md` | 186 | license | `transitive.csv` gives SPDX-style attribution | Inaccurate | `10` of `52` rows use non-SPDX classifier text (`S-5`; the `11`th quality row is the `uvicorn` version mismatch) |
| `C-074` | `doc/dev/licensing.md` | 186 | count | `transitive.csv` covers all packages in the production lock | Accurate | `52` names = `52` lock names (`SC-2`, `S-5`); one row version differs (`uvicorn`) |
| `C-075` | `doc/dev/licensing.md` | 188 | distribution | No pre-built installers, frozen binaries, or bundled Qt libraries | Accurate | Tree contents |
| `C-076` | `doc/dev/licensing.md` | 190 | install | Users install PySide6 via `requirements.txt` / `pip` | Inaccurate | Installs read `pyproject.toml` (`Makefile:53`, `README.md:84`), not `requirements.txt` |
| `C-077` | `doc/dev/licensing.md` | 191 | version | PySide6 currently pinned to `6.11.1` | Accurate | `pyproject.toml:16` |
| `C-078` | `doc/dev/licensing.md` | 196 | path | Production pins live in `requirements.in` / `requirements.txt` | Inaccurate | Installs read `pyproject.toml:15`–`27`; `requirements.in` mirrors it |
| `C-079` | `doc/dev/licensing.md` | 207 | process | Refresh attribution: `make generate-license-inventory` after editing `requirements.in` | Inaccurate | Also needs `pyproject.toml`, `make lock`, and a `3.11` interpreter: on `3.13` the generator raises (`E-7`, run `08`) |
| `C-080` | `doc/dev/licensing.md` | 214 | license | PyPI lists PySide6 as LGPL-3.0 | Unverifiable | Index metadata is not in the repository |
| `C-081` | `doc/dev/setup.md` | 23 | make-target | `make install` sets up the venv and dependencies | Accurate | `Makefile:52`–`54` |
| `C-082` | `doc/dev/setup.md` | 32 | install | Manual install `pip install -e ".[dev,otel]"` (Linux/macOS and Windows) | Accurate | Same as `Makefile:53` |
| `C-083` | `doc/dev/setup.md` | 48 | path | Two-file layout `requirements.in` / `requirements.txt` | Accurate | Files exist |
| `C-084` | `doc/dev/setup.md` | 51 | install | `make install` runs `pip install -e ".[dev,otel]"` | Accurate | `Makefile:53` |
| `C-085` | `doc/dev/setup.md` | 52 | install | Lock files remain the compiled source of truth for pinned transitive graphs | Inaccurate | No install path reads a lock (`M-7`); `16` installed versions differ (`E-7`) |
| `C-086` | `doc/dev/setup.md` | 53 | ci-job | CI pip cache and `pip-audit` key off the lock files | Accurate | `cache-dependency-path`; `pip-audit -r requirements.txt` |
| `C-087` | `doc/dev/setup.md` | 54 | python-version | Lock compiled for Python 3.11 (minimum supported); CI also tests 3.13 | Accurate | Lock headers; `pyproject.toml:11`; `test.yml:101` |
| `C-088` | `doc/dev/setup.md` | 61 | make-target | `make lock` regenerates the lock | Accurate | `Makefile:56`–`57` |
| `C-089` | `doc/dev/setup.md` | 70 | ci-job | CI `check-lock` job runs on every push and PR (PYPOST-927) | Accurate | `test.yml:3`–`8`, `:414`–`427` |
| `C-090` | `doc/dev/setup.md` | 71 | gate | Pinned `uv` stops `check-lock` going red from resolver-version drift alone | Accurate | `test.yml:424`; index drift still turns it red (`F-P1-004`) |
| `C-091` | `doc/dev/setup.md` | 76 | gate | `check-lock` retries 3 times with 1 s, 2 s backoff | Accurate | `Makefile:60`–`77` |
| `C-092` | `doc/dev/setup.md` | 81 | gate | Two distinct stderr messages make the cause diagnosable | Accurate | `Makefile:67`–`68`, `:81`–`82`; `make` returns `2` for both (exit codes collapse, `F-P1-004`) |
| `C-093` | `doc/dev/setup.md` | 83 | process | On a stale message, regenerate with `make lock` | Inaccurate | `make lock` writes onto the existing lock without `--upgrade` (`Makefile:57`), keeping transitive preferences, while `check-lock` resolves fresh; the same reason `:111`–`115` gives for `lock-dev` |
| `C-094` | `doc/dev/setup.md` | 87 | gate | Both failure paths clean up `.check` / `.body` files | Accurate | `Makefile:69`, `:83`; `0` leftovers in `5` runs (`E-7`) |
| `C-095` | `doc/dev/setup.md` | 96 | path | `requirements-dev.in` holds direct dev deps | Accurate | `requirements-dev.in:5`–`14` |
| `C-096` | `doc/dev/setup.md` | 99 | make-target | `make venv-test` installs `[dev]` when its stamp is missing or stale | Accurate | `Makefile:44`–`46` |
| `C-097` | `doc/dev/setup.md` | 100 | ci-job | CI main job installs `pip install -e ".[dev,otel]"` | Accurate | `test.yml:130` |
| `C-098` | `doc/dev/setup.md` | 101 | install | Local and CI share the same optional extras from `pyproject.toml` | Accurate | `Makefile:45`–`53`; `test.yml` |
| `C-099` | `doc/dev/setup.md` | 111 | gate | `make lock-dev` passes `--upgrade` to match the fresh resolve of `check-lock-dev` | Accurate | `Makefile:90` |
| `C-100` | `doc/dev/setup.md` | 123 | ci-job | CI `check-lock-dev` on every push and PR (PYPOST-804) | Accurate | `test.yml:436`–`449` |
| `C-101` | `doc/dev/setup.md` | 124 | gate | Pinned `uv` 0.11.31 guarantees reproducible resolutions | Inaccurate | Fresh resolution against the live index; `check-lock` and `check-lock-dev` went red with no repository change (`E-7`) |
| `C-102` | `doc/dev/setup.md` | 136 | make-target | `Makefile` discovers `uv` on `PATH`, then `.venv/bin/uv` | Accurate | `Makefile:18` |
| `C-103` | `doc/dev/setup.md` | 141 | gate | `check-lock-dev` retries 3 times and cleans scratch files | Accurate | `Makefile:93`–`119` |
| `C-104` | `doc/dev/setup.md` | 145 | ci-job | Dependabot weekly pip PRs may bump `requirements.in` or `requirements.txt` | Unverifiable | Dependabot behavior and PR history are not visible from the repository |
| `C-105` | `doc/dev/setup.md` | 146 | process | After dependency merges: `make lock`, commit both files, `make check` | Inaccurate | Omits `pyproject.toml` (what installs read), the dev and OTel locks, and the license inventory; `make lock` keeps prior transitive pins (`C-093`) |
| `C-106` | `doc/dev/setup.md` | 152 | gate | `make check` runs entirely offline without `uv` or PyPI | Inaccurate | `make test` runs `make check-lock-dev` (`tests/test_lockfile_verification.py:46`–`49`): `Resolved 49 packages` inside run `02` (`E-7`) |
| `C-107` | `doc/dev/setup.md` | 155 | gate | `check-lock*` verify `*.txt` against `*.in` with `uv pip compile`; isolated CI jobs | Accurate | `Makefile:59`–`151`; `test.yml:414`–`471` |
| `C-108` | `doc/dev/setup.md` | 158 | make-target | `check-lock-all` runs the three lock checks and `check-license-inventory` | Accurate | `Makefile:153` |
| `C-109` | `doc/dev/setup.md` | 161 | process | Edit `.in` → regenerate locks → inventory → `check-lock-all` → `check` | Inaccurate | Step 3 cannot pass on the default local Python `3.13`: `check-license-inventory` exits `2` (`E-7`); `make lock` cannot clear transitive drift (`C-093`) |
| `C-110` | `doc/dev/setup.md` | 175 | count | `make install` resolves 11 direct production dependencies | Accurate | `pyproject.toml:15`–`27` |
| `C-111` | `doc/dev/setup.md` | 175 | install | ... from `requirements.in` (locked in `requirements.txt`) | Inaccurate | From `pyproject.toml` ranges and pins (`Makefile:53`); neither file is read |
| `C-112` | `doc/dev/setup.md` | 179 | count | Production table lists the 11 packages | Accurate | Same `11` names as `pyproject.toml` |
| `C-113` | `doc/dev/setup.md` | 187 | usage | mcp pulls starlette/uvicorn transitively | Accurate | `requirements.txt` `# via mcp` |
| `C-114` | `doc/dev/setup.md` | 201 | path | `pyproject.toml` sections mirror the three `.in` files | Accurate | `S-1` mismatches `0`; order equal |
| `C-115` | `doc/dev/setup.md` | 205 | install | `make install` installs `[dev,otel]` from `pyproject.toml` | Accurate | `Makefile:53` |
| `C-116` | `doc/dev/setup.md` | 207 | path | Production `requirements.txt` no longer includes OpenTelemetry | Accurate | `S-1` |
| `C-117` | `doc/dev/setup.md` | 209 | gate | `tests/test_pyproject.py` fails on `pyproject.toml` / `.in` drift | Accurate | `tests/test_pyproject.py:61`–`83` |
| `C-118` | `doc/dev/setup.md` | 211 | path | Version single source `pypost/version.py` via `[tool.setuptools.dynamic]` | Accurate | `pyproject.toml:72`; `pypost/version.py:3` |
| `C-119` | `doc/dev/setup.md` | 217 | usage | OpenTelemetry is optional; Prometheus is the default backend | Accurate | `pypost/core/metrics_otel.py:9`–`11` guarded import |
| `C-120` | `doc/dev/setup.md` | 221 | path | `requirements-otel.in` holds direct OTel pins | Accurate | `requirements-otel.in:5`–`6` |
| `C-121` | `doc/dev/setup.md` | 236 | install | `make venv-otel` installs `[otel]`; CI and `make install` include the OTel extra | Accurate | `Makefile:48`–`54`; `test.yml:43`, `:130`, `:507` |
| `C-122` | `doc/dev/setup.md` | 247 | install | `requirements-otel.txt` only for lock regeneration and verification, not installs (PYPOST-812) | Accurate | No install reads it (`M-7`) |
| `C-123` | `doc/dev/setup.md` | 315 | make-target | Make skips pip when the stamp is current vs `pyproject.toml` | Accurate | `Makefile:44`, `:48` (also depends on the marker) |
| `C-124` | `doc/dev/setup.md` | 320 | make-target | `lint`, `lint-tests`, `typecheck` depend on the marker and `venv-test` | Accurate | `Makefile:234`, `:240`, `:245` |
| `C-125` | `doc/dev/setup.md` | 323 | make-target | `test`, `test-slow`, `test-cov`, `test-agent-e2e` depend on `venv-test` and `venv-otel` | Accurate | `Makefile:164`, `:183`, `:212`, `:223` |
| `C-126` | `doc/dev/setup.md` | 326 | ci-job | Prefer one `make install`; CI does the same | Inaccurate | Only `agent-e2e` runs `make install` (`test.yml:315`); `6` jobs run `pip install -e` directly |
| `C-127` | `doc/dev/testing.md` | 2011 | path | Seed requirement for `[tool.setuptools.packages.find]` | Inaccurate | `pyproject.toml` uses an explicit `packages` list since `eddb7198` (`:52`–`60`); there is no `packages.find` |
| `C-128` | `doc/dev/testing.md` | 2104 | ci-job | `make-install-smoke` runs `-m slow` Makefile tests on Python 3.11 | Accurate | `test.yml:265`, `:284` |
| `C-129` | `doc/dev/testing.md` | 2106 | ci-job | `make-install-smoke`, `test`, `agent-e2e` use the composite action | Accurate | `test.yml:110`, `:260`, `:295` (also `:27`) |
| `C-130` | `doc/dev/testing.md` | 2113 | ci-job | `agent-e2e` runs `make install` and `make test-agent-e2e` on 3.11 | Accurate | `test.yml:299`, `:315`, `:319` |
| `C-131` | `doc/dev/testing.md` | 2214 | ci-job | Both CI jobs use `actions/setup-python@v5` | Inaccurate | `7` jobs use `actions/setup-python@0b93645e…` (`v5.3.0`, SHA-pinned) |
| `C-132` | `doc/dev/testing.md` | 2215 | ci-job | `cache-dependency-path` lists `pyproject.toml` and four requirement files | Inaccurate | `5` of `7` cached jobs list `6` requirement files (incl. OTel); `security-audit` and `check-license-inventory` list `4` |
| `C-133` | `doc/dev/testing.md` | 2221 | ci-job | Cache key = OS + Python + hash of `pyproject.toml` and all four requirement files | Inaccurate | Same as `C-132` |
| `C-134` | `doc/dev/testing.md` | 2223 | ci-job | Cache scope includes `check-lock` and `check-lock-dev` | Inaccurate | Those jobs have no `setup-python` cache (`test.yml:414`–`456`); `jira-mcp-live-smoke` and `windows-process-stop` have one and are not listed |
| `C-135` | `doc/dev/testing.md` | 2224 | install | `make install` uses `.venv`; cache applies to CI only | Accurate | `Makefile:52` |
| `C-136` | `doc/dev/testing.md` | 2236 | ci-job | `check-lock-dev` installs whatever `uv` release is latest | Inaccurate | Pinned `0.11.31` (`test.yml:446`, PYPOST-995) |
| `C-137` | `doc/dev/testing.md` | 2238 | gate | `check-lock` fails only on a genuinely stale lock or a compile error | Inaccurate | Fails whenever a fresh resolution differs, with no repository change (`F-P1-004`) |
| `C-138` | `doc/dev/testing.md` | 2242 | ci-job | `check-lock-dev` job runs `make check-lock-dev` and fails when stale | Accurate | `test.yml:449` |
| `C-139` | `doc/dev/testing.md` | 2249 | ci-job | Lock verification jobs are `check-lock` and `check-lock-dev` | Inaccurate | Also `check-lock-otel` (`test.yml:458`, PYPOST-997) |
| `C-140` | `doc/dev/testing.md` | 2252 | ci-job | Production and dev lock drift gated in CI; local parity uses the same targets | Accurate | `test.yml:427`, `:449` |
| `C-141` | `doc/dev/testing.md` | 2257 | pin | `security-audit` installs `.[dev]` which includes pinned `pip-audit` | Inaccurate | `pip-audit>=2,<4` range (`pyproject.toml:39`) |
| `C-142` | `doc/dev/testing.md` | 2258 | ci-job | `security-audit` runs `pip-audit -r requirements.txt` once on Python 3.11 | Accurate | `test.yml:353`, `:369` |
| `C-143` | `doc/dev/testing.md` | 2259 | make-target | Local parity: `make security-audit` after `make install` | Inaccurate | The target runs `install` itself (`Makefile:253`); CI runs the raw command after `.[dev]`, local after `.[dev,otel]` on `3.13` |
| `C-144` | `doc/dev/testing.md` | 2266 | pin | `check-license-inventory` installs `.[dev]` which includes pinned `pip-licenses` | Inaccurate | `pip-licenses>=5,<6` range (`pyproject.toml:40`) |
| `C-145` | `doc/dev/testing.md` | 2268 | make-target | Local parity: `make check-license-inventory` after `make install` | Inaccurate | Local runs on `3.13` and exits `2` (`3` packages missing); CI runs on `3.11` (`E-7`) |
| `C-146` | `doc/dev/testing.md` | 2273 | make-target | Regenerate with `make generate-license-inventory` | Accurate | `Makefile:262` |
| `C-147` | `README.md` | 56 | python-version | Requirements: Python 3.11+ | Accurate | `pyproject.toml:11` |
| `C-148` | `README.md` | 67 | make-target | `make install` creates `.venv` and installs all necessary libraries | Accurate | `Makefile:34`–`54` |
| `C-149` | `README.md` | 84 | install | Manual install `pip install -e ".[dev,otel]"` | Accurate | Same as `Makefile:53` |
| `C-150` | `requirements*.in headers` | requirements.in:2 | make-target | Regenerate with `make lock` | Accurate | `Makefile:56` |
| `C-151` | `requirements*.in headers` | requirements.in:3 | path | See `doc/dev/setup.md` § Dependency lock file | Accurate | `setup.md:42` |
| `C-152` | `requirements*.in headers` | requirements.in:12 | usage | starlette and uvicorn come via mcp; `metrics_server` imports them directly | Accurate | `requirements.txt` `# via mcp`; `pypost/core/metrics_server.py` imports both |
| `C-153` | `requirements*.in headers` | requirements-dev.in:2 | make-target | Regenerate with `make lock-dev` | Accurate | `Makefile:88` |
| `C-154` | `requirements*.in headers` | requirements-dev.in:3 | path | See `setup.md` § Development dependency lock file | Accurate | `setup.md:90` |
| `C-155` | `requirements*.in headers` | requirements-otel.in:2 | make-target | Regenerate with `make lock-otel` | Accurate | `Makefile:121` |
| `C-156` | `requirements*.in headers` | requirements-otel.in:3 | path | See `setup.md` § OpenTelemetry optional overlay | Accurate | `setup.md:215` |

## E-7 Gate run digest

Every `make` run of Step 4, in order, through `td-log run test --task PYPOST-1620 -- make <target>`.
`G0` = `git status --porcelain` after the run equals the Phase 0 baseline
(`?? ai-tasks/PYPOST-1620/`, `?? ai-tasks/sprint-2129/`). Leftover `*.check` / `*.body`: none before
or after any run. Network: every network target reached its upstream (`Resolved N packages`, pip
build-dependency installs, advisory rows).

| # | Target | Args | Start (UTC) | End (UTC) | Wall s | Exit | Class | Network | `G0` after |
| ---: | --- | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 1 | `help` | — | 2026-12-09T08:57:23Z | 2026-12-09T08:57:23Z | 0.07 | 0 | Pass | not needed | yes |
| 2 | `test` | — | 2026-12-09T08:57:31Z | 2026-12-09T09:02:50Z | 319.6 | 2 | Fail (11 files) | available (lock test inside) | yes |
| 3 | `test` | `tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree…` | 2026-12-09T09:03:54Z | 2026-12-09T09:03:56Z | 2.39 | 2 | Fail (reproducible) | not needed | yes |
| 4 | `test` | `tests/test_env_dialog.py` | 2026-12-09T09:03:58Z | 2026-12-09T09:04:02Z | 4.44 | 2 | Fail (reproducible) | not needed | yes |
| 5 | `test` | `tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_va…` | 2026-12-09T09:04:03Z | 2026-12-09T09:04:06Z | 2.17 | 2 | Fail (reproducible) | not needed | yes |
| 6 | `test` | `tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift` | 2026-12-09T09:04:07Z | 2026-12-09T09:04:09Z | 2.37 | 2 | Fail (reproducible) | available (lock test inside) | yes |
| 7 | `test` | `tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_so…` | 2026-12-09T09:04:11Z | 2026-12-09T09:04:13Z | 2.38 | 2 | Fail (reproducible) | not needed | yes |
| 8 | `test` | `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigge…` | 2026-12-09T09:04:14Z | 2026-12-09T09:04:17Z | 2.29 | 2 | Fail (reproducible) | not needed | yes |
| 9 | `test` | `tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_dis…` | 2026-12-09T09:04:18Z | 2026-12-09T09:04:20Z | 2.08 | 2 | Fail (reproducible) | not needed | yes |
| 10 | `test` | `tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery` | 2026-12-09T09:04:22Z | 2026-12-09T09:04:24Z | 2.12 | 2 | Fail (reproducible) | not needed | yes |
| 11 | `test` | `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test…` | 2026-12-09T09:04:26Z | 2026-12-09T09:04:28Z | 2.12 | 2 | Fail (reproducible) | not needed | yes |
| 12 | `test` | `tests/test_solid_audit_baseline.py::TestSolidAuditBaseline::test_markdown_snapshot_matc…` | 2026-12-09T09:04:29Z | 2026-12-09T09:04:32Z | 2.16 | 2 | Fail (reproducible) | not needed | yes |
| 13 | `test` | `tests/test_tabs_presenter_response_display.py` | 2026-12-09T09:04:33Z | 2026-12-09T09:04:37Z | 4.27 | 2 | Fail (reproducible) | not needed | yes |
| 14 | `lint` | — | 2026-12-09T09:04:54Z | 2026-12-09T09:05:02Z | 8.8 | 0 | Pass | not needed | yes |
| 15 | `typecheck` | — | 2026-12-09T09:05:04Z | 2026-12-09T09:05:04Z | 0.62 | 0 | Pass | not needed | yes |
| 16 | `verify-ai-tasks` | — | 2026-12-09T09:05:05Z | 2026-12-09T09:05:06Z | 0.68 | 0 | Pass | not needed | yes |
| 17 | `check-lock` | — | 2026-12-09T09:05:11Z | 2026-12-09T09:05:14Z | 3.15 | 2 | Drift (stale) | available | yes |
| 18 | `check-lock-dev` | — | 2026-12-09T09:05:16Z | 2026-12-09T09:05:16Z | 0.31 | 2 | Drift (stale) | available | yes |
| 19 | `check-lock-otel` | — | 2026-12-09T09:05:18Z | 2026-12-09T09:05:18Z | 0.42 | 0 | Pass | available | yes |
| 20 | `check-package-data` | — | 2026-12-09T09:05:28Z | 2026-12-09T09:05:33Z | 5.69 | 2 | Fail (PYPOST-1474 members) | available | yes |
| 21 | `security-audit` | — | 2026-12-09T09:05:43Z | 2026-12-09T09:06:27Z | 44.38 | 2 | Fail (31 advisory rows) | available | yes |
| 22 | `check-license-inventory` | — | 2026-12-09T09:06:50Z | 2026-12-09T09:06:55Z | 5.78 | 2 | Fail (3 locked packages not installed) | available | yes |
| 23 | `lint` | — | 2026-12-09T09:27:42Z | 2026-12-09T09:27:51Z | 8.44 | 0 | Pass | not needed | yes |
| 24 | `verify-ai-tasks` | — | 2026-12-09T09:27:52Z | 2026-12-09T09:27:53Z | 0.59 | 0 | Pass | not needed | yes |
| 25 | `lint` | — | 2026-12-09T09:42:48Z | 2026-12-09T09:42:56Z | 8.28 | 0 | Pass | not needed | yes |
| 26 | `verify-ai-tasks` | — | 2026-12-09T09:42:58Z | 2026-12-09T09:42:58Z | 0.85 | 0 | Pass | not needed | yes |

### E-7.1 Install extract (Phase 2)

Both `install` runs (before `security-audit` and `check-license-inventory`) printed identical
output: `Obtaining file:///home/src`, isolated build dependencies installed, `94`
`Requirement already satisfied` lines, and `Successfully installed pypost-0.1.0` (editable
re-install only; no third-party package changed). The stamps `.venv/.venv-test-3.13` and
`.venv/.venv-otel-3.13` were touched at `2026-12-09 09:06:55`. Kept versions that differ from the
locks are in `E-2.1`.

### E-7.2 `make security-audit` output (verbatim table)

```text
Found 31 known vulnerabilities in 5 packages
Name         Version   ID                  Fix Versions
------------ --------- ------------------- ------------
certifi      2026.7.22 PYSEC-2026-4320     2026.10.18
certifi      2026.7.22 PYSEC-2026-4320     2026.10.18
cryptography 48.0.1    PYSEC-2026-3554     49.0.0
cryptography 48.0.1    PYSEC-2026-3552     50.0.0
cryptography 48.0.1    PYSEC-2026-3553     49.0.0
cryptography 48.0.1    PYSEC-2026-3552     50.0.0
cryptography 48.0.1    PYSEC-2026-3553     49.0.0
cryptography 48.0.1    PYSEC-2026-3554     49.0.0
mcp          1.29.0    CVE-2026-59951      1.30.0,2.2.0
mcp          1.29.0    CVE-2026-116685     1.30.0,2.2.0
mcp          1.29.0    CVE-2026-116684     1.30.0,2.2.0
mcp          1.29.0    CVE-2026-116686     1.30.0,2.2.0
mcp          1.29.0    CVE-2026-115563     1.30.0,2.2.0
pyjwt        2.13.0    PYSEC-2026-4145     2.14.0
pyjwt        2.13.0    PYSEC-2026-4146
pyjwt        2.13.0    PYSEC-2026-4149     2.14.0
pyjwt        2.13.0    PYSEC-2026-4152     2.14.0
pyjwt        2.13.0    PYSEC-2026-4144     2.14.0
pyjwt        2.13.0    PYSEC-2026-4143     2.14.0
pyjwt        2.13.0    PYSEC-2026-4148     2.14.0
pyjwt        2.13.0    PYSEC-2026-4140     2.14.0
pyjwt        2.13.0    PYSEC-2026-4141     2.15.0
pyjwt        2.13.0    PYSEC-2026-4147     2.14.0
pyjwt        2.13.0    PYSEC-2026-4151     2.14.0
pyjwt        2.13.0    PYSEC-2026-4150     2.14.0
pyjwt        2.13.0    PYSEC-2026-4142     2.14.0
pyjwt        2.13.0    PYSEC-2026-4183     2.15.0
pyjwt        2.13.0    GHSA-pxh4-856f-4h89 2.14.0
urllib3      2.7.0     PYSEC-2026-4177     2.8.0
urllib3      2.7.0     PYSEC-2026-4176     2.8.0
urllib3      2.7.0     PYSEC-2026-4175     2.8.0
make: *** [Makefile:254: security-audit] Error 1
```

### E-7.3 `make check-license-inventory` failure (verbatim tail)

```text
    )
ValueError: requirements.txt lists 52 packages but inventory matched 49; missing: backports-tarfile, importlib-metadata, zipp
make: *** [Makefile:266: check-license-inventory] Error 1
```

### E-7.4 `make check-package-data` failure (verbatim tail)

```text
  Building wheel for pypost (pyproject.toml): finished with status 'done'
  Created wheel for pypost: filename=pypost-0.1.0-py3-none-any.whl size=716196 sha256=9660c7a8ed061193265d3826c88538fec76c827bcfa8627f47a240f26a8963ce
  Stored in directory: /tmp/pip-ephem-wheel-cache-6_1y2v3j/wheels/bc/07/e7/03102897fda7d7114f7ebb34eefd5b38f039a5e632806790c8
Successfully built pypost

[notice] A new release of pip is available: 26.2.1 -> 26.3
[notice] To update, run: /home/src/.venv/bin/python -m pip install --upgrade pip
check-package-data: wheel missing required members: pypost/ui/models/__init__.py, pypost/ui/views/__init__.py, pypost/ui/workers/__init__.py
make: *** [Makefile:176: check-package-data] Error 1
```

### E-7.5 `make check-lock*` stderr (verbatim)

```text
Resolved 53 packages in 3.05s
check-lock: requirements.txt is stale relative to requirements.in (run 'make lock' and commit)
make: *** [Makefile:63: check-lock] Error 1
Resolved 49 packages in 150ms
check-lock-dev: requirements-dev.txt is stale relative to requirements-dev.in (run 'make lock-dev' and commit)
make: *** [Makefile:96: check-lock-dev] Error 1
Resolved 4 packages in 170ms
```

### E-7.6 `build/` and `pypost.egg-info/` listing before and after `check-package-data`

```text
## before check-package-data
build:
total 0
drwxr-xr-x  4 il video  128 2026-10-09 23:13:37.753953367 +0000 .
drwxr-xr-x 41 il video 1312 2026-12-09 09:05:18.207315956 +0000 ..
drwxr-xr-x  2 il video   64 2026-12-06 20:58:31.829842063 +0000 bdist.linux-aarch64
drwxr-xr-x  3 il video   96 2026-10-09 23:13:37.544378346 +0000 lib

build/lib:
total 0
drwxr-xr-x  3 il video  96 2026-10-09 23:13:37.544378346 +0000 .
drwxr-xr-x  4 il video 128 2026-10-09 23:13:37.753953367 +0000 ..
drwxr-xr-x 13 il video 416 2026-12-06 10:32:13.860503794 +0000 pypost

build/lib/pypost/ui/styles:
total 16
drwxr-xr-x  5 il video  160 2026-10-09 23:13:37.732437746 +0000 .
drwxr-xr-x 25 il video  800 2026-12-06 10:32:13.906675015 +0000 ..
-rw-r--r--  1 il video 1891 2026-08-02 01:03:00.231826968 +0000 custom_style.py
-rw-r--r--  1 il video 6005 2026-09-02 10:16:08.353984971 +0000 style_manager.py
-rw-r--r--  1 il video  475 2026-09-02 10:16:23.493287554 +0000 ui_tokens.py

build/lib/pypost/ui/theme:
total 4
drwxr-xr-x  3 il video   96 2026-10-09 23:13:37.733088911 +0000 .
drwxr-xr-x 25 il video  800 2026-12-06 10:32:13.906675015 +0000 ..
-rw-r--r--  1 il video 1457 2026-08-02 01:03:00.232007386 +0000 json_syntax_theme.py

pypost.egg-info:
total 60
drwxr-xr-x  8 il video   256 2026-12-06 20:58:31.381109116 +0000 .
drwxr-xr-x 41 il video  1312 2026-12-09 09:05:18.207315956 +0000 ..
-rw-r--r--  1 il video     1 2026-12-06 20:58:31.381506495 +0000 dependency_links.txt
-rw-r--r--  1 il video   134 2026-12-06 20:58:31.381885415 +0000 entry_points.txt
-rw-r--r--  1 il video  5410 2026-12-06 20:58:31.380807113 +0000 PKG-INFO
-rw-r--r--  1 il video   437 2026-12-06 20:58:31.382388045 +0000 requires.txt
-rw-r--r--  1 il video 33672 2026-12-06 20:58:31.400058512 +0000 SOURCES.txt
-rw-r--r--  1 il video     7 2026-12-06 20:58:31.382657423 +0000 top_level.txt
collection_item_dialogs.py delegates dialogs hotkeys.py __init__.py main_window_lifecycle.py main_window_protocol_hotkeys.py main_window.py main_window_signals.py mcp_builtin_collection_copy.py mcp_client_save_orchestrator.py mcp_library_source_picker.py mcp_persistence_transaction.py mcp_port_validation.py mcp_server_controller.py presenters request_save_orchestrator.py styles theme variable_setup_wizard_dialog.py websocket_save_orchestrator.py widget_ids.py widgets 
342
--- diff after ---
@@ -1 +1 @@
-## before check-package-data
+## after check-package-data
@@ -6 +6 @@
-drwxr-xr-x  2 il video   64 2026-12-06 20:58:31.829842063 +0000 bdist.linux-aarch64
+drwxr-xr-x  2 il video   64 2026-12-09 09:05:33.644921088 +0000 bdist.linux-aarch64
@@ -31 +31 @@
-drwxr-xr-x  8 il video   256 2026-12-06 20:58:31.381109116 +0000 .
+drwxr-xr-x  8 il video   256 2026-12-09 09:05:33.090251309 +0000 .
@@ -33,6 +33,6 @@
--rw-r--r--  1 il video     1 2026-12-06 20:58:31.381506495 +0000 dependency_links.txt
--rw-r--r--  1 il video   134 2026-12-06 20:58:31.381885415 +0000 entry_points.txt
--rw-r--r--  1 il video  5410 2026-12-06 20:58:31.380807113 +0000 PKG-INFO
--rw-r--r--  1 il video   437 2026-12-06 20:58:31.382388045 +0000 requires.txt
--rw-r--r--  1 il video 33672 2026-12-06 20:58:31.400058512 +0000 SOURCES.txt
--rw-r--r--  1 il video     7 2026-12-06 20:58:31.382657423 +0000 top_level.txt
+-rw-r--r--  1 il video     1 2026-12-09 09:05:33.090595726 +0000 dependency_links.txt
+-rw-r--r--  1 il video   134 2026-12-09 09:05:33.090906850 +0000 entry_points.txt
+-rw-r--r--  1 il video  5410 2026-12-09 09:05:33.089963518 +0000 PKG-INFO
+-rw-r--r--  1 il video   437 2026-12-09 09:05:33.091391308 +0000 requires.txt
+-rw-r--r--  1 il video 33672 2026-12-09 09:05:33.125586024 +0000 SOURCES.txt
+-rw-r--r--  1 il video     7 2026-12-09 09:05:33.091633850 +0000 top_level.txt
```
