import importlib.util
import sys
import types
from pathlib import Path
from typing import Any, cast

import pytest


def test_burp_config_deployment_is_private_and_contains_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    operations: list[dict[str, object]] = []

    class FakeHost:
        data = types.SimpleNamespace(
            backup_burp={
                "enabled": True,
                "secret_store_app_name": "backup-app",
                "secret_store_server_instance": "server",
                "secret_store_local_pw_instance": "local",
                "ppa": "ppa:burp/burp",
                "ppa_list_filename": "burp.list",
                "backup_host": "backup.example.test",
                "client_name": "client",
                "ssl_peer_cn": "backup.example.test",
            }
        )

        @staticmethod
        def get_fact(fact: Any, command: str) -> str:
            if "server" in command:
                return "server-secret-value\n"
            if "local" in command:
                return "backup-secret-value\n"
            return ""

    def put(**kwargs: Any) -> None:
        operations.append(kwargs)

    def noop(**kwargs: Any) -> None:
        return None

    pyinfra = types.ModuleType("pyinfra")
    facts_files = types.ModuleType("pyinfra.facts.files")
    facts_server = types.ModuleType("pyinfra.facts.server")
    operations_module = types.ModuleType("pyinfra.operations")
    user_module = types.ModuleType("operations.user")
    pyinfra.__dict__.update(host=FakeHost())
    facts_files.__dict__.update(File=object)
    facts_server.__dict__.update(Command=object)
    operations_module.__dict__.update(
        apt=types.SimpleNamespace(packages=noop),
        files=types.SimpleNamespace(directory=noop, link=noop, put=put),
        server=types.SimpleNamespace(shell=noop),
        systemd=types.SimpleNamespace(service=noop),
    )
    user_module.__dict__.update(get_user_name=lambda: "test-user")
    monkeypatch.setitem(sys.modules, "pyinfra", pyinfra)
    monkeypatch.setitem(sys.modules, "pyinfra.facts", types.ModuleType("pyinfra.facts"))
    monkeypatch.setitem(sys.modules, "pyinfra.facts.files", facts_files)
    monkeypatch.setitem(sys.modules, "pyinfra.facts.server", facts_server)
    monkeypatch.setitem(sys.modules, "pyinfra.operations", operations_module)
    monkeypatch.setitem(sys.modules, "operations.user", user_module)

    deploy_path = Path(__file__).parents[1] / "deploys/backup_burp/deploy.py"
    spec = importlib.util.spec_from_file_location("backup_burp_deploy", deploy_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    config = cast(Any, next(operation for operation in operations if operation["dest"] == "/etc/burp/burp.conf"))
    assert config["mode"] == "600"
    assert config["dest"] == "/etc/burp/burp.conf"
    assert "password = server-secret-value" in config["src"].getvalue()
    assert "encryption_password = backup-secret-value" in config["src"].getvalue()
