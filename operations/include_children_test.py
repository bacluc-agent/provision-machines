from pathlib import Path
from typing import Any

from include_children import include_children


def test_include_children_sorts_deploys_and_ignores_missing_directories(mocker: Any, tmp_path: Path) -> None:
    for child_dir in ("docker", "openwebui", "without-deploy"):
        (tmp_path / child_dir).mkdir()
    for child_dir in ("docker", "openwebui"):
        (tmp_path / child_dir / "deploy.py").touch()

    mocker.patch("include_children.os.listdir", return_value=["openwebui", "without-deploy", "docker"])
    include = mocker.patch("include_children.local.include")

    include_children(str(tmp_path))
    include_children(str(tmp_path / "nonexistent"))

    assert [call.kwargs["filename"] for call in include.call_args_list] == [
        str(tmp_path / "docker" / "deploy.py"),
        str(tmp_path / "openwebui" / "deploy.py"),
    ]
