"""Create a Steam-friendly launcher wrapper for the official Nexon Plug."""

from __future__ import annotations

import shlex
from pathlib import Path
from typing import Any

from .callback import host_target
from .status import (
    DATA_REL,
    find_prefix,
    find_proton,
    find_runtime,
    find_steam_root,
    user_home,
)

WINDOWS_EXE = r"C:\Nexon\NexonPlug\NexonPlug.exe"


def build_launch_script(prefix: Path, steam: Path, proton_dir: Path, runtime_entry: Path) -> str:
    return "\n".join(
        [
            "#!/usr/bin/env bash",
            "set -euo pipefail",
            f"export STEAM_COMPAT_DATA_PATH={shlex.quote(str(prefix))}",
            "",
            "# Steam passes its Proton command in \"$@\" when the shortcut uses",
            "# the wrapper in launch options: \"<wrapper>\" %command%",
            "if (( $# )); then",
            '  exec "$@"',
            "fi",
            "",
            "# Direct terminal fallback.",
            f"export STEAM_COMPAT_CLIENT_INSTALL_PATH={shlex.quote(str(steam))}",
            "exec "
            f"{shlex.quote(str(runtime_entry))} --verb=waitforexitandrun -- "
            f"{shlex.quote(str(proton_dir / 'proton'))} waitforexitandrun "
            f"{shlex.quote(WINDOWS_EXE)}",
            "",
        ]
    )


def prepare_launch_script(home: Path | None = None) -> dict[str, Any]:
    home = home or user_home()
    prefix = find_prefix(home)
    if not prefix:
        return {"ok": False, "error": "Nexon Plug prefix not found."}

    target = host_target(prefix, "nexonplug")
    if not target or not target.is_file():
        return {"ok": False, "error": "NexonPlug.exe not found in the prefix."}

    steam = find_steam_root(home)
    proton = find_proton(steam)
    runtime = find_runtime(steam, proton)
    if not steam or not proton or not runtime:
        return {"ok": False, "error": "Proton or Steam Linux Runtime not found."}

    data_dir = home / DATA_REL
    data_dir.mkdir(parents=True, exist_ok=True)
    script = data_dir / "launch.sh"
    script.write_text(
        build_launch_script(prefix, steam, proton[1], runtime[1]),
        encoding="utf-8",
    )
    script.chmod(0o755)
    return {
        "ok": True,
        "path": str(script),
        "dir": str(data_dir),
        "target": str(target),
        "startDir": str(target.parent),
        "proton": proton[0],
        "runtime": runtime[0],
    }
