"""Headless MCP worker entrypoint for process-mode isolation (PYPOST-1439).

Must not import PySide6 / Qt — keep the child RSS near the evaluation baseline.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import threading
import time
from collections.abc import Callable
from typing import Any, Literal, cast

import uvicorn

from pypost.core.execution_context import (
    execution_id_or_dash,
    get_execution_id,
    optional_execution_context,
)
from pypost.core.mcp_activity_log import McpActivityLog
from pypost.core.mcp_proxy_server_impl import MCPProxyServerImpl
from pypost.core.mcp_server_impl import MCPServerImpl
from pypost.core.mcp_worker_ipc import (
    McpProtocolVersionError,
    decode_tools,
    encode_activity_entry,
    make_message,
    message_execution_id,
    message_type,
    validate_message_version,
)
from pypost.core.server_bind import (
    drain_pending_tasks,
    format_bind_error,
)
from pypost.core.template_service import TemplateService

logger = logging.getLogger(__name__)

# Same family as PYPOST_MCP_TEST_ECHO_VARS — production workers ignore DEBUG_*.
_ALLOW_DEBUG_IPC_ENV = "PYPOST_MCP_ALLOW_DEBUG_IPC"


def _debug_ipc_allowed() -> bool:
    return os.environ.get(_ALLOW_DEBUG_IPC_ENV) == "1"


def _instance_id_label(instance_id: Any) -> str:
    """Return a non-blank string instance_id, or '-' when unbound."""
    if not isinstance(instance_id, str):
        return "-"
    return instance_id.strip() or "-"


class _SnapshotStore:
    """Mutable variable snapshots owned by the child process."""

    def __init__(
        self,
        variables: dict[str, str],
        hidden_keys: set[str],
        overridable_keys: set[str],
    ) -> None:
        self.variables = dict(variables)
        self.hidden_keys = set(hidden_keys)
        self.overridable_keys = set(overridable_keys)

    def update(
        self,
        variables: dict[str, str],
        hidden_keys: set[str],
        overridable_keys: set[str],
    ) -> None:
        self.variables = dict(variables)
        self.hidden_keys = set(hidden_keys)
        self.overridable_keys = set(overridable_keys)


def _run_uvicorn(
    impl: MCPServerImpl | MCPProxyServerImpl,
    host: str,
    port: int,
    stop_flag: dict[str, Any],
    send_ipc: Callable[[dict[str, Any]], None],
    instance_id: str | None = None,
    execution_id: str | None = None,
) -> None:
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    server_instance: uvicorn.Server | None = None
    with optional_execution_context(execution_id):
        try:
            app = impl.create_app()
            config = uvicorn.Config(
                app=app,
                host=host,
                port=port,
                loop="asyncio",
                log_config=None,
                log_level="warning",
            )
            server_instance = uvicorn.Server(config)
            # Supervisor owns SIGTERM/SIGKILL; child reacts to IPC STOP.
            # setattr: uvicorn 0.54+ uses capture_signals (no-op off main thread);
            # keep install_signal_handlers override for older uvicorn stubs/APIs.
            setattr(server_instance, "install_signal_handlers", lambda: None)

            original_startup = server_instance.startup

            async def startup_with_notify(sockets=None):
                try:
                    await original_startup(sockets=sockets)
                except Exception as exc:
                    send_ipc(
                        make_message(
                            "START_FAILED",
                            execution_id=execution_id,
                            message=format_bind_error(exc, host, port, "MCP server")
                            if isinstance(exc, OSError)
                            else f"MCP worker failed: {exc}",
                        )
                    )
                    raise
                send_ipc(
                    make_message(
                        "STARTED",
                        execution_id=execution_id,
                        pid=os.getpid(),
                        host=host,
                        port=port,
                    )
                )

            setattr(server_instance, "startup", startup_with_notify)

            # Expose for STOP handler.
            stop_flag["server"] = server_instance
            loop.run_until_complete(server_instance.serve())
            if not getattr(server_instance, "started", False):
                send_ipc(
                    make_message(
                        "START_FAILED",
                        execution_id=execution_id,
                        message=f"MCP server on {host}:{port} failed to start",
                    )
                )
        except OSError as exc:
            send_ipc(
                make_message(
                    "START_FAILED",
                    execution_id=execution_id,
                    message=format_bind_error(exc, host, port, "MCP server"),
                )
            )
        except Exception as exc:
            logger.exception(
                "mcp_worker_start_failed instance_id=%s execution_id=%s",
                _instance_id_label(instance_id),
                execution_id_or_dash(execution_id),
            )
            send_ipc(
                make_message(
                    "START_FAILED",
                    execution_id=execution_id,
                    message=f"MCP worker failed: {exc}",
                )
            )
        finally:
            drain_pending_tasks(loop)
            loop.close()


def worker_main(conn: Any) -> None:
    """Top-level spawn target: IPC control loop + uvicorn serving."""
    logging.basicConfig(level=logging.WARNING)
    session = _WorkerSession(conn)
    try:
        session.run()
    except Exception:
        logger.exception("mcp_worker_fatal")
        try:
            session.send(
                make_message(
                    "WORKER_ERROR",
                    execution_id=session.execution_id,
                    message="fatal worker error",
                )
            )
        except Exception:
            pass
        raise
    finally:
        try:
            conn.close()
        except Exception:
            pass


class _WorkerSession:
    """Per-worker IPC state, locked sender, receive loop and message handlers.

    Every handler takes the decoded message and returns ``True`` to keep
    receiving or ``False`` to leave the loop.
    """

    def __init__(self, conn: Any) -> None:
        self.conn = conn
        self.store: _SnapshotStore | None = None
        self.impl: MCPServerImpl | MCPProxyServerImpl | None = None
        self.instance_id: str | None = None
        self.execution_id: str | None = None
        self.hang_mode = False
        self.stop_flag: dict[str, Any] = {"stop": False, "server": None}
        self.serve_thread: threading.Thread | None = None
        self._send_lock = threading.Lock()
        self._handlers: dict[str, Callable[[dict[str, Any]], bool]] = {
            "START": self._handle_start,
            "UPDATE_TOOLS": self._handle_update_tools,
            "UPDATE_VARIABLES": self._handle_update_variables,
            "HEARTBEAT": self._handle_heartbeat,
            "STOP": self._handle_stop,
            "DEBUG_ABORT": self._handle_debug_abort,
            "DEBUG_HANG": self._handle_debug_hang,
        }

    def send(self, payload: dict[str, Any]) -> None:
        """The only sender: shared with the serving thread and activity log."""
        with self._send_lock:
            try:
                self.conn.send(payload)
            except (BrokenPipeError, OSError, EOFError):
                pass

    def run(self) -> None:
        """Receive and handle messages until a step returns ``False``."""
        keep_running = True
        while keep_running:
            keep_running = self._step()

    def _step(self) -> bool:
        """Poll once and handle one dict message; ``False`` on EOF / broken pipe."""
        if self.hang_mode:
            # Ignore STOP; wait for supervisor SIGKILL.
            time.sleep(3600)
            return True

        try:
            if not self.conn.poll(0.2):
                return True
            message = self.conn.recv()
        except (EOFError, OSError, BrokenPipeError):
            return False

        if not isinstance(message, dict):
            return True
        return self._handle(message)

    def _handle(self, message: dict[str, Any]) -> bool:
        """Check the protocol version, then dispatch; unknown types are ignored."""
        try:
            validate_message_version(message)
        except McpProtocolVersionError as exc:
            return self._reject_version(exc)

        handler = self._handlers.get(message_type(message))
        if handler is None:
            return True
        return self._dispatch_with_context(handler, message)

    def _dispatch_with_context(
        self,
        handler: Callable[[dict[str, Any]], bool],
        message: dict[str, Any],
    ) -> bool:
        """Dispatch an IPC handler under optional message or session execution context."""
        eid = message_execution_id(message) or self.execution_id
        with optional_execution_context(eid):
            return handler(message)

    def _record_start_identity(self, message: dict[str, Any]) -> None:
        """Record optional instance_id and execution_id from START."""
        raw_instance_id = message.get("instance_id")
        if isinstance(raw_instance_id, str) and raw_instance_id.strip():
            self.instance_id = raw_instance_id.strip()
        self.execution_id = message_execution_id(message)

    def _uvicorn_args(
        self,
        impl: MCPServerImpl | MCPProxyServerImpl,
        host: str,
        port: int,
    ) -> tuple[Any, ...]:
        """Build _run_uvicorn thread args; keep legacy 5-tuple when identity is unbound."""
        if self.instance_id is None and self.execution_id is None:
            return (impl, host, port, self.stop_flag, self.send)
        return (
            impl,
            host,
            port,
            self.stop_flag,
            self.send,
            self.instance_id,
            self.execution_id,
        )

    def _reject_version(self, exc: McpProtocolVersionError) -> bool:
        """Log a version mismatch and report it to the supervisor.

        Before START: ``START_FAILED`` and leave the loop; after: ``WORKER_ERROR`` and continue.
        """
        logger.warning(
            "mcp_worker_ipc_version_rejected received_v=%s supported=%s error=%s",
            getattr(exc, "received_v", None),
            getattr(exc, "supported_versions", None),
            exc,
        )
        if self.store is None:
            self.send(
                make_message(
                    "START_FAILED",
                    execution_id=self.execution_id,
                    message=f"Incompatible IPC protocol version: {exc}",
                )
            )
            return False
        self.send(
            make_message(
                "WORKER_ERROR",
                execution_id=self.execution_id,
                message=f"Incompatible IPC protocol version: {exc}",
            )
        )
        return True

    def _handle_start(self, message: dict[str, Any]) -> bool:
        if self.store is not None:
            return True
        self._record_start_identity(message)
        store = _SnapshotStore(*_snapshot_fields(message))
        self.store = store
        tools = decode_tools(list(message.get("tools") or []))
        host = str(message.get("host") or "127.0.0.1")
        port = int(message.get("port") or 0)

        impl = _build_impl(message, store, self.send)
        self.impl = impl
        if isinstance(impl, MCPServerImpl):
            impl.register_tools(tools)

        self.serve_thread = threading.Thread(
            target=_run_uvicorn,
            args=self._uvicorn_args(impl, host, port),
            daemon=True,
        )
        self.serve_thread.start()
        return True

    def _handle_update_tools(self, message: dict[str, Any]) -> bool:
        impl = self.impl
        if impl is None:
            return True
        try:
            tools = decode_tools(list(message.get("tools") or []))
            if isinstance(impl, MCPServerImpl):
                impl.register_tools(tools)
            self.send(
                make_message(
                    "ACK",
                    execution_id=get_execution_id(),
                    correlating="UPDATE_TOOLS",
                )
            )
        except Exception as exc:
            err_name = type(exc).__name__
            logger.error(
                "mcp_worker_update_tools_failed instance_id=%s execution_id=%s error=%s",
                _instance_id_label(self.instance_id),
                execution_id_or_dash(),
                err_name,
            )
            self.send(
                make_message(
                    "WORKER_ERROR",
                    execution_id=get_execution_id(),
                    message=f"update_tools failed: {err_name}",
                )
            )
        return True

    def _handle_update_variables(self, message: dict[str, Any]) -> bool:
        store = self.store
        if store is None:
            return True
        store.update(*_snapshot_fields(message))
        logger.debug(
            "mcp_worker_variables_updated variable_count=%d hidden_count=%d "
            "instance_id=%s execution_id=%s",
            len(store.variables),
            len(store.hidden_keys),
            _instance_id_label(self.instance_id),
            execution_id_or_dash(),
        )
        self.send(
            make_message(
                "ACK",
                execution_id=get_execution_id(),
                correlating="UPDATE_VARIABLES",
            )
        )
        return True

    def _handle_heartbeat(self, message: dict[str, Any]) -> bool:
        self.send(
            make_message(
                "HEARTBEAT_PONG",
                execution_id=get_execution_id(),
                nonce=message.get("nonce"),
            )
        )
        return True

    def _handle_stop(self, message: dict[str, Any]) -> bool:
        if self.hang_mode:
            return True
        self.stop_flag["stop"] = True
        server = self.stop_flag.get("server")
        if server is not None:
            server.should_exit = True
        if self.serve_thread is not None:
            self.serve_thread.join(timeout=1.5)
        self.send(make_message("EXITED", execution_id=get_execution_id()))
        return False

    def _handle_debug_abort(self, message: dict[str, Any]) -> bool:
        if not _debug_ipc_allowed():
            logger.warning(
                "mcp_worker_debug_opcode_rejected opcode=DEBUG_ABORT"
            )
            return True
        # Test-only fatal child exit without killing the host.
        os._exit(1)
        return True  # Reached only when tests patch ``os._exit`` to return.

    def _handle_debug_hang(self, message: dict[str, Any]) -> bool:
        if not _debug_ipc_allowed():
            logger.warning(
                "mcp_worker_debug_opcode_rejected opcode=DEBUG_HANG"
            )
            return True
        self.hang_mode = True
        # Keep uvicorn running but ignore future STOP messages.
        return True


def _snapshot_fields(
    message: dict[str, Any],
) -> tuple[dict[str, str], set[str], set[str]]:
    """Variables, hidden keys and overridable keys of START / UPDATE_VARIABLES."""
    return (
        dict(message.get("variables") or {}),
        set(message.get("hidden_keys") or []),
        set(message.get("overridable_keys") or []),
    )


def _build_impl(
    message: dict[str, Any],
    store: _SnapshotStore,
    send: Callable[[dict[str, Any]], None],
) -> MCPServerImpl | MCPProxyServerImpl:
    """Build the local or proxy server with late-bound snapshot suppliers."""
    implementation = (
        MCPProxyServerImpl
        if message.get("server_type") == "proxy"
        else MCPServerImpl
    )
    proxy_settings: dict[str, Any] = {}
    if implementation is MCPProxyServerImpl:
        proxy_settings = _proxy_settings(message)
    worker_template_service = TemplateService()
    worker_activity_log = McpActivityLog(
        on_append=lambda entry: send(
            make_message(
                "ACTIVITY_RECORDED",
                execution_id=get_execution_id(),
                entry=encode_activity_entry(entry),
            )
        )
    )
    logger.debug(
        "mcp_worker_template_service_initialized server_type=%s "
        "instance_id=%s execution_id=%s",
        "proxy" if implementation is MCPProxyServerImpl else "local",
        _instance_id_label(message.get("instance_id")),
        execution_id_or_dash(),
    )
    return implementation(
        name=str(message.get("name") or "pypost-mcp-worker"),
        variable_supplier=lambda: dict(store.variables),
        hidden_keys_supplier=lambda: set(store.hidden_keys),
        overridable_keys_supplier=lambda: set(store.overridable_keys),
        template_service=worker_template_service,
        activity_log=worker_activity_log,
        **proxy_settings,
    )


def _proxy_settings(message: dict[str, Any]) -> dict[str, Any]:
    """Upstream connection settings of a proxy START."""
    return {
        "upstream_url": str(message.get("upstream_url") or ""),
        "upstream_transport": cast(
            Literal["streamable_http", "sse"],
            message.get("upstream_transport", "streamable_http"),
        ),
        "headers": dict(message.get("headers") or {}),
        "timeout": float(message.get("timeout", 30.0)),
    }


if __name__ == "__main__":
    # Allow `python -m pypost.core.mcp_worker_process` debugging only.
    sys.stderr.write("mcp_worker_process is a spawn target, not a CLI\n")
    sys.exit(2)
