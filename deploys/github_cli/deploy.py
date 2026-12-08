from pyinfra import host

from operations.github_release_binary import github_release_binary

github_cli = host.data.github_cli

if github_cli["enabled"]:
    # renovate: datasource=github-release-attachments depName=cli/cli
    gh_release = {"version": "v2.106.0", "checksum": "a476449fa9625413c54a3734eded62e9e480e49f421ff08e7f3b3879c059a033"}

    gh_version = gh_release["version"].removeprefix("v")

    github_release_binary(
        url=f"https://github.com/cli/cli/releases/download/v{gh_version}/gh_{gh_version}_linux_amd64.tar.gz",
        binary_name="gh",
        checksum=gh_release["checksum"],
        strip_components=2,
    )
