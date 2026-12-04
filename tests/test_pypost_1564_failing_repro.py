"""Red repros for PYPOST-1564 upstream proxy exception classification and logging."""
from __future__ import annotations

import asyncio
import logging
import ssl
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from mcp.shared.exceptions import McpError
from mcp.types import INTERNAL_ERROR, METHOD_NOT_FOUND, ErrorData

from pypost.core.mcp_activity_log import McpActivityLog
from pypost.core.mcp_proxy_headers import McpUnresolvedVariableError
from pypost.core.mcp_proxy_server_impl import MCPProxyServerImpl
from pypost.core.metrics_protocol import NullMetrics

pytestmark = pytest.mark.timeout(60)

PROXY_LOGGER = "pypost.core.mcp_proxy_server_impl"


def _proxy(
    *,
    upstream_url: str = "https://upstream.invalid/mcp",
    headers: dict[str, str] | None = None,
    env_vars: dict[str, str] | None = None,
    hidden_keys: set[str] | None = None,
    activity_log: McpActivityLog | None = None,
    metrics: MagicMock | None = None,
) -> MCPProxyServerImpl:
    return MCPProxyServerImpl(
        name="repro-proxy",
        upstream_url=upstream_url,
        headers=headers,
        variable_supplier=(lambda: dict(env_vars or {})),
        hidden_keys_supplier=(lambda: set(hidden_keys or set())),
        activity_log=activity_log,
        metrics=metrics,
    )


def _http_status_error(
    status_code: int, *, url: str = "https://upstream.invalid/mcp"
) -> httpx.HTTPStatusError:
    request = httpx.Request("POST", url)
    response = httpx.Response(status_code, request=request, text=f"HTTP {status_code}")
    return httpx.HTTPStatusError(
        f"Server error '{status_code}' for url '{url}'",
        request=request,
        response=response,
    )


def _mcp_error(code: int, message: str = "upstream mcp error") -> McpError:
    return McpError(ErrorData(code=code, message=message))


def _wrap_in_group(exc: BaseException) -> ExceptionGroup:
    return ExceptionGroup("unhandled errors in a TaskGroup", [exc])


@pytest.mark.parametrize("status_code", [401, 403])
@pytest.mark.parametrize("wrapped", [False, True], ids=["direct", "group"])
def test_upstream_auth_errors_logged_with_category_and_status(
    caplog: pytest.LogCaptureFixture,
    status_code: int,
    wrapped: bool,
) -> None:
    proxy = _proxy()
    exc: BaseException = _http_status_error(status_code)
    if wrapped:
        exc = _wrap_in_group(exc)

    with (
        patch.object(proxy, "_connect_upstream", side_effect=exc),
        caplog.at_level(logging.ERROR, logger=PROXY_LOGGER),
        pytest.raises(BaseException),
    ):
        asyncio.run(proxy.list_tools())

    assert "category=upstream_auth" in caplog.text
    assert f"http_status={status_code}" in caplog.text


@pytest.mark.parametrize("status_code", [500, 502, 503])
@pytest.mark.parametrize("wrapped", [False, True], ids=["direct", "group"])
def test_upstream_server_errors_logged_with_category_and_status(
    caplog: pytest.LogCaptureFixture,
    status_code: int,
    wrapped: bool,
) -> None:
    proxy = _proxy()
    exc: BaseException = _http_status_error(status_code)
    if wrapped:
        exc = _wrap_in_group(exc)

    with (
        patch.object(proxy, "_connect_upstream", side_effect=exc),
        caplog.at_level(logging.ERROR, logger=PROXY_LOGGER),
        pytest.raises(BaseException),
    ):
        asyncio.run(proxy.list_prompts())

    assert "category=upstream_server_error" in caplog.text
    assert f"http_status={status_code}" in caplog.text


@pytest.mark.parametrize(
    ("exc_factory", "expected_category"),
    [
        (lambda: httpx.ReadTimeout("timed out"), "timeout"),
        (lambda: TimeoutError("timed out"), "timeout"),
        (lambda: httpx.ConnectError("connection refused"), "network_error"),
        (lambda: ssl.SSLError("CERTIFICATE_VERIFY_FAILED"), "tls_error"),
    ],
    ids=["read_timeout", "timeout_error", "connect_error", "tls_error"],
)
@pytest.mark.parametrize("wrapped", [False, True], ids=["direct", "group"])
def test_transport_and_tls_errors_logged_with_category(
    caplog: pytest.LogCaptureFixture,
    exc_factory,
    expected_category: str,
    wrapped: bool,
) -> None:
    proxy = _proxy()
    exc: BaseException = exc_factory()
    if wrapped:
        exc = _wrap_in_group(exc)

    with (
        patch.object(proxy, "_connect_upstream", side_effect=exc),
        caplog.at_level(logging.ERROR, logger=PROXY_LOGGER),
        pytest.raises(BaseException),
    ):
        asyncio.run(proxy.list_resources())

    assert f"category={expected_category}" in caplog.text


def test_mcp_method_not_found_distinguished_from_generic_mcp_and_unresolved_var(
    caplog: pytest.LogCaptureFixture,
) -> None:
    proxy_unsupported = _proxy()
    session_unsupported = AsyncMock()
    session_unsupported.list_prompts.side_effect = _mcp_error(
        METHOD_NOT_FOUND, "prompts/list not supported"
    )

    with (
        patch.object(proxy_unsupported, "_connect_upstream") as connect_unsupported,
        caplog.at_level(logging.ERROR, logger=PROXY_LOGGER),
        pytest.raises(McpError),
    ):
        connect_unsupported.return_value.__aenter__.return_value = session_unsupported
        asyncio.run(proxy_unsupported.list_prompts())

    assert "category=unsupported_capability" in caplog.text
    assert f"mcp_code={METHOD_NOT_FOUND}" in caplog.text

    caplog.clear()
    proxy_protocol = _proxy()
    session_protocol = AsyncMock()
    session_protocol.call_tool.side_effect = _mcp_error(INTERNAL_ERROR, "internal error")

    with (
        patch.object(proxy_protocol, "_connect_upstream") as connect_protocol,
        caplog.at_level(logging.ERROR, logger=PROXY_LOGGER),
        pytest.raises(McpError),
    ):
        connect_protocol.return_value.__aenter__.return_value = session_protocol
        asyncio.run(proxy_protocol.call_tool("demo"))

    assert "category=mcp_protocol" in caplog.text
    assert f"mcp_code={INTERNAL_ERROR}" in caplog.text

    caplog.clear()
    proxy_var = _proxy(headers={"Authorization": "Bearer {{ MISSING_TOKEN }}"})

    with (
        caplog.at_level(logging.ERROR, logger=PROXY_LOGGER),
        pytest.raises(McpUnresolvedVariableError),
    ):
        asyncio.run(proxy_var.list_tools())

    assert "category=unresolved_variable" in caplog.text


def test_lifecycle_stage_distinguishes_initialize_from_call(
    caplog: pytest.LogCaptureFixture,
) -> None:
    proxy = _proxy()

    with (
        patch.object(proxy, "_connect_upstream", side_effect=_http_status_error(502)),
        caplog.at_level(logging.ERROR, logger=PROXY_LOGGER),
        pytest.raises(httpx.HTTPStatusError),
    ):
        asyncio.run(proxy.list_tools())

    assert "stage=initialize" in caplog.text

    caplog.clear()
    session = AsyncMock()
    session.call_tool.side_effect = _http_status_error(503)

    with (
        patch.object(proxy, "_connect_upstream") as connect,
        caplog.at_level(logging.ERROR, logger=PROXY_LOGGER),
        pytest.raises(httpx.HTTPStatusError),
    ):
        connect.return_value.__aenter__.return_value = session
        asyncio.run(proxy.call_tool("my-tool"))

    assert "stage=call" in caplog.text


def test_deeply_nested_exception_chains_and_groups_are_bounded(
    caplog: pytest.LogCaptureFixture,
) -> None:
    proxy = _proxy()

    # Build a 10-deep __cause__ chain with a TimeoutError beyond MAX_CAUSE_DEPTH (5).
    deep_exc: BaseException = TimeoutError("beyond depth limit")
    for idx in range(10):
        outer = RuntimeError(f"wrapper-{idx}")
        outer.__cause__ = deep_exc
        deep_exc = outer

    with (
        patch.object(proxy, "_connect_upstream", side_effect=deep_exc),
        caplog.at_level(logging.ERROR, logger=PROXY_LOGGER),
        pytest.raises(RuntimeError),
    ):
        asyncio.run(proxy.list_tools())

    assert "causes=" in caplog.text
    assert "TimeoutError" not in caplog.text

    caplog.clear()
    # Build a wide ExceptionGroup with 12 distinct errors, exceeding MAX_CAUSE_COUNT (8).
    wide_group = ExceptionGroup(
        "many failures",
        [ValueError(f"err-{idx}") for idx in range(12)],
    )

    with (
        patch.object(proxy, "_connect_upstream", side_effect=wide_group),
        caplog.at_level(logging.ERROR, logger=PROXY_LOGGER),
        pytest.raises(ExceptionGroup),
    ):
        asyncio.run(proxy.list_tools())

    assert "causes=" in caplog.text
    assert caplog.text.count("ValueError") <= 8


def test_canary_secrets_never_leak_in_logs_or_activity(
    caplog: pytest.LogCaptureFixture,
) -> None:
    canary_header_secret = "canary-header-secret-9911"
    canary_env_secret = "canary-env-secret-8822"
    canary_url_secret = "canary-url-secret-7733"
    canary_upstream_secret = "canary-upstream-secret-6644"

    activity_log = McpActivityLog()
    proxy = _proxy(
        upstream_url=f"https://upstream.invalid/mcp?token={canary_url_secret}",
        headers={
            "Authorization": "Bearer {{ API_KEY }}",
            "X-Custom-Secret": canary_header_secret,
        },
        env_vars={"API_KEY": canary_env_secret},
        hidden_keys={"API_KEY"},
        activity_log=activity_log,
    )

    request = httpx.Request(
        "POST",
        f"https://upstream.invalid/mcp?token={canary_url_secret}",
        headers={"Authorization": f"Bearer {canary_env_secret}"},
    )
    response = httpx.Response(
        401,
        request=request,
        text=f"Unauthorized: {canary_upstream_secret}",
    )
    exc = httpx.HTTPStatusError(
        f"401 Unauthorized for https://upstream.invalid/mcp?token={canary_url_secret} "
        f"body={canary_upstream_secret} header={canary_header_secret} env={canary_env_secret}",
        request=request,
        response=response,
    )

    with (
        patch.object(proxy, "_connect_upstream", side_effect=exc),
        caplog.at_level(logging.ERROR, logger=PROXY_LOGGER),
        pytest.raises(httpx.HTTPStatusError),
    ):
        asyncio.run(proxy.call_tool("secret-tool", {"arg": canary_upstream_secret}))

    assert "category=upstream_auth" in caplog.text
    assert "http_status=401" in caplog.text

    activity_text = str(activity_log.get_entries())
    for secret in (
        canary_header_secret,
        canary_env_secret,
        canary_url_secret,
        canary_upstream_secret,
    ):
        assert secret not in caplog.text
        assert secret not in activity_text


def test_cancelled_error_propagates_without_error_logging_metrics_or_activity(
    caplog: pytest.LogCaptureFixture,
) -> None:
    activity_log = McpActivityLog()
    metrics = MagicMock(spec=NullMetrics)
    proxy = _proxy(activity_log=activity_log, metrics=metrics)

    with (
        patch.object(proxy, "_connect_upstream", side_effect=asyncio.CancelledError()),
        caplog.at_level(logging.ERROR, logger=PROXY_LOGGER),
        pytest.raises(asyncio.CancelledError),
    ):
        asyncio.run(proxy.list_tools())

    assert caplog.records == []
    assert activity_log.get_entries() == []
    metrics.track_mcp_response_sent.assert_not_called()
    metrics.track_mcp_tool_call_duration.assert_not_called()
