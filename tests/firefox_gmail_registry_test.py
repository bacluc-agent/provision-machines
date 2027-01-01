import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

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


@pytest.mark.parametrize("registry", ["not json", '{"version": 1}'])
def test_deploy_does_not_write_unrecognized_registry(monkeypatch: pytest.MonkeyPatch, registry: str) -> None:
    registry_writes: list[str] = []
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1]))

    class Files:
        def directory(self, **kwargs: object) -> None:
            return None

        def file(self, **kwargs: object) -> SimpleNamespace:
            return SimpleNamespace(changed=False)

        def put(self, **kwargs: object) -> SimpleNamespace:
            registry_writes.append(str(kwargs["dest"]))
            return SimpleNamespace(changed=False)

    class Server:
        def shell(self, **kwargs: object) -> None:
            return None

    host = SimpleNamespace(
        data=SimpleNamespace(firefox_gmail={"enabled": True}),
        get_fact=lambda fact, path: [registry] if fact is not None else None,
    )
    pyinfra = ModuleType("pyinfra")
    vars(pyinfra)["host"] = host
    facts = ModuleType("pyinfra.facts")
    facts_files = ModuleType("pyinfra.facts.files")
    vars(facts_files)["File"] = object
    vars(facts_files)["FileContents"] = object
    operations = ModuleType("pyinfra.operations")
    vars(operations)["files"] = Files()
    vars(operations)["server"] = Server()
    user_operations = ModuleType("operations.user")
    vars(user_operations)["get_user_name"] = lambda: "runner"
    monkeypatch.setitem(sys.modules, "pyinfra", pyinfra)
    monkeypatch.setitem(sys.modules, "pyinfra.facts", facts)
    monkeypatch.setitem(sys.modules, "pyinfra.facts.files", facts_files)
    monkeypatch.setitem(sys.modules, "pyinfra.operations", operations)
    monkeypatch.setitem(sys.modules, "operations.user", user_operations)

    spec = importlib.util.spec_from_file_location(
        "firefox_gmail_deploy", Path(__file__).parents[1] / "deploys/firefox_gmail/deploy.py"
    )
    assert spec is not None
    assert spec.loader is not None
    with pytest.raises(ValueError):
        spec.loader.exec_module(importlib.util.module_from_spec(spec))

    assert not any(path.endswith("/taskbartabs/taskbartabs.json") for path in registry_writes)


def test_disabled_deploy_schedules_no_operations(monkeypatch: pytest.MonkeyPatch) -> None:
    operations_scheduled: list[str] = []
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1]))

    class Files:
        def directory(self, **kwargs: object) -> None:
            operations_scheduled.append("directory")

        def file(self, **kwargs: object) -> SimpleNamespace:
            operations_scheduled.append("file")
            return SimpleNamespace(changed=False)

        def put(self, **kwargs: object) -> SimpleNamespace:
            operations_scheduled.append("put")
            return SimpleNamespace(changed=False)

    class Server:
        def shell(self, **kwargs: object) -> None:
            operations_scheduled.append("shell")

    host = SimpleNamespace(data=SimpleNamespace(firefox_gmail={"enabled": False}))
    pyinfra = ModuleType("pyinfra")
    vars(pyinfra)["host"] = host
    facts = ModuleType("pyinfra.facts")
    facts_files = ModuleType("pyinfra.facts.files")
    vars(facts_files)["File"] = object
    vars(facts_files)["FileContents"] = object
    operations = ModuleType("pyinfra.operations")
    vars(operations)["files"] = Files()
    vars(operations)["server"] = Server()
    user_operations = ModuleType("operations.user")
    vars(user_operations)["get_user_name"] = lambda: "runner"
    monkeypatch.setitem(sys.modules, "pyinfra", pyinfra)
    monkeypatch.setitem(sys.modules, "pyinfra.facts", facts)
    monkeypatch.setitem(sys.modules, "pyinfra.facts.files", facts_files)
    monkeypatch.setitem(sys.modules, "pyinfra.operations", operations)
    monkeypatch.setitem(sys.modules, "operations.user", user_operations)

    spec = importlib.util.spec_from_file_location(
        "firefox_gmail_disabled_deploy", Path(__file__).parents[1] / "deploys/firefox_gmail/deploy.py"
    )
    assert spec is not None
    assert spec.loader is not None
    spec.loader.exec_module(importlib.util.module_from_spec(spec))

    assert operations_scheduled == []
