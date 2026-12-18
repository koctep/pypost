"""Qt-native WebSocket transport adapter wrapping PySide6.QtWebSockets.QWebSocket."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, NamedTuple, Optional

from PySide6.QtCore import QByteArray, QObject, QUrl
from PySide6.QtNetwork import QAbstractSocket, QNetworkRequest, QSslConfiguration, QSslSocket
from PySide6.QtWebSockets import (
    QWebSocket,
    QWebSocketHandshakeOptions,
    QWebSocketProtocol,
)

from pypost.core.websocket_security_policy import TlsCertificateError
from pypost.core.websocket_transport_protocol import (
    HandshakeTarget,
    WebSocketTransport,
    WebSocketTransportListener,
)

logger = logging.getLogger(__name__)


class QtWebSocketTransport(WebSocketTransport):
    """Concrete WebSocketTransport adapter using PySide6.QtWebSockets.QWebSocket."""

    def __init__(self, parent: Optional[QObject] = None) -> None:
        self._listener: Optional[WebSocketTransportListener] = None
        self._local_close_requested: bool = False
        self._socket: QWebSocket = QWebSocket(
            "",
            QWebSocketProtocol.Version.VersionLatest,
            parent,
        )
        self._connect_signals()

    def _connect_signals(self) -> None:
        self._socket.connected.connect(self._on_connected)
        self._socket.disconnected.connect(self._on_disconnected)
        self._socket.textMessageReceived.connect(self._on_text_message)
        self._socket.binaryMessageReceived.connect(self._on_binary_message)
        self._socket.pong.connect(self._on_pong)
        self._socket.errorOccurred.connect(self._on_error_occurred)
        self._socket.sslErrors.connect(self._on_ssl_errors)

    def _on_connected(self) -> None:
        if self._listener is not None:
            sub = self._socket.subprotocol() or ""
            self._listener.on_opened(sub)

    def _on_disconnected(self) -> None:
        if self._listener is not None:
            raw_code = self._socket.closeCode()
            code_val = (
                int(raw_code.value)
                if hasattr(raw_code, "value") and isinstance(raw_code.value, int)
                else 1000
            )
            reason = self._socket.closeReason() or ""
            peer_initiated = not self._local_close_requested
            self._listener.on_closed(code_val, reason, peer_initiated)

    def _on_text_message(self, message: str) -> None:
        if self._listener is not None:
            self._listener.on_text(message)

    def _on_binary_message(self, payload: QByteArray) -> None:
        if self._listener is not None:
            self._listener.on_binary(bytes(payload.data()))

    def _on_pong(self, elapsed_time: int, payload: QByteArray) -> None:
        if self._listener is not None:
            self._listener.on_pong(elapsed_time, bytes(payload.data()))

    def _on_error_occurred(self, error: object) -> None:
        if self._listener is not None:
            error_str = self._socket.errorString() or "WebSocket error"
            category = getattr(error, "name", "socket_error")
            logger.warning(
                "websocket_transport_socket_error category=%s message=%s",
                category,
                error_str,
            )
            self._listener.on_failed(category, error_str, str(error))

    def _on_ssl_errors(self, errors: list[object]) -> None:
        if self._listener is not None:
            parsed_errors: list[TlsCertificateError] = [_parse_ssl_error(e) for e in errors]
            logger.warning(
                "websocket_transport_ssl_errors_encountered count=%d errors=%s",
                len(parsed_errors),
                [e.message for e in parsed_errors],
            )
            self._listener.on_tls_errors(tuple(parsed_errors))

    def set_listener(self, listener: WebSocketTransportListener) -> None:
        """Register the listener receiving transport lifecycle callbacks."""
        self._listener = listener

    def open(self, target: HandshakeTarget) -> None:
        """Configure socket and open connection to target."""
        from pypost.core.sensitive_text_sanitizer import sanitize_text
        logger.debug(
            "websocket_transport_open_initiated url=%s max_bytes=%d subprotocols=%s verify_tls=%s",
            sanitize_text(target.url),
            target.max_incoming_message_bytes,
            target.subprotocols,
            target.verify_tls,
        )
        self._local_close_requested = False
        self._socket.setMaxAllowedIncomingMessageSize(target.max_incoming_message_bytes)

        if target.url.lower().startswith("wss://"):
            ssl_config = QSslConfiguration.defaultConfiguration()
            if target.verify_tls:
                ssl_config.setPeerVerifyMode(QSslSocket.PeerVerifyMode.VerifyPeer)
            else:
                ssl_config.setPeerVerifyMode(QSslSocket.PeerVerifyMode.VerifyNone)
            self._socket.setSslConfiguration(ssl_config)

        request = QNetworkRequest(QUrl(target.url))
        for header_name, header_val in target.headers.items():
            request.setRawHeader(
                QByteArray(header_name.encode("utf-8")),
                QByteArray(header_val.encode("utf-8")),
            )

        if target.subprotocols:
            options = QWebSocketHandshakeOptions()
            options.setSubprotocols(list(target.subprotocols))
            self._socket.open(request, options)
        else:
            self._socket.open(request)

    def send_text(self, message: str) -> bool:
        """Return whether the connected socket accepted the complete text message."""
        if self._socket.state() != QAbstractSocket.SocketState.ConnectedState:
            return False
        byte_size = len(message.encode("utf-8"))
        logger.debug("QtWebSocketTransport sending text frame (%d bytes)", byte_size)
        return self._socket.sendTextMessage(message) == byte_size

    def send_binary(self, payload: bytes) -> bool:
        """Return whether the connected socket accepted the complete binary message."""
        if self._socket.state() != QAbstractSocket.SocketState.ConnectedState:
            return False
        logger.debug("QtWebSocketTransport sending binary frame (%d bytes)", len(payload))
        return self._socket.sendBinaryMessage(QByteArray(payload)) == len(payload)

    def ping(self, payload: bytes = b"") -> None:
        """Send a WebSocket ping control frame."""
        logger.debug("QtWebSocketTransport sending ping frame (%d bytes)", len(payload))
        self._socket.ping(QByteArray(payload))

    def close(self, code: int = 1000, reason: str = "") -> None:
        """Initiate clean close handshake."""
        logger.debug("QtWebSocketTransport closing (code=%d, reason=%s)", code, reason)
        self._local_close_requested = True
        try:
            close_code = QWebSocketProtocol.CloseCode(code)
        except ValueError:
            close_code = QWebSocketProtocol.CloseCode.CloseCodeNormal
        self._socket.close(close_code, reason)

    def abort(self) -> None:
        """Immediately terminate the socket."""
        logger.debug("QtWebSocketTransport aborting socket")
        self._socket.abort()

    def negotiated_subprotocol(self) -> str:
        """Return the negotiated subprotocol or empty string."""
        return self._socket.subprotocol() or ""


class _CertificateDetails(NamedTuple):
    """Certificate fields of one TLS error; defaults mean no usable certificate."""

    subject: Any = ""
    issuer: Any = ""
    fingerprint: str = ""
    expiry_date: Optional[datetime] = None


def _parse_ssl_error(e: object) -> TlsCertificateError:
    """Return ``e`` unchanged if already parsed, else convert one Qt SSL error."""
    if isinstance(e, TlsCertificateError):
        return e
    msg = _ssl_error_message(e)
    code = _ssl_error_code(e, msg)
    details = _certificate_details(e)
    return TlsCertificateError(
        error_code=code,
        message=msg,
        certificate_subject=details.subject,
        certificate_issuer=details.issuer,
        certificate_fingerprint=details.fingerprint,
        expiry_date=details.expiry_date,
    )


def _ssl_error_message(e: object) -> str:
    """Return the human-readable message of one SSL error."""
    return str(getattr(e, "errorString", lambda: str(e))())


def _ssl_error_code(e: object, message: str) -> str:
    """Return the error code: the ``error()`` enum name if present, else a message heuristic."""
    if hasattr(e, "error"):
        err_enum = e.error()
        return getattr(err_enum, "name", str(err_enum)).lower()
    return _ssl_message_code(message)


def _ssl_message_code(message: str) -> str:
    """Classify an SSL error message without an ``error()`` enum; first match wins."""
    if "self-signed" in message.lower():
        return "self_signed"
    if "host" in message.lower() and "match" in message.lower():
        return "host_mismatch"
    if "expired" in message.lower():
        return "expired"
    return "ssl_error"


def _certificate_details(e: object) -> _CertificateDetails:
    """Collect subject, issuer, fingerprint and expiry of the error's certificate."""
    cert = _usable_certificate(e)
    if cert is None:
        return _CertificateDetails()
    subject: Any = ""
    issuer: Any = ""
    fingerprint = ""
    expiry_date: Optional[datetime] = None
    if hasattr(cert, "subjectDisplayName"):
        subject = cert.subjectDisplayName()
    if hasattr(cert, "issuerDisplayName"):
        issuer = cert.issuerDisplayName()
    if hasattr(cert, "digest"):
        fingerprint = _certificate_fingerprint(cert)
    if hasattr(cert, "expiryDate"):
        expiry_date = _certificate_expiry(cert)
    return _CertificateDetails(subject, issuer, fingerprint, expiry_date)


def _usable_certificate(e: object) -> Any:
    """Return the error's certificate when present and ``isNull()`` is exactly ``False``."""
    cert = getattr(e, "certificate", lambda: None)()
    if cert is not None and getattr(cert, "isNull", lambda: True)() is False:
        return cert
    return None


def _certificate_fingerprint(cert: Any) -> str:
    """Return a SHA256 fingerprint or an empty string for invalid or deleted data."""
    fingerprint = ""
    try:
        digest_hex = cert.digest().toHex().data().decode("utf-8")
        if digest_hex:
            fingerprint = f"SHA256:{digest_hex}"
    except (RuntimeError, ValueError):
        pass
    return fingerprint


def _certificate_expiry(cert: Any) -> Optional[datetime]:
    """Return ``cert.expiryDate().toPython()``, or ``None`` for unavailable or invalid data."""
    expiry_date: Optional[datetime] = None
    try:
        qdt = cert.expiryDate()
        if hasattr(qdt, "toPython"):
            expiry_date = qdt.toPython()
    except (RuntimeError, ValueError):
        pass
    return expiry_date
