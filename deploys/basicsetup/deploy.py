from pyinfra import host
from pyinfra.facts.server import Command
from pyinfra.operations import apt
from pyinfra.operations.server import shell

if host.data.basicsetup["enabled"]:
    basic_tools = host.data.basicsetup["basic_tools"]
    additional_tools = host.data.basicsetup["additional_tools"]
    timezone = host.data.basicsetup["timezone"]
    locale = host.data.basicsetup["locale"]
    grub_cmdline_linux_default_flags = host.data.basicsetup["grub_cmdline_linux_default_flags"]

    apt.packages(
        name="Install basic tools",
        packages=basic_tools,
        update=True,
        _sudo=True,
    )

    apt.packages(
        name="Install additional tools",
        packages=additional_tools,
        _sudo=True,
    )

    shell(
        name=f"Set timezone to {timezone}",
        commands=[
            f"ln -sf /usr/share/zoneinfo/{timezone} /etc/localtime",
            f"echo '{timezone}' > /etc/timezone",
        ],
        _sudo=True,
    )

    shell(
        name=f"Set locale to {locale}",
        commands=[
            f"update-locale LANG={locale}",
            f"locale-gen {locale}",
        ],
        _sudo=True,
    )

    shell(
        name="Add kernel parameters to GRUB_CMDLINE_LINUX_DEFAULT",
        commands=[
            "python3 - <<'PY'\n"
            "import re\n"
            "import subprocess\n"
            "path = '/etc/default/grub'\n"
            f"flags = {grub_cmdline_linux_default_flags}\n"
            "with open(path) as f:\n"
            "    text = f.read()\n"
            'match = re.search(r\'^GRUB_CMDLINE_LINUX_DEFAULT="([^"]*)"\', text, re.M)\n'
            "if match:\n"
            "    value = match.group(1)\n"
            "    tokens = value.split()\n"
            "    missing = [flag for flag in flags if flag not in tokens]\n"
            "    if missing:\n"
            "        updated = (value + ' ' if value else '') + ' '.join(missing)\n"
            "        with open(path, 'w') as f:\n"
            "            f.write(text[:match.start(1)] + updated + text[match.end(1):])\n"
            "        subprocess.run(['update-grub'], check=True)\n"
            "PY"
        ],
        _if=lambda: (
            not all(
                flag in host.get_fact(Command, "grep '^GRUB_CMDLINE_LINUX_DEFAULT=' /etc/default/grub")
                for flag in grub_cmdline_linux_default_flags
            )
        ),
        _sudo=True,
    )
