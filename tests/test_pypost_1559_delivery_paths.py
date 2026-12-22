"""PYPOST-1559: trailing-slash rules across the real GUI and MCP variable paths.

The variables mapping is never built by hand here: it crosses the real Qt signal between
``EnvPresenter`` and ``TabsPresenter``, the environment snapshot, or the MCP server.
"""
from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from pypost.core.mcp_server_impl import MCPServerImpl
from pypost.core.template_service import TemplateService
from pypost.models.models import Environment, RequestData
from pypost.models.settings import AppSettings
from pypost.ui.presenters.env_presenter import EnvPresenter
from pypost.ui.presenters.tabs_presenter import RequestTab, TabsPresenter
from tests.helpers.process_until import process_until
from tests.helpers.qt_widget_dispose import dispose_qt_root
from tests.test_pypost_1559_trailing_slash import (
    BLANK_EVENT,
    HOST,
    REFUSAL_MESSAGE,
    capture_pypost_logs,
    make_session,
    sent_urls,
)

pytestmark = pytest.mark.timeout(60)

WAIT_MS = 10_000
NESTED_BLANK = "{{host}}/users/{{blank}}"
SERVICE_DETAIL = "retries_attempted: 0"
SERVICE_EVENT = "request_execution_failed"


@pytest.fixture
def session() -> Iterator[MagicMock]:
    """Replace the transport session of every HTTP client created by the application."""
    double = make_session()
    with patch("pypost.core.http_client.create_abortable_session", return_value=double):
        yield double


@dataclass
class _Gui:
    """Environment and tabs presenters joined by the signals the main window connects."""

    env: EnvPresenter
    tabs: TabsPresenter
    tab: RequestTab
    environment: Environment
    mcp_manager: MagicMock
    session: MagicMock
    error_dialog: MagicMock  # opened only for unexpected worker errors

    def send(self, url: str, post_script: str = "") -> list[str]:
        """Send from the tab, wait for its terminal event, and return the logged events."""
        finished: list[bool] = []
        connection = self.tabs.request_executed.connect(lambda: finished.append(True))
        request = RequestData(method="GET", url=url, post_script=post_script)
        try:
            with capture_pypost_logs(logging.INFO) as records:
                self.tab.request_editor.send_requested.emit(request)
                worker = self.tab.worker
                process_until(
                    lambda: bool(finished) or self.error_dialog.called,
                    timeout_ms=WAIT_MS,
                )
                if worker is not None and shiboken6.isValid(worker):
                    assert worker.wait(WAIT_MS)
        finally:
            self.tabs.request_executed.disconnect(connection)
        self.error_dialog.assert_not_called()
        return [record.getMessage().split()[0] for record in records]


@pytest.fixture
def gui(qapp: QApplication, session: MagicMock) -> Iterator[_Gui]:
    environment = Environment(
        name="Dev",
        variables={
            "host": HOST,
            "base": f"{HOST}/api/",
            "blank": "",
            "link": NESTED_BLANK,
        },
    )
    storage = MagicMock()
    storage.load_environments.return_value = [environment]
    settings = AppSettings(env_encryption_enabled=False)
    mcp_manager = MagicMock()
    env = EnvPresenter(storage, MagicMock(), mcp_manager, settings, lambda: [], MagicMock())
    request_manager = MagicMock()
    request_manager.find_request.return_value = None
    tabs = TabsPresenter(request_manager, MagicMock(), settings, metrics=MagicMock())
    env.env_variables_changed.connect(tabs.on_env_variables_changed)
    tabs.env_update_accepted.connect(
        lambda sequence, variables: env.on_env_update(variables, sequence),
        Qt.ConnectionType.QueuedConnection,
    )
    env.environment_update_disposition.connect(tabs.record_env_update_disposition)
    try:
        with patch(
            "pypost.ui.presenters.tabs_presenter_worker.show_request_error"
        ) as error_dialog:
            tabs.add_new_tab(RequestData(method="GET", url=HOST), save_state=False)
            tab = tabs.widget.widget(0)
            assert isinstance(tab, RequestTab)
            env.load_environments()
            env.select_environment_index(1)
            yield _Gui(env, tabs, tab, environment, mcp_manager, session, error_dialog)
    finally:
        tabs.teardown(timeout_ms=5_000)
        env.teardown(timeout_ms=5_000)
        dispose_qt_root(tabs.widget, qapp)
        dispose_qt_root(env.widget, qapp)


def _assert_gui_refuses(gui: _Gui, url: str) -> None:
    sent_before = sent_urls(gui.session)
    events = gui.send(url)
    assert sent_urls(gui.session) == sent_before
    shown = json.loads(gui.tab.response_view.body_view.toPlainText())
    assert shown == {"error": REFUSAL_MESSAGE, "detail": SERVICE_DETAIL}
    assert events.count(BLANK_EVENT) == 1
    assert events.count(SERVICE_EVENT) == 1


def test_gui_signal_path_sends_value_with_trailing_slash(gui: _Gui) -> None:
    gui.send("{{base}}")
    assert sent_urls(gui.session) == [f"{HOST}/api/"]


def test_gui_signal_path_refuses_nested_blank(gui: _Gui) -> None:
    _assert_gui_refuses(gui, "{{link}}")


@pytest.mark.parametrize(
    "script",
    [
        pytest.param("pypost.env.set('token', 'abc')", id="sets-a-variable"),
        pytest.param("  \n", id="whitespace-only"),
    ],
)
def test_script_update_does_not_hide_nested_blank(gui: _Gui, script: str) -> None:
    gui.send("{{host}}/users", post_script=script)
    assert sent_urls(gui.session) == [f"{HOST}/users"]
    if script.strip():
        # The update crossed RequestWorker.env_update and reached the environment.
        assert gui.environment.variables["token"] == "abc"

    assert gui.environment.variables["link"] == NESTED_BLANK
    _assert_gui_refuses(gui, "{{link}}")


def _call_tool(
    url: str,
    variables: dict[str, str],
    arguments: dict[str, Any] | None = None,
    overridable: tuple[str, ...] = (),
    *,
    variable_supplier: Any = None,
) -> tuple[dict[str, Any], list[str]]:
    """Call one MCP tool on a real server; return its payload and the logged events."""
    server = MCPServerImpl(
        metrics=MagicMock(),
        template_service=TemplateService(),
        variable_supplier=variable_supplier or (lambda: dict(variables)),
        overridable_keys_supplier=lambda: set(overridable),
    )
    server.register_tools(
        [RequestData(name="users", method="GET", url=url, expose_as_mcp=True)]
    )
    with capture_pypost_logs(logging.INFO) as records:
        content = asyncio.run(
            asyncio.wait_for(server.call_tool("users", arguments or {}), timeout=10)
        )
    return json.loads(content[0].text), [r.getMessage().split()[0] for r in records]


def _assert_tool_refused(
    session: MagicMock, payload: dict[str, Any], events: list[str]
) -> None:
    session.request.assert_not_called()
    assert payload["error"] is True
    assert payload["status"] == 0
    assert payload["error_category"] == "template"
    assert payload["error_message"] == REFUSAL_MESSAGE
    assert payload["error_detail"] == SERVICE_DETAIL
    assert events.count(BLANK_EVENT) == 1
    assert events.count(SERVICE_EVENT) == 1


@pytest.mark.parametrize(
    ("url", "arguments", "expected"),
    [
        pytest.param(f"{HOST}/api/users/", {}, f"{HOST}/api/users/", id="row1"),
        pytest.param("{{host}}/users/{{id}}/", {}, f"{HOST}/users/42/", id="row5"),
        pytest.param(
            "{{host}}/users/{{ mcp.request.user }}/",
            {"user": "7"},
            f"{HOST}/users/7/",
            id="row5-tool-argument",
        ),
    ],
)
def test_mcp_path_sends_typed_trailing_slash(
    session: MagicMock, url: str, arguments: dict[str, Any], expected: str
) -> None:
    payload, _events = _call_tool(url, {"host": HOST, "id": "42"}, arguments)
    assert sent_urls(session) == [expected]
    assert payload["status"] == 200
    assert payload["error"] is False


@pytest.mark.parametrize(
    ("url", "variables", "arguments", "overridable"),
    [
        pytest.param(
            "{{link}}", {"host": HOST, "blank": "", "link": NESTED_BLANK}, {}, (), id="row24"
        ),
        pytest.param(
            "{{link}}",
            {"host": HOST, "id": "42", "link": "{{host}}/users/{{id}}"},
            {"id": ""},
            ("id",),
            id="override-blanks-nested-variable",
        ),
        pytest.param(
            "{{host}}/users/{{ mcp.request.user }}",
            {"host": HOST},
            {"user": ""},
            (),
            id="blank-tool-argument",
        ),
    ],
)
def test_mcp_path_refuses_nested_blank(
    session: MagicMock,
    url: str,
    variables: dict[str, str],
    arguments: dict[str, Any],
    overridable: tuple[str, ...],
) -> None:
    payload, events = _call_tool(url, variables, arguments, overridable)
    _assert_tool_refused(session, payload, events)


@pytest.mark.parametrize(
    ("variables", "arguments"),
    [
        pytest.param({"q": "42"}, {"q": "#{{blank}}"}, id="fragment-override"),
        pytest.param({"q": "42"}, {"q": "?a={{blank}}"}, id="query-override"),
        pytest.param(
            {"q": "#{{anchor}}", "anchor": "top"}, {"anchor": ""}, id="blank-anchor-override"
        ),
    ],
)
def test_mcp_override_with_query_or_fragment_mark_is_refused(
    session: MagicMock, variables: dict[str, str], arguments: dict[str, str]
) -> None:
    payload, events = _call_tool(
        "{{host}}/users/{{q}}",
        {"host": HOST, "blank": "", **variables},
        arguments,
        tuple(arguments),
    )
    assert events.count("mcp_env_override_applied") == 1
    _assert_tool_refused(session, payload, events)


def test_gui_snapshot_to_mcp_path_refuses_nested_blank(gui: _Gui) -> None:
    supplier = gui.mcp_manager.set_variable_supplier.call_args.args[0]
    assert supplier()["link"] == f"{HOST}/users/"
    payload, events = _call_tool("{{link}}", {}, variable_supplier=supplier)
    _assert_tool_refused(gui.session, payload, events)
