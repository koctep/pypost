"""CI failure artifact uploads, retention and proof documentation contracts."""

from pathlib import Path

import pytest

from tests.helpers.ci_workflow_yaml import workflow_job_block

pytestmark = pytest.mark.timeout(10)

_ROOT = Path(__file__).resolve().parents[1]
_DOCS = _ROOT / "doc" / "dev"
_FAILURE_DOC = _DOCS / "agent_e2e_failure_artifacts.md"
_NOTES = _ROOT / "ai-tasks" / "PYPOST-911" / "live-proof-notes.md"
_WORKFLOW = _ROOT / ".github" / "workflows" / "test.yml"
_ARTIFACT_PATH = "artifacts/agent_e2e/"
_ARTIFACT_NAME = "agent-e2e-failure-artifacts"


@pytest.fixture(scope="module")
def docs() -> str:
    paths = (_FAILURE_DOC, _DOCS / "agent_e2e.md", _DOCS / "testing.md")
    return "\n".join(path.read_text(encoding="utf-8") for path in paths)


@pytest.fixture(scope="module")
def proof_notes() -> str:
    assert _NOTES.is_file()
    return _NOTES.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def workflow() -> str:
    return _WORKFLOW.read_text(encoding="utf-8")


@pytest.mark.timeout(10)
def test_docs_record_enable_failure_artifact_upload(docs: str) -> None:
    assert "PYPOST-874" in docs
    assert "enable" in docs.lower()
    assert _ARTIFACT_NAME in docs


@pytest.mark.timeout(10)
def test_docs_record_enable_matrix_failure_artifact_upload(docs: str) -> None:
    assert "PYPOST-909" in docs
    assert "enable" in docs.lower()
    assert "matrix" in docs.lower()
    assert f"{_ARTIFACT_NAME}-" in docs


@pytest.mark.timeout(10)
@pytest.mark.parametrize(
    ("job", "artifact"),
    [
        ("agent-e2e", _ARTIFACT_NAME),
        ("test", _ARTIFACT_NAME + "-${{ matrix.python-version }}"),
    ],
    ids=["agent-e2e", "matrix"],
)
def test_failure_upload(workflow: str, job: str, artifact: str) -> None:
    block = workflow_job_block(workflow, job, workflow_path=_WORKFLOW)
    assert "upload-artifact" in block
    assert _ARTIFACT_PATH in block
    assert "if: failure()" in block
    assert artifact in block


@pytest.mark.timeout(10)
def test_docs_record_failure_artifact_retention_days(docs: str) -> None:
    assert "PYPOST-910" in docs
    assert "retention" in docs.lower()
    assert "14" in docs


@pytest.mark.timeout(10)
def test_workflow_sets_retention_on_agent_e2e_failure_uploads(workflow: str) -> None:
    for job in ("agent-e2e", "test"):
        block = workflow_job_block(workflow, job, workflow_path=_WORKFLOW)
        # Ignore unrelated retention settings before the failure upload.
        _, path, region = block.partition(_ARTIFACT_PATH)
        assert path, job
        assert "retention-days: 14" in region, job


@pytest.mark.timeout(10)
def test_docs_record_deferred_artifacts_ui_proof_procedure(docs: str) -> None:
    assert "PYPOST-911" in docs
    assert "defer" in docs.lower()
    assert _ARTIFACT_NAME in docs
    assert "what to capture" in docs.lower()
    assert "live-proof-notes.md" in docs


@pytest.mark.timeout(10)
def test_live_proof_notes_stub_exists_for_maintainers(proof_notes: str) -> None:
    lower = proof_notes.lower()
    assert "PYPOST-911" in proof_notes
    assert "defer" in lower or "captured" in lower
    assert "checklist" in lower


@pytest.mark.timeout(10)
def test_live_proof_notes_record_pypost_933_rescan(proof_notes: str) -> None:
    lower = proof_notes.lower()
    assert "PYPOST-933" in proof_notes
    assert "re-scan" in lower
    assert "defer" in lower or "captured" in lower


@pytest.mark.timeout(10)
def test_failure_doc_references_pypost_933_rescan() -> None:
    assert "PYPOST-933" in _FAILURE_DOC.read_text(encoding="utf-8")
