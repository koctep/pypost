"""Offscreen Qt and service tests for GUI HTTP execution_id propagation (PYPOST-1743)."""

from __future__ import annotations

import logging
import re
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import MagicMock

import pytest
import shiboken6
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

from pypost.core.execution_context import execution_context, get_execution_id
from pypost.core.http_client import HTTPClient
from pypost.core.qt.worker import RequestWorker
from pypost.core.request_service import RequestService
from pypost.models.errors import ErrorCategory, ExecutionError
from pypost.models.models import RequestData
from pypost.models.retry import RetryPolicy
from pypost.models.settings import AppSettings
from pypost.ui.presenters.tabs_presenter import RequestTab, TabsPresenter
from pypost.ui.widgets.new_tab_protocol_picker import TabProtocol
from tests.helpers.process_until import process_until
from tests.helpers.qt_widget_dispose import dispose_qt_root

pytestmark = pytest.mark.timeout(30)

_HEX_EID_RE = re.compile(r"(?:^|\s)execution_id=([0-9a-f]{16})(?:\s|$)")
_RAW_EID_RE = re.compile(r"(?:^|\s)execution_id=(\S+)")

_LOGGER_TABS_PRESENTER = "pypost.ui.presenters.tabs_presenter"
_LOGGER_TABS_WORKER = "pypost.ui.presenters.tabs_presenter_worker"
_LOGGER_WORKER = "pypost.core.qt.worker"
_LOGGER_SERVICE = "pypost.core.request_service"
_LOGGER_HTTP_CLIENT = "pypost.core.http_client"


class _LoopbackHTTPServer(ThreadingHTTPServer):
    """Local loopback HTTP stub supporting /ok, /slow, /flaky, and /sse endpoints."""

    daemon_threads = True

    def __init__(self, server_address: tuple[str, int], handler_cls) -> None:
        super().__init__(server_address, handler_cls)
        self.slow_arrived = threading.Event()
        self.release_slow = threading.Event()
        self.flaky_calls = 0
        self._flaky_lock = threading.Lock()


class _LoopbackHandler(BaseHTTPRequestHandler):
    server: _LoopbackHTTPServer

    def do_GET(self) -> None:
        if self.path == "/ok":
            self._send_json(200, b'{"ok": true}')
            return
        if self.path == "/slow":
            self.server.slow_arrived.set()
            self.server.release_slow.wait(timeout=5.0)
            self._send_json(200, b'{"slow": true}')
            return
        if self.path == "/flaky":
            with self.server._flaky_lock:
                self.server.flaky_calls += 1
                attempt = self.server.flaky_calls
            if attempt == 1:
                self._send_json(503, b'{"error": "unavailable"}')
            else:
                self._send_json(200, b'{"recovered": true}')
            return
        if self.path == "/sse":
            self._send_sse(b"data: ping\n\n")
            return
        self._send_json(404, b'{"error": "not_found"}')

    def _send_sse(self, body: bytes) -> None:
        self._send_response(200, "text/event-stream", body)

    def _send_json(self, status_code: int, body: bytes) -> None:
        self._send_response(status_code, "application/json", body)

    def _send_response(self, status_code: int, content_type: str, body: bytes) -> None:
        try:
            self.send_response(status_code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            return

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


@contextmanager
def _loopback_http_server() -> Iterator[tuple[_LoopbackHTTPServer, str]]:
    server = _LoopbackHTTPServer(("127.0.0.1", 0), _LoopbackHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server, f"http://127.0.0.1:{port}"
    finally:
        server.release_slow.set()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5.0)


class _FakeRequestManager:
    def __init__(self) -> None:
        self.collections: list = []

    def find_request(self, _req_id: str):
        return None

    def get_collections(self) -> list:
        return self.collections

    def save_request(self, _req, _col_id: str) -> None:
        return None


class _FakeStateManager:
    def __init__(self) -> None:
        self._open_tabs: list[str] = []
        self._expanded: list[str] = []
        self.settings = AppSettings()

    def get_open_tabs(self) -> list[str]:
        return list(self._open_tabs)

    def set_open_tabs(self, ids: list[str]) -> None:
        self._open_tabs = list(ids)

    def get_expanded_collections(self) -> list[str]:
        return list(self._expanded)

    def set_expanded_collections(self, ids: list[str]) -> None:
        self._expanded = list(ids)


class _RecordingHistoryManager:
    def __init__(self) -> None:
        self.entries: list = []

    def append(self, entry) -> None:
        self.entries.append(entry)


def _make_request(url: str, req_id: str = "req-1") -> RequestData:
    return RequestData(id=req_id, name="Correlation Test", method="GET", url=url)


def _make_presenter_with_tab(
    request_data: RequestData,
    *,
    history_manager: _RecordingHistoryManager | None = None,
) -> tuple[TabsPresenter, RequestTab]:
    presenter = TabsPresenter(
        _FakeRequestManager(),
        _FakeStateManager(),
        AppSettings(),
        metrics=MagicMock(),
        history_manager=history_manager,
        protocol_picker=lambda *_a, **_k: TabProtocol.HTTP,
    )
    presenter.add_new_tab(request_data, save_state=False)
    tab = presenter.widget.widget(0)
    assert isinstance(tab, RequestTab)
    return presenter, tab


def _drain_deferred_deletes(qapp: QApplication) -> None:
    """Drain queued DeferredDelete events so worker.deleteLater() completes promptly."""
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qapp.processEvents()


def _teardown_presenter(presenter: TabsPresenter, qapp: QApplication) -> None:
    """Fence presenter workers and dispose its top-level Qt widget cleanly."""
    presenter.teardown(timeout_ms=5_000)
    dispose_qt_root(presenter.widget, qapp)


class _IsolatedLogCaptureHandler(logging.Handler):
    """In-memory handler that captures formatted records without propagating to root."""

    def __init__(self, level: int) -> None:
        super().__init__(level)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        record.message = record.getMessage()
        self.records.append(record)


@contextmanager
def _capture_isolated_logs(
    logger_name: str,
    *,
    level: int = logging.ERROR,
) -> Iterator[list[logging.LogRecord]]:
    """Capture logs on one logger with propagation disabled to avoid CI pytest.log drift."""
    target_logger = logging.getLogger(logger_name)
    handler = _IsolatedLogCaptureHandler(level)
    previous_propagate = target_logger.propagate
    previous_level = target_logger.level
    target_logger.addHandler(handler)
    target_logger.propagate = False
    if previous_level == logging.NOTSET or previous_level > level:
        target_logger.setLevel(level)
    try:
        yield handler.records
    finally:
        target_logger.removeHandler(handler)
        target_logger.propagate = previous_propagate
        target_logger.setLevel(previous_level)


def _is_worker_done(worker: RequestWorker | None, native_finished: list[bool]) -> bool:
    if native_finished or worker is None or not shiboken6.isValid(worker):
        return True
    try:
        return worker.isFinished() or not worker.isRunning()
    except RuntimeError:
        return True


def _cleanup_worker(worker: RequestWorker | None) -> None:
    if worker is None or not shiboken6.isValid(worker):
        return
    try:
        if worker.isRunning():
            worker.stop()
            if shiboken6.isValid(worker):
                worker.wait(5_000)
    except RuntimeError:
        return


def _run_gui_send(
    presenter: TabsPresenter,
    tab: RequestTab,
    request_data: RequestData,
    qapp: QApplication,
) -> None:
    executed: list[bool] = []
    native_finished: list[bool] = []

    def _on_executed() -> None:
        executed.append(True)

    presenter.request_executed.connect(_on_executed)
    worker: RequestWorker | None = None
    try:
        tab.request_editor.send_requested.emit(request_data)
        worker = tab.worker
        assert worker is not None
        worker.finished.connect(lambda: native_finished.append(True))
        process_until(
            lambda: (
                bool(executed)
                and tab.worker is None
                and _is_worker_done(worker, native_finished)
            ),
            timeout_ms=5_000,
        )
    finally:
        presenter.request_executed.disconnect(_on_executed)
        _cleanup_worker(worker)
        _drain_deferred_deletes(qapp)


def _extract_hex_execution_id(message: str) -> str | None:
    match = _HEX_EID_RE.search(message)
    return match.group(1) if match else None


def _extract_raw_execution_id(message: str) -> str | None:
    match = _RAW_EID_RE.search(message)
    return match.group(1) if match else None


def _assert_correlated_events(
    records: list[logging.LogRecord],
    expected_events: list[tuple[str, str]],
) -> tuple[str, set[str]]:
    extracted_ids: set[str] = set()
    components_seen: set[str] = set()

    for logger_name, event_name in expected_events:
        matched = [
            record
            for record in records
            if record.name == logger_name and event_name in record.message
        ]
        assert matched, f"Expected log event {event_name!r} on logger {logger_name!r}"
        for record in matched:
            eid = _extract_hex_execution_id(record.message)
            assert eid is not None, (
                f"Expected 16-hex execution_id on {logger_name} {event_name!r}; "
                f"got: {record.message!r}"
            )
            extracted_ids.add(eid)
        components_seen.add(logger_name)

    assert len(extracted_ids) == 1, (
        f"Expected identical execution_id across all components, got: {sorted(extracted_ids)}"
    )
    single_eid = next(iter(extracted_ids))
    assert re.fullmatch(r"[0-9a-f]{16}", single_eid) is not None
    return single_eid, components_seen


def test_gui_send_propagates_identical_execution_id_across_chain(qapp, caplog) -> None:
    """Real GUI send carries one 16-hex execution_id across all 5 HTTP-chain components."""
    with _loopback_http_server() as (_server, base_url):
        request_data = _make_request(f"{base_url}/ok")
        history_manager = _RecordingHistoryManager()
        presenter, tab = _make_presenter_with_tab(
            request_data,
            history_manager=history_manager,
        )
        try:
            with caplog.at_level(logging.DEBUG, logger="pypost"):
                _run_gui_send(presenter, tab, request_data, qapp)

            assert len(history_manager.entries) == 1
            assert tab.response_view.status_label.text() == "Status: 200"

            expected_events = [
                (_LOGGER_TABS_PRESENTER, "request_send_initiated"),
                (_LOGGER_WORKER, "worker_run_started"),
                (_LOGGER_WORKER, "worker_run_completed"),
                (_LOGGER_SERVICE, "retry_policy_resolved"),
                (_LOGGER_SERVICE, "http_attempt"),
                (_LOGGER_SERVICE, "history_masking_applied"),
                (_LOGGER_SERVICE, "history_entry_recorded"),
                (_LOGGER_HTTP_CLIENT, "request_complete"),
                (_LOGGER_TABS_WORKER, "request_finished"),
            ]
            _eid, components = _assert_correlated_events(caplog.records, expected_events)
            assert len(components) == 5
        finally:
            _teardown_presenter(presenter, qapp)


def test_consecutive_gui_sends_mint_distinct_execution_ids(qapp, caplog) -> None:
    """Two consecutive GUI sends on one tab mint distinct 16-hex IDs without leakage."""
    expected_events = [
        (_LOGGER_TABS_PRESENTER, "request_send_initiated"),
        (_LOGGER_WORKER, "worker_run_started"),
        (_LOGGER_WORKER, "worker_run_completed"),
        (_LOGGER_SERVICE, "retry_policy_resolved"),
        (_LOGGER_SERVICE, "http_attempt"),
        (_LOGGER_HTTP_CLIENT, "request_complete"),
        (_LOGGER_TABS_WORKER, "request_finished"),
    ]

    with _loopback_http_server() as (_server, base_url):
        request_data = _make_request(f"{base_url}/ok")
        presenter, tab = _make_presenter_with_tab(request_data)
        try:
            with caplog.at_level(logging.DEBUG, logger="pypost"):
                _run_gui_send(presenter, tab, request_data, qapp)
            first_records = list(caplog.records)
            caplog.clear()

            with caplog.at_level(logging.DEBUG, logger="pypost"):
                _run_gui_send(presenter, tab, request_data, qapp)
            second_records = list(caplog.records)

            eid_1, components_1 = _assert_correlated_events(first_records, expected_events)
            eid_2, components_2 = _assert_correlated_events(second_records, expected_events)
            assert len(components_1) == 5
            assert len(components_2) == 5
            assert eid_1 != eid_2
        finally:
            _teardown_presenter(presenter, qapp)


def test_stop_in_flight_request_correlates_presenter_and_worker_stop_logs(
    qapp, caplog
) -> None:
    """Stopping an in-flight request logs the originating send's execution_id on both sides."""
    with _loopback_http_server() as (server, base_url):
        request_data = _make_request(f"{base_url}/slow")
        presenter, tab = _make_presenter_with_tab(request_data)
        worker: RequestWorker | None = None
        native_finished: list[bool] = []
        try:
            with caplog.at_level(logging.DEBUG, logger="pypost"):
                tab.request_editor.send_requested.emit(request_data)
                worker = tab.worker
                assert worker is not None
                worker.finished.connect(lambda: native_finished.append(True))

                assert server.slow_arrived.wait(timeout=5.0), "Loopback /slow did not arrive"
                assert tab.worker is worker
                assert shiboken6.isValid(worker) and worker.isRunning()

                tab.request_editor.send_requested.emit(request_data)
                server.release_slow.set()

                process_until(
                    lambda: (
                        tab.worker is None
                        and _is_worker_done(worker, native_finished)
                    ),
                    timeout_ms=5_000,
                )
                _drain_deferred_deletes(qapp)

            expected_events = [
                (_LOGGER_TABS_PRESENTER, "request_send_initiated"),
                (_LOGGER_WORKER, "worker_run_started"),
                (_LOGGER_TABS_PRESENTER, "request_stop_requested"),
                (_LOGGER_WORKER, "worker_stop_requested"),
            ]
            _assert_correlated_events(caplog.records, expected_events)
        finally:
            server.release_slow.set()
            _cleanup_worker(worker)
            _drain_deferred_deletes(qapp)
            _teardown_presenter(presenter, qapp)


def test_direct_service_and_client_calls_emit_dash_outside_context(caplog) -> None:
    """Direct unbound RequestService and HTTPClient calls emit execution_id=-."""
    assert get_execution_id() is None

    with _loopback_http_server() as (_server, base_url):
        request_data = _make_request(f"{base_url}/ok")
        service = RequestService(metrics=MagicMock())
        client = HTTPClient(metrics=MagicMock())

        with caplog.at_level(logging.DEBUG, logger="pypost"):
            service_result = service.execute(request_data)
            client_result = client.send_request(request_data)

    assert service_result.response.status_code == 200
    assert client_result.response.status_code == 200
    assert get_execution_id() is None

    expected_events = [
        (_LOGGER_SERVICE, "retry_policy_resolved", 1),
        (_LOGGER_SERVICE, "http_attempt", 1),
        (_LOGGER_HTTP_CLIENT, "request_complete", 2),
    ]
    for logger_name, event_name, expected_count in expected_events:
        matched = [
            record
            for record in caplog.records
            if record.name == logger_name and event_name in record.message
        ]
        assert len(matched) == expected_count, (
            f"Expected {expected_count} {event_name!r} log(s) on {logger_name!r}, "
            f"got {len(matched)}"
        )
        for record in matched:
            raw_eid = _extract_raw_execution_id(record.message)
            assert raw_eid == "-", (
                f"Expected execution_id=- on unbound {logger_name} {event_name!r}; "
                f"got: {record.message!r}"
            )


def test_script_output_ignored_emits_execution_id_when_bound(qapp, caplog) -> None:
    """script_output_ignored emits execution_id=<eid> under active context or explicit kwarg."""
    request_data = _make_request("http://127.0.0.1/unused")
    presenter, tab = _make_presenter_with_tab(request_data)
    eid_ctx = "0123456789abcdef"
    eid_explicit = "fedcba9876543210"
    payload = {"secret": "must-not-be-forwarded"}

    try:
        with caplog.at_level(logging.WARNING, logger=_LOGGER_TABS_WORKER):
            with execution_context(eid_ctx):
                presenter._on_script_output(tab, [], payload)

        ctx_records = [
            record
            for record in caplog.records
            if record.name == _LOGGER_TABS_WORKER
            and "script_output_ignored" in record.message
        ]
        assert len(ctx_records) == 1
        assert f"execution_id={eid_ctx}" in ctx_records[0].message
        assert "must-not-be-forwarded" not in ctx_records[0].message

        caplog.clear()
        assert get_execution_id() is None
        with caplog.at_level(logging.WARNING, logger=_LOGGER_TABS_WORKER):
            presenter._on_script_output(tab, [], payload, execution_id=eid_explicit)

        explicit_records = [
            record
            for record in caplog.records
            if record.name == _LOGGER_TABS_WORKER
            and "script_output_ignored" in record.message
        ]
        assert len(explicit_records) == 1
        assert f"execution_id={eid_explicit}" in explicit_records[0].message
        assert "must-not-be-forwarded" not in explicit_records[0].message
    finally:
        _teardown_presenter(presenter, qapp)


def test_retry_events_propagate_active_execution_id(caplog) -> None:
    """retryable_status and retry_backoff carry the active execution_id."""
    eid = "1122334455667788"
    with _loopback_http_server() as (_server, base_url):
        request_data = RequestData(
            id="req-retry",
            name="Retry Test",
            method="GET",
            url=f"{base_url}/flaky",
            retry_policy=RetryPolicy(
                max_retries=1,
                retry_delay_seconds=0.05,
                retry_backoff_multiplier=1.0,
                retryable_status_codes=[503],
            ),
        )
        service = RequestService(metrics=MagicMock())
        with caplog.at_level(logging.DEBUG, logger="pypost"):
            with execution_context(eid):
                result = service.execute(request_data)

    assert result.response.status_code == 200
    assert get_execution_id() is None
    expected_events = [
        (_LOGGER_SERVICE, "retry_policy_resolved"),
        (_LOGGER_SERVICE, "http_attempt"),
        (_LOGGER_SERVICE, "retryable_status"),
        (_LOGGER_SERVICE, "retry_backoff"),
        (_LOGGER_HTTP_CLIENT, "request_complete"),
    ]
    matched_eid, _components = _assert_correlated_events(caplog.records, expected_events)
    assert matched_eid == eid


def test_http_client_sse_truncation_and_path_rejection_emit_execution_id(caplog) -> None:
    """sse_stream_detected, response_body_truncated, and path-segment rejections emit eid."""
    eid = "aabbccddeeff0011"
    with _loopback_http_server() as (_server, base_url):
        sse_client = HTTPClient(metrics=MagicMock())
        trunc_client = HTTPClient(metrics=MagicMock(), max_response_bytes=4)

        with caplog.at_level(logging.DEBUG, logger=_LOGGER_HTTP_CLIENT):
            with execution_context(eid):
                sse_res = sse_client.send_request(_make_request(f"{base_url}/sse"))
                trunc_res = trunc_client.send_request(_make_request(f"{base_url}/ok"))

        assert sse_res.response.status_code == 200
        assert trunc_res.response.status_code == 200
        matched_eid, _ = _assert_correlated_events(
            caplog.records,
            [
                (_LOGGER_HTTP_CLIENT, "sse_stream_detected"),
                (_LOGGER_HTTP_CLIENT, "response_body_truncated"),
                (_LOGGER_HTTP_CLIENT, "request_complete"),
            ],
        )
        assert matched_eid == eid

        for bad_url, expected_event in (
            (f"{base_url}/a/../b", "dot_path_segment_rejected"),
            (f"{base_url}/a//b", "blank_path_segment_rejected"),
        ):
            with _capture_isolated_logs(_LOGGER_HTTP_CLIENT, level=logging.ERROR) as records:
                with execution_context(eid):
                    with pytest.raises(ExecutionError) as exc_info:
                        sse_client.send_request(_make_request(bad_url))
            assert exc_info.value.category == ErrorCategory.TEMPLATE
            err_records = [
                r
                for r in records
                if r.name == _LOGGER_HTTP_CLIENT and r.message.startswith(expected_event)
            ]
            assert len(err_records) == 1
            assert f"execution_id={eid}" in err_records[0].message
            assert ".." not in err_records[0].message.split("url=", 1)[-1]


def test_worker_direct_instantiation_and_unexpected_error_emit_execution_id() -> None:
    """RequestWorker inherits/mints execution_id, logs it on unexpected error, and resets."""
    inherited_eid = "0011223344556677"
    with execution_context(inherited_eid):
        inherited_worker = RequestWorker(_make_request("http://127.0.0.1/x"), metrics=MagicMock())
    assert inherited_worker.execution_id == inherited_eid

    assert get_execution_id() is None
    failing_service = MagicMock()
    failing_service.execute.side_effect = RuntimeError("boom")
    worker = RequestWorker(
        _make_request("http://127.0.0.1/x"),
        service=failing_service,
    )
    assert re.fullmatch(r"[0-9a-f]{16}", worker.execution_id) is not None

    errors: list[object] = []
    worker.error.connect(errors.append)
    with _capture_isolated_logs(_LOGGER_WORKER, level=logging.ERROR) as records:
        worker.run()

    assert get_execution_id() is None
    assert len(errors) == 1
    assert isinstance(errors[0], ExecutionError)
    assert errors[0].category == ErrorCategory.UNKNOWN
    err_records = [
        r
        for r in records
        if r.name == _LOGGER_WORKER and r.message.startswith("RequestWorker unexpected error:")
    ]
    assert len(err_records) == 1
    assert f"execution_id={worker.execution_id}" in err_records[0].message


def test_script_output_stale_worker_and_magicmock_worker_fallback(qapp, caplog) -> None:
    """script_output, stale_worker_cleared, and MagicMock workers handle execution_id safely."""
    request_data = _make_request("http://127.0.0.1/unused")
    presenter, tab = _make_presenter_with_tab(request_data)
    eid = "cafebabe01234567"

    try:
        with caplog.at_level(logging.DEBUG, logger=_LOGGER_TABS_WORKER):
            presenter._on_script_output(tab, ["line-1"], None, execution_id=eid)
            presenter._on_script_output(tab, ["line-unbound"], None)
        script_records = [
            r
            for r in caplog.records
            if r.name == _LOGGER_TABS_WORKER and "script_output " in r.message
        ]
        assert len(script_records) == 2
        assert f"execution_id={eid}" in script_records[0].message
        assert "execution_id=-" in script_records[1].message

        caplog.clear()
        stale_worker = MagicMock()
        stale_worker.execution_id = eid
        tab.worker = stale_worker
        with caplog.at_level(logging.DEBUG, logger=_LOGGER_TABS_WORKER):
            presenter._clear_tab_worker(tab, reason="stale", request_data=request_data)
        stale_records = [
            r
            for r in caplog.records
            if r.name == _LOGGER_TABS_WORKER and "stale_worker_cleared" in r.message
        ]
        assert len(stale_records) == 1
        assert f"execution_id={eid}" in stale_records[0].message

        caplog.clear()
        bare_mock_worker = MagicMock()
        bare_mock_worker.isRunning.return_value = True
        tab.worker = bare_mock_worker
        with caplog.at_level(logging.INFO, logger=_LOGGER_TABS_PRESENTER):
            presenter._handle_send_request(tab, request_data)
        stop_records = [
            r
            for r in caplog.records
            if r.name == _LOGGER_TABS_PRESENTER and "request_stop_requested" in r.message
        ]
        assert len(stop_records) == 1
        assert "execution_id=-" in stop_records[0].message
        assert "MagicMock" not in stop_records[0].message

        caplog.clear()
        bare_stale_worker = MagicMock()
        tab.worker = bare_stale_worker
        with caplog.at_level(logging.DEBUG, logger=_LOGGER_TABS_WORKER):
            presenter._clear_tab_worker(tab, reason="stale", request_data=request_data)
        bare_stale_records = [
            r
            for r in caplog.records
            if r.name == _LOGGER_TABS_WORKER and "stale_worker_cleared" in r.message
        ]
        assert len(bare_stale_records) == 1
        assert "execution_id=-" in bare_stale_records[0].message
        assert "MagicMock" not in bare_stale_records[0].message
    finally:
        tab.worker = None
        _teardown_presenter(presenter, qapp)
