import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "deploys/cleanup_scripts/files/cleanup-script.sh"


def run_cleanup(tmp_path: Path, *, create_scripts_dir: bool = True, user_id: str = "0") -> subprocess.CompletedProcess[str]:
    script = tmp_path / "cleanup-script"
    script.write_text(SCRIPT.read_text())
    script.chmod(0o755)
    if create_scripts_dir:
        (tmp_path / "cleanup_scripts.d").mkdir(exist_ok=True)
    systemd_cat = tmp_path / "systemd-cat"
    systemd_cat.write_text("#!/bin/sh\nexit 0\n")
    systemd_cat.chmod(0o755)
    id_command = tmp_path / "id"
    id_command.write_text(f"#!/bin/sh\nprintf '%s\\n' {user_id}\n")
    id_command.chmod(0o755)
    return subprocess.run(
        [str(script)],
        cwd=tmp_path,
        env=os.environ | {"PATH": f"{tmp_path}:{os.environ['PATH']}"},
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )


def test_cleanup_script_handles_spaces_and_skips_invalid_entries(tmp_path: Path) -> None:
    scripts_dir = tmp_path / "cleanup_scripts.d"
    scripts_dir.mkdir()
    executed = tmp_path / "executed"
    executable = scripts_dir / "cleanup script"
    executable.write_text(f"#!/bin/sh\nprintf '%s' done >> '{executed}'\n")
    executable.chmod(0o755)
    (scripts_dir / "not executable").write_text("#!/bin/sh\n")
    executable_directory = scripts_dir / "executable directory"
    executable_directory.mkdir()
    executable_directory.chmod(0o755)

    result = run_cleanup(tmp_path)

    assert result.returncode == 0, result.stderr
    assert executed.read_text() == "done"
    assert result.stdout.count(f"Running {executable}") == 1
    assert f"Running {scripts_dir / 'not executable'}" not in result.stdout
    assert f"Running {executable_directory}" not in result.stdout


def test_cleanup_script_handles_empty_directory(tmp_path: Path) -> None:
    (tmp_path / "cleanup_scripts.d").mkdir()

    result = run_cleanup(tmp_path)

    assert result.returncode == 0, result.stderr
    assert "Running" not in result.stdout


def test_cleanup_script_fails_when_directory_is_missing(tmp_path: Path) -> None:
    result = run_cleanup(tmp_path, create_scripts_dir=False)

    assert result.returncode != 0


def test_cleanup_script_requires_root(tmp_path: Path) -> None:
    result = run_cleanup(tmp_path, user_id="1000")

    assert result.returncode != 0
    assert result.stdout == "This script must be run with root permissions.\n"


def test_cleanup_script_logs_output_and_propagates_failures(tmp_path: Path) -> None:
    scripts_dir = tmp_path / "cleanup_scripts.d"
    scripts_dir.mkdir()
    failing = scripts_dir / "failing script"
    failing.write_text("#!/bin/sh\nprintf '%s\\n' failed output\nexit 7\n")
    failing.chmod(0o755)

    result = run_cleanup(tmp_path)

    assert result.returncode == 7
    assert f"Running {failing}\n" in result.stdout
    assert "failed\noutput\n" in result.stdout
