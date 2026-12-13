import os
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent


def test_debug_inventory_does_not_print_sudo_password() -> None:
    sentinel = "debug-inventory-sudo-password-sentinel"
    environment = os.environ.copy()
    environment["SUDO_PASSWORD"] = sentinel
    result = subprocess.run(
        [sys.executable, "scripts/debug-inventory.py"],
        cwd=_ROOT,
        capture_output=True,
        text=True,
        env=environment,
        check=False,
    )
    assert result.returncode == 0
    assert sentinel not in result.stdout
    assert sentinel not in result.stderr
