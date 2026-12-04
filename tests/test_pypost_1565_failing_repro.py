"""Failing repro tests for PYPOST-1565: upstream HTTP status in proxy activity."""
from __future__ import annotations

import asyncio
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import logging
import threading
from typing import Iterator
from unittest.mock import MagicMock, patch

import anyio
import httpx
from mcp.shared.exceptions import McpError
from mcp.types import INVALID_PARAMS, ErrorData
import pytest

from pypost.core.mcp_activity_log import McpActivityLog
from pypost.core.mcp_proxy_server_impl import MCPProxyServerImpl
from pypost.core.mcp_server_registry import MCPServerRegistry
from pypost.core.mcp_proxy_headers import McpUnresolvedVariableError
from pypost.models.settings import AppSettings, McpServerConfiguration
from pypost.ui.dialogs.mcp_activity_dialog import McpActivityDialog
from pypost.ui.mcp_server_controller import McpServerSettingsController
from tests.helpers.port_allocation import EphemeralPortReserve
from tests.test_mcp_server_integration import _mcp_list_tools

pytestmark = pytest.mark.timeout(60)

PROXY_LOGGER = "pypost.core.mcp_proxy_server_impl"


def _http_error(status_code: int) -> httpx.HTTPStatusError:
    request = httpx.Request("POST", "https://upstream.invalid/mcp?token=secret")
    response = httpx.Response(status_code, request=request, text="secret upstream body")
    return httpx.HTTPStatusError(f"status {status_code}", request=request, response=response)


def _proxy(
    activity_log: McpActivityLog,
    headers: dict[str, str] | None = None,
) -> MCPProxyServerImpl:
    return MCPProxyServerImpl(
        name="status-repro",
        upstream_url="https://upstream.invalid/mcp",
        headers=headers,
        activity_log=activity_log,
    )


class _Always401Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        self.send_response(401)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:
        self.send_response(401)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


@contextmanager
def _http_401_upstream() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Always401Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}/mcp"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.mark.parametrize("status_code", [401, 403, 429, 502])
@pytest.mark.parametrize("operation", ["list_tools", "call_tool"])
def test_direct_upstream_http_error_records_status_and_renders_in_dialog(
    status_code: int,
    operation: str,
    caplog: pytest.LogCaptureFixture,
    qapp,
) -> None:
    activity_log = McpActivityLog()
    proxy = _proxy(activity_log)
    err = _http_error(status_code)

    with caplog.at_level(logging.ERROR, logger=PROXY_LOGGER):
        with patch.object(proxy, "_connect_upstream", side_effect=err):
            with pytest.raises(httpx.HTTPStatusError):
                if operation == "list_tools":
                    asyncio.run(proxy.list_tools())
                else:
                    asyncio.run(proxy.call_tool("ping", {"x": 1}))

    assert any(f"http_status={status_code}" in r.message for r in caplog.records)
    entries = activity_log.get_entries()
    assert len(entries) == 1
    assert entries[0].http_status == status_code
    assert entries[0].outcome == "error"

    dlg = McpActivityDialog(entries)
    try:
        details_text = dlg._table.item(0, 3).text()
        assert f"status={status_code}" in details_text
    finally:
        dlg.close()


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        ([403, 401], 401),
        ([401, 403], 401),
        ([503, 502], 502),
        ([502, 503], 502),
    ],
)
def test_grouped_http_errors_select_deterministic_status_on_activity(
    statuses: list[int],
    expected: int,
    caplog: pytest.LogCaptureFixture,
) -> None:
    activity_log = McpActivityLog()
    proxy = _proxy(activity_log)
    group = BaseExceptionGroup("upstream", [_http_error(code) for code in statuses])

    with caplog.at_level(logging.ERROR, logger=PROXY_LOGGER):
        with patch.object(proxy, "_connect_upstream", side_effect=group):
            with pytest.raises(BaseExceptionGroup):
                asyncio.run(proxy.list_tools())

    assert any(f"http_status={expected}" in r.message for r in caplog.records)
    entries = activity_log.get_entries()
    assert len(entries) == 1
    assert entries[0].http_status == expected


def test_non_http_and_jsonrpc_errors_preserve_none_http_status(
    caplog: pytest.LogCaptureFixture,
) -> None:
    activity_log = McpActivityLog()

    proxy_conn = _proxy(activity_log)
    with caplog.at_level(logging.ERROR, logger=PROXY_LOGGER):
        with patch.object(
            proxy_conn,
            "_connect_upstream",
            side_effect=httpx.ConnectError("connection refused"),
        ):
            with pytest.raises(httpx.ConnectError):
                asyncio.run(proxy_conn.list_tools())

    proxy_var = _proxy(activity_log, headers={"Authorization": "Bearer {{ MISSING_VAR }}"})
    with caplog.at_level(logging.ERROR, logger=PROXY_LOGGER):
        with pytest.raises(McpUnresolvedVariableError):
            asyncio.run(proxy_var.list_tools())

    proxy_rpc = _proxy(activity_log)
    rpc_err = McpError(ErrorData(code=INVALID_PARAMS, message="bad params"))
    with caplog.at_level(logging.ERROR, logger=PROXY_LOGGER):
        with patch.object(proxy_rpc, "_connect_upstream", side_effect=rpc_err):
            with pytest.raises(McpError):
                asyncio.run(proxy_rpc.call_tool("ping"))

    assert len(caplog.records) == 3
    entries = activity_log.get_entries()
    assert len(entries) == 3
    assert all(entry.http_status is None for entry in entries)


def test_process_mode_controller_activity_includes_upstream_http_status() -> None:
    reserve = EphemeralPortReserve(1)
    port = reserve.allocate()[0]
    registry = MCPServerRegistry(execution_mode="process")
    controller = McpServerSettingsController(
        settings_provider=lambda: AppSettings(),
        config_manager=MagicMock(),
        collection_lookup=lambda _id: None,
        environment_lookup=lambda _id: None,
        metrics=MagicMock(),
        template_service=MagicMock(),
        mcp_manager=MagicMock(),
        registry=registry,
    )
    try:
        with _http_401_upstream() as upstream_url:
            config = McpServerConfiguration(
                id="process-proxy-401",
                name="Process Proxy 401",
                port=port,
                server_type="proxy",
                upstream_url=upstream_url,
                upstream_transport="streamable_http",
                timeout=5.0,
            )
            registry.upsert(config)
            reserve.release()
            registry.start(config.id)
            with pytest.raises(Exception):
                anyio.run(_mcp_list_tools, f"http://127.0.0.1:{port}/mcp")

            entries = controller.mcp_server_activity(config.id)
            assert entries, "Expected process-mode proxy activity entries, got []"
            assert any(
                entry.operation == "list_tools" and entry.http_status == 401
                for entry in entries
            )
    finally:
        registry.stop_all()
        assert reserve.verify_all_rebound(timeout=5)
