from pyinfra import host
from pyinfra.operations import files, server

from operations.filesystem import dirname_of
from operations.user import get_user_name

user = get_user_name()

if host.data.jetbrains_cleanup["enabled"]:
    local_bin = f"/home/{user}/.local/bin"
    cleanup_script = f"{local_bin}/jetbrains-cleanup"

    files.directory(
        name="Create local bin directory",
        path=local_bin,
        user=user,
        group=user,
        mode="755",
    )

    files.put(
        name="Copy JetBrains cleanup script",
        src=f"{dirname_of(__file__)}/files/jetbrains_cleanup.py",
        dest=cleanup_script,
        user=user,
        group=user,
        mode="755",
    )

    server.shell(
        name="Remove stale JetBrains product data",
        commands=[f"{cleanup_script} /home/{user}/JetBrains /home/{user}/.local/share/JetBrains"],
    )
