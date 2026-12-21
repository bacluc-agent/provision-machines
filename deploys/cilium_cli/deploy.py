from pyinfra import host

from operations.github_release_binary import github_release_binary

# renovate: datasource=github-releases depName=cilium/cilium-cli
cilium_cli_version = "0.20.3"
cilium_cli_checksum = "b987ad0d195310d3fc96553aa7bcd41d1e97b64713ecdfee3eb48dd27e1ec7d7"

cilium_cli = host.data.cilium_cli

if cilium_cli["enabled"]:
    github_release_binary(
        url=f"https://github.com/cilium/cilium-cli/releases/download/v{cilium_cli_version}/cilium-linux-amd64.tar.gz",
        binary_name="cilium",
        checksum=cilium_cli_checksum,
    )
