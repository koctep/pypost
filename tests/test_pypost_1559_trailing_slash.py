"""PYPOST-1559: send deliberate trailing slashes, keep refusing blank path variables.

Case ids ``rowN`` are the rows of the expected behaviour table in
``ai-tasks/PYPOST-1559/10-requirements.md``.
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any
from unittest.mock import MagicMock

import pytest

from pypost.core.environment_variable_resolver import resolve_environment_variables
from pypost.core.http_client import HTTPClient
from pypost.core.template_service import TemplateService
from pypost.models.errors import ErrorCategory, ExecutionError
from pypost.models.models import RequestData

pytestmark = pytest.mark.timeout(30)

HOST = "https://example.com"
REFUSAL_MESSAGE = "Rejected request URL path segment."
BLANK_DETAIL = "Blank path segment is not allowed."
BLANK_EVENT = "blank_path_segment_rejected"
DOT_EVENT = "dot_path_segment_rejected"

BASE_VARIABLES = {
    "host": HOST,
    "base": f"{HOST}/api/",
    "id": "42",
    "blank": "",
}


class _RecordingHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@contextmanager
def capture_pypost_logs(level: int = logging.ERROR) -> Iterator[list[logging.LogRecord]]:
    """Collect ``pypost`` records and keep them out of the global log budget.

    Unlike ``assertLogs``, a request that is sent without logging anything is accepted.
    """
    target = logging.getLogger("pypost")
    handler = _RecordingHandler()
    previous = target.level, target.propagate
    target.addHandler(handler)
    target.setLevel(level)
    target.propagate = False
    try:
        yield handler.records
    finally:
        target.removeHandler(handler)
        target.setLevel(previous[0])
        target.propagate = previous[1]


def make_session() -> MagicMock:
    """Return a session double that answers 200 to every request, without network."""

    def respond(**_kwargs: Any) -> MagicMock:
        response = MagicMock()
        response.status_code = 200
        response.headers = {"Content-Type": "application/json"}
        response.iter_content.return_value = iter([b"{}"])
        return response

    session = MagicMock()
    session.request.side_effect = respond
    return session


def sent_urls(session: MagicMock) -> list[str]:
    return [call.kwargs["url"] for call in session.request.call_args_list]


def _client(
    template_service: Any = None, metrics: MagicMock | None = None
) -> tuple[HTTPClient, MagicMock]:
    session = make_session()
    client = HTTPClient(
        metrics=MagicMock() if metrics is None else metrics,
        template_service=TemplateService() if template_service is None else template_service,
        session=session,
    )
    return client, session


def _assert_sent(url: str, variables: dict[str, Any], expected: str) -> None:
    client, session = _client()
    try:
        result = client.send_request(RequestData(method="GET", url=url), variables=variables)
    except ExecutionError as exc:
        pytest.fail(f"{url!r} was refused instead of sent: {exc.message} {exc.detail}")
    assert sent_urls(session) == [expected]
    assert result.resolved.url == expected
    assert result.response.status_code == 200


def _assert_refused(
    url: str,
    variables: dict[str, Any],
    *,
    detail: str = BLANK_DETAIL,
    event: str = BLANK_EVENT,
    template_service: Any = None,
) -> None:
    client, session = _client(template_service)
    with capture_pypost_logs() as records:
        with pytest.raises(ExecutionError) as caught:
            client.send_request(RequestData(method="GET", url=url), variables=variables)
    session.request.assert_not_called()
    assert caught.value.category == ErrorCategory.TEMPLATE
    assert caught.value.message == REFUSAL_MESSAGE
    assert caught.value.detail == detail
    assert [record.getMessage().split()[0] for record in records] == [event]


def _raw(variables: dict[str, str]) -> dict[str, str]:
    return dict(variables)


def _resolved(variables: dict[str, str]) -> dict[str, str]:
    return resolve_environment_variables(variables)


def _resolved_twice(variables: dict[str, str]) -> dict[str, str]:
    return resolve_environment_variables(resolve_environment_variables(variables))


Delivery = Callable[[dict[str, str]], dict[str, str]]
RAW_AND_RESOLVED = (
    pytest.param(_raw, id="raw"),
    pytest.param(_resolved, id="resolved"),
)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        pytest.param(f"{HOST}/api/users/", f"{HOST}/api/users/", id="row1"),
        pytest.param(f"{HOST}/", f"{HOST}/", id="row3"),
        pytest.param("{{host}}/users/{{id}}/", f"{HOST}/users/42/", id="row5"),
        pytest.param("{{base}}", f"{HOST}/api/", id="row6"),
        pytest.param("{{host}}/users{{blank}}/", f"{HOST}/users/", id="row12"),
        pytest.param(f"{HOST}/api/users/?page=2", f"{HOST}/api/users/?page=2", id="row17"),
        pytest.param(f"{HOST}/api/users/#top", f"{HOST}/api/users/#top", id="row18"),
        pytest.param("{{host}}/users/?q={{blank}}", f"{HOST}/users/?q=", id="row19"),
    ],
)
def test_deliberate_trailing_slash_is_sent_unchanged(url: str, expected: str) -> None:
    _assert_sent(url, BASE_VARIABLES, expected)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        pytest.param(f"{HOST}/api/users", f"{HOST}/api/users", id="row2"),
        pytest.param(HOST, HOST, id="row4"),
        pytest.param("{{host}}/users/{{blank}}{{id}}", f"{HOST}/users/42", id="row11"),
    ],
)
def test_address_without_trailing_slash_is_unchanged(url: str, expected: str) -> None:
    _assert_sent(url, BASE_VARIABLES, expected)


@pytest.mark.parametrize("blank_is_defined", [True, False], ids=["empty", "undefined"])
@pytest.mark.parametrize(
    "url",
    [
        pytest.param("{{host}}/users/{{blank}}", id="row7"),
        pytest.param("{{host}}/{{blank}}", id="row8"),
        pytest.param("{{base}}{{blank}}", id="row9"),
        pytest.param("{{host}}/users/{{blank}}{{blank}}", id="row10"),
        pytest.param("{{host}}/users/{{blank}}?page=2", id="row20"),
        pytest.param("{{host}}/users/{{blank}}#top", id="row21"),
    ],
)
def test_blank_final_variable_is_refused(url: str, blank_is_defined: bool) -> None:
    variables = dict(BASE_VARIABLES)
    if not blank_is_defined:
        del variables["blank"]
    _assert_refused(url, variables)


def test_final_variable_blank_after_transformation_is_refused() -> None:
    _assert_refused("{{host}}/users/{{ urlencode(blank) }}", BASE_VARIABLES)


@pytest.mark.parametrize(
    ("url", "detail", "event"),
    [
        pytest.param("{{host}}/users/{{blank}}/", BLANK_DETAIL, BLANK_EVENT, id="row13"),
        pytest.param("{{base}}/users", BLANK_DETAIL, BLANK_EVENT, id="row14"),
        pytest.param(f"{HOST}/api//users", BLANK_DETAIL, BLANK_EVENT, id="row15"),
        pytest.param(f"{HOST}/api/users//", BLANK_DETAIL, BLANK_EVENT, id="row16"),
        pytest.param(
            f"{HOST}/api/../users/", "Path segment '..' is not allowed.", DOT_EVENT, id="row22"
        ),
        pytest.param(
            f"{HOST}/api/./", "Path segment '.' is not allowed.", DOT_EVENT, id="row23"
        ),
    ],
)
def test_double_slash_and_dot_segments_are_refused(url: str, detail: str, event: str) -> None:
    _assert_refused(url, BASE_VARIABLES, detail=detail, event=event)


@pytest.mark.parametrize(
    "deliver",
    [*RAW_AND_RESOLVED, pytest.param(_resolved_twice, id="resolved-twice")],
)
@pytest.mark.parametrize("url", ["{{link}}", "{{link2}}"], ids=["row24", "two-levels"])
def test_nested_blank_is_refused(url: str, deliver: Delivery) -> None:
    variables = {
        **BASE_VARIABLES,
        "link": "{{host}}/users/{{blank}}",
        "link2": "{{link}}",
    }
    _assert_refused(url, deliver(variables))


@pytest.mark.parametrize("deliver", RAW_AND_RESOLVED)
@pytest.mark.parametrize("name", ["q", "q2"], ids=["one-level", "two-levels"])
@pytest.mark.parametrize("value", ["#{{blank}}", "?a={{blank}}"], ids=["fragment", "query"])
def test_nested_blank_after_query_or_fragment_mark_is_refused(
    value: str, name: str, deliver: Delivery
) -> None:
    variables = {**BASE_VARIABLES, "q": value, "q2": "{{q}}"}
    _assert_refused("{{host}}/users/{{" + name + "}}", deliver(variables))


@pytest.mark.parametrize(
    ("link", "expected"),
    [
        pytest.param("{{host}}/users{{blank}}/", f"{HOST}/users/", id="blank-before-slash"),
        pytest.param("{{host}}/users/{{id}}/", f"{HOST}/users/42/", id="no-blank"),
    ],
)
def test_nested_deliberate_slash_is_sent(link: str, expected: str) -> None:
    _assert_sent("{{link}}", _resolved({**BASE_VARIABLES, "link": link}), expected)


class _RenderOnlyService:
    """Template service double: renders, but cannot tell where a slash came from."""

    def render_string(
        self, content: str, variables: dict[str, Any], render_path: str = "runtime"
    ) -> str:
        return TemplateService().render_string(content, variables, render_path)


@pytest.mark.parametrize(
    ("url", "extra"),
    [
        pytest.param("{{host}}/{{ no_such_function(id) }}/", {}, id="failed-render"),
        pytest.param("{{host}}/{{a}}/", {"a": "{{b}}", "b": "{{a}}"}, id="cycle"),
        pytest.param(
            "{{host}}/users/{% if blank %}{{blank}}{% endif %}", {}, id="skipped-statement"
        ),
        pytest.param("{{blank}}/users/", {}, id="blank-host"),
        pytest.param("{{host}}/users/{{q}}", {"q": "#"}, id="bare-fragment-value"),
        pytest.param("{{host}}/users/{{q}}", {"q": "#top"}, id="fragment-value"),
        pytest.param("{{host}}/users/{{q}}", {"q": "?a=1"}, id="query-value"),
        pytest.param("{{host}}/users/{{q}}", {"q": "\n"}, id="line-break-value"),
    ],
)
@pytest.mark.parametrize("deliver", RAW_AND_RESOLVED)
def test_unproven_trailing_slash_is_refused(
    url: str, extra: dict[str, str], deliver: Delivery
) -> None:
    _assert_refused(url, deliver({**BASE_VARIABLES, **extra}))


def test_unproven_trailing_slash_from_template_service_double_is_refused() -> None:
    _assert_refused(
        "{{host}}/users/{{blank}}", BASE_VARIABLES, template_service=_RenderOnlyService()
    )


@pytest.mark.parametrize(
    "link", ["{{host}}/users/{{blank}}", "{{host}}/users/"], ids=["blank", "typed-slash"]
)
def test_unproven_trailing_slash_from_resolver_service_double_is_refused(link: str) -> None:
    variables = resolve_environment_variables(
        {**BASE_VARIABLES, "link": link},
        template_service=_RenderOnlyService(),  # type: ignore[arg-type]
    )
    assert variables["link"] == f"{HOST}/users/"
    _assert_refused("{{link}}", variables)


def _expected_metric_calls(env_resolve_renders: int) -> list[tuple[str, ...]]:
    paths = ["env_resolve"] * env_resolve_renders + ["http"]
    calls: list[tuple[str, ...]] = [("track_request_sent", "GET")]
    for path in paths:
        calls.append(("track_template_expression_render_duration", path))
        calls.append(("track_template_expression_render_attempt", path, "success"))
    return calls


def _metric_calls(metrics: MagicMock) -> list[tuple[str, ...]]:
    """Return metric names with their labels; measured durations are left out."""
    return [
        (name, *(value for value in (*args, *kwargs.values()) if isinstance(value, str)))
        for name, args, kwargs in metrics.mock_calls
    ]


@pytest.mark.parametrize(
    ("url", "deliver", "env_resolve_renders", "warnings"),
    [
        pytest.param("{{host}}/users/{{blank}}", _raw, 1, 0, id="row7-raw"),
        pytest.param("{{host}}/users/{{blank}}", _resolved, 0, 0, id="row7-resolved"),
        pytest.param("{{host}}/users/{{blank}}/", _raw, 1, 0, id="row13-raw"),
        pytest.param("{{host}}/users/{{blank}}/", _resolved, 0, 0, id="row13-resolved"),
        pytest.param("{{link}}", _raw, 1, 0, id="row24-raw"),
        pytest.param("{{link}}", _resolved, 0, 0, id="row24-resolved"),
        pytest.param("{{host}}/{{a}}/", _raw, 2, 1, id="cycle-raw"),
        pytest.param("{{host}}/{{a}}/", _resolved, 2, 1, id="cycle-resolved"),
    ],
)
def test_refusal_keeps_error_and_safe_log(
    url: str, deliver: Delivery, env_resolve_renders: int, warnings: int
) -> None:
    """A refusal keeps its error, log records and metric calls, and logs no path or value."""
    variables = {**BASE_VARIABLES, "link": "{{host}}/users/{{blank}}"}
    if "{{a}}" in url:
        variables = {**BASE_VARIABLES, "a": "{{b}}", "b": "{{a}}"}
    delivered = deliver(variables)
    metrics = MagicMock()
    client, session = _client(TemplateService(metrics=metrics), metrics)

    with capture_pypost_logs(logging.INFO) as records:
        with pytest.raises(ExecutionError) as caught:
            client.send_request(RequestData(method="GET", url=url), variables=delivered)

    session.request.assert_not_called()
    assert caught.value.category == ErrorCategory.TEMPLATE
    assert caught.value.message == REFUSAL_MESSAGE
    assert caught.value.detail == BLANK_DETAIL
    messages = [record.getMessage() for record in records]
    assert [message.split()[0] for message in messages[:-1]] == (
        ["environment_variable_cycle_detected"] * warnings
    )
    # The whole ERROR line is compared: origin only, without path, query or values.
    assert records[-1].levelno == logging.ERROR
    assert messages[-1] == f"{BLANK_EVENT} method=GET url={HOST!r} execution_id=-"
    assert _metric_calls(metrics) == _expected_metric_calls(env_resolve_renders)
