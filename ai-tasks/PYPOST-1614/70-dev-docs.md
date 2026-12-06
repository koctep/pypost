# PYPOST-1614: Dev Docs

## Updates

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/security_audit.md` | **Updated** — refreshed with verified `PYPOST-1614` security & secrets audit findings (`1 P0`, `7 P1`, `8 P2`, `3 P3`; `0` live credentials in git; `16` verified positive controls), full `PYPOST-685` → `PYPOST-1614` delta (all 31 baseline IDs), Phase 8 policy alignment table, and Jira Debt links | Keep developer-facing security and secrets audit documentation aligned with the 2026-12-06 codebase state and tracked remediation tickets while preserving historical `PYPOST-685` context and `#storage-and-ui` anchor compatibility |
| `doc/dev/README.md` | **Updated** — updated the Audits TOC label for `security_audit.md` to `(PYPOST-685 / PYPOST-1614)` | Ensure developers discover both the `PYPOST-685` baseline and the `PYPOST-1614` re-audit from the dev docs index |

*Note on scope:* Per `PYPOST-1614` audit-only boundaries, zero edits were made under `pypost/`,
`tests/`, or `scripts/`. Broader `doc/dev/` synchronization for runtime drift (`F-P3-001` across
`git_library_service.md`, `library_manifest_and_overlay.md`, `mcp_proxy.md`, and
`mcp_trust_model.md`) remains cross-referenced to `PYPOST-1619` and resolved alongside `TD-2`,
`TD-3`, and `TD-5`.

## Key Security Takeaways for Maintainers

- **Full audit report:** [30-audit-report.md](30-audit-report.md) (`1 P0`, `7 P1`, `8 P2`, `3 P3`;
  `0` live credentials in `git ls-files`; `16` verified positive controls across 333 `pypost/`
  modules)
- **Developer-facing summary:** [doc/dev/security_audit.md](../../doc/dev/security_audit.md)
- **Zero live credentials in git, one confirmed `P0` SSTI/code-execution boundary (`F-P0-001`):**
  `TemplateService` instantiates an unsandboxed Jinja2 `Environment()` while expression validation
  skips `{% ... %}` statement tags, `FunctionRegistry._env` reads arbitrary `os.environ` keys, and
  `collection_import.py` / Git libraries import `post_script` (`ScriptExecutor` `exec()`) without
  stripping or operator consent.
- **High-priority (`P1`) gaps center on subprocess/path/IPC boundaries and partial redaction:**
  unquoted `key_path` & missing `--` in Git auth/service (`F-P1-001`), library manifest/overlay
  `../` path traversal (`F-P1-002`), unhardened desktop `AgentUiAttachHost` `AF_UNIX` socket
  (`F-P1-003`), `HTTPClient._error_log_url` missing `hidden_keys` & raw `str(exc)` URLs
  (`F-P1-004`), `SensitiveDataMaskingPolicy` header-redaction bypass when `hidden_keys` is
  non-empty (`F-P1-005`), unsanitized `MCPProxyServerImpl` upstream responses/errors (`F-P1-006`),
  and unwired `LocalOverlayManager(secrets_codec=None)` with plaintext fallback (`F-P1-007`).
- **`PYPOST-685` delta summary (31 baseline IDs):** `18` baseline controls/remediations are
  **Remediated & Holding** (`S-001`, `E-002`, `E-004`–`E-008`, `M-001`, `M-003`–`M-006`,
  `T-001`–`T-003`, `T-005`, `C-001`, `P-003`; with `E-004` carrying the `F-P1-005` header caveat),
  `6` are **Partially Remediated** (`S-003`, `E-001`, `E-003`, `M-002`, `P-001`, `P-002`), `4` are
  **Unchanged / Still Open** (`S-002`, `S-005`, `M-007`, `T-004`), `1` **Regressed** (`S-004` via
  `VariableHoverResolver` indirect/function expressions), and `2` are **Superseded** (`C-002`,
  `C-003`).

## Follow-up Jira Links

- **Consolidated follow-up Debt tickets ([60-tech-debt.md](60-tech-debt.md)):**
  - `TD-1` (Highest — `F-P0-001`): [PYPOST-1627](https://pypost.atlassian.net/browse/PYPOST-1627)
  - `TD-2` (High — `F-P1-001`, `F-P2-003`): [PYPOST-1628](https://pypost.atlassian.net/browse/PYPOST-1628)
  - `TD-3` (High — `F-P1-002`, `F-P1-007`): [PYPOST-1629](https://pypost.atlassian.net/browse/PYPOST-1629)
  - `TD-4` (High — `F-P1-003`, `F-P2-001`): [PYPOST-1630](https://pypost.atlassian.net/browse/PYPOST-1630)
  - `TD-5` (High — `F-P1-006`, `F-P2-006`): [PYPOST-1631](https://pypost.atlassian.net/browse/PYPOST-1631)
  - `TD-6` (High — `F-P1-004`, `F-P1-005`, `F-P2-005`, `F-P3-003`): [PYPOST-1632](https://pypost.atlassian.net/browse/PYPOST-1632)
  - `TD-8` (Medium — `F-P2-004`, `F-P2-008`, `F-P3-002`): [PYPOST-1633](https://pypost.atlassian.net/browse/PYPOST-1633)
  - `TD-7` (Medium — `F-P2-002`, `F-P2-007`): [PYPOST-1634](https://pypost.atlassian.net/browse/PYPOST-1634)
- **Cross-referenced Code Audit & open backlog tickets:**
  - [PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) (`Audit: observability and logging`)
  - [PYPOST-1619](https://pypost.atlassian.net/browse/PYPOST-1619) (`Audit: documentation and ADR alignment`)
  - [PYPOST-1573](https://pypost.atlassian.net/browse/PYPOST-1573) (strict MCP config mutations)
  - [PYPOST-1575](https://pypost.atlassian.net/browse/PYPOST-1575) /
    [PYPOST-1576](https://pypost.atlassian.net/browse/PYPOST-1576) (proxy `_connect_upstream`
    `extra_secrets` refactor & tests)
  - [PYPOST-1621](https://pypost.atlassian.net/browse/PYPOST-1621) (decoupling
    `websocket_mcp_tools.py` from `PySide6`)
  - [PYPOST-1622](https://pypost.atlassian.net/browse/PYPOST-1622) (centralizing
    `LibraryManagerService` in `compose_app()`)
- **Historical accepted-scope references:**
  [PYPOST-707](https://pypost.atlassian.net/browse/PYPOST-707) (`S-002`),
  [PYPOST-713](https://pypost.atlassian.net/browse/PYPOST-713) (`S-005`)

## Operator Responsibilities (Quick Reference)

- Mark all sensitive environment variables as **hidden** for UI masking, at-rest encryption, and
  `history.json` redaction (note `F-P2-002` and `F-P1-005` caveats until `PYPOST-1634` /
  `PYPOST-1632` land).
- Treat **imported collections** and **cloned Git libraries** as untrusted code until `PYPOST-1627`
  (`TD-1`) sandboxes Jinja2 `{% ... %}` tags, restricts `env()`, and gates imported `post_script`
  execution.
- Keep `mcp_host` and `metrics_host` bound to `127.0.0.1` and avoid exposing local MCP/metrics
  ports on shared hosts until `PYPOST-1630` (`TD-4`) adds authentication and hardens attach IPC.
- Treat MCP reverse-proxy (`MCPProxyServerImpl`) and WebSocket probe tool outputs as unredacted
  until `PYPOST-1631` (`TD-5`) lands.
