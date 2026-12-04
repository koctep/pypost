"""Unit and regression tests for PYPOST-1564 proxy failure classification."""
from __future__ import annotations

import asyncio
import concurrent.futures
import logging
import multiprocessing
import ssl
from unittest.mock import MagicMock, patch

import httpx
import pytest
from mcp.shared.exceptions import McpError
from mcp.types import INVALID_PARAMS, METHOD_NOT_FOUND, ErrorData

from pypost.core.mcp_proxy_error_classifier import (
    MAX_CAUSE_COUNT,
    MAX_CAUSE_DEPTH,
    ProxyErrorCategory,
    classify_proxy_exception,
    format_proxy_causes,
    is_cancellation_exception,
)
from pypost.core.mcp_proxy_server_impl import MCPProxyServerImpl
from pypost.core.metrics_protocol import NullMetrics

pytestmark = pytest.mark.timeout(60)

PROXY_LOGGER = "pypost.core.mcp_proxy_server_impl"


def _http_error(
    status_code: int,
    url: str = "https://upstream.invalid/mcp?token=secret",
) -> httpx.HTTPStatusError:
    request = httpx.Request("POST", url)
    response = httpx.Response(status_code, request=request, text="secret upstream body")
    return httpx.HTTPStatusError(f"status {status_code}", request=request, response=response)


def test_classifier_covers_other_4xx_and_oserror_and_prioritizes_specific_causes() -> None:
    http_404 = classify_proxy_exception(
        _http_error(404), operation="list_tools", stage="call"
    )
    assert http_404.category is ProxyErrorCategory.UPSTREAM_HTTP_ERROR
    assert http_404.http_status == 404
    assert http_404.causes == ()

    os_err = classify_proxy_exception(
        OSError("secret socket path /tmp/secret"), operation="list_tools", stage="initialize"
    )
    assert os_err.category is ProxyErrorCategory.NETWORK_ERROR

    mixed_group = ExceptionGroup(
        "mixed",
        [
            RuntimeError("generic wrapper"),
            McpError(ErrorData(code=INVALID_PARAMS, message="bad params")),
            _http_error(403),
        ],
    )
    mixed = classify_proxy_exception(mixed_group, operation="call_tool", stage="call")
    assert mixed.category is ProxyErrorCategory.UPSTREAM_AUTH
    assert mixed.http_status == 403
    assert mixed.mcp_code is None
    assert len(mixed.causes) == 3
    formatted = format_proxy_causes(mixed.causes)
    assert "HTTPStatusError:upstream_auth:http=403" in formatted
    assert "McpError:mcp_protocol:mcp=-32602" in formatted
    assert "secret" not in formatted


def test_classifier_handles_cycles_and_bounds() -> None:
    err_a = RuntimeError("a")
    err_b = ValueError("b")
    err_a.__cause__ = err_b
    err_b.__cause__ = err_a

    classified = classify_proxy_exception(err_a, operation="list_tools", stage="initialize")
    assert classified.category is ProxyErrorCategory.UNKNOWN
    assert len(classified.causes) == 1
    assert classified.causes[0].exception_type == "ValueError"

    deep: BaseException = ssl.SSLError("deep tls")
    for idx in range(MAX_CAUSE_DEPTH + 2):
        wrapper = RuntimeError(f"w{idx}")
        wrapper.__cause__ = deep
        deep = wrapper
    bounded_depth = classify_proxy_exception(deep, operation="list_tools", stage="initialize")
    assert bounded_depth.truncated is True
    assert bounded_depth.category is ProxyErrorCategory.UNKNOWN

    wide = ExceptionGroup("wide", [ValueError(f"v{i}") for i in range(MAX_CAUSE_COUNT + 4)])
    bounded_width = classify_proxy_exception(wide, operation="list_tools", stage="call")
    assert bounded_width.truncated is True
    assert len(bounded_width.causes) == MAX_CAUSE_COUNT


def test_is_cancellation_exception_distinguishes_pure_and_mixed_groups() -> None:
    pure_group = BaseExceptionGroup("cancel", [asyncio.CancelledError()])
    assert is_cancellation_exception(asyncio.CancelledError()) is True
    assert is_cancellation_exception(pure_group) is True

    mixed_group = BaseExceptionGroup(
        "mixed", [asyncio.CancelledError(), ValueError("real error")]
    )
    assert is_cancellation_exception(mixed_group) is False

    classified = classify_proxy_exception(mixed_group, operation="list_tools", stage="call")
    assert len(classified.causes) == 1
    assert classified.causes[0].exception_type == "ValueError"


def test_metrics_preserved_on_classified_failures_and_cancelled_group(
    caplog: pytest.LogCaptureFixture,
) -> None:
    metrics = MagicMock(spec=NullMetrics)
    proxy = MCPProxyServerImpl(
        name="metrics-proxy",
        upstream_url="https://upstream.invalid/mcp",
        metrics=metrics,
    )

    with (
        patch.object(proxy, "_connect_upstream", side_effect=_http_error(503)),
        caplog.at_level(logging.ERROR, logger=PROXY_LOGGER),
        pytest.raises(httpx.HTTPStatusError),
    ):
        asyncio.run(proxy.call_tool("demo", {"a": 1}))

    metrics.track_mcp_request_received.assert_called_once_with("POST")
    metrics.track_mcp_response_sent.assert_called_once_with("POST", "error")
    metrics.track_mcp_tool_call_duration.assert_called_once()
    assert "category=upstream_server_error" in caplog.text

    metrics.reset_mock()
    caplog.clear()
    cancel_group = BaseExceptionGroup("cancel", [asyncio.CancelledError()])
    with (
        patch.object(proxy, "_connect_upstream", side_effect=cancel_group),
        caplog.at_level(logging.ERROR, logger=PROXY_LOGGER),
        pytest.raises(BaseExceptionGroup),
    ):
        asyncio.run(proxy.call_tool("demo", {"a": 1}))

    metrics.track_mcp_request_received.assert_called_once_with("POST")
    metrics.track_mcp_response_sent.assert_not_called()
    metrics.track_mcp_tool_call_duration.assert_not_called()
    assert caplog.records == []


def test_concurrent_thread_execution_classifies_independently(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def run_failure(kind: str) -> str:
        proxy = MCPProxyServerImpl(
            name=f"thread-{kind}", upstream_url="https://upstream.invalid/mcp"
        )
        exc: BaseException
        if kind == "auth":
            exc = _http_error(401)
        elif kind == "tls":
            exc = ssl.SSLError("bad cert")
        else:
            exc = McpError(ErrorData(code=METHOD_NOT_FOUND, message="unsupported"))
        with patch.object(proxy, "_connect_upstream", side_effect=exc):
            try:
                asyncio.run(proxy.list_tools())
            except BaseException as raised:
                return type(raised).__name__
        return "unexpected-success"

    with (
        caplog.at_level(logging.ERROR, logger=PROXY_LOGGER),
        concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool,
    ):
        results = list(pool.map(run_failure, ["auth", "tls", "cap"]))

    assert results == ["HTTPStatusError", "SSLError", "McpError"]
    assert "category=upstream_auth" in caplog.text
    assert "category=tls_error" in caplog.text
    assert "category=unsupported_capability" in caplog.text


def _process_classify_worker(queue: multiprocessing.Queue) -> None:
    err = _http_error(401, url="https://upstream.invalid/mcp?token=proc-secret")
    classification = classify_proxy_exception(
        ExceptionGroup("bg", [err]),
        operation="list_tools",
        stage="initialize",
    )
    queue.put(
        (
            classification.category.value,
            classification.http_status,
            classification.stage,
            format_proxy_causes(classification.causes),
        )
    )


def test_process_execution_classifies_without_secret_leakage() -> None:
    ctx = multiprocessing.get_context("spawn")
    queue: multiprocessing.Queue = ctx.Queue()
    proc = ctx.Process(target=_process_classify_worker, args=(queue,))
    proc.start()
    proc.join(timeout=15)
    if proc.is_alive():
        proc.kill()
        proc.join(timeout=5)
        pytest.fail("Worker process timed out")
    assert proc.exitcode == 0
    category, http_status, stage, causes = queue.get(timeout=5)
    assert category == "upstream_auth"
    assert http_status == 401
    assert stage == "initialize"
    assert "HTTPStatusError:upstream_auth:http=401" in causes
    assert "proc-secret" not in causes


@pytest.mark.parametrize(
    ("statuses", "expected_status", "expected_category"),
    [
        ([403, 401], 401, ProxyErrorCategory.UPSTREAM_AUTH),
        ([401, 403], 401, ProxyErrorCategory.UPSTREAM_AUTH),
        ([503, 502], 502, ProxyErrorCategory.UPSTREAM_SERVER_ERROR),
        ([502, 503], 502, ProxyErrorCategory.UPSTREAM_SERVER_ERROR),
        ([429, 404], 404, ProxyErrorCategory.UPSTREAM_HTTP_ERROR),
        ([404, 429], 404, ProxyErrorCategory.UPSTREAM_HTTP_ERROR),
    ],
)
def test_same_category_http_status_tie_breaking_is_deterministic(
    statuses: list[int],
    expected_status: int,
    expected_category: ProxyErrorCategory,
) -> None:
    req = httpx.Request("POST", "https://upstream.invalid/mcp")
    excs = [
        httpx.HTTPStatusError(
            f"status {code}",
            request=req,
            response=httpx.Response(code, request=req),
        )
        for code in statuses
    ]
    group = BaseExceptionGroup("upstream", excs)
    classification = classify_proxy_exception(group, operation="list_tools", stage="call")
    assert classification.category == expected_category
    assert classification.http_status == expected_status


def test_unresolved_variable_beats_upstream_auth_regardless_of_order() -> None:
    from pypost.core.mcp_proxy_headers import McpUnresolvedVariableError

    req = httpx.Request("POST", "https://upstream.invalid/mcp")
    auth_err = httpx.HTTPStatusError(
        "401",
        request=req,
        response=httpx.Response(401, request=req),
    )
    var_err = McpUnresolvedVariableError(["API_KEY"])

    for pair in ([auth_err, var_err], [var_err, auth_err]):
        classification = classify_proxy_exception(
            BaseExceptionGroup("mixed", pair),
            operation="list_tools",
            stage="initialize",
        )
        assert classification.category == ProxyErrorCategory.UNRESOLVED_VARIABLE
        assert classification.http_status is None
