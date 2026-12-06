from pyinfra import host

from operations.github_release_binary import github_release_binary

git_lfs = host.data.git_lfs

# renovate: datasource=github-releases depName=git-lfs/git-lfs
git_lfs_version = "3.7.1"
git_lfs_checksum = "6b92b05c4588b4a5373b2b4102dbb302757d8ec6671da67cf9e4f9ccb01cd349"

if git_lfs["enabled"]:
    github_release_binary(
        url=f"https://github.com/git-lfs/git-lfs/releases/download/v{git_lfs_version}/git-lfs-linux-amd64-v{git_lfs_version}.tar.gz",
        binary_name="git-lfs",
        checksum=git_lfs_checksum,
        strip_components=1,
    )
