"""PYPOST-1764 loopback credential, failure and recovery observations."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any
from unittest.mock import Mock

import anyio
import pytest
from mcp import ClientSession, types
from mcp.server import Server
from mcp.shared.exceptions import McpError
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse

from pypost.core.mcp_server_runner import MCPServerRunnerProtocol, ServerStartSpec
from pypost.core.mcp_streamable_http import build_streamable_http_route
from pypost.core.qt.mcp_server import MCPServerManager
from pypost.models.settings import McpServerConfiguration
from tests.helpers.mcp_live_server import LiveMCPServer, free_port
from tests.helpers.mcp_proxy_wire import live_proxy, wire_session

pytestmark = [pytest.mark.slow, pytest.mark.timeout(60)]
_ENV = "PYPOST_1764_TEST_TOKEN"
_TOKENS = ("canary-os-first", "canary-os-next")
_HIDDEN = ("canary-hidden-first", "canary-hidden-next")
_LOGGER = "pypost.core.mcp_proxy_server_impl"


@dataclass
class Provider:
    """Control only the provider. Keep both network connections real."""

    fault: str = ""
    stalled: bool = False
    received: list[tuple[str, str]] = field(default_factory=list)

    def app(self) -> Any:
        server = Server("local-auth")

        @server.list_tools()
        async def tools() -> list[types.Tool]:
            return [types.Tool(name="reflect", inputSchema={"type": "object"})]

        @server.call_tool()
        async def reflect(name: str, arguments: dict[str, Any]) -> list[types.TextContent]:
            return [types.TextContent(type="text", text=self.received[-1][0])]

        route, lifespan = build_streamable_http_route(server)
        app = Starlette(routes=[route], lifespan=lifespan)

        async def controlled(scope: dict, receive: Any, send: Any) -> None:
            if scope["type"] == "http":
                headers = dict(scope["headers"])
                auth = headers[b"authorization"].decode()
                self.received.append((auth, headers[b"x-private"].decode()))
                fault = self.fault
                if fault.isdigit():
                    await PlainTextResponse(auth, status_code=int(fault))(scope, receive, send)
                    return
                if fault == "timeout":
                    await anyio.sleep(2)
                    await PlainTextResponse("late")(scope, receive, send)
                    return
                if fault == "disconnect":
                    # Start a response but close the socket before its body completes.
                    headers = [(b"content-type", b"application/json")]
                    await send({"type": "http.response.start", "status": 200,
                                "headers": headers})
                    return
            await app(scope, receive, send)

        return controlled


@contextmanager
def _provider(provider: Provider) -> Iterator[str]:
    upstream = LiveMCPServer([])
    upstream.impl.create_app = provider.app
    try:
        upstream.start()
        yield upstream.mcp_url
    finally:
        upstream.stop()


def _spec(url: str) -> ServerStartSpec:
    config = McpServerConfiguration(
        id="authorization-audit", name="Authorization audit", host="127.0.0.1",
        port=free_port(), server_type="proxy", upstream_url=url, timeout=1.0,
        headers={"Authorization": "Bearer {{ env('PYPOST_1764_TEST_TOKEN') }}",
                 "X-Private": "{{ PRIVATE }}"},
    )
    return ServerStartSpec(
        configuration=config, variables={"PRIVATE": _HIDDEN[0]}, hidden_keys={"PRIVATE"}
    )


def _no_secrets(value: object) -> None:
    for secret in (*_TOKENS, *_HIDDEN):
        assert secret not in str(value)


async def _discover(client: ClientSession) -> None:
    assert [tool.name for tool in (await client.list_tools()).tools] == ["reflect"]


async def _failure(client: ClientSession) -> None:
    with pytest.raises(McpError) as error:
        await client.list_tools()
    _no_secrets(error.value.error)


async def _rotate(
    client: ClientSession, runner: MCPServerRunnerProtocol, provider: Provider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for index, token in enumerate(_TOKENS):
        if index:
            monkeypatch.setenv(_ENV, token)
            runner.update_variables({"PRIVATE": _HIDDEN[index]}, {"PRIVATE"}, set())
        before = len(provider.received)
        await _discover(client)
        result = await client.call_tool("reflect", {})
        assert not result.isError
        expected = f"Bearer {token}"
        assert result.content == [types.TextContent(type="text", text=expected)]
        assert set(provider.received[before:]) == {(expected, _HIDDEN[index])}

    before = len(provider.received)
    monkeypatch.delenv(_ENV)
    await _failure(client)
    monkeypatch.setenv(_ENV, _TOKENS[1])
    runner.update_variables({}, {"PRIVATE"}, set())
    await _failure(client)
    assert len(provider.received) == before
    runner.update_variables({"PRIVATE": _HIDDEN[1]}, {"PRIVATE"}, set())
    await _discover(client)


async def _probe(
    spec: ServerStartSpec, runner: MCPServerRunnerProtocol, provider: Provider,
    monkeypatch: pytest.MonkeyPatch, scenario: str,
) -> None:
    async with wire_session(spec.configuration.port, "streamable_http") as client:
        if scenario == "rotate":
            await _rotate(client, runner, provider, monkeypatch)
            return
        if scenario == "tls":
            await _failure(client)
            assert not provider.received
            return
        provider.fault = scenario
        with anyio.move_on_after(6) as deadline:
            await _failure(client)
        if deadline.cancel_called:
            assert scenario == "disconnect"
            provider.stalled = True
        assert provider.received
        provider.fault = ""
        await _discover(client)


class InterruptedResponseTimeout(AssertionError):
    """The client received no error after the provider disconnected."""


@pytest.mark.parametrize("scenario", [
    "rotate", "401", "403", "503", "timeout", "tls",
    pytest.param("disconnect", marks=pytest.mark.xfail(
        strict=True, raises=InterruptedResponseTimeout, reason="Interrupted response stalled"
    )),
])
def test_authorization_and_recovery(
    scenario: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Check client errors, diagnostics and the provider response trust boundary."""
    monkeypatch.setenv(_ENV, _TOKENS[0])
    provider = Provider()
    metrics = Mock()
    manager = MCPServerManager(metrics=metrics)
    with _provider(provider) as url, caplog.at_level(logging.DEBUG, logger=_LOGGER):
        spec = _spec(url.replace("http:", "https:") if scenario == "tls" else url)
        with live_proxy("thread", spec, manager=manager) as runner:
            anyio.run(_probe, spec, runner, provider, monkeypatch, scenario)

    entries = manager.activity_log.get_entries()
    _no_secrets(entries)
    _no_secrets(metrics.mock_calls)
    _no_secrets(caplog.text)
    if scenario != "tls":
        assert any(entry.outcome == "success" for entry in entries)
        metrics.track_mcp_response_sent.assert_any_call("POST", "success")
    if provider.stalled:
        assert "RemoteProtocolError" in caplog.text
        raise InterruptedResponseTimeout("No client error within 6s of truncated response")
    assert any(entry.outcome == "error" for entry in entries)
    metrics.track_mcp_response_sent.assert_any_call("POST", "error")
    expected = {
        "rotate": "category=unresolved_variable",
        "timeout": "category=timeout",
        "tls": "category=network_error",
        "disconnect": "RemoteProtocolError",
    }.get(scenario, f"http_status={scenario}")
    assert expected in caplog.text
