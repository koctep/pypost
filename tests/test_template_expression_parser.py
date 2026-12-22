"""Regression tests for the centralized template expression lexer and parser."""

from unittest.mock import MagicMock

import pytest

from pypost.core.function_expression_resolver import FunctionExpressionResolver
from pypost.core.function_registry import FunctionRegistry
from pypost.core.template_expression_parser import (
    function_names,
    identifier_names,
    lex_template_expressions,
    parse_function_argument,
    split_single_argument,
)
from pypost.core.template_service import TemplateService

pytestmark = pytest.mark.timeout(30)


def test_lexer_handles_closed_and_unclosed_placeholders_in_one_pass():
    tokens = lex_template_expressions("{{ first }} / {{ broken / {{ second }}")

    assert [(token.expression, token.closed) for token in tokens] == [
        ("first", True),
        ("broken /", False),
        ("second", True),
    ]


def test_parser_handles_nested_calls_and_quoted_delimiters():
    expression = 'outer(inner("a,b"))'

    assert function_names(expression) == ("outer", "inner")
    assert split_single_argument('inner("a,b")') == 'inner("a,b")'
    assert split_single_argument('a, inner(b)') is None


def test_identifier_extraction_is_shared_with_environment_resolution():
    assert identifier_names("profile.base_url + urlencode(host)") == (
        "profile",
        "urlencode",
        "host",
    )


@pytest.mark.timeout(30)
@pytest.mark.parametrize(
    ("expression", "code", "function"),
    [
        ("{{ md5(urlencode(db) }}", "invalid_argument", "md5"),
        ("{{ md5(urlencode(db))) }}", "invalid_argument", "urlencode"),
        ("{{ base64(md5(urlencode(db) }}", "invalid_argument", "base64"),
        ("{{ urlencode(db)) }}", "invalid_argument", "urlencode"),
        ("{{ md5(x)) }}", "invalid_argument", "md5"),
        ("{{ urlencode(a, b) }}", "invalid_arity", "urlencode"),
    ],
    ids=["M1", "M2", "M4", "P1", "P2", "arity"],
)
def test_resolver_argument_error(expression: str, code: str, function: str) -> None:
    """PYPOST-1261 distinguishes malformed calls from true arity failures."""
    result = FunctionExpressionResolver(FunctionRegistry()).validate_content(expression)
    assert not result.is_valid
    assert result.code == code
    assert result.function_name == function


@pytest.mark.timeout(30)
def test_template_service_validate_malformed_nested() -> None:
    service = TemplateService(metrics=MagicMock())
    result = service.validate_function_expressions("{{ md5(urlencode(db) }}")
    assert not result.is_valid
    assert result.code == "invalid_argument"
    assert result.function_name == "md5"


@pytest.mark.timeout(30)
def test_template_service_observability_hover_tracks_invalid_argument() -> None:
    metrics = MagicMock()
    service = TemplateService(metrics=metrics)
    content = "{{ md5(urlencode(db) }}"
    assert service.render_string(content, {"db": "x"}, render_path="hover") == content
    metrics.track_template_expression_validation_failure.assert_called_with(
        render_path="hover", code="invalid_argument", function_name="md5",
    )


@pytest.mark.timeout(30)
def test_parse_function_argument_interface_distinguishes_arity_and_malformation() -> None:
    malformed = parse_function_argument("urlencode(db")
    assert malformed.is_malformed
    assert not malformed.has_multiple_arguments

    multi = parse_function_argument("a, b")
    assert not multi.is_malformed
    assert multi.has_multiple_arguments
