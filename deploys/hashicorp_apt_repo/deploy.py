import io

from pyinfra import host
from pyinfra.facts import server as server_facts
from pyinfra.operations import apt, files, server

if host.data.hashicorp_apt_repo["enabled"] or host.data.hashicorp_vault_cli["enabled"] or host.data.vagrant["enabled"]:
    keyfile = "/usr/share/keyrings/hashicorp-archive-keyring.asc"

    server.shell(
        name="Install keyrings",
        commands=["install -m 0755 -d /usr/share/keyrings"],
        _sudo=True,
    )

    files.download(
        name="Download hashicorp gpg key",
        src="https://apt.releases.hashicorp.com/gpg",
        dest=keyfile,
        _sudo=True,
        mode="644",
    )

    arch = "amd64"
    os_release = host.get_fact(server_facts.OsRelease)["version_codename"]

    files.put(
        name="Add hashicorp apt repository",
        src=io.StringIO(f"deb [arch={arch} signed-by={keyfile}] https://apt.releases.hashicorp.com {os_release} main"),
        dest="/etc/apt/sources.list.d/hashicorp.list",
        _sudo=True,
        mode="644",
    )

    apt.update(
        name="Update apt cache after hashicorp repo",
        _sudo=True,
    )
