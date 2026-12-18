"""Guard the six module limits and their 10% reserve (PYPOST-1749)."""

import pytest

from scripts.audit_baseline_metrics import measure_file


@pytest.mark.timeout(10)
@pytest.mark.parametrize(
    ("path", "original_cap"),
    [
        ("pypost/core/collection_item_dispatch.py", 83),
        ("pypost/core/qt/worker.py", 180),
        ("pypost/ui/presenters/collections_presenter.py", 535),
        ("pypost/core/template_service.py", 265),
        ("pypost/core/mcp_server_impl.py", 407),
        ("pypost/core/websocket_registry.py", 131),
    ],
)
def test_module_headroom(path: str, original_cap: int) -> None:
    metrics = measure_file(path)
    assert metrics.cap is not None
    assert metrics.cap <= original_cap
    assert metrics.total_lines <= metrics.cap * 9 // 10
