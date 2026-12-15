import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).parents[1]
SCRIPT = Path(os.environ.get("CLEANUP_SCRIPT", ROOT / "deploys/docker/files/docker-volume-network-cleanup.sh"))
ANSI = re.compile(r"\x1b\[[0-9;]*m")
DIRECTORY = object()

FAKE_DOCKER = """#!{python}
import json
import os
import sys

args = sys.argv[1:]
log = os.environ.get("DOCKER_LOG")
if log:
    with open(log, "a") as handle:
        handle.write(" ".join(args) + "\\n")
state_path = os.environ.get("FAKE_DOCKER_STATE")
state = {{}}
if state_path and os.path.exists(state_path):
    with open(state_path) as handle:
        state = json.load(handle)


def entries(key, kind):
    return state.get(key, {{}}).get(kind, {{}})


def main():
    if not args:
        return 1
    if args[0] == "ps":
        key, value = args[3].split("=", 1)
        names = entries("containers", key).get(value, "")
        if names:
            print(names)
        return 0
    kind = args[0]
    if kind not in ("volume", "network"):
        return 1
    command = args[1]
    if command == "inspect":
        name = args[2]
        fmt = args[4]
        if "compose.project" in fmt:
            project = entries("compose", kind).get(name, "")
            if project:
                print(project)
            return 0
        if fmt == "{{{{json .Labels}}}}":
            print(json.dumps(entries("labels", kind).get(name, {{}})))
            return 0
        if fmt == "{{{{json .Options}}}}":
            print(json.dumps(entries("options", kind).get(name, {{}})))
            return 0
        return 1
    if command == "ls":
        name = args[4].removeprefix("name=^").removesuffix("$")
        if name not in entries("missing", kind):
            print(name)
        return 0
    if command == "rm":
        return 1 if args[2] in entries("rm_fail", kind) else 0
    return 1


sys.exit(main())
"""


class Result(NamedTuple):
    returncode: int
    stdout: str
    raw_stdout: str
    stderr: str
    docker_calls: list[str]
    home: Path


def days_ago(days: int) -> int:
    return int(time.time()) - days * 86400 - 3600


def write_metadata(directory: Path, entries: dict[str, object]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for filename, value in entries.items():
        target = directory / filename
        if value is DIRECTORY:
            target.mkdir()
        elif isinstance(value, str):
            target.write_text(value)
        else:
            target.write_text(json.dumps(value))


def run(
    tmp_path: Path,
    volume_metadata: dict[str, object] | None = None,
    network_metadata: dict[str, object] | None = None,
    state: dict[str, object] | None = None,
    env: dict[str, str] | None = None,
    replace_env: bool = False,
    create_volume_dir: bool = True,
    create_network_dir: bool = True,
    home: Path | None = None,
) -> Result:
    home = home or tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    docker = bin_dir / "docker"
    docker.write_text(FAKE_DOCKER.format(python=sys.executable))
    docker.chmod(0o755)
    log = tmp_path / "docker.log"
    log.write_text("")
    state_file = tmp_path / "state.json"
    state_file.write_text(json.dumps(state or {}))
    if create_volume_dir:
        write_metadata(home / ".local/share/docker-volume-usage", volume_metadata or {})
    if create_network_dir:
        write_metadata(home / ".local/share/docker-network-usage", network_metadata or {})
    base = {
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(home),
        "CLEANUP_HOME": str(home),
        "DOCKER_LOG": str(log),
        "FAKE_DOCKER_STATE": str(state_file),
    }
    if replace_env:
        environment = {"PATH": base["PATH"], **(env or {})}
    else:
        environment = {**base, **(env or {})}
    completed = subprocess.run(
        ["bash", str(SCRIPT)],
        env=environment,
        cwd=tmp_path,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    return Result(
        returncode=completed.returncode,
        stdout=ANSI.sub("", completed.stdout),
        raw_stdout=completed.stdout,
        stderr=completed.stderr,
        docker_calls=log.read_text().splitlines(),
        home=home,
    )


def test_old_unused_volume_and_network_are_deleted(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        volume_metadata={"vol.json": {"name": "vol", "last_used": days_ago(61)}},
        network_metadata={"net.json": {"name": "net", "last_used": days_ago(61)}},
    )
    assert result.returncode == 0, result.stderr
    assert "volume rm vol" in result.docker_calls
    assert "network rm net" in result.docker_calls
    assert not (result.home / ".local/share/docker-volume-usage/vol.json").exists()
    assert not (result.home / ".local/share/docker-network-usage/net.json").exists()
    assert "Summary: deleted=2 would_delete=2 kept=0 skipped=0" in result.stdout


def test_young_resource_is_kept(tmp_path: Path) -> None:
    result = run(tmp_path, volume_metadata={"vol.json": {"name": "vol", "last_used": days_ago(3)}})
    assert result.returncode == 0, result.stderr
    assert "[KEEP] vol — only 3 days old (< 60)" in result.stdout
    assert "volume rm vol" not in result.docker_calls


def test_container_referenced_resource_is_kept(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        volume_metadata={"vol.json": {"name": "vol", "last_used": days_ago(61)}},
        network_metadata={"net.json": {"name": "net", "last_used": days_ago(61)}},
        state={"containers": {"volume": {"vol": "web db"}, "network": {"net": "web"}}},
    )
    assert result.returncode == 0, result.stderr
    assert "[KEEP] vol — referenced by containers: web db" in result.stdout
    assert "[KEEP] net — referenced by containers: web" in result.stdout
    assert "volume rm vol" not in result.docker_calls
    assert "network rm net" not in result.docker_calls


def test_compose_resources_are_skipped(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        volume_metadata={"vol.json": {"name": "vol", "last_used": days_ago(61)}},
        network_metadata={"net.json": {"name": "net", "last_used": days_ago(61)}},
        state={"compose": {"volume": {"vol": "project"}, "network": {"net": "project"}}},
    )
    assert "[SKIP] vol (docker-compose volume: project)" in result.stdout
    assert "[SKIP] net (docker-compose network: project)" in result.stdout
    assert not (result.home / ".local/share/docker-volume-usage/vol.json").exists()
    assert not (result.home / ".local/share/docker-network-usage/net.json").exists()
    assert "volume rm vol" not in result.docker_calls
    assert "network rm net" not in result.docker_calls


def test_anonymous_volume_is_skipped(tmp_path: Path) -> None:
    name = "0123456789abcdef" * 4
    result = run(tmp_path, volume_metadata={"vol.json": {"name": name, "last_used": days_ago(61)}})
    assert f"[SKIP] {name} (anonymous volume)" in result.stdout
    assert not (result.home / ".local/share/docker-volume-usage/vol.json").exists()
    assert result.docker_calls == []


def test_kubernetes_volumes_are_skipped(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        volume_metadata={
            "labels.json": {"name": "k8s-label", "last_used": days_ago(61)},
            "options.json": {"name": "k8s-option", "last_used": days_ago(61)},
        },
        state={
            "labels": {"volume": {"k8s-label": {"kubernetes.io/created-for/pvc/name": "data"}}},
            "options": {"volume": {"k8s-option": {"csi": "driver"}}},
        },
    )
    assert "[SKIP] k8s-label (externally-provisioned volume)" in result.stdout
    assert "[SKIP] k8s-option (externally-provisioned volume)" in result.stdout
    assert "volume rm k8s-label" not in result.docker_calls
    assert "volume rm k8s-option" not in result.docker_calls


def test_builtin_network_is_skipped(tmp_path: Path) -> None:
    result = run(tmp_path, network_metadata={"bridge.json": {"name": "bridge", "last_used": days_ago(61)}})
    assert "[SKIP] bridge (built-in network)" in result.stdout
    assert not (result.home / ".local/share/docker-network-usage/bridge.json").exists()
    assert result.docker_calls == []


def test_missing_resource_is_skipped(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        volume_metadata={"vol.json": {"name": "gone", "last_used": days_ago(61)}},
        network_metadata={"net.json": {"name": "gone-net", "last_used": days_ago(61)}},
        state={"missing": {"volume": ["gone"], "network": ["gone-net"]}},
    )
    assert "[SKIP] gone (no longer exists)" in result.stdout
    assert "[SKIP] gone-net (no longer exists)" in result.stdout
    assert not (result.home / ".local/share/docker-volume-usage/vol.json").exists()
    assert not (result.home / ".local/share/docker-network-usage/net.json").exists()


def test_non_numeric_timestamps_are_kept(tmp_path: Path) -> None:
    values = ["abc", "12x", "1.5", -5]
    metadata: dict[str, object] = {
        f"vol{index}.json": {"name": f"vol{index}", "last_used": value} for index, value in enumerate(values)
    }
    result = run(tmp_path, volume_metadata=metadata)
    assert result.returncode == 0, result.stderr
    assert result.stdout.count("[KEEP]") == len(values)
    assert result.stdout.count("non-numeric timestamp in metadata") == len(values)
    assert "volume rm" not in result.docker_calls


def test_missing_timestamp_is_kept(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        volume_metadata={"absent.json": {"name": "absent"}, "null.json": {"name": "null-value", "last_used": None}},
    )
    assert "[KEEP] absent — no timestamp in metadata" in result.stdout
    assert "[KEEP] null-value — no timestamp in metadata" in result.stdout
    assert "volume rm" not in result.docker_calls


def test_dry_run_deletes_nothing_and_keeps_metadata(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        volume_metadata={"vol.json": {"name": "vol", "last_used": days_ago(61)}},
        env={"DRY_RUN": "true"},
    )
    assert "[DELETE] vol — idle 61 days, no container references (dry run)" in result.stdout
    assert "volume rm vol" not in result.docker_calls
    assert (result.home / ".local/share/docker-volume-usage/vol.json").exists()
    assert "Summary: deleted=0 would_delete=1 kept=0 skipped=0" in result.stdout


def test_failed_delete_keeps_metadata(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        volume_metadata={"vol.json": {"name": "vol", "last_used": days_ago(61)}},
        state={"rm_fail": {"volume": ["vol"]}},
    )
    assert "⚠ Failed to delete (may be in use)" in result.stdout
    assert (result.home / ".local/share/docker-volume-usage/vol.json").exists()
    assert "Summary: deleted=0 would_delete=1 kept=0 skipped=0" in result.stdout


def test_missing_metadata_directories_exit_zero(tmp_path: Path) -> None:
    result = run(tmp_path, create_volume_dir=False, create_network_dir=False)
    assert result.returncode == 0, result.stderr
    assert f"No volume metadata directory found at {result.home}/.local/share/docker-volume-usage" in result.stdout
    assert f"No network metadata directory found at {result.home}/.local/share/docker-network-usage" in result.stdout
    assert result.docker_calls == []


def test_invalid_age_threshold_falls_back_to_60(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        volume_metadata={"vol.json": {"name": "vol", "last_used": days_ago(61)}},
        env={"AGE_THRESHOLD_DAYS": "abc"},
    )
    assert "idle > 60 days" in result.stdout
    assert "volume rm vol" in result.docker_calls


def test_custom_age_threshold_keeps_61_day_volume(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        volume_metadata={"vol.json": {"name": "vol", "last_used": days_ago(61)}},
        env={"AGE_THRESHOLD_DAYS": "100"},
    )
    assert "[KEEP] vol — only 61 days old (< 100)" in result.stdout
    assert "volume rm vol" not in result.docker_calls


def test_age_boundary(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        volume_metadata={
            "young.json": {"name": "young", "last_used": days_ago(59)},
            "old.json": {"name": "old", "last_used": days_ago(60)},
        },
    )
    assert "[KEEP] young — only 59 days old (< 60)" in result.stdout
    assert "[DELETE] old — idle 60 days, no container references" in result.stdout
    assert "volume rm young" not in result.docker_calls
    assert "volume rm old" in result.docker_calls


def test_malformed_metadata_is_ignored(tmp_path: Path) -> None:
    result = run(tmp_path, volume_metadata={"bad.json": "not json"})
    assert result.returncode == 0, result.stderr
    assert result.docker_calls == []
    assert (result.home / ".local/share/docker-volume-usage/bad.json").exists()


def test_json_directory_is_ignored(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        volume_metadata={
            "x.json": DIRECTORY,
            "vol.json": {"name": "vol", "last_used": days_ago(61)},
        },
    )
    assert result.returncode == 0, result.stderr
    assert (result.home / ".local/share/docker-volume-usage/x.json").is_dir()
    assert "volume rm vol" in result.docker_calls


def test_golden_output(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        volume_metadata={"vol.json": {"name": "myvol", "last_used": days_ago(61)}},
        network_metadata={"net.json": {"name": "mynet", "last_used": days_ago(61)}},
    )
    expected = (
        "Starting Docker Volume Cleanup...\n"
        "Volumes must be tracked (have metadata) AND idle > 60 days to be deleted.\n"
        "\n"
        "[DELETE] myvol — idle 61 days, no container references\n"
        "  ✓ Deleted\n"
        "\n"
        "Starting Docker Network Cleanup...\n"
        "Networks must be tracked (have metadata), idle > 60 days, and not in use.\n"
        "\n"
        "[DELETE] mynet — idle 61 days, no container connections\n"
        "  ✓ Deleted\n"
        "\n"
        "Docker volume/network cleanup complete!\n"
        "Summary: deleted=2 would_delete=2 kept=0 skipped=0\n"
    )
    assert result.stdout == expected


def test_raw_output_contains_ansi_codes(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        volume_metadata={"vol.json": {"name": "myvol", "last_used": days_ago(61)}},
        network_metadata={"net.json": {"name": "mynet", "last_used": days_ago(61)}},
    )
    assert "\x1b[0;32mStarting Docker Volume Cleanup...\x1b[0m" in result.raw_stdout
    assert "\x1b[0;31m[DELETE]\x1b[0m" in result.raw_stdout
    assert "\x1b[0m" in result.raw_stdout
    assert ANSI.sub("", result.raw_stdout) == result.stdout


def test_docker_call_sequence(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        volume_metadata={"vol.json": {"name": "myvol", "last_used": days_ago(61)}},
        network_metadata={"net.json": {"name": "mynet", "last_used": days_ago(61)}},
    )
    assert result.docker_calls == [
        'volume inspect myvol --format {{index .Labels "com.docker.compose.project"}}',
        "volume inspect myvol --format {{json .Labels}}",
        "volume inspect myvol --format {{json .Options}}",
        "ps -a --filter volume=myvol --format {{.Names}}",
        "volume ls -q --filter name=^myvol$",
        "volume rm myvol",
        'network inspect mynet --format {{index .Labels "com.docker.compose.project"}}',
        "ps -a --filter network=mynet --format {{.Names}}",
        "network ls -q --filter name=^mynet$",
        "network rm mynet",
    ]


def test_cleanup_home_wins_over_home(tmp_path: Path) -> None:
    other_home = tmp_path / "other-home"
    result = run(
        tmp_path,
        volume_metadata={"vol.json": {"name": "vol", "last_used": days_ago(61)}},
        env={"HOME": str(other_home)},
    )
    assert result.returncode == 0, result.stderr
    assert "volume rm vol" in result.docker_calls
    assert not (other_home / ".local/share/docker-volume-usage").exists()


def test_minimal_environment_with_path_and_home(tmp_path: Path) -> None:
    home = tmp_path / "home"
    result = run(
        tmp_path,
        env={"HOME": str(home)},
        replace_env=True,
        create_volume_dir=False,
        create_network_dir=False,
    )
    assert result.returncode == 0, result.stderr
    assert f"No volume metadata directory found at {home}/.local/share/docker-volume-usage" in result.stdout
    assert f"No network metadata directory found at {home}/.local/share/docker-network-usage" in result.stdout
