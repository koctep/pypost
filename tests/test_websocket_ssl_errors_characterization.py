"""Characterization tests for ``QtWebSocketTransport._on_ssl_errors`` (PYPOST-1719, FR-10).

PYPOST-1757 narrows the certificate fallbacks to invalid values and deleted Qt objects.
These tests preserve passthrough identity, message and code classification (error precedence,
order), certificate details and the two typed catches with their exact ``try`` extents, read
order and count, propagating exceptions, the single WARNING record, the forward, the
no-listener guard and the double ``_listener`` read. They drive only the slot, through a real
``QtWebSocketTransport`` and plain duck-typed fakes (no TLS server).
Case IDs CH-1..CH-16 follow ``ai-tasks/PYPOST-1719/20-architecture.md`` § Test plan.
"""

from __future__ import annotations

import logging
from unittest.mock import Mock
from typing import Any, Iterator, Optional, cast

import pytest

from pypost.core.qt import websocket_transport
from pypost.core.qt.websocket_transport import QtWebSocketTransport
from pypost.core.websocket_security_policy import TlsCertificateError

pytestmark = pytest.mark.timeout(30)

LOGGER_NAME = "pypost.core.qt.websocket_transport"
EVENT = "websocket_transport_ssl_errors_encountered"
DEFAULTS = ("", "", "", None)
_MISSING = object()  # member sentinel: drop it from the fake
FULL_ORDER = [
    "errorString", "error", "certificate", "isNull", "subjectDisplayName",
    "issuerDisplayName", "digest", "toHex", "data", "expiryDate", "toPython",
]


class _Boom(Exception):
    """Distinct exception raised by fakes so propagation is unambiguous."""


class _Raise:
    """Fake method outcome: raise ``exc`` when called."""

    def __init__(self, exc: BaseException) -> None:
        self.exc = exc


class _RaiseOnAccess:
    """Fake attribute: raise ``exc`` on attribute access (so ``hasattr`` propagates it)."""

    def __init__(self, exc: BaseException) -> None:
        self.exc = exc


def _method(calls: list[str], name: str, outcome: Any) -> Any:
    """Fake method that records ``name`` in ``calls``, then returns or raises ``outcome``."""

    def method(self: object) -> Any:
        calls.append(name)
        if isinstance(outcome, _Raise):
            raise outcome.exc
        return outcome

    return method


def _access_raiser(exc: BaseException) -> property:
    """Property that raises ``exc`` on every read."""

    def getter(self: object) -> Any:
        raise exc

    return property(getter)


def _obj(calls: list[str], text: Optional[str] = None, **members: Any) -> Any:
    """Build an object exposing only ``members``; every method call is recorded in ``calls``."""
    ns: dict[str, Any] = {}
    for name, outcome in members.items():
        if isinstance(outcome, _RaiseOnAccess):
            ns[name] = _access_raiser(outcome.exc)
        else:
            ns[name] = _method(calls, name, outcome)
    if text is not None:
        ns["__str__"] = lambda self: text
    return type("Fake", (), ns)()


def _digest(calls: list[str], raw: Any = b"abcd") -> Any:
    """``digest()`` result whose ``toHex().data()`` chain returns ``raw``."""
    return _obj(calls, toHex=_obj(calls, data=raw))


def _cert(calls: list[str], **overrides: Any) -> Any:
    """Non-null certificate with every detail method; ``overrides`` replace or drop members."""
    members: dict[str, Any] = {
        "isNull": False,
        "subjectDisplayName": "CN=subject",
        "issuerDisplayName": "CN=issuer",
        "digest": _digest(calls),
        "expiryDate": _obj(calls, toPython="EXPIRY"),
    }
    members.update(overrides)
    return _obj(calls, **{k: v for k, v in members.items() if v is not _MISSING})


def _fields(err: TlsCertificateError) -> tuple[Any, ...]:
    """Return the four certificate fields in ``DEFAULTS`` order."""
    return (
        err.certificate_subject,
        err.certificate_issuer,
        err.certificate_fingerprint,
        err.expiry_date,
    )


class _Listener:
    """Records each ``on_tls_errors`` argument and the log-record count at call time."""

    def __init__(self, caplog: Optional[pytest.LogCaptureFixture] = None) -> None:
        self._caplog = caplog
        self.received: list[Any] = []
        self.records_at_call: list[int] = []

    def on_tls_errors(self, errors: Any) -> str:
        self.received.append(errors)
        if self._caplog is not None:
            self.records_at_call.append(len(self._records()))
        return "ignored"

    def _records(self) -> list[logging.LogRecord]:
        assert self._caplog is not None
        return _own_records(self._caplog)


def _own_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    """Return the records emitted by the transport module logger."""
    return [r for r in caplog.records if r.name == LOGGER_NAME]


@pytest.fixture
def transport(qapp: object) -> Iterator[QtWebSocketTransport]:
    t = QtWebSocketTransport()
    yield t
    t.abort()


def _attach(transport: QtWebSocketTransport, listener: _Listener) -> _Listener:
    """Install ``listener`` on ``transport`` and return it."""
    transport.set_listener(cast(Any, listener))
    return listener


def _parse_one(transport: QtWebSocketTransport, err: object) -> TlsCertificateError:
    """Run the slot on ``[err]`` and return the single forwarded error."""
    listener = _attach(transport, _Listener())
    transport._on_ssl_errors([err])
    assert len(listener.received) == 1
    (forwarded,) = listener.received[0]
    assert isinstance(forwarded, TlsCertificateError)
    return forwarded


# CH-1 -----------------------------------------------------------------------------------


class _TrapTlsError(TlsCertificateError):
    """Already-parsed error whose Qt-style reads fail the test if called."""

    def errorString(self) -> str:
        raise AssertionError("errorString read on passthrough")

    def error(self) -> str:
        raise AssertionError("error read on passthrough")

    def certificate(self) -> None:
        raise AssertionError("certificate read on passthrough")


def test_ch1_tls_error_passes_through_by_identity(transport: QtWebSocketTransport) -> None:
    err = _TrapTlsError(error_code="self_signed", message="m")

    assert _parse_one(transport, err) is err


# CH-2 -----------------------------------------------------------------------------------


def test_ch2_message_is_str_of_error_string_result(transport: QtWebSocketTransport) -> None:
    calls: list[str] = []
    err = _obj(calls, errorString=_obj(calls, text="custom message"))

    assert _parse_one(transport, err).message == "custom message"


def test_ch2_message_falls_back_to_str_of_error(transport: QtWebSocketTransport) -> None:
    err = _obj([], text="fallback text")

    parsed = _parse_one(transport, err)

    assert (parsed.message, parsed.error_code) == ("fallback text", "ssl_error")


# CH-3 / CH-4 / CH-5 ---------------------------------------------------------------------


class _NamedEnum:
    """``error()`` result with a ``name``."""

    def __init__(self, name: str) -> None:
        self.name = name

    def __str__(self) -> str:
        return "unused"


class _UnnamedEnum:
    """``error()`` result without ``name``; code comes from ``str()``."""

    def __str__(self) -> str:
        return "CODE_X"


class _NamedEnumStrRaises:
    """``error()`` result with ``name`` whose ``str()`` raises."""

    name = "Named"

    def __str__(self) -> str:
        raise _Boom("str(err_enum)")


@pytest.mark.parametrize(
    ("enum", "expected"),
    [(_NamedEnum("SelfSignedCertificate"), "selfsignedcertificate"), (_UnnamedEnum(), "code_x")],
)
def test_ch3_code_from_error_enum(
    transport: QtWebSocketTransport, enum: object, expected: str
) -> None:
    calls: list[str] = []
    err = _obj(calls, errorString="msg", error=enum)

    assert _parse_one(transport, err).error_code == expected
    assert calls.count("error") == 1


def test_ch4_error_enum_wins_over_heuristics(transport: QtWebSocketTransport) -> None:
    err = _obj([], errorString="certificate expired and self-signed", error=_NamedEnum(
        "HostNameMismatch"
    ))

    assert _parse_one(transport, err).error_code == "hostnamemismatch"


def test_ch5_str_of_enum_always_evaluated_and_propagates(
    transport: QtWebSocketTransport, caplog: pytest.LogCaptureFixture
) -> None:
    listener = _attach(transport, _Listener())
    err = _obj([], errorString="msg", error=_NamedEnumStrRaises())

    with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
        with pytest.raises(_Boom, match="str\\(err_enum\\)"):
            transport._on_ssl_errors([err])

    assert _own_records(caplog) == []
    assert listener.received == []


# CH-6 -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("The certificate is Self-Signed", "self_signed"),
        ("host name does not match", "host_mismatch"),
        ("match failed for HOST", "host_mismatch"),
        ("certificate has Expired", "expired"),
        ("self-signed and expired", "self_signed"),
        ("host match expired", "host_mismatch"),
        ("host only", "ssl_error"),
        ("other", "ssl_error"),
        ("self-signed host mismatch", "self_signed"),
    ],
)
def test_ch6_message_heuristics_without_error(
    transport: QtWebSocketTransport, message: str, expected: str
) -> None:
    err = _obj([], errorString=message)

    assert _parse_one(transport, err).error_code == expected


# CH-7 -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("variant", "expected_calls"),
    [
        ("no_certificate", ["errorString"]),
        ("certificate_none", ["errorString", "certificate"]),
        ("no_isnull", ["errorString", "certificate"]),
        ("isnull_true", ["errorString", "certificate", "isNull"]),
        ("isnull_zero", ["errorString", "certificate", "isNull"]),
        ("isnull_none", ["errorString", "certificate", "isNull"]),
    ],
)
def test_ch7_unusable_certificate_keeps_defaults(
    transport: QtWebSocketTransport, variant: str, expected_calls: list[str]
) -> None:
    calls: list[str] = []
    is_null = {"isnull_true": True, "isnull_zero": 0, "isnull_none": None}.get(variant, _MISSING)
    members: dict[str, Any] = {"errorString": "msg"}
    if variant == "certificate_none":
        members["certificate"] = None
    elif variant != "no_certificate":
        members["certificate"] = _cert(calls, isNull=is_null)
    err = _obj(calls, **members)

    assert _fields(_parse_one(transport, err)) == DEFAULTS
    assert calls == expected_calls


# CH-8 / CH-9 ----------------------------------------------------------------------------


def test_ch8_usable_certificate_fills_details(transport: QtWebSocketTransport) -> None:
    calls: list[str] = []
    subject, issuer, expiry = object(), object(), object()
    cert = _cert(
        calls,
        subjectDisplayName=subject,
        issuerDisplayName=issuer,
        digest=_digest(calls, b"0a1b"),
        expiryDate=_obj(calls, toPython=expiry),
    )
    parsed = _parse_one(transport, _obj(calls, errorString="msg", certificate=cert))

    assert parsed.certificate_subject is subject
    assert parsed.certificate_issuer is issuer
    assert parsed.certificate_fingerprint == "SHA256:0a1b"
    assert parsed.expiry_date is expiry


@pytest.mark.parametrize(
    ("missing", "expected"),
    [
        ("subjectDisplayName", ("", "CN=issuer", "SHA256:abcd", "EXPIRY")),
        ("issuerDisplayName", ("CN=subject", "", "SHA256:abcd", "EXPIRY")),
        ("digest", ("CN=subject", "CN=issuer", "", "EXPIRY")),
        ("expiryDate", ("CN=subject", "CN=issuer", "SHA256:abcd", None)),
    ],
)
def test_ch9_missing_detail_method_keeps_its_default(
    transport: QtWebSocketTransport, missing: str, expected: tuple[Any, ...]
) -> None:
    calls: list[str] = []
    cert = _cert(calls, **{missing: _MISSING})

    parsed = _parse_one(transport, _obj(calls, errorString="msg", certificate=cert))

    assert _fields(parsed) == expected
    assert missing not in calls


# CH-10 / CH-11 --------------------------------------------------------------------------


def _digest_variant(calls: list[str], variant: str) -> Any:
    """``digest`` member outcome for one CH-10 failure variant."""
    if variant == "empty_hex":
        return _digest(calls, b"")
    if variant == "digest_raises":
        return _Raise(RuntimeError("digest"))
    if variant == "tohex_raises":
        return _obj(calls, toHex=_Raise(RuntimeError("toHex")))
    return _digest(calls, b"\xff\xfe")  # invalid UTF-8


@pytest.mark.parametrize(
    "variant", ["empty_hex", "digest_raises", "tohex_raises", "invalid_utf8"]
)
def test_ch10_digest_failures_swallowed_and_expiry_still_filled(
    transport: QtWebSocketTransport, caplog: pytest.LogCaptureFixture, variant: str
) -> None:
    calls: list[str] = []
    cert = _cert(calls, digest=_digest_variant(calls, variant))

    with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
        parsed = _parse_one(transport, _obj(calls, errorString="msg", certificate=cert))

    assert _fields(parsed) == ("CN=subject", "CN=issuer", "", "EXPIRY")
    assert len(_own_records(caplog)) == 1  # only the slot's own WARNING


def _expiry_variant(calls: list[str], variant: str) -> Any:
    """``expiryDate`` member outcome for one CH-11 failure variant."""
    if variant == "no_topython":
        return _obj(calls)
    if variant == "expirydate_raises":
        return _Raise(RuntimeError("expiryDate"))
    if variant == "topython_raises":
        return _obj(calls, toPython=_Raise(RuntimeError("toPython")))
    return _obj(calls, toPython=_RaiseOnAccess(RuntimeError("toPython access")))


@pytest.mark.parametrize(
    "variant", ["no_topython", "expirydate_raises", "topython_raises", "topython_access_raises"]
)
def test_ch11_expiry_failures_swallowed_and_fingerprint_still_filled(
    transport: QtWebSocketTransport, caplog: pytest.LogCaptureFixture, variant: str
) -> None:
    calls: list[str] = []
    cert = _cert(calls, expiryDate=_expiry_variant(calls, variant))

    with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
        parsed = _parse_one(transport, _obj(calls, errorString="msg", certificate=cert))

    assert _fields(parsed) == ("CN=subject", "CN=issuer", "SHA256:abcd", None)
    assert len(_own_records(caplog)) == 1


# CH-12 ----------------------------------------------------------------------------------


@pytest.mark.parametrize("with_error", [True, False])
def test_ch12_read_order_and_count(transport: QtWebSocketTransport, with_error: bool) -> None:
    calls: list[str] = []
    members: dict[str, Any] = {"errorString": "msg", "certificate": _cert(calls)}
    if with_error:
        members["error"] = _NamedEnum("Code")
    _parse_one(transport, _obj(calls, **members))

    expected = FULL_ORDER if with_error else [c for c in FULL_ORDER if c != "error"]
    assert calls == expected


# CH-13 ----------------------------------------------------------------------------------


def _raising_error(calls: list[str], where: str) -> Any:
    """Raw error whose read of ``where`` raises (attribute access for ``hasattr`` reads)."""
    if where in ("digest", "expiryDate"):
        cert = _cert(calls, **{where: _RaiseOnAccess(RuntimeError(where))})
        return _obj(calls, errorString="msg", certificate=cert)
    boom = _Boom(where)
    if where in ("errorString", "error", "certificate"):
        members: dict[str, Any] = {"errorString": "msg", "certificate": _cert(calls)}
        members[where] = _Raise(boom)
        return _obj(calls, **members)
    return _obj(calls, errorString="msg", certificate=_cert(calls, **{where: _Raise(boom)}))


@pytest.mark.parametrize(
    "where",
    [
        "errorString", "error", "certificate", "isNull", "subjectDisplayName",
        "issuerDisplayName", "digest", "expiryDate",
    ],
)
def test_ch13_unguarded_reads_propagate(
    transport: QtWebSocketTransport, caplog: pytest.LogCaptureFixture, where: str
) -> None:
    listener = _attach(transport, _Listener())
    err = _raising_error([], where)
    expected = RuntimeError if where in ("digest", "expiryDate") else _Boom

    with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
        with pytest.raises(expected, match=where):
            transport._on_ssl_errors([err])

    assert _own_records(caplog) == []
    assert listener.received == []


# CH-14 ----------------------------------------------------------------------------------


def test_ch14_mixed_list_logs_once_then_forwards_in_order(
    transport: QtWebSocketTransport, caplog: pytest.LogCaptureFixture
) -> None:
    listener = _attach(transport, _Listener(caplog))
    calls: list[str] = []
    cert = _cert(
        calls,
        subjectDisplayName="CN=secret-subject",
        issuerDisplayName="CN=secret-issuer",
        digest=_digest(calls, b"deadbeef"),
    )
    raw1 = _obj(calls, errorString="first raw", error=_NamedEnum("X"), certificate=cert)
    tls = TlsCertificateError(error_code="expired", message="tls passthrough")
    raw2 = _obj(calls, errorString="second raw")

    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        result = transport._on_ssl_errors([raw1, tls, raw2])

    assert result is None
    records = _own_records(caplog)
    assert len(records) == 1
    record = records[0]
    assert record.levelno == logging.WARNING
    assert record.funcName == "_on_ssl_errors"
    message = record.getMessage()
    assert message == (
        f"{EVENT} count=3 errors=['first raw', 'tls passthrough', 'second raw']"
    )
    for secret in ("secret-subject", "secret-issuer", "deadbeef", "SHA256"):
        assert secret not in message
    assert listener.records_at_call == [1]
    assert len(listener.received) == 1
    forwarded = listener.received[0]
    assert type(forwarded) is tuple
    assert [e.message for e in forwarded] == ["first raw", "tls passthrough", "second raw"]
    assert forwarded[1] is tls
    assert forwarded[0].certificate_fingerprint == "SHA256:deadbeef"


def test_ch14_empty_list_still_logs_and_forwards(
    transport: QtWebSocketTransport, caplog: pytest.LogCaptureFixture
) -> None:
    listener = _attach(transport, _Listener(caplog))

    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        result = transport._on_ssl_errors([])

    assert result is None
    assert [r.getMessage() for r in _own_records(caplog)] == [f"{EVENT} count=0 errors=[]"]
    assert listener.records_at_call == [1]
    assert listener.received == [()]


# CH-15 / CH-16 --------------------------------------------------------------------------


def test_ch15_no_listener_touches_nothing(
    transport: QtWebSocketTransport, caplog: pytest.LogCaptureFixture
) -> None:
    accessed: list[str] = []

    class _AccessRecorder:
        def __getattribute__(self, name: str) -> Any:
            accessed.append(name)
            return object.__getattribute__(self, name)

    with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
        result = transport._on_ssl_errors(cast(Any, [_AccessRecorder(), None, 1]))

    assert result is None
    assert accessed == []
    assert _own_records(caplog) == []


class _CountingTransport(QtWebSocketTransport):
    """Counts every read of ``_listener`` (setter keeps ``__init__`` working)."""

    listener_reads = 0
    _stored_listener: Any = None

    @property  # type: ignore[override]
    def _listener(self) -> Any:
        self.listener_reads += 1
        return self._stored_listener

    @_listener.setter
    def _listener(self, value: Any) -> None:
        self._stored_listener = value


@pytest.mark.parametrize(("with_listener", "expected_reads"), [(True, 2), (False, 1)])
def test_ch16_listener_read_count(
    qapp: object, with_listener: bool, expected_reads: int
) -> None:
    t = _CountingTransport()
    try:
        if with_listener:
            _attach(t, _Listener())
        t.listener_reads = 0

        t._on_ssl_errors([])

        assert t.listener_reads == expected_reads
    finally:
        t.abort()


@pytest.mark.parametrize("method", ["digest", "expiryDate"])
@pytest.mark.parametrize("error", [ValueError, _Boom])
def test_certificate_failure_boundary(transport, method, error):
    calls = []
    cert = _cert(calls, **{method: _Raise(error(method))})
    event = _obj(calls, errorString="msg", certificate=cert)
    if error is _Boom:
        with pytest.raises(_Boom, match=method):
            _parse_one(transport, event)
    else:
        parsed = _parse_one(transport, event)
        if method == "digest":
            assert parsed.certificate_fingerprint == ""
            assert parsed.expiry_date == "EXPIRY"
        else:
            assert parsed.expiry_date is None
            assert parsed.certificate_fingerprint == "SHA256:abcd"


@pytest.mark.parametrize("error", [ValueError, _Boom])
def test_close_code_failure_boundary(monkeypatch, error):
    protocol = Mock()
    protocol.CloseCode.side_effect = error
    monkeypatch.setattr(websocket_transport, "QWebSocketProtocol", protocol)
    transport = Mock()
    if error is _Boom:
        with pytest.raises(_Boom):
            QtWebSocketTransport.close(transport, 999)
        transport._socket.close.assert_not_called()
    else:
        QtWebSocketTransport.close(transport, 999)
        transport._socket.close.assert_called_once_with(protocol.CloseCode.CloseCodeNormal, "")
