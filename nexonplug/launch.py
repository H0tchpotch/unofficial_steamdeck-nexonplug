"""Create a Steam-friendly launcher wrapper for the official Nexon Plug.

The wrapper enables the temporary ngm:// bridge only while Nexon Plug is
running, then removes it on exit. No permanent global URL handler is left.
"""

from __future__ import annotations

import hashlib
import os
import shlex
import tempfile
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
BRIDGE_CLI = Path(__file__).resolve().parent.parent / "bridge_cli.py"


def build_launch_script(
    prefix: Path,
    steam: Path,
    proton_dir: Path,
    runtime_entry: Path,
    bridge_cli: Path = BRIDGE_CLI,
) -> str:
    bridge = shlex.quote(str(bridge_cli))
    return "\n".join(
        [
            "#!/bin/bash",
            "set -euo pipefail",
            "umask 077",
            "export PATH=/usr/bin:/bin",
            "unset BASH_ENV ENV CDPATH GLOBIGNORE PYTHONSTARTUP PYTHONINSPECT PYTHONHOME PYTHONPATH GIT_SSH_COMMAND",
            f"export STEAM_COMPAT_DATA_PATH={shlex.quote(str(prefix))}",
            f"export STEAM_COMPAT_CLIENT_INSTALL_PATH={shlex.quote(str(steam))}",
            "export WINEDEBUG=-all",
            "export PROTON_LOG=0",
            "",
            "# The callback bridge lives only while this launcher runs.",
            'log_dir="$HOME/.local/share/nexonplug-decky/logs"',
            '[ -L "$log_dir" ] && rm -f "$log_dir"',
            'mkdir -p "$log_dir"',
            'bridge_log="$log_dir/bridge.log"',
            '[ -L "$bridge_log" ] && rm -f "$bridge_log"',
            'printf \'%s env SteamAppId=%s SteamGameId=%s SteamOverlayGameId=%s\\n\' "$(date -Is)" "${SteamAppId:-}" "${SteamGameId:-}" "${SteamOverlayGameId:-}" >> "$bridge_log" 2>/dev/null || true',
            'if [ -z "${SteamGameId:-}" ] || [ "${SteamGameId}" = "0" ]; then export SteamGameId="${SteamAppId:-0}"; fi',
            "python_bin=/usr/bin/python3",
            '[ -x "$python_bin" ] || python_bin=python3',
            f"bridge_cli={bridge}",
            'begin_bridge() { /usr/bin/env -u LD_LIBRARY_PATH -u LD_PRELOAD -u LD_AUDIT -u LD_DEBUG "$python_bin" "$bridge_cli" begin >> "$bridge_log" 2>&1 || true; }',
            'end_bridge() { /usr/bin/env -u LD_LIBRARY_PATH -u LD_PRELOAD -u LD_AUDIT -u LD_DEBUG "$python_bin" "$bridge_cli" end >> "$bridge_log" 2>&1 || true; }',
            "begin_bridge",
            "trap end_bridge EXIT",
            "",
            "# Steam passes its Proton command in \"$@\" when the shortcut uses",
            "# the wrapper in launch options: \"<wrapper>\" %command%",
            "if (( $# )); then",
            '  "$@"',
            "else",
            "  "
            f"{shlex.quote(str(runtime_entry))} --verb=waitforexitandrun -- "
            f"{shlex.quote(str(proton_dir / 'proton'))} waitforexitandrun "
            f"{shlex.quote(WINDOWS_EXE)}",
            "fi",
            "",
        ]
    )


def _read_existing_script(path: Path) -> str | None:
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 1024 * 1024:
            return None
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


def prepare_launch_script(home: Path | None = None) -> dict[str, Any]:
    home = home or user_home()
    prefix = find_prefix(home)
    if not prefix:
        return {"ok": False, "error": "Nexon Plug prefix not found."}

    target = host_target(prefix, "nexonplug")
    if not target or not target.is_file():
        return {"ok": False, "error": "NexonPlug.exe not found in the prefix."}
    if not BRIDGE_CLI.is_file():
        return {"ok": False, "error": "bridge_cli.py not found in the plugin."}

    steam = find_steam_root(home)
    proton = find_proton(steam)
    runtime = find_runtime(steam, proton)
    if not steam or not proton or not runtime:
        return {"ok": False, "error": "Proton or Steam Linux Runtime not found."}

    data_dir = home / DATA_REL
    data_dir.mkdir(parents=True, exist_ok=True)
    try:
        data_dir.chmod(0o700)
    except OSError:
        pass
    script = data_dir / "launch.sh"
    content = build_launch_script(prefix, steam, proton[1], runtime[1], BRIDGE_CLI)
    config_hash = hashlib.sha256(
        "\0".join(
            [
                content,
                str(target),
                str(target.parent),
                "1600x1000",
            ]
        ).encode("utf-8")
    ).hexdigest()
    if not script.is_file() or _read_existing_script(script) != content:
        descriptor, temporary = tempfile.mkstemp(prefix=".launch-", dir=str(data_dir))
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(content)
            os.chmod(temporary, 0o755)
            os.replace(temporary, script)
        finally:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
    script.chmod(0o755)
    return {
        "ok": True,
        "path": str(script),
        "dir": str(data_dir),
        "target": str(target),
        "startDir": str(target.parent),
        "configHash": config_hash,
        "proton": proton[0],
        "runtime": runtime[0],
    }
