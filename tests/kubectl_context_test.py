import ast
import os
import shutil
import subprocess
from pathlib import Path

import pytest

_DEPLOY = Path(__file__).parents[1] / "deploys" / "kubectl" / "deploy.py"


def _context_management() -> str:
    tree = ast.parse(_DEPLOY.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "context_management" for target in node.targets
        ):
            value = ast.literal_eval(node.value)
            assert isinstance(value, str)
            return value
    raise AssertionError("context_management assignment not found")


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_kubeconfig_discovery_preserves_spaced_paths(shell: str, tmp_path: Path) -> None:
    if shutil.which(shell) is None:
        pytest.skip(f"{shell} is not installed")

    home = tmp_path / "home with spaces"
    config_dir = home / ".kube" / "config.d"
    config_dir.mkdir(parents=True)
    configs = [config_dir / "01 first", config_dir / "02\nsecond"]
    for config in configs:
        config.touch()

    script = "yq() { :; }\n" + _context_management() + '\nprintf "%s\\0" "$KUBECONFIG"\n'
    result = subprocess.run(
        [shell, "-c", script],
        check=True,
        env={**os.environ, "HOME": str(home), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
    )

    kubeconfig = result.stdout.rstrip("\0").split("\0")[-1].split(":")
    generated = {value for value in kubeconfig if kubeconfig.count(value) == 2}
    assert len(generated) == 1
    assert sorted(set(kubeconfig) - generated) == sorted(
        {str(config_dir / "empty"), *(str(config) for config in configs)}
    )
