"""Tests for MetricsServer startup signaling (PYPOST-153)."""

import errno
import socket
import unittest
from unittest.mock import patch

import pytest

from pypost.core.qt.metrics import MetricsManager
from pypost.core.server_bind import format_bind_error
from tests.helpers.qt_wait import wait_for_port, wait_until

pytestmark = pytest.mark.timeout(60)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _occupy_port(port: int) -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", port))
    sock.listen(1)
    return sock


class TestFormatBindError(unittest.TestCase):
    def test_metrics_addr_in_use_message(self):
        exc = OSError("Address already in use")
        exc.errno = errno.EADDRINUSE
        message = format_bind_error(exc, "127.0.0.1", 9080, "metrics server")
        self.assertIn("9080", message)
        self.assertIn("busy", message.lower())


@pytest.mark.usefixtures("qapp")
class TestMetricsServerStartup(unittest.TestCase):
    def test_port_listening_after_start(self):
        port = _free_port()
        manager = MetricsManager()
        manager.start_server("127.0.0.1", port)
        try:
            wait_for_port("127.0.0.1", port)
        finally:
            manager.stop_server()

    @patch("uvicorn.Server.serve", side_effect=OSError(errno.EADDRINUSE, "Address already in use"))
    def test_port_busy_emits_start_failed(self, mock_serve):
        port = _free_port()
        failures: list[str] = []
        manager = MetricsManager()
        manager.connect_start_failed(failures.append)
        try:
            manager.start_server("127.0.0.1", port)
            wait_until(lambda: bool(failures), timeout=10, condition_name="metrics bind error")
            self.assertEqual(len(failures), 1)
            self.assertIn(str(port), failures[0])
        finally:
            manager.stop_server()

    @patch("uvicorn.Server.serve", side_effect=OSError(errno.EADDRINUSE, "Address already in use"))
    def test_pending_failure_delivered_when_handler_connected_late(self, mock_serve):
        port = _free_port()
        manager = MetricsManager()
        try:
            manager.start_server("127.0.0.1", port)
            wait_until(
                lambda: manager._pending_start_failure is not None, timeout=10,
                condition_name="pending metrics startup failure",
            )
            self.assertIsNotNone(manager._pending_start_failure)
            failures: list[str] = []
            manager.connect_start_failed(failures.append)
            self.assertEqual(len(failures), 1)
            self.assertIn(str(port), failures[0])
        finally:
            manager.stop_server()


if __name__ == "__main__":
    unittest.main()
