import importlib.util
import json
from pathlib import Path

import pytest

_REGISTRY = Path(__file__).parents[1] / "deploys/firefox_gmail/registry.py"
_SPEC = importlib.util.spec_from_file_location("firefox_gmail_registry", _REGISTRY)
assert _SPEC is not None
assert _SPEC.loader is not None
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)
read_registry_tabs = _MODULE.read_registry_tabs


def test_read_registry_tabs_rejects_unrecognized_structure() -> None:
    with pytest.raises(ValueError):
        read_registry_tabs(['{"version": 1}'])


def test_read_registry_tabs_rejects_invalid_json() -> None:
    with pytest.raises(ValueError):
        read_registry_tabs(["not json"])


def test_read_registry_tabs_preserves_existing_tabs() -> None:
    tabs = [{"id": "other", "name": "Other"}]

    assert read_registry_tabs([json.dumps({"version": 1, "taskbarTabs": tabs})]) == tabs
