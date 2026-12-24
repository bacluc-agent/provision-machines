import importlib.util
from pathlib import Path
from typing import Any

_MODULE_PATH = Path(__file__).parent.parent / "operations" / "include_children.py"
_SPEC = importlib.util.spec_from_file_location("include_children", _MODULE_PATH)
assert _SPEC is not None
assert _SPEC.loader is not None
include_children = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(include_children)


def test_include_children_uses_lexical_order_and_skips_invalid_children(
    tmp_path: Path, mocker: Any
) -> None:
    for child_dir in ("zulu", "alpha", "missing-deploy"):
        child_path = tmp_path / child_dir
        child_path.mkdir()
        if child_dir != "missing-deploy":
            (child_path / "deploy.py").touch()
    (tmp_path / "not-a-directory").touch()

    include = mocker.patch.object(include_children.local, "include")

    include_children.include_children(str(tmp_path))

    assert [call.kwargs["filename"] for call in include.call_args_list] == [
        str(tmp_path / "alpha" / "deploy.py"),
        str(tmp_path / "zulu" / "deploy.py"),
    ]


def test_include_children_ignores_missing_directory(tmp_path: Path, mocker: Any) -> None:
    include = mocker.patch.object(include_children.local, "include")

    include_children.include_children(str(tmp_path / "missing"))

    include.assert_not_called()
