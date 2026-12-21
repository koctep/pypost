"""Loopback proxy worker and SDK session contexts for the compatibility audit."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from typing import Literal

import anyio
from mcp.client.session import ClientSession
from mcp.client.sse import sse_client
from mcp.client.streamable_http import streamable_http_client

from pypost.core.mcp_server_runner import (
    MCPServerRunnerProtocol,
    ProcessServerRunner,
    ServerStartSpec,
    ThreadServerRunner,
)
from pypost.core.mcp_transport_routes import MCP_LEGACY_SSE_MOUNT_PATH
from pypost.core.qt.mcp_server import MCPServerManager
from tests.helpers.mcp_live_server import wait_for_port

Mode = Literal["thread", "process"]
Transport = Literal["streamable_http", "sse"]


@contextmanager
def live_proxy(
    mode: Mode, spec: ServerStartSpec, *, manager: MCPServerManager | None = None
) -> Iterator[MCPServerRunnerProtocol]:
    """Run a production worker through readiness and bounded shutdown."""
    config = spec.configuration
    if config.host != "127.0.0.1":
        raise ValueError("The audit requires a loopback proxy")
    runner = (
        ThreadServerRunner(manager if manager is not None else MCPServerManager())
        if mode == "thread"
        else ProcessServerRunner(config.id)
    )
    try:
        runner.start(spec)
        wait_for_port(config.host, config.port, timeout=15.0)
        assert runner.is_running(), runner.last_start_error
        yield runner
    finally:
        try:
            stopped = runner.stop(timeout=10.0)
            assert stopped, "Proxy shutdown timed out"
        finally:
            if isinstance(runner, ProcessServerRunner):
                runner.supervisor.shutdown()


@asynccontextmanager
async def wire_session(port: int, ingress: Transport) -> AsyncIterator[ClientSession]:
    """Initialize a real downstream client and close it before the worker."""
    base = f"http://127.0.0.1:{port}"
    transport = (
        sse_client(f"{base}{MCP_LEGACY_SSE_MOUNT_PATH}/")
        if ingress == "sse"
        else streamable_http_client(f"{base}/mcp")
    )
    with anyio.fail_after(45):
        async with transport as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                initialized = await session.initialize()
                assert initialized.capabilities.tools is not None
                yield session
