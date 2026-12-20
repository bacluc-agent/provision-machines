#!/usr/bin/env python3

import re
import shutil
import sys
from pathlib import Path

VERSIONED_NAME = re.compile(r"^(?P<product>[A-Za-z][A-Za-z0-9_]*?)(?P<version>[0-9]+(?:\.[0-9]+)+)$")


def split_product_version(name: str) -> tuple[str, tuple[int, ...]] | None:
    match = VERSIONED_NAME.match(name)
    if match is None:
        return None
    return match.group("product").casefold(), tuple(int(part) for part in match.group("version").split("."))


def remove_stale(root: Path) -> int:
    if not root.is_dir():
        return 0

    root_real = root.resolve()
    newest: dict[str, tuple[int, ...]] = {}
    candidates: list[tuple[Path, str, tuple[int, ...]]] = []

    for entry in root.iterdir():
        if entry.is_symlink() or not entry.is_dir():
            continue
        parsed = split_product_version(entry.name)
        if parsed is None:
            continue
        product, version = parsed
        candidates.append((entry, product, version))
        if product not in newest or version > newest[product]:
            newest[product] = version

    failures = 0
    for entry, product, version in candidates:
        if version >= newest[product]:
            continue
        if not entry.resolve().is_relative_to(root_real):
            continue
        try:
            shutil.rmtree(entry)
        except OSError as error:
            print(f"Failed to remove {entry}: {error}", file=sys.stderr)
            failures += 1
        else:
            print(f"Removed {entry}")

    return failures


def main(argv: list[str]) -> int:
    if not argv:
        print("usage: jetbrains_cleanup.py <absolute JetBrains directory>...", file=sys.stderr)
        return 2

    roots = [Path(argument) for argument in argv]
    for root in roots:
        if not root.is_absolute() or root.name != "JetBrains":
            print(f"invalid JetBrains directory: {root}", file=sys.stderr)
            return 2

    failures = sum(remove_stale(root) for root in roots)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
