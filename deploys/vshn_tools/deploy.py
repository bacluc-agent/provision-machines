import io
import os

from pyinfra import host, local
from pyinfra.operations import files
from pyinfra.operations.files import download
from pyinfra.operations.server import shell

from operations.filesystem import DEPLOYS_DIR
from operations.github_release_binary import github_release_binary
from operations.user import get_user_name

enabled = host.data.vshn_tools["enabled"]
user_name = get_user_name()

# renovate: datasource=github-releases depName=vshn/appcat-cli
appcat_cli_version = "0.5.0"
appcat_cli_checksum = "2141bf312b56ff7baf7727a98bbe0488dab7769162fb88e63255209e3e8140f1"

github_release_binary(
    url=f"https://github.com/vshn/appcat-cli/releases/download/v{appcat_cli_version}/appcat-cli_{appcat_cli_version}_linux_amd64.tar.gz",
    binary_name="appcat-cli",
    checksum=appcat_cli_checksum,
    _if=enabled,
)

# renovate: datasource=github-releases depName=vshn/k8ify
k8ify_version = "2.7.0"
k8ify_checksum = "a21a561d65a3c9cf8a050fba9063c64f469ccc4034b809ff3eafac1297edcb06"

github_release_binary(
    url=f"https://github.com/vshn/k8ify/releases/download/v{k8ify_version}/k8ify_{k8ify_version}_linux_amd64.tar.gz",
    binary_name="k8ify",
    checksum=k8ify_checksum,
    _if=enabled,
)

# renovate: datasource=github-release-attachments depName=vshn/kharon
kharon_release = {"version": "v2.0.2", "checksum": "a58934107c784c1395a71dc5615f1224530ef1779fc2656f5dc6ee5c77a98a62"}
kharon_version = kharon_release["version"].removeprefix("v")

if enabled:
    github_release_binary(
        url=f"https://github.com/vshn/kharon/releases/download/v{kharon_version}/kharon-linux-x86_64",
        binary_name="kharon",
        checksum=kharon_release["checksum"],
        is_tar=False,
    )

    files.put(
        name="Add kharon completion for bash",
        src=io.StringIO("source <(kharon completion bash)\n"),
        dest=f"/home/{user_name}/.bashrc.d/kharon-completion.sh",
        user=user_name,
        group=user_name,
        mode="644",
    )

    if host.data.zsh["enabled"]:
        files.put(
            name="Add kharon completion for zsh",
            src=io.StringIO("source <(kharon completion zsh)\n"),
            dest=f"/home/{user_name}/.zshrc.d/kharon-completion.zsh",
            user=user_name,
            group=user_name,
            mode="644",
        )

    files.line(
        name="Add kharon alias",
        path=f"/home/{user_name}/.bash_aliases",
        line="^alias kl=",
        replace="alias kl='kharon switch'",
        present=True,
    )

# renovate: datasource=github-releases depName=projectsyn/jsonnet-bundler
jsonnet_bundler_version = "0.6.3"
jsonnet_bundler_checksum = "424be2836ffee389d93a8cb873eb891a69fef4509026c7c1a825943292b8c841"

download(
    name="Download jsonnet-bundler",
    src=f"https://github.com/projectsyn/jsonnet-bundler/releases/download/v{jsonnet_bundler_version}/jb_linux_amd64",
    dest=f"/home/{user_name}/bin/jb",
    mode="755",
    sha256sum=jsonnet_bundler_checksum,
    _if=lambda: enabled,
)

local.include(f"{DEPLOYS_DIR}/development_tools/python/uv/deploy.py")
commodore_python_version = 3.12

shell(
    name="Install commodore",
    commands=f"/home/{user_name}/bin/uv tool install --python=python{commodore_python_version} --python-preference=system syn-commodore",
    _if=[lambda: enabled, lambda: not os.path.exists(f"/home/{user_name}/.local/bin/commodore")],
)
