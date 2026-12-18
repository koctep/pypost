# SOLID Audit Baseline Metrics

**Baseline date:** 2026-06-11

## MainWindow regression guard

| Metric | Audit era (PYPOST-40) | Baseline | Cap |
| --- | ---: | ---: | ---: |
| `main_window.py` file LOC | 1040 | 462 | 477 |
| `MainWindow` class LOC | 1040 | 414 | 426 |

## Module inventory caps

| Module | Audit era LOC | Baseline LOC | Cap |
| --- | ---: | ---: | ---: |
| `pypost/core/collection_item_dispatch.py` | — | 70 | 83 |
| `pypost/core/encryption_migration.py` | — | 752 | 828 |
| `pypost/core/http_client.py` | 198 | 404 | 418 |
| `pypost/core/mcp_server_impl.py` | 231 | 357 | 407 |
| `pypost/core/qt/metrics.py` | 286 | 63 | 70 |
| `pypost/core/qt/metrics_tracking.py` | — | 166 | 180 |
| `pypost/core/qt/metrics_websocket.py` | — | 40 | 45 |
| `pypost/core/qt/worker.py` | 57 | 160 | 180 |
| `pypost/core/request_manager.py` | 201 | 250 | 264 |
| `pypost/core/request_service.py` | 95 | 453 | — |
| `pypost/core/storage.py` | 80 | 364 | 380 |
| `pypost/core/template_service.py` | 36 | 230 | 265 |
| `pypost/core/websocket_registry.py` | — | 117 | 131 |
| `pypost/ui/mcp_persistence_transaction.py` | — | 857 | 943 |
| `pypost/ui/mcp_server_controller.py` | — | 482 | 795 |
| `pypost/ui/presenters/collection_import_actions.py` | — | 794 | 874 |
| `pypost/ui/presenters/collections_presenter.py` | — | 479 | 535 |
| `pypost/ui/presenters/env_presenter.py` | — | 406 | 482 |
| `pypost/ui/presenters/mcp_controls_presenter.py` | — | 391 | 407 |
| `pypost/ui/presenters/tabs_presenter.py` | — | 1095 | 1165 |
| `pypost/ui/widgets/library_manager_panel.py` | — | 920 | 1012 |
| `pypost/ui/widgets/mixins.py` | — | 396 | 411 |
| `pypost/ui/widgets/request_editor.py` | — | 734 | 808 |

Regenerate:

```sh
make baseline-metrics
```
