"""PYPOST-1763 direct controls and proxy protocol characterization."""

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from threading import Event
from typing import Any

import anyio
import pytest
from mcp import ClientSession, types
from mcp.client.streamable_http import streamable_http_client
from mcp.server import Server
from mcp.server.lowlevel.helper_types import ReadResourceContents
from mcp.shared.exceptions import McpError
from pydantic import AnyUrl
from starlette.applications import Starlette

from pypost.core.mcp_server_runner import ServerStartSpec
from pypost.core.mcp_streamable_http import build_streamable_http_route
from pypost.models.settings import McpServerConfiguration
from tests.helpers.mcp_live_server import LiveMCPServer, free_port
from tests.helpers.mcp_proxy_wire import live_proxy

pytestmark = [pytest.mark.slow, pytest.mark.timeout(60)]
_SCHEMA = {"type": "object", "properties": {"value": {"type": "string"}}, "required": ["value"]}
_URI = AnyUrl("audit://records/1")


@dataclass
class Observations:
    """Provider observations shared across the loopback thread boundary."""

    opened: int = 0
    closed: int = 0
    started: Event = field(default_factory=Event)
    interrupted: Event = field(default_factory=Event)
    finished: Event = field(default_factory=Event)

    @asynccontextmanager
    async def lifespan(self, _: Server) -> AsyncIterator[dict[str, int]]:
        self.opened += 1
        try:
            yield {"count": 0}
        finally:
            self.closed += 1


def _provider(events: Observations) -> Starlette:
    server = Server("protocol-provider", lifespan=events.lifespan)

    @server.list_tools()
    async def tools(request: types.ListToolsRequest) -> types.ListToolsResult:
        second = request and request.params and request.params.cursor == "more"
        tool = types.Tool(name="next" if second else "echo", inputSchema=_SCHEMA)
        return types.ListToolsResult(tools=[tool], nextCursor=None if second else "more")

    @server.call_tool()
    async def echo(name: str, arguments: dict[str, Any]) -> types.CallToolResult:
        context = server.request_context
        value = arguments["value"]
        if value == "wait":
            events.started.set()
            try:
                await anyio.sleep(2)
                events.finished.set()
            except anyio.get_cancelled_exc_class():
                events.interrupted.set()
                raise
        if value == "notify":
            await context.session.send_log_message(
                "info", "audit", related_request_id=context.request_id
            )
        state = context.lifespan_context
        state["count"] += 1
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=value)],
            structuredContent={"value": value, "count": state["count"]},
            isError=value == "reject",
        )

    @server.list_prompts()
    async def prompts() -> list[types.Prompt]:
        return [types.Prompt(name="welcome", arguments=[types.PromptArgument(name="user")])]

    @server.get_prompt()
    async def welcome(name: str, arguments: dict[str, str] | None) -> types.GetPromptResult:
        text = types.TextContent(type="text", text=f"Hi {(arguments or {})['user']}")
        return types.GetPromptResult(messages=[types.PromptMessage(role="user", content=text)])

    @server.list_resources()
    async def resources() -> list[types.Resource]:
        return [types.Resource(uri=_URI, name="record")]

    @server.list_resource_templates()
    async def templates() -> list[types.ResourceTemplate]:
        return [types.ResourceTemplate(name="records", uriTemplate="audit://records/{id}")]

    @server.read_resource()
    async def read(uri: AnyUrl) -> list[ReadResourceContents]:
        return [ReadResourceContents(content="sample", mime_type="text/plain")]

    route, lifespan = build_streamable_http_route(server)
    return Starlette(routes=[route], lifespan=lifespan)


@contextmanager
def _endpoint(proxied: bool, events: Observations) -> Iterator[str]:
    upstream = LiveMCPServer([])
    upstream.impl.create_app = lambda: _provider(events)
    try:
        upstream.start()
        if not proxied:
            yield upstream.mcp_url
            return
        config = McpServerConfiguration(
            id="audit", name="Protocol", server_type="proxy", port=free_port(),
            host="127.0.0.1", upstream_url=upstream.mcp_url, upstream_transport="streamable_http",
        )
        with live_proxy("thread", ServerStartSpec(configuration=config)):
            yield f"http://127.0.0.1:{config.port}/mcp"
    finally:
        upstream.stop()


async def _operations(client: ClientSession, proxied: bool, logs: list[str]) -> None:
    first = await client.list_tools()
    assert [(t.name, t.inputSchema) for t in first.tools] == [("echo", _SCHEMA)]
    assert first.nextCursor == (None if proxied else "more")
    page = await client.list_tools(params=types.PaginatedRequestParams(cursor="more"))
    assert [t.name for t in page.tools] == (["echo"] if proxied else ["next"])
    for index, value in enumerate(("notify", "second", "reject"), start=1):
        result = await client.call_tool("echo", {"value": value})
        assert result.isError == (value == "reject")
        assert result.content == [types.TextContent(type="text", text=value)]
        assert result.structuredContent == {"value": value, "count": 1 if proxied else index}
    assert logs == ([] if proxied else ["audit"])
    assert [p.name for p in (await client.list_prompts()).prompts] == ["welcome"]
    prompt = await client.get_prompt("welcome", {"user": "Kai"})
    assert prompt.messages[0].content.text == "Hi Kai"
    assert [r.uri for r in (await client.list_resources()).resources] == [_URI]
    if proxied:
        with pytest.raises(McpError) as failure:
            await client.list_resource_templates()
        assert failure.value.error.code == -32601
    else:
        templates = await client.list_resource_templates()
        assert templates.resourceTemplates[0].uriTemplate == "audit://records/{id}"
    with pytest.raises(McpError) as failure:
        await client.subscribe_resource(_URI)
    assert failure.value.error.code == -32601


async def _read(client: ClientSession) -> None:
    result = await client.read_resource(_URI)
    expected = types.TextResourceContents(uri=_URI, text="sample", mimeType="text/plain")
    assert result.contents == [expected]


async def _cancel(client: ClientSession, events: Observations, proxied: bool) -> None:
    # Single sender. Capture the SDK's next ID immediately before the call.
    request_id = client._request_id

    async def cancel_when_started() -> None:
        assert await anyio.to_thread.run_sync(events.started.wait, 4)
        params = types.CancelledNotificationParams(requestId=request_id)
        notification = types.CancelledNotification(params=params)
        await client.send_notification(types.ClientNotification(notification))

    async with anyio.create_task_group() as group:
        group.start_soon(cancel_when_started)
        with pytest.raises(McpError, match="Request cancelled"):
            await client.call_tool("echo", {"value": "wait"})
    observed = events.finished if proxied else events.interrupted
    assert await anyio.to_thread.run_sync(observed.wait, 4)


class ResourceConversionError(AssertionError):
    """The proxy returns an incompatible resource shape to the SDK."""


class CancelCleanupError(AssertionError):
    """The cancelled request leaves one provider session open."""


async def _probe(url: str, proxied: bool, events: Observations, scenario: str) -> None:
    logs: list[str] = []
    read_error = None

    async def record(params: types.LoggingMessageNotificationParams) -> None:
        logs.append(params.data)

    with anyio.fail_after(30):
        async with streamable_http_client(url) as (read, write, _):
            async with ClientSession(read, write, logging_callback=record) as client:
                caps = (await client.initialize()).capabilities
                assert caps.tools and caps.resources and caps.prompts
                assert not caps.resources.subscribe
                if scenario == "operations":
                    await _operations(client, proxied, logs)
                elif scenario == "read":
                    try:
                        await _read(client)
                    except McpError as exc:
                        if not proxied or str(exc) != "'tuple' object has no attribute 'content'":
                            raise
                        read_error = exc
                else:
                    await _cancel(client, events, proxied)
        with anyio.move_on_after(3):
            while events.closed != events.opened:
                await anyio.sleep(0.01)
        if proxied and scenario == "cancel" and (events.opened, events.closed) == (2, 1):
            raise CancelCleanupError("Only one of two provider sessions closed within 3s")
        assert events.closed == events.opened
        expected = {"operations": 8, "read": 1, "cancel": 2}
        assert events.opened == (expected[scenario] if proxied else 1)
        if read_error is not None:
            raise ResourceConversionError(str(read_error)) from read_error


@pytest.mark.parametrize("scenario,proxied", [
    pytest.param("operations", False, id="operations-direct"),
    pytest.param("operations", True, id="operations-proxy"),
    pytest.param("read", False, id="read-direct"),
    pytest.param(
        "read", True, id="read-proxy",
        marks=pytest.mark.xfail(
            strict=True, raises=ResourceConversionError, reason="Resource conversion error"
        ),
    ),
    pytest.param("cancel", False, id="cancel-direct"),
    pytest.param(
        "cancel", True, id="cancel-proxy",
        marks=pytest.mark.xfail(
            strict=True, raises=CancelCleanupError, reason="Incomplete cancellation cleanup"
        ),
    ),
])
def test_proxy_protocol(proxied: bool, scenario: str) -> None:
    """Compare direct and proxied requests against the same local provider."""
    events = Observations()
    with _endpoint(proxied, events) as url:
        anyio.run(_probe, url, proxied, events, scenario)
