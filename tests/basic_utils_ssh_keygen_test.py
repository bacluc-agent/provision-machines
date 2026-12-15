import ast
import subprocess
from pathlib import Path

DEPLOY = Path(__file__).parents[1] / "deploys/basic_utils/deploy.py"


def test_ssh_keygen_passphrase_not_in_command_and_uses_stdin() -> None:
    deploy = ast.parse(DEPLOY.read_text())
    call = next(
        node
        for node in ast.walk(deploy)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "shell"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "server"
        and any(
            keyword.arg == "name" and isinstance(keyword.value, ast.Constant) and keyword.value.value == "Create ssh-key"
            for keyword in node.keywords
        )
    )
    commands = next(keyword for keyword in call.keywords if keyword.arg == "commands")
    commands_text = ast.unparse(commands.value)
    assert "-N" not in commands_text
    assert "password" not in commands_text
    assert "setsid -w ssh-keygen" in commands_text
    stdin_keyword = next((keyword for keyword in call.keywords if keyword.arg == "_stdin"), None)
    assert stdin_keyword is not None
    assert isinstance(stdin_keyword.value, ast.JoinedStr)
    parts: list[str] = []
    for value in stdin_keyword.value.values:
        if isinstance(value, ast.FormattedValue) and isinstance(value.value, ast.Name):
            parts.append(value.value.id)
        elif isinstance(value, ast.Constant) and isinstance(value.value, str):
            parts.append(repr(value.value))
        else:
            parts.append(ast.unparse(value))
    assert parts == ["password", repr("\n"), "password", repr("\n")]


def test_ssh_keygen_accepts_passphrase_from_stdin(tmp_path: Path) -> None:
    key = tmp_path / "k"
    generated = subprocess.run(
        ["setsid", "-w", "ssh-keygen", "-f", str(key), "-C", "probe"],
        input="probe-pw\nprobe-pw\n",
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert generated.returncode == 0, generated.stderr
    unlocked = subprocess.run(
        ["ssh-keygen", "-y", "-f", str(key), "-P", "probe-pw"],
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert unlocked.returncode == 0, unlocked.stderr
    assert unlocked.stdout.startswith("ssh-ed25519")
    wrong = subprocess.run(
        ["ssh-keygen", "-y", "-f", str(key), "-P", "wrong-pw"],
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert wrong.returncode != 0
    empty = subprocess.run(
        ["ssh-keygen", "-y", "-f", str(key), "-P", ""],
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert empty.returncode != 0
