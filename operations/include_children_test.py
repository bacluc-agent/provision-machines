import os
from pathlib import Path

import include_children as include_children_module
from pytest_mock import MockerFixture


def test_include_children_includes_deploys_in_lexical_order(
    tmp_path: Path, mocker: MockerFixture
) -> None:
    deploy_dirs = ["zeta", "alpha"]
    for child_dir in deploy_dirs:
        child_path = tmp_path / child_dir
        child_path.mkdir()
        (child_path / "deploy.py").touch()
    (tmp_path / "empty").mkdir()
    (tmp_path / "regular.txt").touch()

    mocker.patch.object(
        include_children_module.os,
        "listdir",
        return_value=["zeta", "regular.txt", "empty", "alpha"],
    )
    include = mocker.patch.object(include_children_module.local, "include")

    include_children_module.include_children(str(tmp_path))

    assert [call.kwargs["filename"] for call in include.call_args_list] == [
        os.path.join(str(tmp_path), "alpha", "deploy.py"),
        os.path.join(str(tmp_path), "zeta", "deploy.py"),
    ]
