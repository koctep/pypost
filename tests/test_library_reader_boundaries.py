"""Regression coverage for malformed library input at the parser boundary."""

import pytest

from pypost.core import collection_serializer as collections
from pypost.core import library_manifest as manifests
from pypost.core.library_manifest import ManifestDiagnosticError, deserialize_manifest_from_yaml

pytestmark = pytest.mark.timeout(15)


def test_invalid_boolean_reports_manifest_syntax_error():
    with pytest.raises(ManifestDiagnosticError) as caught:
        deserialize_manifest_from_yaml("!!bool maybe")
    assert caught.value.code == "MANIFEST_SYNTAX_ERROR"


@pytest.mark.parametrize("source", [
    "!!bool maybe", '!!int ""', "!!timestamp foo", "!!int abc",
    "!!float " + "1:" * 200 + "1.0", "- " * 6000 + "1", "!!bool CANARY_VALUE",
])
@pytest.mark.parametrize("reader, error", [
    (deserialize_manifest_from_yaml, ManifestDiagnosticError),
    (collections.deserialize_collection_from_yaml, collections.CollectionSerializationError),
])
def test_malformed_yaml(source, reader, error, caplog):
    with pytest.raises(error) as caught:
        reader(source)
    if error is ManifestDiagnosticError:
        assert caught.value.code == "MANIFEST_SYNTAX_ERROR"
    assert caught.value.__cause__ is not None
    assert "CANARY_VALUE" not in caplog.text


@pytest.mark.parametrize("reader, error", [
    (manifests.deserialize_manifest_from_json, ManifestDiagnosticError),
    (collections.deserialize_collection_from_json, collections.CollectionSerializationError),
])
def test_deep_json(reader, error):
    with pytest.raises(error) as caught:
        reader("[" * 30000 + "]" * 30000)
    if error is ManifestDiagnosticError:
        assert caught.value.code == "MANIFEST_SYNTAX_ERROR"
    assert isinstance(caught.value.__cause__, RecursionError)


@pytest.mark.parametrize("reader", [
    deserialize_manifest_from_yaml, collections.deserialize_collection_from_yaml,
])
def test_unexpected_parser_defect_propagates(reader, monkeypatch):
    def fail(source):
        raise RuntimeError("parser defect")

    monkeypatch.setattr(manifests.yaml, "safe_load", fail)
    with pytest.raises(RuntimeError, match="parser defect"):
        reader("example")
