"""PYPOST-1765 loopback measurements and independent worker lifecycle checks."""

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass
from importlib.metadata import version
import json
import os
from math import ceil
from pathlib import Path
import platform
import socket
from statistics import median
from time import perf_counter
from typing import Any

import anyio
import pytest
from mcp import ClientSession, types
from mcp.server import Server
from starlette.applications import Starlette

from pypost.core.mcp_server_runner import ServerStartSpec
from pypost.core.mcp_streamable_http import build_streamable_http_route
from pypost.models.settings import McpServerConfiguration
from tests.helpers.mcp_live_server import LiveMCPServer, free_port
from tests.helpers.mcp_proxy_wire import Mode, live_proxy, wire_session

pytestmark = [pytest.mark.slow, pytest.mark.timeout(120)]
_CALLS = 100
_DELAY = 0.02


@dataclass
class Provider:
    """Track actual provider overlap and session lifetimes on its event loop."""

    opened: int = 0
    closed: int = 0
    active: int = 0
    peak: int = 0

    @asynccontextmanager
    async def session(self, _: Server) -> AsyncIterator[None]:
        self.opened += 1
        try:
            yield
        finally:
            self.closed += 1

    def app(self) -> Starlette:
        server = Server("load", lifespan=self.session)

        @server.list_tools()
        async def tools() -> list[types.Tool]:
            return [types.Tool(name="echo", inputSchema={"type": "object"})]

        @server.call_tool()
        async def echo(name: str, arguments: dict[str, Any]) -> list[types.TextContent]:
            identity = server.request_context.request.headers.get("authorization", "direct")
            self.active += 1
            self.peak = max(self.peak, self.active)
            try:
                await anyio.sleep(_DELAY)
                text = f"{identity}:{arguments['marker']}"
                return [types.TextContent(type="text", text=text)]
            finally:
                self.active -= 1

        route, lifespan = build_streamable_http_route(server)
        return Starlette(routes=[route], lifespan=lifespan)


@contextmanager
def _upstream(events: Provider) -> Iterator[LiveMCPServer]:
    upstream = LiveMCPServer([])
    upstream.impl.create_app = events.app
    try:
        upstream.start()
        yield upstream
    finally:
        upstream.stop()


def _spec(url: str, port: int, identity: str) -> ServerStartSpec:
    return ServerStartSpec(configuration=McpServerConfiguration(
        id=f"load-{port}", name="Load", host="127.0.0.1", port=port,
        server_type="proxy", upstream_url=url, timeout=30.0,
        headers={"Authorization": identity},
    ))


async def _call(client: ClientSession, identity: str, marker: int) -> None:
    result = await client.call_tool("echo", {"marker": marker})
    assert not result.isError
    assert result.content == [types.TextContent(type="text", text=f"{identity}:{marker}")]


async def _burst(port: int, identity: str, events: Provider) -> dict[str, Any]:
    release = anyio.Event()
    ready = anyio.Event()
    waiting = 0
    samples: list[float] = []

    async def timed(marker: int) -> None:
        nonlocal waiting
        waiting += 1
        if waiting == _CALLS:
            ready.set()
        await release.wait()
        start = perf_counter()
        await _call(client, identity, marker)
        samples.append((perf_counter() - start) * 1000)

    async with wire_session(port, "streamable_http") as client:
        assert [tool.name for tool in (await client.list_tools()).tools] == ["echo"]
        setup = events.opened
        async with anyio.create_task_group() as group:
            for marker in range(_CALLS):
                group.start_soon(timed, marker)
            await ready.wait()
            start = perf_counter()
            release.set()
        elapsed = perf_counter() - start
    await _check_closed(events)
    assert len(samples) == _CALLS
    return {
        "calls": len(samples),
        "peak_handlers": events.peak,
        "setup_handshakes": setup,
        "call_handshakes": events.opened - setup,
        "closed": events.closed,
        "seconds": elapsed,
        "calls_per_second": len(samples) / elapsed,
        "p50_ms": median(samples),
        "p95_ms": sorted(samples)[ceil(len(samples) * 0.95) - 1],
        "samples_ms": samples,
    }


async def _check_closed(events: Provider) -> None:
    with anyio.fail_after(5):
        while events.closed != events.opened:
            await anyio.sleep(0.01)
    assert events.opened > 0
    assert events.active == 0


def test_proxy_load() -> None:
    """Compare two matched bursts without gating on elapsed time."""
    report: dict[str, Any] = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "mcp": version("mcp"),
        "cpu_count": os.cpu_count(),
        "delay_seconds": _DELAY,
    }
    direct = Provider()
    with _upstream(direct) as server:
        report["direct"] = anyio.run(_burst, server.port, "direct", direct)
    proxy = Provider()
    with _upstream(proxy) as server:
        port = free_port()
        with live_proxy("thread", _spec(server.mcp_url, port, "synthetic")):
            report["proxy"] = anyio.run(_burst, port, "synthetic", proxy)
    output = Path("artifacts/mcp-proxy-load.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


async def _check_identity(port: int, identity: str) -> None:
    async with wire_session(port, "streamable_http") as client:
        await client.list_tools()
        for marker in (port, port + 1):
            await _call(client, identity, marker)


async def _pair(ports: tuple[int, int], generation: int, events: Provider) -> None:
    async with anyio.create_task_group() as group:
        for port in ports:
            group.start_soon(_check_identity, port, f"synthetic-{port}-{generation}")
    await _check_closed(events)


@pytest.mark.parametrize("mode", ["thread", "process"])
def test_worker_isolation_and_restart(mode: Mode) -> None:
    """Reuse both ports with new identities and verify each response and shutdown."""
    events = Provider()
    with _upstream(events) as server:
        ports = (free_port(), free_port())
        for generation in range(2):
            left, right = [
                _spec(server.mcp_url, port, f"synthetic-{port}-{generation}")
                for port in ports
            ]
            with live_proxy(mode, left) as first, live_proxy(mode, right) as second:
                anyio.run(_pair, ports, generation, events)
            assert not first.is_running() and not second.is_running()
            for port in ports:
                with socket.socket() as probe:
                    probe.settimeout(1)
                    assert probe.connect_ex(("127.0.0.1", port)) != 0
