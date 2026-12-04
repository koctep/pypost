# PYPOST-1563: Restore TemplateService Parity for Process-Mode Proxy Workers

## Research

Inspection of the MCP proxy and process-isolation codebase revealed the exact boundary between thread-mode and process-mode execution:

1. **Thread-Mode Path (`pypost/core/qt/mcp_server.py`)**:
   - `MCPServerManager.__init__` accepts `template_service: TemplateService | None = None`.
   - `start_server(...)` passes `template_service=self._template_service` to `MCPServerImpl`.
   - `start_proxy_server(...)` passes `template_service=self._template_service` to `MCPProxyServerImpl`.

2. **Process-Mode Worker (`pypost/core/mcp_worker_process.py`)**:
   - `worker_main(conn)` handles `START` by selecting `MCPProxyServerImpl` when `server_type == "proxy"` (or `MCPServerImpl` otherwise) and constructing `impl = implementation(...)`.
   - Currently, `worker_main` does **not** instantiate or pass `template_service=TemplateService()` to `implementation(...)`, leaving `impl._template_service` as `None` inside the child process.
   - Because `mcp_proxy_server_impl.py` imports `mcp_proxy_headers.py` (which already imports `TemplateService`), `TemplateService` is already loaded in the headless worker process and has no PySide6/Qt dependency.

3. **Header Resolution & Secrets Policy (`pypost/core/mcp_proxy_headers.py`, `pypost/core/mcp_proxy_server_impl.py`)**:
   - In commit `427c940f` (PYPOST-1562), `resolve_proxy_headers` and `collect_proxy_env_secrets` were updated to validate syntax/allow-list rules, recursively validate PyPost `env_vars` and OS `env(...)` dependencies (fail-closed via `McpUnresolvedVariableError`), and fall back to a module-level `_get_default_template_service()` when `template_service is None`.
   - However, `mcp_worker_process.py` still omits explicit `TemplateService` construction and injection, diverging from `MCPServerManager` and leaving `impl._template_service` as `None` in process-mode workers.
   - Furthermore, existing process-mode proxy tests (`tests/test_mcp_process_proxy_repro.py`) only cover plain `{{ TOKEN }}` substitution; there are no process-mode wire-level tests covering `TemplateService` injection, `env()` OS lookups, nested expressions (e.g. `{{ base64(env(...)) }}`), indirect PyPost environment aliases, `UPDATE_VARIABLES` live updates with templated aliases, fail-closed missing-variable responses, or IPC secret-hygiene guarantees.

4. **IPC & Supervision (`pypost/core/mcp_process_supervisor.py`, `pypost/core/mcp_server_runner.py`, `pypost/core/mcp_worker_ipc.py`)**:
   - `McpProcessSupervisor` uses `multiprocessing.get_context("spawn")`, so child processes inherit the OS environment (`os.environ`) at spawn time without serializing `os.environ` over IPC.
   - `START` and `UPDATE_VARIABLES` IPC messages carry only `variables`, `hidden_keys`, `overridable_keys`, and raw `headers` templates—never `TemplateService` instances (which contain Jinja2 environments and `lru_cache` closures and are not picklable) and never OS environment contents.

5. **Execution-Mode & Proxy Documentation (`doc/dev/mcp_process_isolation.md`, `doc/dev/mcp_proxy.md`)**:
   - `doc/dev/mcp_process_isolation.md` and `doc/dev/mcp_proxy.md` describe process-mode proxy workers and `TemplateService`-based header resolution, but should explicitly document worker-local `TemplateService` instantiation in `mcp_worker_process.worker_main` (never serialized across IPC) and the corresponding process-mode parity test coverage.

## Implementation Plan

1. **Worker-Local `TemplateService` Injection (`pypost/core/mcp_worker_process.py`)**:
   - Instantiate a worker-owned `TemplateService()` in `worker_main` on `START` and pass `template_service=worker_template_service` to `implementation(...)` for both `MCPProxyServerImpl` and `MCPServerImpl`.
   - Keep `TemplateService` strictly worker-local (no IPC serialization, no Qt/PySide6 imports).
   - Add safe debug/structured logging confirming `TemplateService` initialization in the worker without logging variable values, header values, or OS environment contents.

2. **Process-Mode Wire & Parity Regression Tests (`tests/test_pypost_1563_failing_repro.py` / `tests/test_mcp_process_proxy_repro.py`)**:
   - Verify worker `TemplateService` injection (`impl._template_service` is a `TemplateService` instance, not `None`).
   - Verify end-to-end process-mode proxy authentication against a local `LiveMCPServer` mock bearer-auth upstream using:
     - Static headers,
     - Plain PyPost variables,
     - Indirect PyPost environment aliases (`{{ AUTH_ALIAS }}` -> `{{ env('PYPOST_1563_TOKEN') }}`),
     - Direct `env('...')` and nested expressions (`{{ base64(env('PYPOST_1563_TOKEN')) }}`),
     - Live `UPDATE_VARIABLES` IPC updates to templated aliases.
   - Verify fail-closed behavior when a referenced PyPost or OS environment variable is unset/empty (no upstream request dispatched, safe error returned).
   - Verify IPC and log hygiene (OS env contents are not in `START` / `UPDATE_VARIABLES` IPC payloads, resolved secrets are not persisted or logged).

3. **Documentation Updates (`doc/dev/mcp_process_isolation.md`, `doc/dev/mcp_proxy.md`)**:
   - Document worker-local `TemplateService` instantiation in `mcp_worker_process.worker_main` and process-mode `env()` / nested expression parity.

**Mandatory — Failing Repro (next Step 3):**
- **File**: `tests/test_pypost_1563_failing_repro.py` (with `@pytest.mark.timeout(...)` per `do-testing/SKILL.md`).
- **What it asserts (red before production fix)**:
  1. Invoking `mcp_worker_process.worker_main` (or inspecting the `MCPProxyServerImpl` constructed during `START`) creates an instance whose `_template_service` is a `TemplateService` instance (not `None`). Before Step 4, `mcp_worker_process.py` constructs `MCPProxyServerImpl` without `template_service`, so `impl._template_service is None` and this assertion fails red.
  2. End-to-end process-mode wire tests (local `LiveMCPServer` mock bearer-auth upstream, synthetic `PYPOST_1563_TEST_TOKEN` OS env var, indirect alias `{{ AUTH_ALIAS }}` -> `{{ env('PYPOST_1563_TEST_TOKEN') }}`, nested `{{ base64(...) }}`, fail-closed missing variable, and IPC payload secret-hygiene check) are included in the suite to lock in full runtime parity once Step 4 lands.
- **How to force failure without live external deps**: Use an in-process/local `LiveMCPServer` mock upstream on an ephemeral loopback port, `monkeypatch.setenv` with synthetic test tokens, and a `multiprocessing.Pipe` / captured constructor args to `MCPProxyServerImpl` in `mcp_worker_process`.
- **Sequencing**: Step 2 (this design) → Step 3 (write and verify red test in `tests/test_pypost_1563_failing_repro.py`) → Step 4 (wire `TemplateService()` in `mcp_worker_process.py` until green) → Steps 5–8.

## Architecture

### System Module Diagram

```mermaid
flowchart LR
    Host["Host Process (MCPServerRegistry / ProcessServerRunner)"] -->|"IPC: START / UPDATE_VARIABLES<br/>(raw headers, env_vars, hidden_keys;<br/>NO TemplateService, NO os.environ)"| Child["Child Process (mcp_worker_process.worker_main)"]
    subgraph ChildProcess ["Isolated Worker Process (No Qt / PySide6)"]
        Child --> Store["_SnapshotStore<br/>(variables, hidden_keys, overridable_keys)"]
        Child --> TS["Worker-local TemplateService()"]
        Child --> Impl["MCPProxyServerImpl / MCPServerImpl<br/>(template_service=TS)"]
        Impl --> Headers["mcp_proxy_headers<br/>(resolve_proxy_headers,<br/>collect_proxy_env_secrets,<br/>sanitize_proxy_headers)"]
        TS --> Headers
        Store --> Impl
        OSEnv["Child os.environ"] --> Headers
    end
    Headers -->|"Resolved headers (per-request)"| Upstream["Upstream MCP Server"]
```

### Module Responsibilities

| Module | Responsibility |
| --- | --- |
| `pypost/core/mcp_server_runner.py` (`ProcessServerRunner`) | Translates host `ServerStartSpec` and `update_variables` calls into `McpProcessSupervisor` IPC operations. |
| `pypost/core/mcp_process_supervisor.py` (`McpProcessSupervisor`) | Spawns headless worker processes (`spawn` context) and sends `START` / `UPDATE_VARIABLES` IPC envelopes containing primitive config/snapshots only. |
| `pypost/core/mcp_worker_process.py` (`worker_main`) | Headless worker entrypoint. Instantiates a worker-local `TemplateService()` on `START` and injects it into `MCPProxyServerImpl` (and `MCPServerImpl`) alongside `_SnapshotStore` suppliers. |
| `pypost/core/mcp_proxy_server_impl.py` (`MCPProxyServerImpl`) | Forwards MCP operations upstream; calls `resolve_proxy_headers(..., template_service=self._template_service)` and `collect_proxy_env_secrets(...)` per request. |
| `pypost/core/mcp_proxy_headers.py` | Validates template syntax/allow-list, recursively checks `env_vars` and `os.environ` (`env()`), renders headers via `TemplateService.render_string`, and redacts secrets. |
| `pypost/core/template_service.py` (`TemplateService`) | Provides Jinja2 template compilation cache, `FunctionRegistry` (`env`, `base64`, etc.), and `EnvironmentVariableResolver`. |

### Module Interaction Scheme

1. **Startup (`START` IPC)**:
   - Host sends `START` with `server_type="proxy"`, `upstream_url`, `upstream_transport`, `headers`, `timeout`, `variables`, `hidden_keys`, `overridable_keys`.
   - `mcp_worker_process.worker_main` creates `_SnapshotStore`, instantiates `TemplateService()`, and constructs `MCPProxyServerImpl(..., template_service=template_service)`.
2. **Per-Request Header Resolution**:
   - Client calls `/mcp` or `/sse` on the worker's Uvicorn server.
   - `MCPProxyServerImpl._resolve_headers()` reads current `store.variables` via `variable_supplier` and invokes `resolve_proxy_headers(self.headers, env_vars, template_service=self._template_service)`.
   - `resolve_proxy_headers` validates all expressions and resolves `{{ VAR }}`, nested aliases, and `env(...)` against the child process's `os.environ` via the injected `TemplateService`.
   - On missing/empty/invalid variable, `McpUnresolvedVariableError` is raised before `_connect_upstream()` is entered.
3. **Live Variable Updates (`UPDATE_VARIABLES` IPC)**:
   - Host sends `UPDATE_VARIABLES` with updated `variables`, `hidden_keys`, `overridable_keys`.
   - `worker_main` updates `_SnapshotStore` in place; subsequent requests resolve against the updated snapshot using the worker-local `TemplateService`.

### Architectural Patterns & Justification

- **Dependency Injection**: Injecting `TemplateService()` into `MCPProxyServerImpl` (and `MCPServerImpl`) inside `worker_main` mirrors `MCPServerManager` in thread mode, eliminates implicit reliance on module-level singleton state, and keeps each worker's Jinja2 compile cache and metrics/resolver state isolated to its own OS process.
- **Process Boundary / Data-Only IPC**: Keeping `TemplateService` and `os.environ` strictly inside the child process avoids pickling non-serializable Jinja2/LRU closures and guarantees OS secrets never cross IPC pipes.

### Main Interfaces / APIs

- `MCPProxyServerImpl(..., template_service: TemplateService | None = None)` — receives worker-owned `TemplateService` instance from `mcp_worker_process.worker_main`.
- `MCPServerImpl(..., template_service: TemplateService | None = None)` — receives worker-owned `TemplateService` instance symmetrically when `server_type == "local"`.
- `resolve_proxy_headers(headers, env_vars, template_service=...) -> dict[str, str]` — raises `McpUnresolvedVariableError` on missing/empty/invalid expressions.

## Q&A

- **Q**: Should `TemplateService` be serialized over IPC from the host process?
  **A**: No. `TemplateService` holds a Jinja2 `Environment` and `@lru_cache` closure that are not picklable, and each worker process must remain isolated. Instantiating `TemplateService()` inside `mcp_worker_process.worker_main` achieves full parity with thread mode without IPC overhead.
- **Q**: Does `TemplateService` introduce PySide6/Qt imports into `mcp_worker_process.py`?
  **A**: No. `pypost/core/template_service.py` is pure Python/Jinja2 and is already imported transitively via `mcp_proxy_headers.py`.
