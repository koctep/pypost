"""Unit tests for blank traces and the values that carry them (PYPOST-1559)."""
from __future__ import annotations

import copy
import pickle
from unittest.mock import MagicMock

import pytest

from pypost.core.blank_trace import BLANK_MARK as M
from pypost.core.blank_trace import TracedStr, is_deliberate_trailing_slash, mark_blank_output
from pypost.core.environment_variable_resolver import resolve_environment_variables
from pypost.core.http_client import HTTPClient, _assert_no_dot_path_segments
from pypost.core.template_service import TemplateService
from pypost.models.errors import ExecutionError

pytestmark = pytest.mark.timeout(30)


@pytest.mark.parametrize(
    "clone", [copy.copy, copy.deepcopy, lambda value: pickle.loads(pickle.dumps(value))]
)
def test_traced_str_survives_copy_and_pickle(clone) -> None:
    cloned = clone(TracedStr("a/", f"a/{M}"))
    assert type(cloned) is TracedStr
    assert (cloned, cloned._trace) == ("a/", f"a/{M}")
    assert type(str(cloned)) is str
    assert TracedStr("a/")._trace == M


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("a", "a"),
        (42, "42"),
        ("", M),
        ("#top", f"{M}#top"),
        ("?a=1", f"{M}?a=1"),
        (TracedStr("a/", f"a/{M}"), f"a/{M}"),
        (TracedStr("#", f"#{M}"), f"{M}#{M}"),
    ],
)
def test_output_hook_applies_one_rule_to_plain_and_traced_values(value, expected) -> None:
    assert mark_blank_output(value) == expected


@pytest.mark.parametrize(
    ("trace", "expected"),
    [("h/a/", True), (f"h/a{M}/", True), (f"h/a/{M}", False), (M, False), ("h/b/", False)],
)
def test_decision_needs_matching_trace_that_ends_with_slash(trace: str, expected: bool) -> None:
    assert is_deliberate_trailing_slash("h/a/", trace) is expected


@pytest.mark.parametrize(
    ("content", "rendered", "trace"),
    [
        ("a/{{blank}}", "a/", f"a/{M}"),
        ("a/{% if blank %}x{% endif %}", "a/", M),
        ("a/{{ no_such(id) }}", "a/{{ no_such(id) }}", M),
        ("a/{{ to_int(blank) }}", "a/", M),
        ("a/{{id}}", "other", M),
        (f"a{M}/", f"a{M}/", M),
    ],
)
def test_trace_value_carries_blank_or_unknown_trace(content, rendered, trace) -> None:
    traced = TemplateService().trace_value(content, {"blank": "", "id": "42"}, rendered)
    assert isinstance(traced, TracedStr)
    assert (traced, traced._trace) == (rendered, trace)


def test_trace_value_returns_same_object_without_blank() -> None:
    rendered = "a/42/"
    assert TemplateService().trace_value("a/{{id}}/", {"id": "42"}, rendered) is rendered


def test_resolver_creates_and_keeps_traces() -> None:
    raw = {"blank": "", "link": "a/{{blank}}", "link2": "{{link}}"}
    raw |= {"plain": "a/", "copy": "{{plain}}"}
    once = resolve_environment_variables(raw)
    twice = resolve_environment_variables(once)
    with_template = resolve_environment_variables({**once, "link3": "{{link2}}"})
    for resolved in (once, twice, with_template):
        assert resolved["link"]._trace == resolved["link2"]._trace == f"a/{M}"
        assert type(resolved["plain"]) is type(resolved["copy"]) is str
    assert with_template["link3"]._trace == f"a/{M}"


def test_resolver_service_without_trace_value_gives_unknown_trace() -> None:
    class RenderOnly:
        def render_string(self, content, variables, render_path="runtime"):
            return TemplateService().render_string(content, variables, render_path)

    resolved = resolve_environment_variables({"id": "42", "link": "a/{{id}}/"}, RenderOnly())
    assert (resolved["link"], resolved["link"]._trace) == ("a/42/", M)


def test_guard_accepts_only_the_last_blank_segment_and_only_with_proof() -> None:
    for url in ("http://h/", "http://h/a/"):
        _assert_no_dot_path_segments(url, trailing_slash_is_deliberate=True)
        with pytest.raises(ExecutionError):
            _assert_no_dot_path_segments(url)
    for url in ("http://h//", "http://h/a//", "http://h//a/", "http://h/../", "http://h/./"):
        with pytest.raises(ExecutionError):
            _assert_no_dot_path_segments(url, trailing_slash_is_deliberate=True)


@pytest.mark.parametrize("url", ["http://h/a", "http://h", "/a/", "http://h/a?b=/"])
def test_client_does_not_trace_without_host_or_trailing_slash(url: str) -> None:
    service = MagicMock(spec=TemplateService)
    client = HTTPClient(template_service=service, session=MagicMock())
    assert client._has_deliberate_trailing_slash(url, {}, url) is False
    service.has_deliberate_trailing_slash.assert_not_called()
