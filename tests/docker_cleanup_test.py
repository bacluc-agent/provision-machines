import os
import subprocess
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[1] / "deploys" / "docker" / "files" / "docker-cleanup.sh"
_DOCKER_STUB = """#!/usr/bin/env bash
echo "$*" >> "$DOCKER_LOG"
"""


def _run_cleanup(tmp_path: Path, dry_run: bool) -> str:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    docker = bin_dir / "docker"
    docker.write_text(_DOCKER_STUB)
    docker.chmod(0o755)
    home = tmp_path / "home"
    home.mkdir()
    log = tmp_path / "docker.log"
    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "CLEANUP_HOME": str(home),
        "DOCKER_LOG": str(log),
        "DRY_RUN": "true" if dry_run else "false",
    }
    subprocess.run(["bash", str(_SCRIPT)], env=env, check=True, capture_output=True, text=True)
    return log.read_text()


def test_system_prune_skipped_on_dry_run(tmp_path: Path) -> None:
    log = _run_cleanup(tmp_path, dry_run=True)

    assert "images" in log
    assert "system prune" not in log


def test_system_prune_runs_without_dry_run(tmp_path: Path) -> None:
    log = _run_cleanup(tmp_path, dry_run=False)

    assert "system prune -f --volumes" in log
