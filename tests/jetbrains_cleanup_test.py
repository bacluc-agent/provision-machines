import contextlib
import importlib.util
import io
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parent.parent / "deploys" / "jetbrains_cleanup" / "files" / "jetbrains_cleanup.py"
_spec = importlib.util.spec_from_file_location("jetbrains_cleanup", _SCRIPT)
assert _spec is not None
assert _spec.loader is not None
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def test_keeps_newest_version_and_removes_older_ones(tmp_path: Path) -> None:
    root = tmp_path / "JetBrains"
    (root / "PyCharm2025.3").mkdir(parents=True)
    (root / "PyCharm2026.2").mkdir()
    (root / "PyCharm2026.3").mkdir()

    assert mod.main([str(root)]) == 0
    assert sorted(entry.name for entry in root.iterdir()) == ["PyCharm2026.3"]


def test_orders_versions_numerically(tmp_path: Path) -> None:
    root = tmp_path / "JetBrains"
    (root / "PhpStorm2026.9").mkdir(parents=True)
    (root / "PhpStorm2026.10").mkdir()

    assert mod.main([str(root)]) == 0
    assert [entry.name for entry in root.iterdir()] == ["PhpStorm2026.10"]


def test_leaves_unversioned_entries_files_and_symlinks_alone(tmp_path: Path) -> None:
    root = tmp_path / "JetBrains"
    root.mkdir()
    (root / "Daemon").mkdir()
    (root / "air-mobile").mkdir()
    (root / "PyCharm2025.3").mkdir()
    (root / "PyCharm2026.3").mkdir()
    (root / "notes.txt").write_text("keep")
    target = tmp_path / "target"
    target.mkdir()
    (root / "link").symlink_to(target)

    assert mod.main([str(root)]) == 0
    assert (root / "Daemon").is_dir()
    assert (root / "air-mobile").is_dir()
    assert (root / "notes.txt").is_file()
    assert (root / "link").is_symlink()
    assert target.is_dir()
    assert not (root / "PyCharm2025.3").exists()


def test_keeps_same_product_with_equal_versions(tmp_path: Path) -> None:
    root = tmp_path / "JetBrains"
    (root / "PhpStorm2026.3").mkdir(parents=True)
    (root / "Phpstorm2026.3").mkdir()

    assert mod.main([str(root)]) == 0
    assert sorted(entry.name for entry in root.iterdir()) == ["PhpStorm2026.3", "Phpstorm2026.3"]


def test_keeps_newest_version_per_root(tmp_path: Path) -> None:
    first = tmp_path / "one" / "JetBrains"
    second = tmp_path / "two" / "JetBrains"
    first.mkdir(parents=True)
    second.mkdir(parents=True)
    (first / "PyCharm2026.3").mkdir()
    (first / "GitClient2025.3").mkdir()
    (second / "PyCharm2026.2").mkdir()
    (second / "GitClient2025.3").mkdir()
    (second / "GitClient2025.2").mkdir()

    assert mod.main([str(first), str(second)]) == 0
    assert sorted(entry.name for entry in first.iterdir()) == ["GitClient2025.3", "PyCharm2026.3"]
    assert sorted(entry.name for entry in second.iterdir()) == ["GitClient2025.3", "PyCharm2026.2"]


def test_second_run_removes_nothing(tmp_path: Path) -> None:
    root = tmp_path / "JetBrains"
    (root / "PyCharm2025.3").mkdir(parents=True)
    (root / "PyCharm2026.3").mkdir()
    assert mod.main([str(root)]) == 0

    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        assert mod.main([str(root)]) == 0
    assert output.getvalue() == ""


def test_missing_root_is_a_noop(tmp_path: Path) -> None:
    assert mod.main([str(tmp_path / "JetBrains")]) == 0


def test_empty_argv_is_rejected() -> None:
    assert mod.main([]) == 2


def test_relative_root_is_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "JetBrains"
    (root / "PyCharm2025.3").mkdir(parents=True)
    monkeypatch.chdir(tmp_path)

    assert mod.main(["JetBrains"]) == 2
    assert (root / "PyCharm2025.3").is_dir()


def test_differently_named_root_is_rejected(tmp_path: Path) -> None:
    root = tmp_path / "Other"
    (root / "PyCharm2025.3").mkdir(parents=True)
    (root / "PyCharm2026.3").mkdir()

    assert mod.main([str(root)]) == 2
    assert (root / "PyCharm2025.3").is_dir()


def test_prints_removed_path(tmp_path: Path) -> None:
    root = tmp_path / "JetBrains"
    (root / "PyCharm2025.3").mkdir(parents=True)
    (root / "PyCharm2026.3").mkdir()

    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        assert mod.main([str(root)]) == 0
    assert output.getvalue() == f"Removed {root / 'PyCharm2025.3'}\n"
