import ast
import os
import subprocess
import time
from pathlib import Path

DEPLOY = Path(__file__).parents[1] / "deploys/development_tools/nvm/deploy.py"


def render_cleanup(name: str) -> str:
    tree = ast.parse(DEPLOY.read_text())
    assign = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == name for target in node.targets)
    )
    assert isinstance(assign.value, ast.JoinedStr)
    rendered: str = eval(
        compile(ast.Expression(assign.value), "<cleanup>", "eval"), {"user": "testuser", "__builtins__": {}}
    )
    return rendered


def run_cleanup(script_text: str, old_root: str, new_root: Path, tmp_path: Path) -> subprocess.CompletedProcess[str]:
    script = tmp_path / "cleanup.sh"
    script.write_text(script_text.replace(old_root, str(new_root)))
    return subprocess.run(["sh", str(script)], cwd=tmp_path, text=True, capture_output=True, timeout=10)


def test_node_modules_cleanup_handles_spaces(tmp_path: Path) -> None:
    projects = tmp_path / "projects"
    old_dir = projects / "my project" / "node_modules" / "pkg"
    old_dir.mkdir(parents=True)
    (old_dir / "file").write_text("old")
    sentinel = projects / "my"
    sentinel.write_text("keep")
    fresh_dir = projects / "fresh project" / "node_modules"
    fresh_dir.mkdir(parents=True)
    (fresh_dir / "file").write_text("fresh")
    old = time.time() - 30 * 86400
    os.utime(old_dir.parent, (old, old))
    result = run_cleanup(render_cleanup("node_modules_cleanup"), "/home/testuser/projects", projects, tmp_path)
    assert result.returncode == 0, result.stderr
    assert not old_dir.parent.exists()
    assert sentinel.exists()
    assert fresh_dir.exists()


def test_node_versions_cleanup_handles_spaces(tmp_path: Path) -> None:
    versions = tmp_path / "versions"
    old_dir = versions / "v20 old"
    old_dir.mkdir(parents=True)
    (old_dir / "file").write_text("old")
    sentinel = versions / "v20"
    sentinel.write_text("keep")
    fresh_dir = versions / "v22 new"
    fresh_dir.mkdir()
    (fresh_dir / "file").write_text("fresh")
    old = time.time() - 210 * 86400
    os.utime(old_dir, (old, old))
    result = run_cleanup(
        render_cleanup("node_versions_cleanup"), "/home/testuser/.nvm/versions/node/", versions, tmp_path
    )
    assert result.returncode == 0, result.stderr
    assert not old_dir.exists()
    assert sentinel.exists()
    assert fresh_dir.exists()
