"""Context-menu actions and rename/delete flows for the collections tree."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import QMenu, QTreeView

from pypost.core.collection_messages import BUTTON_EXPORT_COLLECTION
from pypost.core.metrics_protocol import MetricsTrackerProtocol
from pypost.core.request_manager import RequestManager
from pypost.core.request_persisted_fields import copy_request_for_isolated_tab
from pypost.core.websocket_persisted_fields import copy_websocket_for_isolated_tab
from pypost.core.mcp_client_persisted_fields import copy_mcp_client_for_isolated_tab
from pypost.models.mcp_client import McpClientConnection
from pypost.models.models import RequestData
from pypost.models.websocket import WebSocketConnection
from pypost.ui.collection_item_dialogs import (
    confirm_delete,
    show_delete_failure,
    show_delete_not_found,
    show_rename_empty_name_error,
    show_rename_failure,
    show_rename_not_found,
)

if TYPE_CHECKING:
    from pypost.ui.presenters.collections_presenter import CollectionsPresenter

logger = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class TreeOperations:
    find_item: Callable[[str, str], QStandardItem | None]
    remove_item: Callable[[str, str], bool]
    refresh_tree: Callable[[], None]
    restore_tree_state: Callable[[], None]
    export_collection: Callable[[QModelIndex], None] | None = None


@dataclass(frozen=True, kw_only=True)
class TreeEvents:
    emit_collections_changed: Callable[[], None]
    emit_request_renamed: Callable[[str, str], None]
    emit_requests_deleted: Callable[[list], None]
    emit_open_isolated_tab: Callable[[RequestData], None]
    emit_open_isolated_websocket_tab: Callable[[WebSocketConnection], None] | None = None
    emit_open_isolated_mcp_client_tab: Callable[[McpClientConnection], None] | None = None
    emit_websocket_renamed: Callable[[str, str], None] | None = None
    emit_websockets_deleted: Callable[[list], None] | None = None
    emit_mcp_client_renamed: Callable[[str, str], None] | None = None
    emit_mcp_clients_deleted: Callable[[list], None] | None = None

    @classmethod
    def from_presenter(cls, presenter: CollectionsPresenter) -> TreeEvents:
        """Bind each action notification to its corresponding presenter signal."""
        return cls(
            emit_collections_changed=presenter.collections_changed.emit,
            emit_request_renamed=presenter.request_renamed.emit,
            emit_requests_deleted=presenter.requests_deleted.emit,
            emit_open_isolated_tab=presenter.open_request_in_isolated_tab.emit,
            emit_open_isolated_websocket_tab=presenter.open_websocket_in_isolated_tab.emit,
            emit_websocket_renamed=presenter.websocket_renamed.emit,
            emit_websockets_deleted=presenter.websockets_deleted.emit,
            emit_open_isolated_mcp_client_tab=presenter.open_mcp_client_in_isolated_tab.emit,
            emit_mcp_client_renamed=presenter.mcp_client_renamed.emit,
            emit_mcp_clients_deleted=presenter.mcp_clients_deleted.emit,
        )


class CollectionTreeActions:
    """Builds the collections tree context menu and runs rename/delete flows."""

    def __init__(
        self,
        view: QTreeView,
        model: QStandardItemModel,
        request_manager: RequestManager,
        metrics: MetricsTrackerProtocol,
        *,
        operations: TreeOperations,
        events: TreeEvents,
    ) -> None:
        self._view = view
        self._model = model
        self._request_manager = request_manager
        self._metrics = metrics
        self._find_item = operations.find_item
        self._remove_item = operations.remove_item
        self._refresh_tree = operations.refresh_tree
        self._restore_tree_state = operations.restore_tree_state
        self._emit_collections_changed = events.emit_collections_changed
        self._emit_request_renamed = events.emit_request_renamed
        self._emit_requests_deleted = events.emit_requests_deleted
        self._emit_open_isolated_tab = events.emit_open_isolated_tab
        self._emit_open_isolated_websocket_tab = (
            events.emit_open_isolated_websocket_tab or (lambda _conn: None)
        )
        self._emit_open_isolated_mcp_client_tab = (
            events.emit_open_isolated_mcp_client_tab or (lambda _conn: None)
        )
        self._emit_websocket_renamed = events.emit_websocket_renamed or (lambda _id, _name: None)
        self._emit_websockets_deleted = events.emit_websockets_deleted or (lambda _ids: None)
        self._emit_mcp_client_renamed = events.emit_mcp_client_renamed or (lambda _id, _name: None)
        self._emit_mcp_clients_deleted = events.emit_mcp_clients_deleted or (lambda _ids: None)
        self._export_collection = operations.export_collection
        self._pending_rename: dict | None = None

    @property
    def pending_rename(self) -> dict | None:
        return self._pending_rename

    def show_context_menu(self, pos) -> None:
        index = self._view.indexAt(pos)
        if not index.isValid():
            return

        item = self._model.itemFromIndex(index)
        item_type, item_id, item_label, data = self._resolve_item_target(item)
        if not item_type or not item_id:
            return

        menu = QMenu(self._view)

        new_tab_action = None
        if item_type == "request" and isinstance(data, RequestData):
            new_tab_action = menu.addAction("New tab")
            new_tab_action.setToolTip(
                "Open a separate copy of this request; edits in other tabs won't apply here."
            )
        elif item_type == "websocket" and isinstance(data, WebSocketConnection):
            new_tab_action = menu.addAction("New tab")
            new_tab_action.setToolTip(
                "Open a separate copy of this WebSocket profile; other tabs keep their own session."
            )
        elif item_type == "mcp_client" and isinstance(data, McpClientConnection):
            new_tab_action = menu.addAction("New tab")
            new_tab_action.setToolTip(
                "Open a separate copy of this MCP Client profile; "
                "other tabs keep their own session."
            )

        export_action = None
        export_collection = self._export_collection
        if export_collection is not None:
            export_action = menu.addAction(BUTTON_EXPORT_COLLECTION)

        rename_action = menu.addAction("Rename")
        delete_action = menu.addAction("Delete")
        selected_action = menu.exec(self._view.viewport().mapToGlobal(pos))

        if new_tab_action and selected_action == new_tab_action:
            if item_type == "request" and isinstance(data, RequestData):
                logger.info(
                    "collection_request_open_new_tab request_id=%s request_name=%s",
                    data.id,
                    data.name,
                )
                self._metrics.track_gui_new_tab_action("collections_context")
                self._emit_open_isolated_tab(copy_request_for_isolated_tab(data))
            elif item_type == "websocket" and isinstance(data, WebSocketConnection):
                logger.info(
                    "collection_websocket_open_new_tab ws_id=%s ws_name=%s",
                    data.id,
                    data.name,
                )
                self._metrics.track_gui_new_tab_action(
                    "collections_context",
                    protocol="websocket",
                )
                self._emit_open_isolated_websocket_tab(
                    copy_websocket_for_isolated_tab(data),
                )
            elif item_type == "mcp_client" and isinstance(data, McpClientConnection):
                logger.info(
                    "collection_mcp_client_open_new_tab profile_id=%s profile_name=%s",
                    data.id,
                    data.name,
                )
                self._metrics.track_gui_new_tab_action(
                    "collections_context",
                    protocol="mcp_client",
                )
                self._emit_open_isolated_mcp_client_tab(
                    copy_mcp_client_for_isolated_tab(data),
                )
            return

        if (
            export_action is not None
            and selected_action == export_action
            and export_collection is not None
        ):
            logger.info(
                "collection_export_selected item_type=%s item_id=%s",
                item_type,
                item_id,
            )
            export_collection(index)
            return

        if selected_action == rename_action:
            logger.info(
                "collection_item_rename_selected item_type=%s item_id=%s item_label=%s",
                item_type,
                item_id,
                item_label,
            )
            self._metrics.track_gui_collection_rename_action(item_type, "selected")
            self._start_rename(index)
            return

        if selected_action != delete_action:
            return

        logger.info(
            "collection_item_delete_selected item_type=%s item_id=%s item_label=%s",
            item_type,
            item_id,
            item_label,
        )
        self._metrics.track_gui_collection_delete_action(item_type, "selected")

        if not confirm_delete(self._view, item_label):
            logger.info(
                "collection_item_delete_cancelled item_type=%s item_id=%s",
                item_type,
                item_id,
            )
            self._metrics.track_gui_collection_delete_action(item_type, "cancelled")
            return

        self.handle_delete(item_id, item_type, item_label)

    def _start_rename(self, index) -> None:
        if self._pending_rename:
            return
        item = self._model.itemFromIndex(index)
        item_type, item_id, _, data = self._resolve_item_target(item)
        if not item_type or not item_id:
            return

        self._pending_rename = {"item_id": item_id, "item_type": item_type}
        item.setEditable(True)
        self._view.setCurrentIndex(index)
        self._view.edit(index)

    def is_rename_index(self, index) -> bool:
        if not self._pending_rename:
            return False
        item = self._model.itemFromIndex(index)
        if item is None:
            return False
        item_type, item_id, _, _ = self._resolve_item_target(item)
        return (
            item_id == self._pending_rename["item_id"]
            and item_type == self._pending_rename["item_type"]
        )

    def handle_rename_cancelled(self) -> None:
        if not self._pending_rename:
            return

        item_type = self._pending_rename["item_type"]
        item_id = self._pending_rename["item_id"]
        logger.info(
            "collection_item_rename_cancelled item_type=%s item_id=%s",
            item_type,
            item_id,
        )
        self._metrics.track_gui_collection_rename_action(item_type, "cancelled")
        self._pending_rename = None
        self._finish_rename_tree_update(item_id, item_type)

    def handle_rename_rejected_empty(self) -> None:
        if not self._pending_rename:
            return

        item_type = self._pending_rename["item_type"]
        item_id = self._pending_rename["item_id"]
        logger.warning(
            "collection_item_rename_rejected_empty item_type=%s item_id=%s",
            item_type,
            item_id,
        )
        self._metrics.track_gui_collection_rename_action(item_type, "rejected_empty")
        show_rename_empty_name_error(self._view)
        item = self._find_item(item_id, item_type)
        self._pending_rename = None
        self._finish_rename_tree_update(item_id, item_type, item)

    def handle_rename_committed(self, new_name: str) -> None:
        if not self._pending_rename:
            return

        item_type = self._pending_rename["item_type"]
        item_id = self._pending_rename["item_id"]
        item = self._find_item(item_id, item_type)
        self._pending_rename = None

        if item is None:
            logger.warning(
                "collection_item_rename_not_found_in_model item_type=%s item_id=%s",
                item_type,
                item_id,
            )
            self._metrics.track_gui_collection_rename_action(item_type, "not_found")
            self._finish_rename_tree_update(item_id, item_type)
            return

        try:
            renamed = self._request_manager.rename_collection_item(item_id, item_type, new_name)
        except Exception as exc:
            logger.error(
                "collection_item_rename_failed item_type=%s item_id=%s new_name=%s error=%s",
                item_type,
                item_id,
                new_name,
                exc,
            )
            self._metrics.track_gui_collection_rename_action(item_type, "error")
            show_rename_failure(self._view, item.text(), exc)
            self._finish_rename_tree_update(item_id, item_type, item)
            return

        if not renamed:
            logger.warning(
                "collection_item_rename_not_found item_type=%s item_id=%s new_name=%s",
                item_type,
                item_id,
                new_name,
            )
            self._metrics.track_gui_collection_rename_action(item_type, "not_found")
            show_rename_not_found(self._view, item.text())
            self._finish_rename_tree_update(item_id, item_type, item)
            return

        logger.info(
            "collection_item_rename_succeeded item_type=%s item_id=%s new_name=%s",
            item_type,
            item_id,
            new_name,
        )
        self._metrics.track_gui_collection_rename_action(item_type, "succeeded")

        if item_type == "request":
            self._emit_request_renamed(item_id, new_name)
        elif item_type == "websocket":
            self._emit_websocket_renamed(item_id, new_name)
        elif item_type == "mcp_client":
            self._emit_mcp_client_renamed(item_id, new_name)

        self._finish_rename_tree_update(item_id, item_type, item, new_name=new_name)
        self._emit_collections_changed()

    def handle_delete(self, item_id: str, item_type: str, item_label: str) -> None:
        affected_request_ids = self._affected_request_ids(item_id, item_type)
        affected_websocket_ids = self._affected_websocket_ids(item_id, item_type)
        affected_mcp_client_ids = self._affected_mcp_client_ids(item_id, item_type)
        try:
            deleted = self._request_manager.delete_collection_item(item_id, item_type)
        except Exception as exc:
            logger.error(
                "collection_item_delete_failed item_type=%s item_id=%s error=%s",
                item_type,
                item_id,
                exc,
            )
            self._metrics.track_gui_collection_delete_action(item_type, "error")
            show_delete_failure(self._view, item_label, exc)
            return

        if not deleted:
            logger.warning(
                "collection_item_delete_not_found item_type=%s item_id=%s",
                item_type,
                item_id,
            )
            self._metrics.track_gui_collection_delete_action(item_type, "not_found")
            show_delete_not_found(self._view, item_label)
            return

        logger.info(
            "collection_item_delete_succeeded item_type=%s item_id=%s",
            item_type,
            item_id,
        )
        self._metrics.track_gui_collection_delete_action(item_type, "succeeded")
        if affected_request_ids:
            self._emit_requests_deleted(affected_request_ids)
        if affected_websocket_ids:
            self._emit_websockets_deleted(affected_websocket_ids)
        if affected_mcp_client_ids:
            self._emit_mcp_clients_deleted(affected_mcp_client_ids)
        if not self._remove_item(item_id, item_type):
            self._refresh_tree()
            self._restore_tree_state()
        self._emit_collections_changed()

    def _resolve_item_target(self, item: QStandardItem) -> tuple:
        data = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(data, RequestData):
            return "request", data.id, item.text(), data
        if isinstance(data, WebSocketConnection):
            return "websocket", data.id, item.text(), data
        if isinstance(data, McpClientConnection):
            return "mcp_client", data.id, item.text(), data
        if isinstance(data, str):
            return "collection", data, item.text(), data
        return None, None, item.text(), data

    def _canonical_item_label(self, item_id: str, item_type: str) -> str | None:
        for col in self._request_manager.get_collections():
            if item_type == "collection" and col.id == item_id:
                return col.name
            if item_type == "request":
                for req in col.requests:
                    if req.id == item_id:
                        return f"{req.method} {req.name}"
            if item_type == "websocket":
                for ws in col.websockets:
                    if ws.id == item_id:
                        return f"ws {ws.name}"
            if item_type == "mcp_client":
                for profile in col.mcp_clients:
                    if profile.id == item_id:
                        return f"mcp {profile.name}"
        return None

    def _sync_rename_tree_item(
        self,
        item: QStandardItem,
        item_id: str,
        item_type: str,
        *,
        new_name: str | None = None,
    ) -> None:
        item.setEditable(False)
        if new_name is not None:
            if item_type == "request":
                for col in self._request_manager.get_collections():
                    for req in col.requests:
                        if req.id == item_id:
                            item.setData(req, Qt.ItemDataRole.UserRole)
                            item.setText(f"{req.method} {req.name}")
                            return
            elif item_type == "websocket":
                for col in self._request_manager.get_collections():
                    for ws in col.websockets:
                        if ws.id == item_id:
                            item.setData(ws, Qt.ItemDataRole.UserRole)
                            item.setText(f"ws {ws.name}")
                            return
            elif item_type == "mcp_client":
                for col in self._request_manager.get_collections():
                    for profile in col.mcp_clients:
                        if profile.id == item_id:
                            item.setData(profile, Qt.ItemDataRole.UserRole)
                            item.setText(f"mcp {profile.name}")
                            return
            else:
                item.setText(new_name)
            return

        label = self._canonical_item_label(item_id, item_type)
        if label is not None:
            item.setText(label)

    def _finish_rename_tree_update(
        self,
        item_id: str,
        item_type: str,
        item: QStandardItem | None = None,
        *,
        new_name: str | None = None,
    ) -> None:
        if item is None:
            item = self._find_item(item_id, item_type)
        if item is None:
            logger.warning(
                "collection_item_rename_tree_sync_fallback item_type=%s item_id=%s",
                item_type,
                item_id,
            )
            self._refresh_tree()
            self._restore_tree_state()
            return
        self._sync_rename_tree_item(item, item_id, item_type, new_name=new_name)

    def _affected_request_ids(self, item_id: str, item_type: str) -> list[str]:
        if item_type == "request":
            return [item_id]
        if item_type == "collection":
            for col in self._request_manager.get_collections():
                if col.id == item_id:
                    return [req.id for req in col.requests]
        return []

    def _affected_websocket_ids(self, item_id: str, item_type: str) -> list[str]:
        if item_type == "websocket":
            return [item_id]
        if item_type == "collection":
            for col in self._request_manager.get_collections():
                if col.id == item_id:
                    return [ws.id for ws in col.websockets]
        return []

    def _affected_mcp_client_ids(self, item_id: str, item_type: str) -> list[str]:
        if item_type == "mcp_client":
            return [item_id]
        if item_type == "collection":
            for col in self._request_manager.get_collections():
                if col.id == item_id:
                    return [profile.id for profile in col.mcp_clients]
        return []
