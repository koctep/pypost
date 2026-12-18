"""Resolve saved items against the live request and WebSocket indexes."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import TYPE_CHECKING

from pypost.models.models import Collection
from pypost.models.websocket import WebSocketConnection

if TYPE_CHECKING:
    from pypost.core.request_manager import RequestManager


def resolve_item(
    item_id: str,
    request_manager: RequestManager,
    ws_index: Mapping[str, tuple[WebSocketConnection, Collection]],
    logger: logging.Logger,
) -> tuple[str, object, Collection] | None:
    req_match = request_manager.find_request(item_id)
    if req_match is not None:
        req, col = req_match
        logger.debug("find_item_resolved item_id=%s kind=request col_id=%s", item_id, col.id)
        return ("request", req, col)

    ws_match = ws_index.get(item_id)
    if ws_match is not None:
        conn, col = ws_match
        logger.debug("find_item_resolved item_id=%s kind=websocket col_id=%s", item_id, col.id)
        return ("websocket", conn, col)

    logger.debug("find_item_not_found item_id=%s", item_id)
    return None
