"""Failing reproduction and process-mode parity tests for PYPOST-1563."""

from __future__ import annotations

import base64
from contextlib import contextmanager
import json
import logging
import multiprocessing
import os
import threading
from typing import Any, Iterator

import anyio
import pytest

from pypost.core import mcp_worker_process
from pypost.core.mcp_process_supervisor import McpProcessSupervisor
from pypost.core.mcp_proxy_server_impl import MCPProxyServerImpl
from pypost.core.mcp_server_impl import MCPServerImpl
from pypost.core.mcp_server_runner import ProcessServerRunner, ServerStartSpec
from pypost.core.mcp_worker_ipc import make_message, message_type
from pypost.core.template_service import TemplateService
from pypost.models.models import RequestData
from pypost.models.settings import McpServerConfiguration
from tests.helpers.mcp_live_server import LiveMCPServer
from tests.helpers.port_allocation import EphemeralPortReserve
from tests.test_mcp_server_integration import (
    _exec_result,
    _mcp_call_tool,
    _mcp_list_tools,
)

pytestmark = pytest.mark.timeout(60)


@contextmanager
def _upstream(name: str) -> Iterator[tuple[LiveMCPServer, list[dict[bytes, bytes]]]]:
    tool = RequestData(
        id=name,
        name=name,
        method="GET",
        url="http://unused.invalid",
        expose_as_mcp=True,
    )
    server = LiveMCPServer([tool], execute_result=_exec_result(name))
    headers: list[dict[bytes, bytes]] = []
    create_app = server.impl.create_app

    def instrumented_app() -> Any:
        app = create_app()

        async def capture(scope: dict[str, Any], receive: Any, send: Any) -> None:
            if scope["type"] == "http":
                headers.append(dict(scope["headers"]))
            await app(scope, receive, send)

        return capture

    server.impl.create_app = instrumented_app
    server.start()
    try:
        assert anyio.run(_mcp_list_tools, server.mcp_url) == [name]
        assert anyio.run(_mcp_call_tool, server.mcp_url, name)["body"] == name
        headers.clear()
        yield server, headers
    finally:
        server.stop()


def _proxy_config(
    port: int,
    upstream_url: str,
    headers: dict[str, str],
    transport: str = "streamable_http",
) -> McpServerConfiguration:
    return McpServerConfiguration(
        id="pypost-1563-proxy",
        name="PYPOST-1563 Process Proxy",
        port=port,
        server_type="proxy",
        upstream_url=upstream_url,
        upstream_transport=transport,
        headers=headers,
        timeout=7.5,
    )


def _run_worker_start_and_capture(
    monkeypatch: pytest.MonkeyPatch,
    start_payload: dict[str, Any],
) -> MCPServerImpl | MCPProxyServerImpl:
    captured: dict[str, MCPServerImpl | MCPProxyServerImpl | None] = {"impl": None}

    def fake_run_uvicorn(
        impl: MCPServerImpl | MCPProxyServerImpl,
        host: str,
        port: int,
        stop_flag: dict[str, Any],
        send_ipc: Any,
    ) -> None:
        captured["impl"] = impl
        send_ipc(
            make_message("STARTED", pid=os.getpid(), host=host, port=port)
        )

    monkeypatch.setattr(mcp_worker_process, "_run_uvicorn", fake_run_uvicorn)

    parent_conn, child_conn = multiprocessing.Pipe(duplex=True)
    worker_thread = threading.Thread(
        target=mcp_worker_process.worker_main,
        args=(child_conn,),
        daemon=True,
    )
    worker_thread.start()
    try:
        parent_conn.send(make_message("START", **start_payload))
        assert parent_conn.poll(5.0), "worker_main did not emit STARTED in time"
        started_msg = parent_conn.recv()
        assert message_type(started_msg) == "STARTED"

        parent_conn.send(make_message("STOP"))
        assert parent_conn.poll(5.0), "worker_main did not emit EXITED in time"
        exited_msg = parent_conn.recv()
        assert message_type(exited_msg) == "EXITED"
    finally:
        parent_conn.close()
        worker_thread.join(timeout=5.0)
        assert not worker_thread.is_alive(), "worker_main thread did not exit"

    impl = captured["impl"]
    assert impl is not None
    return impl


def test_worker_main_injects_template_service_into_proxy_impl(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Process-mode worker_main must inject a worker-local TemplateService into proxy impl."""
    impl = _run_worker_start_and_capture(
        monkeypatch,
        {
            "server_type": "proxy",
            "name": "repro-proxy",
            "host": "127.0.0.1",
            "port": 0,
            "upstream_url": "http://127.0.0.1:9/mcp",
            "upstream_transport": "streamable_http",
            "headers": {"Authorization": "Bearer {{ AUTH_ALIAS }}"},
            "timeout": 5.0,
            "variables": {"AUTH_ALIAS": "{{ env('PYPOST_1563_TEST_TOKEN') }}"},
            "hidden_keys": ["AUTH_ALIAS"],
            "overridable_keys": [],
        },
    )
    assert isinstance(impl, MCPProxyServerImpl)
    assert isinstance(impl._template_service, TemplateService)


def test_worker_main_injects_template_service_into_local_impl(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Process-mode worker_main must inject a worker-local TemplateService into MCPServerImpl."""
    impl = _run_worker_start_and_capture(
        monkeypatch,
        {
            "server_type": "local",
            "name": "repro-local",
            "host": "127.0.0.1",
            "port": 0,
            "tools": [],
            "variables": {},
            "hidden_keys": [],
            "overridable_keys": [],
        },
    )
    assert isinstance(impl, MCPServerImpl)
    assert isinstance(impl._template_service, TemplateService)


def test_process_proxy_resolves_static_plain_alias_env_and_nested_headers(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Process-mode proxy must resolve static, plain, alias->env(), and base64(env()) headers."""
    secret = "synthetic-secret-1563"
    monkeypatch.setenv("PYPOST_1563_TEST_TOKEN", secret)
    expected_b64 = base64.b64encode(secret.encode("utf-8")).decode("ascii")

    reserve = EphemeralPortReserve(1)
    port = reserve.allocate()[0]
    supervisor = McpProcessSupervisor()
    runner = ProcessServerRunner("proxy-1563-parity", supervisor)
    try:
        with _upstream("parity_tool") as (upstream, received):
            config = _proxy_config(
                port,
                upstream.mcp_url,
                headers={
                    "X-Static": "static-val",
                    "X-Plain": "{{ PLAIN_VAR }}",
                    "Authorization": "Bearer {{ AUTH_ALIAS }}",
                    "X-Encoded": "{{ base64(env('PYPOST_1563_TEST_TOKEN')) }}",
                },
            )
            caplog.clear()
            with caplog.at_level(logging.INFO):
                reserve.release()
                runner.start(
                    ServerStartSpec(
                        configuration=config,
                        variables={
                            "PLAIN_VAR": "plain-value",
                            "AUTH_ALIAS": "{{ env('PYPOST_1563_TEST_TOKEN') }}",
                        },
                        hidden_keys={"AUTH_ALIAS"},
                    )
                )
                url = f"http://127.0.0.1:{port}/mcp"
                assert anyio.run(_mcp_list_tools, url) == ["parity_tool"]
                result = anyio.run(_mcp_call_tool, url, "parity_tool")
            assert result["body"] == "parity_tool"
            assert received
            assert all(h.get(b"x-static") == b"static-val" for h in received)
            assert all(h.get(b"x-plain") == b"plain-value" for h in received)
            assert all(
                h.get(b"authorization") == f"Bearer {secret}".encode("ascii")
                for h in received
            )
            assert all(
                h.get(b"x-encoded") == expected_b64.encode("ascii")
                for h in received
            )
            assert secret not in caplog.text
            assert expected_b64 not in caplog.text
    finally:
        runner.stop()
        supervisor.shutdown()
        assert reserve.verify_all_rebound(timeout=5)


def test_process_proxy_update_variables_updates_templated_alias(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """UPDATE_VARIABLES IPC must update templated env() aliases in process-mode proxy."""
    monkeypatch.setenv("PYPOST_1563_TOKEN_A", "synthetic-token-alpha")
    monkeypatch.setenv("PYPOST_1563_TOKEN_B", "synthetic-token-beta")

    reserve = EphemeralPortReserve(1)
    port = reserve.allocate()[0]
    supervisor = McpProcessSupervisor()
    runner = ProcessServerRunner("proxy-1563-update", supervisor)
    try:
        with _upstream("update_tool") as (upstream, received):
            config = _proxy_config(
                port,
                upstream.mcp_url,
                headers={"Authorization": "Bearer {{ AUTH_ALIAS }}"},
            )
            reserve.release()
            runner.start(
                ServerStartSpec(
                    configuration=config,
                    variables={"AUTH_ALIAS": "{{ env('PYPOST_1563_TOKEN_A') }}"},
                    hidden_keys={"AUTH_ALIAS"},
                )
            )
            url = f"http://127.0.0.1:{port}/mcp"
            assert anyio.run(_mcp_list_tools, url) == ["update_tool"]
            assert received
            assert all(
                h.get(b"authorization") == b"Bearer synthetic-token-alpha"
                for h in received
            )

            received.clear()
            runner.update_variables(
                {"AUTH_ALIAS": "{{ env('PYPOST_1563_TOKEN_B') }}"},
                hidden_keys={"AUTH_ALIAS"},
                overridable_keys=set(),
            )
            assert anyio.run(_mcp_call_tool, url, "update_tool")["body"] == "update_tool"
            assert received
            assert all(
                h.get(b"authorization") == b"Bearer synthetic-token-beta"
                for h in received
            )
    finally:
        runner.stop()
        supervisor.shutdown()
        assert reserve.verify_all_rebound(timeout=5)


def test_process_proxy_fails_closed_on_missing_env_variable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Process-mode proxy must fail closed without dispatching upstream when env() var is unset."""
    monkeypatch.delenv("PYPOST_1563_MISSING_TOKEN", raising=False)

    reserve = EphemeralPortReserve(1)
    port = reserve.allocate()[0]
    supervisor = McpProcessSupervisor()
    runner = ProcessServerRunner("proxy-1563-missing", supervisor)
    try:
        with _upstream("missing_tool") as (upstream, received):
            config = _proxy_config(
                port,
                upstream.mcp_url,
                headers={"Authorization": "Bearer {{ env('PYPOST_1563_MISSING_TOKEN') }}"},
            )
            reserve.release()
            runner.start(ServerStartSpec(configuration=config, variables={}))
            url = f"http://127.0.0.1:{port}/mcp"
            with pytest.raises(Exception):
                anyio.run(_mcp_list_tools, url)
            assert received == []
    finally:
        runner.stop()
        supervisor.shutdown()
        assert reserve.verify_all_rebound(timeout=5)


def test_process_proxy_ipc_payload_omits_os_env_and_template_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """START and UPDATE_VARIABLES IPC envelopes must not leak OS env or TemplateService."""
    from pypost.core import mcp_process_supervisor

    secret = "synthetic-ipc-secret-1563"
    monkeypatch.setenv("PYPOST_1563_IPC_SECRET", secret)

    reserve = EphemeralPortReserve(1)
    port = reserve.allocate()[0]
    supervisor = McpProcessSupervisor()
    runner = ProcessServerRunner("proxy-1563-ipc", supervisor)
    sent: list[dict[str, Any]] = []
    original_make_message = mcp_process_supervisor.make_message

    def capture_make_message(msg_type: str, **payload: Any) -> dict[str, Any]:
        msg = original_make_message(msg_type, **payload)
        if msg_type in {"START", "UPDATE_VARIABLES"}:
            sent.append(msg)
        return msg

    monkeypatch.setattr(mcp_process_supervisor, "make_message", capture_make_message)
    config = _proxy_config(
        port,
        "http://127.0.0.1:9/mcp",
        headers={"Authorization": "Bearer {{ AUTH_ALIAS }}"},
    )
    try:
        reserve.release()
        runner.start(
            ServerStartSpec(
                configuration=config,
                variables={"AUTH_ALIAS": "{{ env('PYPOST_1563_IPC_SECRET') }}"},
                hidden_keys={"AUTH_ALIAS"},
            )
        )
        runner.update_variables(
            {"AUTH_ALIAS": "{{ env('PYPOST_1563_IPC_SECRET') }}"},
            hidden_keys={"AUTH_ALIAS"},
            overridable_keys=set(),
        )
        assert len(sent) == 2
        for msg in sent:
            assert "template_service" not in msg
            serialized = json.dumps(msg, sort_keys=True)
            assert secret not in serialized
    finally:
        runner.stop()
        supervisor.shutdown()
        assert reserve.verify_all_rebound(timeout=5)


def test_worker_main_creates_distinct_template_service_per_worker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each worker_main START must instantiate an isolated worker-local TemplateService."""
    payload = {
        "server_type": "proxy",
        "name": "repro-proxy-isolated",
        "host": "127.0.0.1",
        "port": 0,
        "upstream_url": "http://127.0.0.1:9/mcp",
        "upstream_transport": "streamable_http",
        "headers": {"Authorization": "Bearer {{ AUTH_ALIAS }}"},
        "timeout": 5.0,
        "variables": {"AUTH_ALIAS": "{{ env('PYPOST_1563_TEST_TOKEN') }}"},
        "hidden_keys": ["AUTH_ALIAS"],
        "overridable_keys": [],
    }
    impl_a = _run_worker_start_and_capture(monkeypatch, payload)
    impl_b = _run_worker_start_and_capture(monkeypatch, payload)
    assert isinstance(impl_a._template_service, TemplateService)
    assert isinstance(impl_b._template_service, TemplateService)
    assert impl_a._template_service is not impl_b._template_service


def test_process_mode_matches_thread_mode_header_resolution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Thread-mode MCPProxyServerImpl and process-mode worker must resolve identical headers."""
    secret = "synthetic-parity-secret-1563"
    monkeypatch.setenv("PYPOST_1563_PARITY_TOKEN", secret)

    headers_cfg = {
        "X-Static": "static-val",
        "X-Plain": "{{ PLAIN_VAR }}",
        "Authorization": "Bearer {{ AUTH_ALIAS }}",
        "X-Encoded": "{{ base64(env('PYPOST_1563_PARITY_TOKEN')) }}",
    }
    variables = {
        "PLAIN_VAR": "plain-value",
        "AUTH_ALIAS": "{{ env('PYPOST_1563_PARITY_TOKEN') }}",
    }

    thread_impl = MCPProxyServerImpl(
        name="thread-parity",
        upstream_url="http://127.0.0.1:9/mcp",
        upstream_transport="streamable_http",
        headers=headers_cfg,
        variable_supplier=lambda: dict(variables),
        hidden_keys_supplier=lambda: {"AUTH_ALIAS"},
        template_service=TemplateService(),
    )
    worker_impl = _run_worker_start_and_capture(
        monkeypatch,
        {
            "server_type": "proxy",
            "name": "process-parity",
            "host": "127.0.0.1",
            "port": 0,
            "upstream_url": "http://127.0.0.1:9/mcp",
            "upstream_transport": "streamable_http",
            "headers": headers_cfg,
            "timeout": 5.0,
            "variables": variables,
            "hidden_keys": ["AUTH_ALIAS"],
            "overridable_keys": [],
        },
    )
    assert isinstance(worker_impl, MCPProxyServerImpl)
    assert worker_impl._resolve_headers() == thread_impl._resolve_headers()


def test_worker_debug_logs_are_secret_free(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Worker startup and variable-update debug logs must not leak secrets or env values."""
    secret = "synthetic-debug-log-secret-1563"
    monkeypatch.setenv("PYPOST_1563_DEBUG_LOG_SECRET", secret)

    def fake_run_uvicorn(
        impl: MCPServerImpl | MCPProxyServerImpl,
        host: str,
        port: int,
        stop_flag: dict[str, Any],
        send_ipc: Any,
    ) -> None:
        send_ipc(make_message("STARTED", pid=os.getpid(), host=host, port=port))

    monkeypatch.setattr(mcp_worker_process, "_run_uvicorn", fake_run_uvicorn)

    parent_conn, child_conn = multiprocessing.Pipe(duplex=True)
    worker_thread = threading.Thread(
        target=mcp_worker_process.worker_main,
        args=(child_conn,),
        daemon=True,
    )
    worker_thread.start()
    try:
        with caplog.at_level(logging.DEBUG, logger="pypost.core.mcp_worker_process"):
            parent_conn.send(
                make_message(
                    "START",
                    server_type="proxy",
                    name="repro-proxy-logs",
                    host="127.0.0.1",
                    port=0,
                    upstream_url="http://127.0.0.1:9/mcp",
                    upstream_transport="streamable_http",
                    headers={"Authorization": "Bearer {{ AUTH_ALIAS }}"},
                    timeout=5.0,
                    variables={"AUTH_ALIAS": secret},
                    hidden_keys=["AUTH_ALIAS"],
                    overridable_keys=[],
                )
            )
            assert parent_conn.poll(5.0)
            assert message_type(parent_conn.recv()) == "STARTED"

            parent_conn.send(
                make_message(
                    "UPDATE_VARIABLES",
                    variables={"AUTH_ALIAS": secret},
                    hidden_keys=["AUTH_ALIAS"],
                    overridable_keys=[],
                )
            )
            assert parent_conn.poll(5.0)
            assert message_type(parent_conn.recv()) == "ACK"
    finally:
        parent_conn.send(make_message("STOP"))
        if parent_conn.poll(2.0):
            parent_conn.recv()
        parent_conn.close()
        worker_thread.join(timeout=5.0)

    assert "mcp_worker_template_service_initialized server_type=proxy" in caplog.text
    assert "mcp_worker_variables_updated variable_count=1 hidden_count=1" in caplog.text
    assert secret not in caplog.text
    assert "PYPOST_1563_DEBUG_LOG_SECRET" not in caplog.text
