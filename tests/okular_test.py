import ast
from pathlib import Path


def test_okular_refreshes_apt_cache_before_install() -> None:
    deploy = ast.parse((Path(__file__).parents[1] / "deploys/okular/deploy.py").read_text())
    calls = [
        node.func.attr
        for node in ast.walk(deploy)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "apt"
    ]

    assert calls[:2] == ["update", "packages"]
