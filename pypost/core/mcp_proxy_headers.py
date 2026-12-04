"""Dynamic template resolution and secrets sanitization for MCP proxy headers."""
from __future__ import annotations

import ast
import logging
import os
from typing import Iterable, Mapping

from pypost.core.environment_variable_resolver import MAX_VARIABLE_RESOLUTION_DEPTH
from pypost.core.function_expression_resolver import (
    FunctionExpressionResolver,
    _is_non_empty_quoted_literal,
)
from pypost.core.function_registry import FunctionRegistry
from pypost.core.sensitive_text_sanitizer import (
    HIDDEN_PLACEHOLDER,
    _SENSITIVE_HEADER_NAMES,
    sanitize_text,
)
from pypost.core.template_expression_parser import (
    lex_template_expressions,
    split_single_argument,
)
from pypost.core.template_service import TemplateService


_FUNCTION_REGISTRY = FunctionRegistry()
_EXPRESSION_RESOLVER = FunctionExpressionResolver(_FUNCTION_REGISTRY)
_DEFAULT_TEMPLATE_SERVICE: TemplateService | None = None
logger = logging.getLogger(__name__)


def _get_default_template_service() -> TemplateService:
    global _DEFAULT_TEMPLATE_SERVICE
    if _DEFAULT_TEMPLATE_SERVICE is None:
        _DEFAULT_TEMPLATE_SERVICE = TemplateService()
    return _DEFAULT_TEMPLATE_SERVICE


class McpUnresolvedVariableError(Exception):
    """Raised when a proxy header references an undefined environment variable."""

    def __init__(
        self,
        variable_name: str,
        header_name: str | None = None,
        message: str | None = None,
    ) -> None:
        self.variable_name = variable_name
        self.header_name = header_name
        if message is None:
            if header_name:
                message = (
                    f"Missing environment variable: '{variable_name}' "
                    f"referenced in header '{header_name}'"
                )
            else:
                message = f"Missing environment variable: '{variable_name}'"
        super().__init__(message)


def _validate_template_syntax_and_allowlist(
    content: str, header_name: str
) -> list[str]:
    """Lex and allow-list validate all template expressions in content."""
    tokens = lex_template_expressions(content)
    if not tokens:
        raise McpUnresolvedVariableError(
            content,
            header_name,
            f"Malformed template expression in header '{header_name}'",
        )
    for token in tokens:
        if not token.closed:
            raise McpUnresolvedVariableError(
                token.expression or content,
                header_name,
                f"Unclosed template expression in header '{header_name}'",
            )

    expressions = [token.expression for token in tokens]
    validation = _EXPRESSION_RESOLVER.validate_expressions(expressions)
    if not validation.is_valid:
        raise McpUnresolvedVariableError(
            validation.expression or validation.function_name or "invalid_expression",
            header_name,
            f"Invalid template expression in header '{header_name}': {validation.code}",
        )
    return [expr.strip() for expr in expressions]


def _validate_expression_dependencies(
    expr: str,
    env_vars: Mapping[str, str],
    header_name: str,
    service: TemplateService,
    visiting: tuple[str, ...],
    collected_secrets: list[str] | None = None,
) -> None:
    """Validate PyPost env_vars and OS env() dependencies recursively (fail closed)."""
    if FunctionExpressionResolver._SAFE_PATH_RE.fullmatch(expr):
        root = expr.split(".", 1)[0]
        if root not in env_vars:
            raise McpUnresolvedVariableError(
                root,
                header_name,
                f"Missing environment variable: '{root}' in header '{header_name}'",
            )
        raw_val = env_vars[root]
        if isinstance(raw_val, str) and "{{" in raw_val:
            if root in visiting:
                raise McpUnresolvedVariableError(
                    root,
                    header_name,
                    f"Cyclic environment variable reference: '{root}' in header '{header_name}'",
                )
            if len(visiting) >= MAX_VARIABLE_RESOLUTION_DEPTH:
                raise McpUnresolvedVariableError(
                    root,
                    header_name,
                    f"Maximum variable resolution depth exceeded for '{root}' "
                    f"in header '{header_name}'",
                )
            _validate_template_content(
                raw_val,
                env_vars,
                header_name,
                service,
                visiting + (root,),
                collected_secrets=collected_secrets,
            )
        return

    func_match = FunctionExpressionResolver._FUNCTION_SIGNATURE_RE.fullmatch(expr)
    if not func_match:
        raise McpUnresolvedVariableError(
            expr,
            header_name,
            f"Invalid template expression in header '{header_name}'",
        )

    func_name = func_match.group("func")
    arg = split_single_argument(func_match.group("args").strip())
    if arg is None:
        raise McpUnresolvedVariableError(
            expr,
            header_name,
            f"Invalid template expression in header '{header_name}'",
        )

    if func_name == "env":
        if _is_non_empty_quoted_literal(arg):
            os_var_name = ast.literal_eval(arg)
        else:
            _validate_expression_dependencies(
                arg,
                env_vars,
                header_name,
                service,
                visiting,
                collected_secrets=collected_secrets,
            )
            os_var_name = service.render_string(
                f"{{{{ {arg} }}}}", dict(env_vars), render_path="mcp_proxy"
            )
        os_val = os.environ.get(os_var_name, "") if os_var_name else ""
        if not os_val:
            raise McpUnresolvedVariableError(os_var_name or arg, header_name)
        if collected_secrets is not None:
            collected_secrets.append(os_val)
        return

    _validate_expression_dependencies(
        arg,
        env_vars,
        header_name,
        service,
        visiting,
        collected_secrets=collected_secrets,
    )


def _validate_template_content(
    content: str,
    env_vars: Mapping[str, str],
    header_name: str,
    service: TemplateService,
    visiting: tuple[str, ...] = (),
    collected_secrets: list[str] | None = None,
) -> None:
    """Validate all template expressions in content and their transitive dependencies."""
    expressions = _validate_template_syntax_and_allowlist(content, header_name)
    for expr in expressions:
        _validate_expression_dependencies(
            expr,
            env_vars,
            header_name,
            service,
            visiting,
            collected_secrets=collected_secrets,
        )


def collect_proxy_env_secrets(
    headers: Mapping[str, str],
    env_vars: Mapping[str, str],
    template_service: TemplateService | None = None,
) -> list[str]:
    """Collect non-empty OS environment secret values referenced by proxy headers."""
    service = template_service or _get_default_template_service()
    secrets: list[str] = []
    for header_name, header_value in headers.items():
        if not header_value or "{{" not in header_value:
            continue
        try:
            _validate_template_content(
                header_value,
                env_vars,
                header_name,
                service,
                collected_secrets=secrets,
            )
        except McpUnresolvedVariableError:
            continue
    return secrets


def resolve_proxy_headers(
    headers: Mapping[str, str],
    env_vars: Mapping[str, str],
    template_service: TemplateService | None = None,
) -> dict[str, str]:
    """Resolve dynamic template placeholders (e.g. {{ VAR }}, {{ env('KEY') }}) in proxy headers.

    Raises:
        McpUnresolvedVariableError: If any template variable, OS env var, or expression is
            missing, empty, or invalid.
    """
    service = template_service or _get_default_template_service()
    resolved: dict[str, str] = {}
    templated_count = 0
    for header_name, header_value in headers.items():
        if not header_value or "{{" not in header_value:
            resolved[header_name] = header_value
            continue

        templated_count += 1
        _validate_template_content(header_value, env_vars, header_name, service)
        resolved[header_name] = service.render_string(
            header_value, dict(env_vars), render_path="mcp_proxy"
        )

    logger.debug(
        "mcp_proxy_headers_resolved header_count=%d templated_count=%d",
        len(resolved),
        templated_count,
    )
    return resolved


def sanitize_proxy_headers(
    headers: Mapping[str, str],
    *,
    env_vars: Mapping[str, str] | None = None,
    hidden_keys: Iterable[str] | None = None,
    extra_secrets: Iterable[str] | None = None,
) -> dict[str, str]:
    """Sanitize proxy headers by redacting sensitive keys, hidden values, and extra secrets."""
    ordered_extra_secrets = sorted(
        {secret for secret in (extra_secrets or ()) if secret},
        key=len,
        reverse=True,
    )
    result: dict[str, str] = {}
    for key, value in headers.items():
        key_lower = key.lower()
        if key_lower == "authorization":
            if value.strip().lower().startswith("bearer "):
                result[key] = f"Bearer {HIDDEN_PLACEHOLDER}"
            else:
                result[key] = HIDDEN_PLACEHOLDER
        elif key_lower in _SENSITIVE_HEADER_NAMES:
            result[key] = HIDDEN_PLACEHOLDER
        else:
            redacted = sanitize_text(
                value, env_vars=env_vars, hidden_keys=hidden_keys
            )
            for secret in ordered_extra_secrets:
                redacted = redacted.replace(secret, HIDDEN_PLACEHOLDER)
            result[key] = redacted
    return result
