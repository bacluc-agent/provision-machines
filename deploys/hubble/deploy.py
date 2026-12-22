from pyinfra import host
from pyinfra.facts.server import Arch

from operations.github_release_binary import github_release_binary

# renovate: datasource=github-releases depName=cilium/hubble
hubble_version = "1.20.6"
hubble_amd64_checksum = "69cc2d1009e470ba2d754ab5f1a6b7f0752859f2838247ec71eb92b2dd0d57f1"
hubble_arm64_checksum = "029d4054324da7e266cda14755571e6133fcbfc70595cb224629b6a83c9a7cca"

hubble = host.data.hubble

if hubble["enabled"]:
    arch = host.get_fact(Arch)
    if arch == "x86_64":
        hubble_arch = "amd64"
        hubble_checksum = hubble_amd64_checksum
    elif arch == "aarch64":
        hubble_arch = "arm64"
        hubble_checksum = hubble_arm64_checksum
    else:
        raise ValueError(f"Unsupported architecture for hubble: {arch}")

    github_release_binary(
        url=f"https://github.com/cilium/hubble/releases/download/v{hubble_version}/hubble-linux-{hubble_arch}.tar.gz",
        binary_name="hubble",
        checksum=hubble_checksum,
    )
