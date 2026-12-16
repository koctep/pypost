"""Characterization tests for ``worker_main`` (PYPOST-1720, FR-12).

These tests pin the behaviour of the MCP worker IPC control loop at ``3632f8e5`` before its
``_WorkerSession`` / dispatch-table split. They PASS on the original code and must keep
passing, unchanged, after Step 4: setup order, the single locked sender, loop and receive
order, the version gate, every message handler, hang / abort, normal exit, the fatal path and
``close()``. ``worker_main(conn)`` runs in the test thread against a scripted fake connection;
``threading`` (``Thread`` / ``Lock``), ``_run_uvicorn``, the two server implementations,
``os._exit``, ``time.sleep(3600)`` and ``logging.basicConfig`` are replaced, and
``decode_tools`` / ``_SnapshotStore`` / ``TemplateService`` / ``McpActivityLog`` are wrapped
by recording spies. No subprocess, socket, uvicorn or real wait.
Case IDs CH-1..CH-22 follow ``ai-tasks/PYPOST-1720/20-architecture.md`` § Test plan.
"""

from __future__ import annotations

import logging
import os
import threading
import time
import types
from typing import Any, Callable, Iterator, Optional

import pytest

from pypost.core import mcp_worker_process as wp
from pypost.core.mcp_activity_log import McpActivityEntry, McpActivityLog
from pypost.core.mcp_worker_ipc import encode_activity_entry, make_message
from pypost.core.template_service import TemplateService

pytestmark = pytest.mark.timeout(30)

LOGGER_NAME = "pypost.core.mcp_worker_process"
DEBUG_ENV = "PYPOST_MCP_ALLOW_DEBUG_IPC"
_REAL_LOCK = threading.Lock
_REAL_SLEEP = time.sleep
_REAL_DECODE = wp.decode_tools
_NOTHING = object()

TOOLS = [{"id": "tool-1", "name": "Get user", "url": "http://api/users"}]
TOOLS_2 = [{"id": "tool-2", "name": "List", "__mcp_tool_kind__": "http"}]
SETUP = ["basicConfig", "lock"]
TS_LOG = "log:DEBUG:mcp_worker_template_service_initialized server_type="
REJECTED = "mcp_worker_debug_opcode_rejected opcode="
V99_ERROR = "Unsupported IPC protocol version 99 (supported: [1])"
NO_V_ERROR = "IPC message missing required 'v' protocol version field"
LOCAL_KWARGS = {
    "name", "variable_supplier", "hidden_keys_supplier", "overridable_keys_supplier",
    "template_service", "activity_log",
}
PROXY_KWARGS = LOCAL_KWARGS | {"upstream_url", "upstream_transport", "headers", "timeout"}


class AbortCalled(BaseException):
    """Raised by the patched ``os._exit`` (bypasses ``except Exception``)."""

    def __init__(self, code: int) -> None:
        super().__init__(code)
        self.code = code


class HangSlept(BaseException):
    """Raised by the patched ``time.sleep(3600)`` to end hang mode."""


class _Idle:
    """Script marker: ``poll`` returns ``False``."""


IDLE = _Idle()


class Fail:
    """Script item: raise ``exc`` from ``poll`` (``on="poll"``) or from ``recv``."""

    def __init__(self, exc: BaseException, *, on: str = "poll") -> None:
        self.exc = exc
        self.on = on


class Do:
    """Script item: run ``fn`` inside ``poll``, then report no data (``False``)."""

    def __init__(self, fn: Callable[[], Any]) -> None:
        self.fn = fn


class FakeServer:
    """Stand-in for the uvicorn server written to ``stop_flag["server"]``."""

    should_exit = False


class Harness:
    """Shared recorder for one ``worker_main`` call."""

    def __init__(self) -> None:
        self.events: list[str] = []
        self.locks: list[Any] = []
        self.threads: list[Any] = []
        self.impls: list[Any] = []
        self.stores: list[Any] = []
        self.template_services: list[TemplateService] = []
        self.activity_logs: list[tuple[tuple[Any, ...], dict[str, Any], McpActivityLog]] = []
        self.uvicorn_calls: list[tuple[Any, ...]] = []
        self.basic_config_calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
        self.sleep_calls: list[float] = []
        self.exit_codes: list[int] = []
        self.run_target_on_start = False
        self.uvicorn_hook: Optional[Callable[..., None]] = None
        self.impl_init_exc: Optional[BaseException] = None
        self.register_exc: dict[int, BaseException] = {}
        self.hang_sleeps_before_raise = 0
        self.exit_returns = False

    def lock_is_held(self) -> bool:
        """Whether the single lock created by ``worker_main`` is currently held."""
        return len(self.locks) == 1 and self.locks[0].locked()


class FakeConn:
    """Scripted duplex connection; an exhausted script raises ``EOFError`` from ``poll``."""

    def __init__(
        self,
        h: Harness,
        script: list[Any],
        *,
        fail_send: Optional[dict[str, BaseException]] = None,
        close_exc: Optional[BaseException] = None,
    ) -> None:
        self._h = h
        self.script = list(script)
        self.fail_send = dict(fail_send or {})
        self.close_exc = close_exc
        self.poll_timeouts: list[Any] = []
        self.sent: list[dict[str, Any]] = []
        self.attempts: list[dict[str, Any]] = []
        self.lock_held: list[bool] = []
        self.close_calls = 0
        self._pending: Any = _NOTHING
        self._recv_exc: Optional[BaseException] = None

    def poll(self, timeout: Any = None) -> bool:
        self.poll_timeouts.append(timeout)
        self._h.events.append("poll")
        if not self.script:
            raise EOFError("script exhausted")
        item = self.script.pop(0)
        if isinstance(item, Do):
            item.fn()
            return False
        if item is IDLE:
            return False
        if isinstance(item, Fail):
            if item.on == "poll":
                raise item.exc
            self._recv_exc = item.exc
            return True
        self._pending = item
        return True

    def recv(self) -> Any:
        self._h.events.append("recv")
        if self._recv_exc is not None:
            exc, self._recv_exc = self._recv_exc, None
            raise exc
        item, self._pending = self._pending, _NOTHING
        return item

    def send(self, payload: dict[str, Any]) -> None:
        kind = payload.get("type")
        self.attempts.append(payload)
        self.lock_held.append(self._h.lock_is_held())
        self._h.events.append(f"send:{kind}")
        exc = self.fail_send.pop(str(kind), None)
        if exc is not None:
            raise exc
        self.sent.append(payload)

    def close(self) -> None:
        self.close_calls += 1
        self._h.events.append("close")
        if self.close_exc is not None:
            raise self.close_exc


class _FakeImplBase:
    """Recording stand-in for ``MCPServerImpl`` / ``MCPProxyServerImpl``."""

    kind = ""

    def __init__(self, h: Harness, *args: Any, **kwargs: Any) -> None:
        h.events.append(f"impl_init:{self.kind}")
        self._h = h
        self.args = args
        self.kwargs = kwargs
        self.registered: list[Any] = []
        h.impls.append(self)
        if h.impl_init_exc is not None:
            raise h.impl_init_exc

    def register_tools(self, tools: Any) -> None:
        self._h.events.append("register_tools")
        self.registered.append(tools)
        exc = self._h.register_exc.get(len(self.registered))
        if exc is not None:
            raise exc


class _EventHandler(logging.Handler):
    """Appends ``log:<LEVEL>:<message>`` to the shared event list (ordering checks)."""

    def __init__(self, events: list[str]) -> None:
        super().__init__(logging.NOTSET)
        self._events = events

    def emit(self, record: logging.LogRecord) -> None:
        self._events.append(f"log:{record.levelname}:{record.getMessage()}")


def _install(monkeypatch: pytest.MonkeyPatch, h: Harness) -> None:
    """Patch the worker's collaborators with fakes and spies that record into ``h``."""

    class FakeThread:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            self.ctor_args = args
            self.ctor_kwargs = kwargs
            self.target = kwargs["target"]
            self.args = kwargs["args"]
            self.daemon = kwargs["daemon"]
            self.initial_stop_flag = dict(self.args[3])
            self.start_calls = 0
            self.join_timeouts: list[Any] = []
            h.threads.append(self)
            h.events.append("thread_init")

        def start(self) -> None:
            self.start_calls += 1
            h.events.append("thread_start")
            if h.run_target_on_start:
                self.target(*self.args)

        def join(self, timeout: Any = None) -> None:
            self.join_timeouts.append(timeout)
            h.events.append(f"join:{timeout}")

    def lock_factory() -> Any:
        lock = _REAL_LOCK()
        h.locks.append(lock)
        h.events.append("lock")
        return lock

    def fake_run_uvicorn(*args: Any) -> None:
        h.uvicorn_calls.append(args)
        h.events.append("run_uvicorn")
        if h.uvicorn_hook is not None:
            h.uvicorn_hook(*args)

    class FakeLocalImpl(_FakeImplBase):
        kind = "local"

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(h, *args, **kwargs)

    class FakeProxyImpl(_FakeImplBase):
        kind = "proxy"

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(h, *args, **kwargs)

    class StoreSpy(wp._SnapshotStore):
        def __init__(self, *args: Any) -> None:
            h.events.append("snapshot")
            h.stores.append(self)
            super().__init__(*args)

    def decode_spy(payload: list[dict[str, Any]]) -> list[Any]:
        h.events.append("decode_tools")
        return _REAL_DECODE(payload)

    def template_spy(*args: Any, **kwargs: Any) -> TemplateService:
        h.events.append("template_service")
        service = TemplateService(*args, **kwargs)
        h.template_services.append(service)
        return service

    def activity_spy(*args: Any, **kwargs: Any) -> McpActivityLog:
        h.events.append("activity_log")
        log = McpActivityLog(*args, **kwargs)
        h.activity_logs.append((args, kwargs, log))
        return log

    def fake_sleep(seconds: float) -> None:
        if seconds != 3600:
            _REAL_SLEEP(seconds)
            return
        h.sleep_calls.append(seconds)
        h.events.append("sleep:3600")
        if len(h.sleep_calls) > h.hang_sleeps_before_raise:
            raise HangSlept()

    def fake_exit(code: int) -> None:
        h.exit_codes.append(code)
        h.events.append(f"os_exit:{code}")
        if not h.exit_returns:
            raise AbortCalled(code)

    def fake_basic_config(*args: Any, **kwargs: Any) -> None:
        h.basic_config_calls.append((args, kwargs))
        h.events.append("basicConfig")

    fake_threading = types.SimpleNamespace(Thread=FakeThread, Lock=lock_factory)
    monkeypatch.setattr(wp, "threading", fake_threading)
    monkeypatch.setattr(wp, "_run_uvicorn", fake_run_uvicorn)
    monkeypatch.setattr(wp, "MCPServerImpl", FakeLocalImpl)
    monkeypatch.setattr(wp, "MCPProxyServerImpl", FakeProxyImpl)
    monkeypatch.setattr(wp, "_SnapshotStore", StoreSpy)
    monkeypatch.setattr(wp, "decode_tools", decode_spy)
    monkeypatch.setattr(wp, "TemplateService", template_spy)
    monkeypatch.setattr(wp, "McpActivityLog", activity_spy)
    monkeypatch.setattr(time, "sleep", fake_sleep)
    monkeypatch.setattr(os, "_exit", fake_exit)
    monkeypatch.setattr(logging, "basicConfig", fake_basic_config)


@pytest.fixture
def h(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> Iterator[Harness]:
    harness = Harness()
    _install(monkeypatch, harness)
    monkeypatch.delenv(DEBUG_ENV, raising=False)
    logger = logging.getLogger(LOGGER_NAME)
    handler = _EventHandler(harness.events)
    logger.addHandler(handler)
    try:
        with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
            yield harness
    finally:
        logger.removeHandler(handler)


def _records(caplog: pytest.LogCaptureFixture) -> list[tuple[int, str]]:
    """``(level, message)`` of every record from the worker logger."""
    return [(r.levelno, r.getMessage()) for r in caplog.records if r.name == LOGGER_NAME]


def _start(**fields: Any) -> dict[str, Any]:
    return make_message("START", **fields)


def _pong(nonce: Any = None) -> dict[str, Any]:
    return make_message("HEARTBEAT_PONG", nonce=nonce)


def _heartbeat(nonce: Any = None) -> dict[str, Any]:
    return make_message("HEARTBEAT", nonce=nonce)


def _full_start(**extra: Any) -> dict[str, Any]:
    """START with every local-server field set, plus ``extra`` fields."""
    return _start(
        variables={"API_TOKEN": "SECRET-VALUE"},
        hidden_keys=["API_TOKEN"],
        overridable_keys=["base_url"],
        tools=TOOLS,
        host="10.0.0.5",
        port=8123,
        name="srv",
        **extra,
    )


def _start_events(kind: str, *, register: bool) -> list[str]:
    """Expected event sequence from the START ``poll`` to ``thread_start``."""
    events = [
        "poll", "recv", "snapshot", "decode_tools", "template_service", "activity_log",
        f"{TS_LOG}{kind} instance_id=- execution_id=-", f"impl_init:{kind}",
    ]
    if register:
        events.append("register_tools")
    return events + ["thread_init", "thread_start"]


# --- CH-1 .. CH-4: START -------------------------------------------------------------------


def test_ch1_start_local_full_payload_order_and_thread(
    h: Harness, caplog: pytest.LogCaptureFixture
) -> None:
    conn = FakeConn(h, [_full_start()])

    assert wp.worker_main(conn) is None

    assert h.events == SETUP + _start_events("local", register=True) + ["poll", "close"]
    assert conn.sent == [] and conn.close_calls == 1
    (impl,) = h.impls
    assert impl.kind == "local" and impl.args == ()
    assert set(impl.kwargs) == LOCAL_KWARGS
    assert impl.kwargs["name"] == "srv"
    assert impl.kwargs["variable_supplier"]() == {"API_TOKEN": "SECRET-VALUE"}
    assert impl.kwargs["hidden_keys_supplier"]() == {"API_TOKEN"}
    assert impl.kwargs["overridable_keys_supplier"]() == {"base_url"}
    assert impl.kwargs["template_service"] is h.template_services[0]
    act_args, act_kwargs, act_log = h.activity_logs[0]
    assert act_args == () and set(act_kwargs) == {"on_append"}
    assert impl.kwargs["activity_log"] is act_log
    assert impl.registered == [_REAL_DECODE(TOOLS)]
    (thread,) = h.threads
    assert thread.ctor_args == () and set(thread.ctor_kwargs) == {"target", "args", "daemon"}
    assert thread.target is wp._run_uvicorn
    assert thread.daemon is True and thread.start_calls == 1
    assert thread.args[0] is impl
    assert thread.args[1:3] == ("10.0.0.5", 8123)
    assert thread.initial_stop_flag == {"stop": False, "server": None}
    sender = thread.args[4]
    sender(make_message("STARTED", pid=1, host="10.0.0.5", port=8123))
    assert conn.sent == [make_message("STARTED", pid=1, host="10.0.0.5", port=8123)]
    assert conn.lock_held == [True]
    assert _records(caplog) == [
        (
            logging.DEBUG,
            "mcp_worker_template_service_initialized server_type=local "
            "instance_id=- execution_id=-",
        ),
    ]


def test_ch2_start_defaults(h: Harness) -> None:
    conn = FakeConn(h, [_start()])

    assert wp.worker_main(conn) is None

    (impl,) = h.impls
    assert impl.kind == "local" and set(impl.kwargs) == LOCAL_KWARGS
    assert impl.kwargs["name"] == "pypost-mcp-worker"
    assert impl.kwargs["variable_supplier"]() == {}
    assert impl.kwargs["hidden_keys_supplier"]() == set()
    assert impl.kwargs["overridable_keys_supplier"]() == set()
    assert impl.registered == [[]]
    assert h.threads[0].args[1:3] == ("127.0.0.1", 0)
    assert conn.sent == []


def test_ch2_start_coerces_host_port_name(h: Harness) -> None:
    conn = FakeConn(h, [_start(host="", port="9001", name="", server_type="local")])

    assert wp.worker_main(conn) is None

    assert h.threads[0].args[1:3] == ("127.0.0.1", 9001)
    assert h.impls[0].kind == "local"
    assert h.impls[0].kwargs["name"] == "pypost-mcp-worker"


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        (
            {
                "upstream_url": "http://up:9000/mcp", "upstream_transport": "sse",
                "headers": {"X-Key": "v"}, "timeout": "12.5",
            },
            ("http://up:9000/mcp", "sse", {"X-Key": "v"}, 12.5),
        ),
        ({}, ("", "streamable_http", {}, 30.0)),
        (
            {"upstream_url": None, "upstream_transport": None, "headers": None, "timeout": 7},
            ("", None, {}, 7.0),
        ),
    ],
    ids=["explicit", "defaults", "none-values"],
)
def test_ch3_start_proxy_settings_order_and_no_register(
    h: Harness,
    caplog: pytest.LogCaptureFixture,
    fields: dict[str, Any],
    expected: tuple[Any, ...],
) -> None:
    message = _full_start(server_type="proxy", **fields)
    conn = FakeConn(h, [message])

    assert wp.worker_main(conn) is None

    assert h.events == SETUP + _start_events("proxy", register=False) + ["poll", "close"]
    (impl,) = h.impls
    assert impl.kind == "proxy" and impl.args == ()
    assert set(impl.kwargs) == PROXY_KWARGS
    got = tuple(impl.kwargs[k] for k in ("upstream_url", "upstream_transport", "headers"))
    assert got == expected[:3]
    assert type(impl.kwargs["timeout"]) is float and impl.kwargs["timeout"] == expected[3]
    if fields.get("headers"):
        assert impl.kwargs["headers"] is not message["headers"]
    assert impl.registered == []
    assert impl.kwargs["template_service"] is h.template_services[0]
    assert impl.kwargs["activity_log"] is h.activity_logs[0][2]
    assert impl.kwargs["variable_supplier"]() == {"API_TOKEN": "SECRET-VALUE"}
    assert h.threads[0].args[0] is impl and h.threads[0].start_calls == 1
    assert _records(caplog) == [
        (
            logging.DEBUG,
            "mcp_worker_template_service_initialized server_type=proxy "
            "instance_id=- execution_id=-",
        ),
    ]


def test_ch4_duplicate_start_ignored(h: Harness, caplog: pytest.LogCaptureFixture) -> None:
    conn = FakeConn(h, [_full_start(), _start(host="other", port=1, server_type="proxy")])

    assert wp.worker_main(conn) is None

    assert h.events == (
        SETUP + _start_events("local", register=True) + ["poll", "recv", "poll", "close"]
    )
    assert len(h.impls) == 1 and len(h.threads) == 1 and len(h.stores) == 1
    assert conn.sent == []
    assert len(_records(caplog)) == 1


# --- CH-5 .. CH-10: UPDATE_VARIABLES, UPDATE_TOOLS, HEARTBEAT -----------------------------


def test_ch5_update_variables_late_bound_suppliers(
    h: Harness, caplog: pytest.LogCaptureFixture
) -> None:
    seen: list[Any] = []

    def snapshot() -> None:
        kwargs = h.impls[0].kwargs
        seen.append(
            (
                kwargs["variable_supplier"](),
                kwargs["hidden_keys_supplier"](),
                kwargs["overridable_keys_supplier"](),
            )
        )

    update = make_message(
        "UPDATE_VARIABLES",
        variables={"x": "SECRET-X", "y": "SECRET-Y"},
        hidden_keys=["x"],
        overridable_keys=["y"],
    )
    conn = FakeConn(
        h, [_full_start(), Do(snapshot), update, Do(snapshot),
            make_message("UPDATE_VARIABLES"), Do(snapshot)],
    )

    assert wp.worker_main(conn) is None

    assert seen == [
        ({"API_TOKEN": "SECRET-VALUE"}, {"API_TOKEN"}, {"base_url"}),
        ({"x": "SECRET-X", "y": "SECRET-Y"}, {"x"}, {"y"}),
        ({}, set(), set()),
    ]
    ack = make_message("ACK", correlating="UPDATE_VARIABLES")
    assert conn.sent == [ack, ack]
    log_1 = (
        "log:DEBUG:mcp_worker_variables_updated variable_count=2 hidden_count=1 "
        "instance_id=- execution_id=-"
    )
    log_2 = (
        "log:DEBUG:mcp_worker_variables_updated variable_count=0 hidden_count=0 "
        "instance_id=- execution_id=-"
    )
    tail = h.events[h.events.index(log_1):]
    assert tail == [
        log_1, "send:ACK", "poll", "poll", "recv", log_2, "send:ACK", "poll", "poll", "close",
    ]
    assert len(h.stores) == 1
    messages = [m for _, m in _records(caplog)]
    assert all("SECRET" not in m for m in messages)


def test_ch5_supplier_results_are_fresh_copies(h: Harness) -> None:
    conn = FakeConn(h, [_full_start()])

    assert wp.worker_main(conn) is None

    kwargs = h.impls[0].kwargs
    for key in ("variable_supplier", "hidden_keys_supplier", "overridable_keys_supplier"):
        first = kwargs[key]()
        first.clear()
        assert kwargs[key]() != first, key


def test_ch6_updates_before_start_ignored(
    h: Harness, caplog: pytest.LogCaptureFixture
) -> None:
    conn = FakeConn(
        h,
        [
            make_message("UPDATE_VARIABLES", variables={"a": "1"}),
            make_message("UPDATE_TOOLS", tools=TOOLS),
            _heartbeat("n"),
        ],
    )

    assert wp.worker_main(conn) is None

    assert conn.sent == [_pong("n")]
    assert "decode_tools" not in h.events and "snapshot" not in h.events
    assert _records(caplog) == []
    assert conn.close_calls == 1


@pytest.mark.parametrize("server_type", ["local", "proxy"])
def test_ch7_update_tools_ack(h: Harness, server_type: str) -> None:
    conn = FakeConn(
        h, [_full_start(server_type=server_type), make_message("UPDATE_TOOLS", tools=TOOLS_2)]
    )

    assert wp.worker_main(conn) is None

    assert conn.sent == [make_message("ACK", correlating="UPDATE_TOOLS")]
    (impl,) = h.impls
    assert h.events.count("decode_tools") == 2
    if server_type == "local":
        assert impl.registered == [_REAL_DECODE(TOOLS), _REAL_DECODE(TOOLS_2)]
        handled = ["decode_tools", "register_tools", "send:ACK"]
    else:
        assert impl.registered == []
        handled = ["decode_tools", "send:ACK"]
    assert h.events[-len(handled) - 3:] == ["recv"] + handled + ["poll", "close"]


def test_ch7_update_tools_missing_tools_registers_empty(h: Harness) -> None:
    conn = FakeConn(h, [_full_start(), make_message("UPDATE_TOOLS")])

    assert wp.worker_main(conn) is None

    assert h.impls[0].registered[-1] == []
    assert conn.sent == [make_message("ACK", correlating="UPDATE_TOOLS")]


def test_ch8_update_tools_failure_logs_and_continues(
    h: Harness, caplog: pytest.LogCaptureFixture
) -> None:
    h.register_exc = {2: ValueError("bad tool SECRET")}
    conn = FakeConn(
        h, [_full_start(), make_message("UPDATE_TOOLS", tools=TOOLS_2), _heartbeat("after")]
    )

    assert wp.worker_main(conn) is None

    error = make_message("WORKER_ERROR", message="update_tools failed: ValueError")
    assert conn.sent == [error, _pong("after")]
    log = (
        "log:ERROR:mcp_worker_update_tools_failed "
        "instance_id=- execution_id=- error=ValueError"
    )
    assert h.events[h.events.index(log) - 1:h.events.index(log) + 2] == [
        "register_tools", log, "send:WORKER_ERROR",
    ]
    (record,) = [r for r in caplog.records if r.name == LOGGER_NAME and r.levelno >= 30]
    assert record.levelno == logging.ERROR and record.exc_info is None
    assert (
        record.getMessage()
        == "mcp_worker_update_tools_failed instance_id=- execution_id=- error=ValueError"
    )


def test_ch9_update_tools_ack_send_failure_inside_try(
    h: Harness, caplog: pytest.LogCaptureFixture
) -> None:
    conn = FakeConn(
        h,
        [_full_start(), make_message("UPDATE_TOOLS", tools=TOOLS_2), _heartbeat(5)],
        fail_send={"ACK": RuntimeError("pipe state")},
    )

    assert wp.worker_main(conn) is None

    error = make_message("WORKER_ERROR", message="update_tools failed: RuntimeError")
    assert [p["type"] for p in conn.attempts] == ["ACK", "WORKER_ERROR", "HEARTBEAT_PONG"]
    assert conn.sent == [error, _pong(5)]
    errors = [(lvl, m) for lvl, m in _records(caplog) if lvl >= logging.WARNING]
    assert errors == [
        (
            logging.ERROR,
            "mcp_worker_update_tools_failed instance_id=- execution_id=- error=RuntimeError",
        )
    ]


def test_ch10_heartbeat_before_start(h: Harness, caplog: pytest.LogCaptureFixture) -> None:
    conn = FakeConn(h, [_heartbeat("n-1"), make_message("HEARTBEAT"), IDLE, _heartbeat(0)])

    assert wp.worker_main(conn) is None

    assert conn.sent == [_pong("n-1"), _pong(None), _pong(0)]
    assert conn.lock_held == [True, True, True]
    assert _records(caplog) == []
    assert h.impls == [] and h.threads == []


# --- CH-11: STOP ---------------------------------------------------------------------------


def test_ch11_stop_before_start(h: Harness, caplog: pytest.LogCaptureFixture) -> None:
    conn = FakeConn(h, [make_message("STOP"), _heartbeat("unread")])

    assert wp.worker_main(conn) is None

    assert h.events == SETUP + ["poll", "recv", "send:EXITED", "close"]
    assert conn.sent == [make_message("EXITED")]
    assert conn.script == [_heartbeat("unread")]
    assert _records(caplog) == []


def test_ch11_stop_after_start_without_server(h: Harness) -> None:
    conn = FakeConn(h, [_full_start(), make_message("STOP"), _heartbeat("unread")])

    assert wp.worker_main(conn) is None

    (thread,) = h.threads
    assert thread.join_timeouts == [1.5]
    assert thread.args[3] == {"stop": True, "server": None}
    assert h.events[-5:] == ["poll", "recv", "join:1.5", "send:EXITED", "close"]
    assert conn.sent == [make_message("EXITED")]
    assert len(conn.script) == 1


def test_ch11_stop_after_start_with_server(h: Harness) -> None:
    server = FakeServer()

    def hook(impl: Any, host: str, port: int, stop_flag: dict[str, Any], send: Any) -> None:
        stop_flag["server"] = server
        send(make_message("STARTED", pid=7, host=host, port=port))

    h.run_target_on_start = True
    h.uvicorn_hook = hook
    conn = FakeConn(h, [_full_start(), IDLE, make_message("STOP"), _heartbeat("unread")])

    assert wp.worker_main(conn) is None

    (thread,) = h.threads
    stop_flag = thread.args[3]
    assert stop_flag["stop"] is True and stop_flag["server"] is server
    assert server.should_exit is True
    assert thread.join_timeouts == [1.5]
    assert h.events[-9:] == [
        "thread_start", "run_uvicorn", "send:STARTED", "poll", "poll", "recv",
        "join:1.5", "send:EXITED", "close",
    ]
    assert conn.sent == [
        make_message("STARTED", pid=7, host="10.0.0.5", port=8123),
        make_message("EXITED"),
    ]
    assert conn.script == [_heartbeat("unread")]


# --- CH-12, CH-13: version gate, ignored messages ------------------------------------------


def test_ch12_version_rejected_before_start(
    h: Harness, caplog: pytest.LogCaptureFixture
) -> None:
    conn = FakeConn(h, [{"v": 99, "type": "START"}, _heartbeat("unread")])

    assert wp.worker_main(conn) is None

    text = f"Incompatible IPC protocol version: {V99_ERROR}"
    assert conn.sent == [make_message("START_FAILED", message=text)]
    assert conn.script == [_heartbeat("unread")]
    assert h.events[-2:] == ["send:START_FAILED", "close"]
    assert h.impls == [] and h.threads == [] and h.stores == []
    assert _records(caplog) == [
        (
            logging.WARNING,
            "mcp_worker_ipc_version_rejected received_v=99 supported=frozenset({1}) "
            f"error={V99_ERROR}",
        ),
    ]


def test_ch12_version_rejected_after_start_continues(
    h: Harness, caplog: pytest.LogCaptureFixture
) -> None:
    conn = FakeConn(
        h,
        [_full_start(), {"v": 99, "type": "HEARTBEAT"}, {"type": "STOP"}, _heartbeat("ok")],
    )

    assert wp.worker_main(conn) is None

    assert conn.sent == [
        make_message("WORKER_ERROR", message=f"Incompatible IPC protocol version: {V99_ERROR}"),
        make_message("WORKER_ERROR", message=f"Incompatible IPC protocol version: {NO_V_ERROR}"),
        _pong("ok"),
    ]
    warnings = [m for lvl, m in _records(caplog) if lvl == logging.WARNING]
    assert warnings == [
        "mcp_worker_ipc_version_rejected received_v=99 supported=frozenset({1}) "
        f"error={V99_ERROR}",
        "mcp_worker_ipc_version_rejected received_v=None supported=frozenset({1}) "
        f"error={NO_V_ERROR}",
    ]
    assert h.threads[0].join_timeouts == []


@pytest.mark.parametrize(
    "item",
    [
        {"v": 1, "type": "BOGUS"},
        {"v": 1},
        {"v": 1, "type": None},
        make_message("ACK", correlating="START"),
        make_message("EXITED"),
        None,
        ["v", 1, "type", "STOP"],
        "STOP",
        ("STOP",),
    ],
    ids=["unknown", "missing", "none-type", "ack", "exited", "none", "list", "str", "tuple"],
)
def test_ch13_unknown_and_non_dict_ignored(
    h: Harness, caplog: pytest.LogCaptureFixture, item: Any
) -> None:
    conn = FakeConn(h, [item, _heartbeat("next")])

    assert wp.worker_main(conn) is None

    assert conn.sent == [_pong("next")]
    assert _records(caplog) == []
    assert h.events == SETUP + [
        "poll", "recv", "poll", "recv", "send:HEARTBEAT_PONG", "poll", "close",
    ]


# --- CH-14 .. CH-16, CH-22: DEBUG opcodes ---------------------------------------------------


@pytest.mark.parametrize("env", [None, "true", "0", " 1", "11"])
@pytest.mark.parametrize("opcode", ["DEBUG_ABORT", "DEBUG_HANG"])
def test_ch14_debug_opcode_rejected_without_env(
    h: Harness,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    opcode: str,
    env: Optional[str],
) -> None:
    if env is not None:
        monkeypatch.setenv(DEBUG_ENV, env)
    conn = FakeConn(h, [{"v": 1, "type": opcode}, _heartbeat("next")])

    assert wp.worker_main(conn) is None

    assert conn.sent == [_pong("next")]
    assert h.exit_codes == [] and h.sleep_calls == []
    assert _records(caplog) == [(logging.WARNING, REJECTED + opcode)]


def test_ch15_debug_abort_allowed_exits(
    h: Harness, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(DEBUG_ENV, "1")
    conn = FakeConn(h, [make_message("DEBUG_ABORT"), _heartbeat("unread")])

    with pytest.raises(AbortCalled) as excinfo:
        wp.worker_main(conn)

    assert excinfo.value.code == 1
    assert h.exit_codes == [1]
    assert conn.attempts == []
    assert conn.script == [_heartbeat("unread")]
    assert _records(caplog) == []
    assert h.events == SETUP + ["poll", "recv", "os_exit:1", "close"]


def test_ch16_debug_hang_never_reads_again(
    h: Harness, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(DEBUG_ENV, "1")
    h.hang_sleeps_before_raise = 2
    conn = FakeConn(h, [_full_start(), make_message("DEBUG_HANG"), make_message("STOP")])

    with pytest.raises(HangSlept):
        wp.worker_main(conn)

    assert h.sleep_calls == [3600, 3600, 3600]
    assert h.events[-6:] == [
        "poll", "recv", "sleep:3600", "sleep:3600", "sleep:3600", "close",
    ]
    assert conn.script == [make_message("STOP")]
    assert conn.attempts == []
    assert h.threads[0].join_timeouts == []
    assert [lvl for lvl, _ in _records(caplog)] == [logging.DEBUG]
    assert conn.close_calls == 1


def test_ch22_debug_env_read_per_message_abort(
    h: Harness, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    h.exit_returns = True
    monkeypatch.setenv(DEBUG_ENV, "1")
    conn = FakeConn(
        h,
        [
            make_message("DEBUG_ABORT"),
            Do(lambda: monkeypatch.delenv(DEBUG_ENV)),
            make_message("DEBUG_ABORT"),
            _heartbeat("after"),
        ],
    )

    assert wp.worker_main(conn) is None

    assert h.exit_codes == [1]
    assert conn.sent == [_pong("after")]
    assert _records(caplog) == [(logging.WARNING, REJECTED + "DEBUG_ABORT")]


def test_ch22_debug_env_read_per_message_hang(
    h: Harness, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    conn = FakeConn(
        h,
        [
            make_message("DEBUG_HANG"),
            Do(lambda: monkeypatch.setenv(DEBUG_ENV, "1")),
            make_message("DEBUG_HANG"),
            make_message("STOP"),
        ],
    )

    with pytest.raises(HangSlept):
        wp.worker_main(conn)

    assert _records(caplog) == [(logging.WARNING, REJECTED + "DEBUG_HANG")]
    assert h.sleep_calls == [3600]
    assert conn.script == [make_message("STOP")]
    assert conn.attempts == []


# --- CH-17 .. CH-19: exits, fatal path, close ----------------------------------------------


@pytest.mark.parametrize(
    "script",
    [
        [Fail(EOFError("eof"))],
        [Fail(OSError("closed"))],
        [Fail(BrokenPipeError("pipe"))],
        [Fail(EOFError("eof"), on="recv")],
        [Fail(OSError("closed"), on="recv")],
        [Fail(BrokenPipeError("pipe"), on="recv")],
        [IDLE, IDLE],
    ],
    ids=["poll-eof", "poll-os", "poll-pipe", "recv-eof", "recv-os", "recv-pipe", "idle-eof"],
)
def test_ch17_receive_errors_exit_normally(
    h: Harness, caplog: pytest.LogCaptureFixture, script: list[Any]
) -> None:
    tail = [] if script[0] is IDLE else [_heartbeat("unread")]
    conn = FakeConn(h, [_heartbeat("first")] + script + tail)

    assert wp.worker_main(conn) is None

    assert conn.sent == [_pong("first")]
    assert _records(caplog) == []
    assert conn.close_calls == 1
    assert set(conn.poll_timeouts) == {0.2}
    assert conn.script == tail


@pytest.mark.parametrize("on", ["recv", "poll"])
def test_ch18_fatal_receive_error(
    h: Harness, caplog: pytest.LogCaptureFixture, on: str
) -> None:
    boom = RuntimeError("boom")
    conn = FakeConn(h, [Fail(boom, on=on), _heartbeat("unread")])

    with pytest.raises(RuntimeError) as excinfo:
        wp.worker_main(conn)

    assert excinfo.value is boom
    assert conn.sent == [make_message("WORKER_ERROR", message="fatal worker error")]
    (record,) = [r for r in caplog.records if r.name == LOGGER_NAME]
    assert record.levelno == logging.ERROR and record.getMessage() == "mcp_worker_fatal"
    assert record.exc_info is not None and record.exc_info[1] is boom
    assert h.events[-3:] == ["log:ERROR:mcp_worker_fatal", "send:WORKER_ERROR", "close"]
    assert conn.close_calls == 1


def test_ch18_fatal_impl_constructor_error(
    h: Harness, caplog: pytest.LogCaptureFixture
) -> None:
    boom = ValueError("ctor")
    h.impl_init_exc = boom
    conn = FakeConn(h, [_full_start(), _heartbeat("unread")])

    with pytest.raises(ValueError) as excinfo:
        wp.worker_main(conn)

    assert excinfo.value is boom
    assert h.threads == []
    assert conn.sent == [make_message("WORKER_ERROR", message="fatal worker error")]
    assert [m for _, m in _records(caplog)][-1] == "mcp_worker_fatal"
    assert conn.close_calls == 1


@pytest.mark.parametrize(
    "send_exc", [RuntimeError("send"), BrokenPipeError("pipe")], ids=["runtime", "pipe"]
)
def test_ch18_fatal_reply_send_error_swallowed(
    h: Harness, caplog: pytest.LogCaptureFixture, send_exc: BaseException
) -> None:
    boom = RuntimeError("boom")
    conn = FakeConn(
        h, [Fail(boom, on="recv")], fail_send={"WORKER_ERROR": send_exc}
    )

    with pytest.raises(RuntimeError) as excinfo:
        wp.worker_main(conn)

    assert excinfo.value is boom
    assert [p["type"] for p in conn.attempts] == ["WORKER_ERROR"]
    assert conn.sent == []
    assert [m for _, m in _records(caplog)] == ["mcp_worker_fatal"]
    assert conn.close_calls == 1


def test_ch19_keyboard_interrupt_skips_fatal_handler(
    h: Harness, caplog: pytest.LogCaptureFixture
) -> None:
    conn = FakeConn(h, [Fail(KeyboardInterrupt(), on="recv")])

    with pytest.raises(KeyboardInterrupt):
        wp.worker_main(conn)

    assert conn.attempts == []
    assert _records(caplog) == []
    assert conn.close_calls == 1


@pytest.mark.parametrize("close_exc", [OSError("close"), RuntimeError("close")])
def test_ch19_close_error_swallowed(
    h: Harness, caplog: pytest.LogCaptureFixture, close_exc: BaseException
) -> None:
    conn = FakeConn(h, [make_message("STOP")], close_exc=close_exc)

    assert wp.worker_main(conn) is None

    assert conn.close_calls == 1
    assert conn.sent == [make_message("EXITED")]
    assert _records(caplog) == []


def test_ch19_close_error_swallowed_on_fatal_path(h: Harness) -> None:
    boom = RuntimeError("boom")
    conn = FakeConn(h, [Fail(boom, on="recv")], close_exc=OSError("close"))

    with pytest.raises(RuntimeError) as excinfo:
        wp.worker_main(conn)

    assert excinfo.value is boom and conn.close_calls == 1


# --- CH-20, CH-21: sender, lock, setup ------------------------------------------------------


@pytest.mark.parametrize(
    "exc", [BrokenPipeError("pipe"), OSError("os"), EOFError("eof")], ids=["pipe", "os", "eof"]
)
def test_ch20_swallowed_send_errors_continue(
    h: Harness, caplog: pytest.LogCaptureFixture, exc: BaseException
) -> None:
    conn = FakeConn(
        h, [_heartbeat(1), _heartbeat(2)], fail_send={"HEARTBEAT_PONG": exc}
    )

    assert wp.worker_main(conn) is None

    assert [p["nonce"] for p in conn.attempts] == [1, 2]
    assert conn.sent == [_pong(2)]
    assert _records(caplog) == []
    assert conn.close_calls == 1


def test_ch20_type_error_from_send_is_fatal(
    h: Harness, caplog: pytest.LogCaptureFixture
) -> None:
    boom = TypeError("not picklable")
    conn = FakeConn(h, [_heartbeat(1), _heartbeat(2)], fail_send={"HEARTBEAT_PONG": boom})

    with pytest.raises(TypeError) as excinfo:
        wp.worker_main(conn)

    assert excinfo.value is boom
    assert conn.sent == [make_message("WORKER_ERROR", message="fatal worker error")]
    assert conn.script == [_heartbeat(2)]
    assert [m for _, m in _records(caplog)] == ["mcp_worker_fatal"]
    assert conn.close_calls == 1


def test_ch20_one_lock_shared_by_loop_uvicorn_and_activity_log(h: Harness) -> None:
    entry = McpActivityEntry.new_list_tools(3)

    def hook(impl: Any, host: str, port: int, stop_flag: dict[str, Any], send: Any) -> None:
        send(make_message("STARTED", pid=7, host=host, port=port))

    h.run_target_on_start = True
    h.uvicorn_hook = hook
    conn = FakeConn(
        h,
        [
            _full_start(),
            Do(lambda: h.impls[0].kwargs["activity_log"].append(entry)),
            _heartbeat("hb"),
        ],
    )

    assert wp.worker_main(conn) is None

    assert len(h.locks) == 1
    assert h.uvicorn_calls == [h.threads[0].args]
    assert conn.sent == [
        make_message("STARTED", pid=7, host="10.0.0.5", port=8123),
        make_message("ACTIVITY_RECORDED", entry=encode_activity_entry(entry)),
        _pong("hb"),
    ]
    assert conn.lock_held == [True, True, True]
    assert not h.locks[0].locked()


def test_ch20_lock_released_after_swallowed_send_error(h: Harness) -> None:
    conn = FakeConn(h, [_heartbeat(1), _heartbeat(2)], fail_send={"HEARTBEAT_PONG": OSError()})

    assert wp.worker_main(conn) is None

    assert conn.lock_held == [True, True]
    assert len(h.locks) == 1 and not h.locks[0].locked()


def test_ch21_basic_config_first(h: Harness) -> None:
    conn = FakeConn(h, [])

    assert wp.worker_main(conn) is None

    assert h.basic_config_calls == [((), {"level": logging.WARNING})]
    assert h.events == ["basicConfig", "lock", "poll", "close"]
    assert conn.poll_timeouts == [0.2]
