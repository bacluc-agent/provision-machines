import os
from pathlib import Path

import pytest
from include_children import include_children
from pyinfra import local


def test_include_children_includes_in_sorted_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ["b_deploy", "a_deploy", "no_deploy"]:
        (tmp_path / name).mkdir()
    for name in ["b_deploy", "a_deploy"]:
        (tmp_path / name / "deploy.py").touch()
    (tmp_path / "plain_file").touch()

    monkeypatch.setattr(os, "listdir", lambda directory: ["b_deploy", "plain_file", "no_deploy", "a_deploy"])
    included: list[str] = []
    monkeypatch.setattr(local, "include", lambda filename: included.append(filename))

    include_children(str(tmp_path))

    assert included == [str(tmp_path / "a_deploy" / "deploy.py"), str(tmp_path / "b_deploy" / "deploy.py")]


def test_include_children_returns_for_non_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plain_file = tmp_path / "plain_file"
    plain_file.touch()
    included: list[str] = []
    monkeypatch.setattr(local, "include", lambda filename: included.append(filename))

    include_children(str(plain_file))

    assert included == []
