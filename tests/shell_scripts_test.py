from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent


def test_shell_scripts_start_with_shebang() -> None:
    scripts = [*_ROOT.joinpath("deploys").rglob("*.sh"), *_ROOT.joinpath("scripts").rglob("*.sh")]
    missing = sorted(str(path.relative_to(_ROOT)) for path in scripts if not path.read_bytes().startswith(b"#!"))
    assert missing == []


def test_python_sources_do_not_contain_misspelled_shebang() -> None:
    sources = [*_ROOT.joinpath("deploys").rglob("*.py"), *_ROOT.joinpath("scripts").rglob("*.py")]
    offenders = sorted(str(path.relative_to(_ROOT)) for path in sources if "#/bin/" in path.read_text())
    assert offenders == []
