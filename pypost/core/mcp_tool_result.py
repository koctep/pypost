"""Format sanitized MCP tool responses for agents."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from pypost.core.mcp_response_sanitizer import McpResponseSanitizer
from pypost.core.request_service import ExecutionResult


def _tool_result_has_error(result: ExecutionResult) -> bool:
    """True when PyPost failed to execute the request (not upstream HTTP 4xx/5xx)."""
    if result.execution_error is not None:
        return True
    return result.response.status_code == 0


def format_structured_tool_result(
    result: ExecutionResult,
    *,
    env_vars: dict[str, str] | None = None,
    hidden_keys: set[str] | None = None,
    hidden_response_fields: Sequence[str] | None = None,
) -> str:
    """Serialize ExecutionResult as agent-facing JSON (status, error, body, optional logs)."""
    env, hidden = env_vars or {}, hidden_keys or set()
    body = McpResponseSanitizer.sanitize_body(
        result.response.body,
        env_vars=env,
        hidden_keys=hidden,
        hidden_response_fields=hidden_response_fields,
    )
    payload: dict[str, Any] = {
        "status": result.response.status_code,
        "error": _tool_result_has_error(result),
        "body": body,
    }
    if result.script_logs:
        payload["logs"] = McpResponseSanitizer.sanitize_logs(
            result.script_logs, env_vars=env, hidden_keys=hidden
        )
    if result.execution_error is not None:
        payload["error_category"] = result.execution_error.category.value
        payload["error_message"] = result.execution_error.message
        if result.execution_error.detail is not None:
            payload["error_detail"] = McpResponseSanitizer.sanitize_text(
                result.execution_error.detail, env_vars=env, hidden_keys=hidden
            )
    return json.dumps(payload, ensure_ascii=False)
