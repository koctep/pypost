"""PYPOST-1746 correlation across MCP admission, HTTP, activity and worker IPC."""

from __future__ import annotations

import ast
import asyncio
from collections.abc import Iterator
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
import re
import threading
from typing import Any

import anyio
import pytest

from pypost.core import mcp_activity_log, mcp_observability, mcp_server_impl
from pypost.core.execution_context import execution_context, get_execution_id
from pypost.core.mcp_activity_log import McpActivityEntry, McpActivityLog
from pypost.core.mcp_process_supervisor import McpProcessSupervisor
from pypost.core.mcp_server_impl import MCPServerImpl
from pypost.core.mcp_tool_contract import McpArgumentValidationError
from pypost.core.mcp_worker_process import worker_main
from pypost.models.models import McpToolParam, RequestData
from pypost.models.settings import McpHeartbeatPolicy
from tests.helpers.mcp_live_server import wait_for_port
from tests.helpers.port_allocation import EphemeralPortReserve
from tests.test_mcp_server_integration import _mcp_call_tool

pytestmark = pytest.mark.timeout(60)

_OUTER = "aaaaaaaaaaaaaaaa"
_START = "mcp_tool_call_started"
_CREATE = "MCPServerImpl: creating RequestService for MCP call"
_ACTIVITY = "mcp_activity_recorded operation=call_tool"
_CHAIN = {
    "mcp_observability": [_START],
    "mcp_server_impl": ["mcp_execution_variables_merged", _CREATE],
    "request_service": ["retry_policy_resolved", "http_attempt"],
    "http_client": ["request_complete"],
    "mcp_activity_log": [_ACTIVITY],
}


@pytest.fixture
def endpoint() -> Iterator[str]:
    barrier = threading.Barrier(2, timeout=5)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path.startswith("/barrier_"):
                barrier.wait()
            body = b'{"ok":true,"token":"hidden"}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join(timeout=5)
            assert not thread.is_alive()


def _tool(name: str, url: str, **kwargs: Any) -> RequestData:
    return RequestData(name=name, method="GET", url=url, expose_as_mcp=True, **kwargs)


def _lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [f"{r.name} {r.levelname} {r.getMessage()}" for r in caplog.records]


def _one(lines: list[str], event: str, match: str = "") -> str:
    hits = [line for line in lines if event in line and match in line]
    assert len(hits) == 1, (event, match, hits)
    return hits[0]


def _eid(line: str) -> str:
    match = re.search(r"\bexecution_id=([0-9a-f]{16})\b", line)
    assert match, line
    return match[1]


def _assert_chain(lines: list[str], eid: str) -> None:
    for module, events in _CHAIN.items():
        for event in events:
            assert _eid(_one(lines, event, f"pypost.core.{module} ")) == eid


def test_thread_mode_mcp_tool_call_propagates_execution_id_across_chain(
    endpoint: str, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    activity = McpActivityLog()
    impl = MCPServerImpl(activity_log=activity)
    impl.register_tools([_tool(
        "lookup", endpoint + "/ok", hidden_response_fields=["token"],
        mcp_params={"count": McpToolParam(type="integer", required=False, default=2)},
    )])

    async def invoke() -> str:
        caplog.clear()
        before = get_execution_id()
        result = await impl.call_tool("lookup", {})
        assert get_execution_id() == before
        assert json.loads(result[0].text)["status"] == 200
        lines = _lines(caplog)
        eid = _eid(_one(lines, _START, "DEBUG"))
        _assert_chain(lines, eid)
        for event in ("mcp_param_default_applied", "mcp_response_masking_applied"):
            assert _eid(_one(lines, event)) == eid
        assert activity.get_entries()[0].execution_id == eid
        return eid

    assert get_execution_id() is None
    first = asyncio.run(invoke())
    with execution_context(_OUTER):
        assert asyncio.run(invoke()) not in {first, _OUTER}


def test_concurrent_mcp_tool_calls_keep_isolated_execution_ids(
    endpoint: str, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    activity = McpActivityLog()
    impl = MCPServerImpl(activity_log=activity)
    impl.register_tools([_tool(f"tool_{k}", endpoint + f"/barrier_{k}") for k in "ab"])

    async def overlap() -> None:
        await asyncio.gather(impl.call_tool("tool_a", {}), impl.call_tool("tool_b", {}))
        assert get_execution_id() is None

    asyncio.run(overlap())
    lines = _lines(caplog)
    ids = set()
    for key in "ab":
        name = f"tool_{key}"
        eid = _eid(_one(lines, _START, f"tool={name}"))
        ids.add(eid)
        for event in ("retry_policy_resolved", "http_attempt"):
            assert _eid(_one(lines, event, f"/barrier_{key}")) == eid
        assert _eid(_one(lines, _ACTIVITY, f"tool_name={name}")) == eid
        entry, = [e for e in activity.get_entries() if e.tool_name == name]
        assert entry.execution_id == eid
        assert entry.http_status == 200
    assert len(ids) == 2
    assert {_eid(line) for line in lines if "request_complete " in line} == ids


@pytest.mark.parametrize("stage", ["preflight", "execution_boundary"])
def test_validation_failure_correlates_start_warning_and_activity_entry(
    stage: str, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    activity = McpActivityLog()
    impl = MCPServerImpl(activity_log=activity)
    secret = "sensitive-val"
    param = McpToolParam(type="integer")
    args = {"count": secret}
    if stage == "execution_boundary":
        param = McpToolParam(type="integer_or_string", required=False, default=secret)
        args = {}
    impl.register_tools([_tool("typed", "http://127.0.0.1/", mcp_params={"count": param})])

    async def reject() -> None:
        with pytest.raises(McpArgumentValidationError):
            await impl.call_tool("typed", args)
        assert get_execution_id() is None

    asyncio.run(reject())
    lines = _lines(caplog)
    assert secret not in caplog.text
    warning = _one(lines, "WARNING mcp_argument_validation_failed", f"stage={stage}")
    eid = _eid(_one(lines, _START, "DEBUG"))
    assert _eid(warning) == _eid(_one(lines, _ACTIVITY, "outcome=validation_error")) == eid
    assert activity.get_entries()[0].execution_id == eid


def test_unbound_observability_helpers(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    impl = MCPServerImpl()
    impl._create_request_service()
    impl._build_execution_variables({}, {}, set())
    mcp_observability.record_mcp_validation_failure(
        McpArgumentValidationError("count", "integer", "invalid"),
        "preflight", "http", "tool", "GET", 1, 0, impl._metrics, McpActivityLog(),
    )
    for event in (_CREATE, "mcp_execution_variables_merged", "mcp_argument_validation_failed",
                  _ACTIVITY):
        assert "execution_id=-" in _one(_lines(caplog), event)
    mcp_observability.log_mcp_tool_call_started("tool", None, 1)
    assert "execution_id=-" in _one(_lines(caplog), _START)


def test_mcp_activity_entry_execution_id_serialization_and_defaults(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    activity = McpActivityLog()

    def create(**kwargs: Any) -> McpActivityEntry:
        return McpActivityEntry.new_call_tool("tool", outcome="success", mcp_arg_count=0, **kwargs)

    unbound = create()
    assert unbound.execution_id is None
    assert unbound.to_dict()["execution_id"] is None
    activity.append(unbound)
    with execution_context(_OUTER):
        assert create().execution_id == create(execution_id="  ").execution_id == _OUTER
        entry = create(execution_id="bbbbbbbbbbbbbbbb")
        assert entry.execution_id == "bbbbbbbbbbbbbbbb"
        activity.append(unbound)
        activity.append(entry)
    assert [line.split("execution_id=")[-1] for line in _lines(caplog) if _ACTIVITY in line] == [
        "-", _OUTER, entry.execution_id,
    ]
    data = json.loads(json.dumps(entry.to_dict()))
    assert McpActivityEntry.from_dict(data) == entry
    data["execution_id"] = f" {entry.execution_id} "
    assert McpActivityEntry.from_dict(data) == entry
    del data["execution_id"]
    assert McpActivityEntry.from_dict(data).execution_id is None
    for value in (None, "", "   ", 123, True, ["abc"]):
        assert McpActivityEntry.from_dict(dict(data, execution_id=value)).execution_id is None


def test_tool_call_modules_remain_qt_free() -> None:
    for module in (mcp_server_impl, mcp_observability, mcp_activity_log):
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                assert not any(alias.name.startswith("PySide6") for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith("PySide6")


def test_queued_cancellation_restores_caller_context(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    impl = MCPServerImpl()
    impl.register_tools([_tool("queued", "http://127.0.0.1/")])

    async def exercise() -> None:
        waiting = asyncio.Event()

        class Gate(asyncio.Semaphore):
            async def acquire(self) -> bool:
                if self.locked():
                    waiting.set()
                return await super().acquire()

        gate = Gate(1)
        impl._call_tool_semaphore = gate

        async def caller() -> None:
            with execution_context(_OUTER):
                with pytest.raises(asyncio.CancelledError):
                    await impl.call_tool("queued", {})
                assert get_execution_id() == _OUTER

        async with gate:
            task = asyncio.create_task(caller())
            try:
                await asyncio.wait_for(waiting.wait(), timeout=5)
                assert _eid(_one(_lines(caplog), _START, "tool=queued")) != _OUTER
            finally:
                task.cancel()
                await asyncio.wait_for(task, timeout=5)

    asyncio.run(exercise())


def test_unknown_tool_has_safe_start_and_restores_context(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)

    async def reject() -> None:
        with execution_context(_OUTER):
            with pytest.raises(ValueError, match="not found"):
                await MCPServerImpl().call_tool("secret-name", {"key": "secret-value"})
            assert get_execution_id() == _OUTER

    asyncio.run(reject())
    assert "secret-name" not in caplog.text and "secret-value" not in caplog.text
    start = _one(_lines(caplog), _START)
    assert "tool=- transport=- method=- mcp_arg_count=1" in start
    assert _eid(start) != _OUTER


def _worker_main_capture_logs(conn: Any, log_file: str) -> None:
    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    with closing(logging.FileHandler(log_file, encoding="utf-8")) as handler:
        handler.setFormatter(logging.Formatter("%(name)s %(levelname)s %(message)s"))
        root.addHandler(handler)
        try:
            worker_main(conn)
        finally:
            root.removeHandler(handler)


class _LogCapturingSpawnContext:
    def __init__(self, ctx: Any, path: Path) -> None:
        self.ctx = ctx
        self.path = path

    def Pipe(self, **kwargs: Any) -> Any:
        return self.ctx.Pipe(**kwargs)

    def Process(self, *, target: Any, args: tuple[Any, ...], **kwargs: Any) -> Any:
        assert target is worker_main
        return self.ctx.Process(
            target=_worker_main_capture_logs, args=(*args, str(self.path)), **kwargs,
        )


def test_process_mode_spawn_worker_correlates_tool_call_and_worker_start(
    endpoint: str, caplog: pytest.LogCaptureFixture, tmp_path: Path,
) -> None:
    caplog.set_level(logging.DEBUG)
    path = tmp_path / "worker.log"
    received = threading.Event()
    activity = McpActivityLog()
    observed = []

    def on_activity(instance_id: str, entry: McpActivityEntry) -> None:
        if entry.operation == "call_tool":
            observed.append((instance_id, get_execution_id()))
            activity.append(entry)
            received.set()

    supervisor = McpProcessSupervisor(
        on_activity=on_activity, heartbeat_policy=McpHeartbeatPolicy(enabled=False),
    )
    supervisor._ctx = _LogCapturingSpawnContext(supervisor._ctx, path)
    reserve = EphemeralPortReserve(1)
    port, = reserve.allocate()
    reserve.release()
    try:
        supervisor.spawn_worker(
            "proc-eid-1", host="127.0.0.1", port=port,
            tools=[_tool("ping_tool", endpoint + "/ping")], variables={},
            hidden_keys=set(), overridable_keys=set(),
        )
        wait_for_port("127.0.0.1", port, timeout=15)
        result = anyio.run(_mcp_call_tool, f"http://127.0.0.1:{port}/mcp", "ping_tool", {})
        assert result["status"] == 200
        assert received.wait(timeout=5)
    finally:
        try:
            supervisor.stop_worker("proc-eid-1", timeout=5)
        finally:
            supervisor.shutdown()
        assert reserve.verify_all_rebound(timeout=5)

    parent = _lines(caplog)
    child = path.read_text(encoding="utf-8").splitlines()
    worker = _eid(_one(parent, "mcp_worker_spawned"))
    assert _eid(_one(parent, "mcp_worker_started")) == worker
    assert _eid(_one(child, "mcp_worker_template_service_initialized")) == worker
    tool = _eid(_one(child, _START))
    assert tool != worker
    _assert_chain(child, tool)
    assert observed == [("proc-eid-1", tool)]
    assert activity.get_entries()[0].execution_id == tool
    assert _eid(_one(parent, _ACTIVITY)) == tool
