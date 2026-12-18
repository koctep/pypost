"""Keep collection action constructors small (PYPOST-1748)."""

from inspect import signature

import pytest

from pypost.ui.presenters.collection_import_actions import CollectionImportActions
from pypost.ui.presenters.collection_tree_actions import CollectionTreeActions


@pytest.mark.timeout(10)
@pytest.mark.parametrize("handler", [CollectionTreeActions, CollectionImportActions])
def test_collection_action_input_limit(handler: type) -> None:
    inputs = signature(handler.__init__).parameters.keys() - {"self"}
    assert len(inputs) <= 7
