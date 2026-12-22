"""Traces that show where a blank variable left a rendered path position empty (PYPOST-1559).

A trace is the rendered text plus ``BLANK_MARK`` wherever an expression added nothing to the path.
A trace that is only the mark means *unknown*. Traces hold variable values: never log them.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from jinja2 import Environment

BLANK_MARK = "\ue000"  # private-use character


class TracedStr(str):
    """Resolved text that also carries its blank trace; survives copy and pickle."""

    _trace: str

    def __new__(cls, text: str, trace: str = BLANK_MARK) -> TracedStr:
        traced = super().__new__(cls, text)
        traced._trace = trace
        return traced

    def __reduce__(self) -> tuple[type[TracedStr], tuple[str, str]]:
        return type(self), (str(self), self._trace)


def mark_blank_output(value: object) -> str:
    """Jinja ``finalize`` hook: mark output that adds nothing to the path."""
    text = str(value)
    trace = value._trace if isinstance(value, TracedStr) else text
    return trace if text and text[0] not in "?#" else BLANK_MARK + trace


def is_deliberate_trailing_slash(url: str, trace: str) -> bool:
    """Tell whether ``trace`` proves that the path in ``url`` was written with a final ``/``."""
    path = re.split("[?#]", trace, maxsplit=1)[0]
    return trace.replace(BLANK_MARK, "") == url and path.endswith("/")


def compile_trace_cache(env: Environment) -> Any:
    """Return a cached compiler of trace templates that shares the globals of ``env``."""
    return lru_cache(maxsize=256)(env.overlay(finalize=mark_blank_output).from_string)


class BlankTraceMixin:
    """Trace methods of ``TemplateService``; they emit no logs or metrics."""

    _compile_trace: Any  # set by the service from compile_trace_cache()

    def trace_value(self, content: str, variables: dict[str, Any], rendered: str) -> str:
        """Return ``rendered``, as a ``TracedStr`` when its trace has a blank mark."""
        trace = self._render_trace(content, variables, rendered)
        return TracedStr(rendered, trace) if BLANK_MARK in trace else rendered

    def has_deliberate_trailing_slash(
        self, content: str, variables: dict[str, Any], url: str
    ) -> bool:
        """Tell whether the final ``/`` of the path in rendered ``url`` was really written."""
        return is_deliberate_trailing_slash(url, self._render_trace(content, variables, url))

    def _render_trace(self, content: str, variables: dict[str, Any], rendered: str) -> str:
        """Render again with blanks marked; anything unproven is unknown."""
        if "{%" in content or "{{" in rendered:
            return BLANK_MARK
        try:
            trace = self._compile_trace(content).render(**variables)
        except Exception:
            return BLANK_MARK
        return trace if trace.replace(BLANK_MARK, "") == rendered else BLANK_MARK
