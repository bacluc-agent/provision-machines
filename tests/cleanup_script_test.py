import os
import shutil
import subprocess
from pathlib import Path

_SCRIPT = Path(__file__).parent.parent / "deploys" / "cleanup_scripts" / "files" / "cleanup-script.sh"


def _install_cleanup_script(tmp_path: Path) -> tuple[Path, Path]:
    bin_dir = tmp_path / "bin"
    scripts_dir = bin_dir / "cleanup_scripts.d"
    bin_dir.mkdir()
    scripts_dir.mkdir()
    cleanup_script = bin_dir / "cleanup-script"
    shutil.copy(_SCRIPT, cleanup_script)
    cleanup_script.chmod(0o755)
    (bin_dir / "systemd-cat").write_text("#!/bin/sh\nexit 0\n")
    (bin_dir / "systemd-cat").chmod(0o755)
    (bin_dir / "id").write_text("#!/bin/sh\nprintf '0\\n'\n")
    (bin_dir / "id").chmod(0o755)
    return bin_dir, scripts_dir


def _run_cleanup_script(bin_dir: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(bin_dir / "cleanup-script")],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )


def test_cleanup_script_runs_only_executable_regular_files_with_spaces(tmp_path: Path) -> None:
    bin_dir, scripts_dir = _install_cleanup_script(tmp_path)
    result_file = tmp_path / "result"
    executable = scripts_dir / "runs once"
    executable.write_text(f'printf "%s|%s\\n" "$CLEANUP_USER" "$CLEANUP_HOME" > "{result_file}"\n')
    executable.chmod(0o755)
    (scripts_dir / "not executable").write_text("exit 1\n")
    (scripts_dir / "a directory").mkdir()
    env = os.environ | {
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "CLEANUP_USER": "cleanup-user",
        "CLEANUP_HOME": "/home/cleanup-user",
    }

    result = _run_cleanup_script(bin_dir, env)

    assert result.returncode == 0
    assert result_file.read_text() == "cleanup-user|/home/cleanup-user\n"
    assert result.stdout.count("Running ") == 1
    assert "runs once" in result.stdout
    assert "not executable" not in result.stdout
    assert "a directory" not in result.stdout


def test_cleanup_script_succeeds_with_empty_directory(tmp_path: Path) -> None:
    bin_dir, _ = _install_cleanup_script(tmp_path)
    env = os.environ | {"PATH": f"{bin_dir}:{os.environ['PATH']}"}

    result = _run_cleanup_script(bin_dir, env)

    assert result.returncode == 0
    assert result.stdout == "Starting update script\n"
