"""Failing repro tests for PYPOST-1562: env() in reverse-proxy headers."""
from __future__ import annotations

import asyncio
import base64
import logging
from unittest.mock import MagicMock, patch

import pytest

from pypost.core.mcp_activity_log import McpActivityLog
from pypost.core.mcp_proxy_headers import (
    McpUnresolvedVariableError,
    resolve_proxy_headers,
    sanitize_proxy_headers,
)
from pypost.core.mcp_proxy_server_impl import MCPProxyServerImpl
from pypost.core.template_service import TemplateService

pytestmark = pytest.mark.timeout(30)


def _make_proxy(
    *,
    headers: dict[str, str],
    env_vars: dict[str, str] | None = None,
    activity_log: McpActivityLog | None = None,
    template_service: TemplateService | None = None,
) -> MCPProxyServerImpl:
    vars_copy = dict(env_vars or {})
    return MCPProxyServerImpl(
        name="pypost-1562-repro",
        upstream_url="http://upstream.invalid/mcp",
        headers=headers,
        variable_supplier=lambda: dict(vars_copy),
        activity_log=activity_log,
        template_service=template_service,
    )


@pytest.mark.parametrize("template_service", [None, TemplateService()])
def test_direct_env_expressions_resolve_in_proxy_headers(
    monkeypatch: pytest.MonkeyPatch,
    template_service: TemplateService | None,
) -> None:
    """Direct env('...') and env(\"...\") expressions resolve to OS env values."""
    secret = "CANARY_DIRECT_TOKEN_1562"
    monkeypatch.setenv("VVT_TOKEN", secret)

    headers = {
        "Authorization": "Bearer {{ env('VVT_TOKEN') }}",
        "X-Double-Quoted": '{{ env("VVT_TOKEN") }}',
        "X-Whitespace": "{{  env( 'VVT_TOKEN' )  }}",
        "X-Nested": "{{ base64(env('VVT_TOKEN')) }}",
        "X-Static": "static-value",
    }
    resolved = resolve_proxy_headers(
        headers, {}, template_service=template_service
    )

    expected_b64 = base64.b64encode(secret.encode("utf-8")).decode("ascii")
    assert resolved == {
        "Authorization": f"Bearer {secret}",
        "X-Double-Quoted": secret,
        "X-Whitespace": secret,
        "X-Nested": expected_b64,
        "X-Static": "static-value",
    }


@pytest.mark.parametrize("template_service", [None, TemplateService()])
def test_indirect_env_reference_via_pypost_environment_resolves(
    monkeypatch: pytest.MonkeyPatch,
    template_service: TemplateService | None,
) -> None:
    """Proxy header referencing a PyPost var with {{ env(...) }} resolves the OS secret."""
    secret = "CANARY_INDIRECT_TOKEN_1562"
    monkeypatch.setenv("VVT_TOKEN", secret)

    headers = {"Authorization": "Bearer {{ VVT_AUTH }}"}
    env_vars = {"VVT_AUTH": "{{ env('VVT_TOKEN') }}"}

    resolved = resolve_proxy_headers(
        headers, env_vars, template_service=template_service
    )
    assert resolved == {"Authorization": f"Bearer {secret}"}


@pytest.mark.parametrize("missing_mode", ["unset", "empty"])
@pytest.mark.parametrize("template_service", [None, TemplateService()])
def test_direct_env_missing_or_empty_fails_closed_before_dispatch(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    missing_mode: str,
    template_service: TemplateService | None,
) -> None:
    """Missing or empty OS env var in direct env() aborts before upstream connect."""
    if missing_mode == "unset":
        monkeypatch.delenv("VVT_TOKEN", raising=False)
    else:
        monkeypatch.setenv("VVT_TOKEN", "")

    activity_log = McpActivityLog()
    proxy = _make_proxy(
        headers={"Authorization": "Bearer {{ env('VVT_TOKEN') }}"},
        activity_log=activity_log,
        template_service=template_service,
    )

    with caplog.at_level(logging.ERROR, logger="pypost.core.mcp_proxy_server_impl"):
        with patch.object(proxy, "_connect_upstream") as connect_mock:
            with pytest.raises(McpUnresolvedVariableError) as exc_info:
                asyncio.run(proxy.list_tools())

    connect_mock.assert_not_called()
    assert exc_info.value.variable_name == "VVT_TOKEN"
    assert "VVT_TOKEN" in str(exc_info.value)
    assert any("mcp_proxy_list_tools_error" in r.message for r in caplog.records)


@pytest.mark.parametrize("missing_mode", ["unset", "empty"])
@pytest.mark.parametrize("template_service", [None, TemplateService()])
def test_indirect_env_missing_or_empty_fails_closed_before_dispatch(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    missing_mode: str,
    template_service: TemplateService | None,
) -> None:
    """Missing or empty OS env var in indirect env() aborts before upstream connect."""
    if missing_mode == "unset":
        monkeypatch.delenv("VVT_TOKEN", raising=False)
    else:
        monkeypatch.setenv("VVT_TOKEN", "")

    activity_log = McpActivityLog()
    proxy = _make_proxy(
        headers={"Authorization": "Bearer {{ VVT_AUTH }}"},
        env_vars={"VVT_AUTH": "{{ env('VVT_TOKEN') }}"},
        activity_log=activity_log,
        template_service=template_service,
    )

    with caplog.at_level(logging.ERROR, logger="pypost.core.mcp_proxy_server_impl"):
        with patch.object(proxy, "_connect_upstream") as connect_mock:
            with pytest.raises(McpUnresolvedVariableError) as exc_info:
                asyncio.run(proxy.list_tools())

    connect_mock.assert_not_called()
    assert exc_info.value.variable_name == "VVT_TOKEN"
    assert "VVT_TOKEN" in str(exc_info.value)
    assert any("mcp_proxy_list_tools_error" in r.message for r in caplog.records)


@pytest.mark.parametrize(
    "bad_header",
    [
        "Bearer {{ MISSING }}",
        "Bearer {{ unknown_fn('x') }}",
        "Bearer {{ env() }}",
        "Bearer {{ env('') }}",
        "Bearer {{ env('VVT_TOKEN')",
    ],
)
@pytest.mark.parametrize("template_service", [None, TemplateService()])
def test_missing_plain_vars_and_malformed_expressions_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
    bad_header: str,
    template_service: TemplateService | None,
) -> None:
    """Missing plain variables, disallowed functions, and unclosed tokens fail closed."""
    monkeypatch.setenv("VVT_TOKEN", "CANARY_SHOULD_NOT_BE_SENT")

    with pytest.raises(McpUnresolvedVariableError):
        resolve_proxy_headers(
            {"Authorization": bad_header},
            {},
            template_service=template_service,
        )


def test_secret_canary_never_leaks_in_errors_logs_activity_or_sanitized_headers(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """OS secret canary never appears in errors, logs, activity log, or sanitized headers."""
    canary = "CANARY_TOP_SECRET_1562_VALUE"
    monkeypatch.setenv("VVT_TOKEN", canary)
    monkeypatch.delenv("MISSING_SECRET", raising=False)

    activity_log = McpActivityLog()
    proxy = _make_proxy(
        headers={
            "Authorization": "Bearer {{ env('VVT_TOKEN') }}",
            "X-Custom-Token": "{{ env('VVT_TOKEN') }}",
            "X-Broken": "{{ env('MISSING_SECRET') }}",
        },
        activity_log=activity_log,
        template_service=TemplateService(),
    )

    with caplog.at_level(logging.DEBUG):
        with patch.object(proxy, "_connect_upstream", MagicMock()):
            with pytest.raises(McpUnresolvedVariableError) as exc_info:
                asyncio.run(proxy.list_tools())

    assert canary not in str(exc_info.value)
    assert canary not in caplog.text
    for entry in activity_log.get_entries():
        assert canary not in entry.detail
        assert canary not in entry.operation

    resolved = resolve_proxy_headers(
        {"X-Custom-Token": "{{ env('VVT_TOKEN') }}"},
        {},
        template_service=TemplateService(),
    )
    sanitized = sanitize_proxy_headers(resolved, extra_secrets=[canary])
    assert sanitized["X-Custom-Token"] == "***"
    assert canary not in str(sanitized)


@pytest.mark.parametrize("template_service", [None, TemplateService()])
def test_env_with_pypost_var_key_name_resolves_and_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
    template_service: TemplateService | None,
) -> None:
    """env(PYPOST_VAR) resolves the named OS variable and fails closed if missing/empty."""
    monkeypatch.setenv("VVT_TOKEN", "CANARY_KEY_REF_1562")
    headers = {"Authorization": "Bearer {{ env(KEY_NAME) }}"}
    env_vars = {"KEY_NAME": "VVT_TOKEN"}

    resolved = resolve_proxy_headers(
        headers, env_vars, template_service=template_service
    )
    assert resolved == {"Authorization": "Bearer CANARY_KEY_REF_1562"}
    assert headers == {"Authorization": "Bearer {{ env(KEY_NAME) }}"}
    assert env_vars == {"KEY_NAME": "VVT_TOKEN"}

    monkeypatch.setenv("VVT_TOKEN", "")
    with pytest.raises(McpUnresolvedVariableError) as exc_info:
        resolve_proxy_headers(
            headers, env_vars, template_service=template_service
        )
    assert exc_info.value.variable_name == "VVT_TOKEN"


def test_cyclic_pypost_env_reference_fails_closed() -> None:
    """Cyclic PyPost environment variable references fail closed."""
    with pytest.raises(McpUnresolvedVariableError):
        resolve_proxy_headers(
            {"Authorization": "Bearer {{ A }}"},
            {"A": "{{ B }}", "B": "{{ A }}"},
        )
