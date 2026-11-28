"""Temporary host URL bridge for the official login callback.

The bridge is active only while the user has started the login flow. It writes
a short-lived marker and a handler that validates the URL before passing it to
the official NGM/NexonPlug. No token is stored or logged.
"""

from __future__ import annotations

import os
import shlex
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from .callback import host_target
from .status import (
    APPLICATIONS_REL,
    DATA_REL,
    find_prefix,
    find_proton,
    find_runtime,
    find_steam_root,
    user_home,
)

TTL_SECONDS = 600
MARKER_NAME = "callback-active"
HANDLER_NAME = "callback-handler.sh"
DESKTOP_FILES = {
    "ngm": "nexonplug-decky-ngm.desktop",
    "nexonplug": "nexonplug-decky-nexonplug.desktop",
}
WINDOWS_TARGETS = {
    "ngm": r"C:\ProgramData\Nexon\NGM\NGM.exe",
    "nexonplug": r"C:\Nexon\NexonPlug\NexonPlug.exe",
}


def build_handler_script(
    home: Path,
    prefix: Path,
    steam: Path,
    proton_dir: Path,
    runtime_entry: Path,
) -> str:
    data_dir = home / DATA_REL
    apps_dir = home / APPLICATIONS_REL
    marker = data_dir / MARKER_NAME
    desktops = " ".join(shlex.quote(str(apps_dir / name)) for name in DESKTOP_FILES.values())
    return "\n".join(
        [
            "#!/bin/bash",
            "set -euo pipefail",
            "umask 077",
            "export PATH=/usr/bin:/bin",
            'url="${1:-}"',
            'case "$url" in',
            "  [Nn][Gg][Mm]:*|[Nn][Ee][Xx][Oo][Nn][Pp][Ll][Uu][Gg]:*) ;;",
            "  *) exit 1 ;;",
            "esac",
            '[ "${#url}" -le 16384 ] || exit 1',
            'case "$url" in',
            '  *[[:space:]]*|*\\"*|*\\\'*|*\\\\*) exit 1 ;;',
            "esac",
            f"marker={shlex.quote(str(marker))}",
            '[ -f "$marker" ] || exit 1',
            "now=$(date +%s)",
            'mtime=$(stat -c %Y "$marker" 2>/dev/null || echo 0)',
            f"[ $((now - mtime)) -le {TTL_SECONDS} ] || {{ rm -f \"$marker\" {desktops}; exit 1; }}",
            'case "$url" in',
            f"  [Nn][Gg][Mm]:*) target={shlex.quote(WINDOWS_TARGETS['ngm'])} ;;",
            f"  *) target={shlex.quote(WINDOWS_TARGETS['nexonplug'])} ;;",
            "esac",
            'log="$HOME/.local/share/nexonplug-decky/logs/bridge.log"',
            'mkdir -p "$(dirname "$log")"',
            f"cleanup() {{ rm -f \"$marker\" {desktops}; }}",
            "trap cleanup EXIT",
            'printf \'%s callback scheme=%s length=%s\\n\' "$(date -Is)" "${url%%:*}" "${#url}" >> "$log" 2>/dev/null || true',
            "env WINEDEBUG=-all PROTON_LOG=0 "
            f"STEAM_COMPAT_CLIENT_INSTALL_PATH={shlex.quote(str(steam))} "
            f"STEAM_COMPAT_DATA_PATH={shlex.quote(str(prefix))} "
            f"{shlex.quote(str(runtime_entry))} --verb=waitforexitandrun -- "
            f"{shlex.quote(str(proton_dir / 'proton'))} waitforexitandrun "
            '"$target" "$url"',
            "",
        ]
    )


def _desktop_entry(name: str, handler: Path, scheme: str) -> str:
    return "\n".join(
        [
            "[Desktop Entry]",
            "Type=Application",
            f"Name={name}",
            f'Exec="{handler}" %u',
            f"MimeType=x-scheme-handler/{scheme};",
            "NoDisplay=true",
            "Terminal=false",
            "StartupNotify=false",
            "",
        ]
    )


def _sanitized_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PATH"] = "/usr/bin:/bin"
    for name in (
        "BASH_ENV",
        "ENV",
        "SHELLOPTS",
        "CDPATH",
        "GLOBIGNORE",
        "LD_PRELOAD",
        "LD_AUDIT",
        "LD_DEBUG",
        "PYTHONSTARTUP",
        "PYTHONINSPECT",
        "PYTHONHOME",
        "PYTHONPATH",
        "GIT_SSH_COMMAND",
    ):
        env.pop(name, None)
    return env


def _atomic_write(path: Path, content: str, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".tmp-", dir=str(path.parent))
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def _set_default(apps_dir: Path, filename: str, scheme: str) -> bool:
    xdg_mime = "/usr/bin/xdg-mime" if Path("/usr/bin/xdg-mime").is_file() else "xdg-mime"
    try:
        subprocess.run(
            [xdg_mime, "default", filename, f"x-scheme-handler/{scheme}"],
            cwd=str(apps_dir),
            env=_sanitized_env(),
            timeout=15,
            capture_output=True,
            text=True,
            errors="replace",
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    try:
        result = subprocess.run(
            [xdg_mime, "query", "default", f"x-scheme-handler/{scheme}"],
            env=_sanitized_env(),
            timeout=15,
            capture_output=True,
            text=True,
            errors="replace",
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.stdout.strip() == filename


def begin_callback(home: Path | None = None) -> dict[str, Any]:
    home = home or user_home()
    prefix = find_prefix(home)
    if not prefix:
        return {"ok": False, "error": "Nexon Plug prefix not found."}

    for scheme in ("ngm", "nexonplug"):
        target = host_target(prefix, scheme)
        if not target or not target.is_file():
            return {"ok": False, "error": f"{scheme} target not found in the prefix."}

    steam = find_steam_root(home)
    proton = find_proton(steam)
    runtime = find_runtime(steam, proton)
    if not steam or not proton or not runtime:
        return {"ok": False, "error": "Proton or Steam Linux Runtime not found."}

    data_dir = home / DATA_REL
    apps_dir = home / APPLICATIONS_REL
    data_dir.mkdir(parents=True, exist_ok=True)
    apps_dir.mkdir(parents=True, exist_ok=True)
    try:
        data_dir.chmod(0o700)
    except OSError:
        pass

    handler = data_dir / HANDLER_NAME
    _atomic_write(
        handler,
        build_handler_script(home, prefix, steam, proton[1], runtime[1]),
        0o700,
    )

    for scheme, filename in DESKTOP_FILES.items():
        _atomic_write(
            apps_dir / filename,
            _desktop_entry(f"Nexon Plug ({scheme})", handler, scheme),
            0o644,
        )
        if not _set_default(apps_dir, filename, scheme):
            for cleanup in DESKTOP_FILES.values():
                (apps_dir / cleanup).unlink(missing_ok=True)
            return {
                "ok": False,
                "error": "xdg-mime could not register the callback handler. Install xdg-utils.",
            }

    marker = data_dir / MARKER_NAME
    _atomic_write(marker, str(int(time.time())), 0o600)
    return {
        "ok": True,
        "expires_at": int(time.time()) + TTL_SECONDS,
        "handler": str(handler),
    }


def end_callback(home: Path | None = None) -> dict[str, Any]:
    home = home or user_home()
    data_dir = home / DATA_REL
    apps_dir = home / APPLICATIONS_REL
    (data_dir / MARKER_NAME).unlink(missing_ok=True)
    for filename in DESKTOP_FILES.values():
        (apps_dir / filename).unlink(missing_ok=True)
    return {"ok": True}


def callback_status(home: Path | None = None) -> dict[str, Any]:
    home = home or user_home()
    marker = home / DATA_REL / MARKER_NAME
    if not marker.is_file():
        return {"active": False, "expires_at": None}
    try:
        started = int(marker.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return {"active": False, "expires_at": None}
    expires = started + TTL_SECONDS
    return {"active": expires > int(time.time()), "expires_at": expires}
