from pyinfra import host
from pyinfra.operations import apt

from operations.github_release_binary import github_release_binary

lazygit = host.data.lazygit

# renovate: datasource=github-releases depName=jesseduffield/lazygit
lazygit_version = "0.65.1"
lazygit_checksum = "971bc18be3ddd75f67462016eeda9bc5581644f90e5e961ec11b450ef60be894"

if lazygit["enabled"]:
    github_release_binary(
        url=f"https://github.com/jesseduffield/lazygit/releases/download/v{lazygit_version}/lazygit_{lazygit_version}_Linux_x86_64.tar.gz",
        binary_name="lazygit",
        checksum=lazygit_checksum,
    )

    apt.packages(
        name="Install wl-clipboard",
        packages=["wl-clipboard"],
        _sudo=True,
    )
