import io
import json
import re

from pyinfra import host
from pyinfra.facts.files import Directory, FindInFile
from pyinfra.operations import files, server

from operations.filesystem import dirname_of
from operations.user import get_user_name

user = get_user_name()
junie = host.data.junie

if junie["enabled"]:
    home = f"/home/{user}"
    junie_dir = f"{home}/.junie"
    caller_key = host.data.openwebui["openwebui_caller_key"]
    if not caller_key:
        matches = host.get_fact(FindInFile, f"{home}/openwebui/.env", pattern="OPENWEBUI_CALLER_KEY") or []
        for match in matches:
            key_match = re.search(r"OPENWEBUI_CALLER_KEY=(\S+)", match)
            if key_match:
                caller_key = key_match.group(1)
                break
    if not caller_key:
        raise Exception("no openwebui caller key found for junie model profile")

    files.directory(
        name="Create Junie directory",
        path=junie_dir,
        user=user,
        group=user,
        mode="700",
    )

    files.directory(
        name="Create Junie models directory",
        path=f"{junie_dir}/models",
        user=user,
        group=user,
        mode="700",
    )

    files.directory(
        name="Create Junie sandbox directory",
        path=f"{home}/.local/share/junie-sbx",
        user=user,
        group=user,
        mode="700",
    )

    profile = json.loads(open(f"{dirname_of(__file__)}/files/aisix.json").read())
    profile["id"] = junie["model"]
    profile["apiKey"] = caller_key
    profile["primaryModel"] = {"id": junie["model"]}
    profile["fasterModel"] = {"id": junie["model"]}

    files.put(
        name="Deploy Aisix Junie model profile",
        src=io.StringIO(json.dumps(profile, indent=2) + "\n"),
        dest=f"{junie_dir}/models/aisix.json",
        user=user,
        group=user,
        mode="600",
    )

    files.put(
        name="Deploy Junie default model config",
        src=f"{dirname_of(__file__)}/files/config.json",
        dest=f"{junie_dir}/config.json",
        user=user,
        group=user,
        mode="600",
    )

    files.put(
        name="Deploy Junie command allowlist",
        src=f"{dirname_of(__file__)}/files/allowlist.json",
        dest=f"{junie_dir}/allowlist.json",
        user=user,
        group=user,
        mode="600",
    )

    files.directory(
        name="Create user environment directory",
        path=f"{home}/.config/environment.d",
        user=user,
        group=user,
        mode="700",
    )

    files.put(
        name="Set Junie custom model environment",
        src=io.StringIO("JUNIE_MODEL=custom:aisix\n"),
        dest=f"{home}/.config/environment.d/junie.conf",
        user=user,
        group=user,
        mode="600",
    )

    server.shell(
        name="Build restricted shell for Junie sandbox",
        commands=[
            f"cc -O2 -o {home}/.local/share/junie-sbx/rbash {dirname_of(__file__)}/files/rbash.c && chmod 755 {home}/.local/share/junie-sbx/rbash",
        ],
    )

    if host.get_fact(Directory, f"{home}/.local/share/junie/current") is not None:
        files.put(
            name="Deploy Junie CLI sandbox wrapper",
            src=f"{dirname_of(__file__)}/files/junie-cli-wrapper",
            dest=f"{home}/.local/bin/junie",
            user=user,
            group=user,
            mode="755",
        )

    server.shell(
        name="Patch JetBrains ACP Junie agent launcher",
        commands=[
            f"""set -eu
for junie_bin in {home}/.cache/JetBrains/PyCharm*/acp-agents/junie/*/junie-app/bin/junie; do
  [ -e "$junie_bin" ] || continue
  bin_dir=$(dirname "$junie_bin")
  if [ -f "$junie_bin" ] && [ ! -e "$bin_dir/junie.real" ] && head -c4 "$junie_bin" | grep -q ELF; then
    mv "$junie_bin" "$bin_dir/junie.real"
  fi
  cp {dirname_of(__file__)}/files/junie-ide-launcher "$bin_dir/junie"
  chmod 755 "$bin_dir/junie" "$bin_dir/junie.real"
done""",
        ],
        _if=lambda: host.get_fact(Directory, f"{home}/.cache/JetBrains") is not None,
    )
