#!/usr/bin/env -S uv run --script

import os
import sys

from pyinfra_cli.main import main as pyinfra_main


def main() -> None:
    sys.argv = ["pyinfra", "inventory.py", "debug-inventory"]
    os.environ.pop("SUDO_PASSWORD", None)

    sys.exit(pyinfra_main())


if __name__ == "__main__":
    main()
