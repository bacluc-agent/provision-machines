from pyinfra import host
from pyinfra.operations import files

from operations.filesystem import dirname_of
from operations.user import get_user_name

cleanup_user = get_user_name()

files.directory(
    name="Create cleanup scripts folder",
    path=host.data.cleanup_scripts["dir"],
    _sudo=True,
    mode="755",
)

files.template(
    name="Copy cleanup script",
    src=f"{dirname_of(__file__)}/files/cleanup-script.sh",
    dest="/usr/local/bin/cleanup-script",
    _sudo=True,
    mode="755",
    cleanup_user=cleanup_user,
)
