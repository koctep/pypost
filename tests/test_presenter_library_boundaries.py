"""Library operation outcomes when file, guard and cleanup operations fail."""

from unittest.mock import Mock, patch

import pytest

from pypost.core.qt.library_operation_worker import LibraryOperationWorker
from pypost.models.git_library import GitOperationResult
from pypost.ui.presenters.library_presenter import LibraryPresenter

pytestmark = pytest.mark.timeout(15)


@pytest.fixture
def presenter(qapp, tmp_path):
    service = Mock(base_dir=tmp_path)
    root = tmp_path / "sample"
    root.mkdir()
    (root / "pypost-library.yaml").write_text("!!bool maybe", encoding="utf-8")
    service.get_library_dir.return_value = root
    presenter = LibraryPresenter(service=service, overlay_manager=Mock())
    presenter.load_libraries()
    return presenter


@pytest.mark.parametrize("operation", ["pull", "checkout", "clone"])
def test_bad_manifest_preserves_success(presenter, operation):
    completed, manifests = [], []
    presenter.operation_completed.connect(completed.append)
    presenter.manifest_loaded.connect(manifests.append)
    result = GitOperationResult(success=True, operation=operation, library_id="sample")
    presenter.refresh_status = Mock()
    if operation == "pull":
        presenter._pull_for_library = Mock(return_value=result)
        presenter.pull_library("sample")
    elif operation == "checkout":
        presenter._switch_for_library = Mock(return_value=result)
        presenter.switch_branch("sample", "main")
    else:
        presenter.service.clone.return_value = result
        presenter.clone_library("sample")
    assert completed == [result]
    assert manifests == [None]


def test_manifest_defect_propagates(presenter):
    target = "pypost.ui.presenters.library_presenter.find_and_read_manifest"
    with patch(target, side_effect=RuntimeError), pytest.raises(RuntimeError):
        presenter.refresh_manifest("sample")


def test_guard_blocks_known_error(presenter):
    presenter.check_dirty = Mock(side_effect=OSError)
    assert presenter.guard_operation("sample", "pull").is_blocked


@pytest.mark.parametrize("switch", [True, False])
def test_guard_defect_reports_worker_failure_before_mutation(presenter, switch):
    defect = RuntimeError("guard defect")
    presenter.check_dirty = Mock(side_effect=defect)
    presenter._pull_for_library = Mock()
    presenter._switch_for_library = Mock()
    if switch:
        worker = LibraryOperationWorker(presenter._switch_branch_worker, "sample", "main", None)
    else:
        worker = LibraryOperationWorker(presenter._pull_worker, "sample", None)
    failures = []
    worker.operation_failed.connect(failures.append)
    worker.run()
    assert failures == [defect]
    presenter._pull_for_library.assert_not_called()
    presenter._switch_for_library.assert_not_called()


@pytest.mark.parametrize("error", [OSError, RuntimeError])
def test_overlay_cleanup_after_delete(presenter, error, caplog):
    def remove(key):
        root = presenter.get_local_path(key)
        (root / "pypost-library.yaml").unlink()
        root.rmdir()
        return True

    presenter.service.delete_library.side_effect = remove
    presenter.overlay_manager.delete_overlay.side_effect = error
    if error is RuntimeError:
        with pytest.raises(RuntimeError):
            presenter.delete_library("sample", confirmed=True)
        assert "library_operation_failed" in caplog.text
        assert presenter.load_libraries() == []
    else:
        assert presenter.delete_library("sample", confirmed=True)
        assert "library_overlay_delete_failed" in caplog.text
    assert presenter.list_entries() == []
    presenter.service.delete_library.assert_called_once_with("sample")


def test_status_defect_reports_safe_location(presenter, caplog):
    def fail_status(key):
        raise RuntimeError("CANARY_STATUS")

    presenter._status_for_library = fail_status
    status = presenter.refresh_status("sample")
    assert status.is_stale
    assert "library_operation_failed" in caplog.text
    assert "library_status_refresh_failed" in caplog.text
    assert " in fail_status" in caplog.text
    assert "CANARY_STATUS" not in caplog.text
