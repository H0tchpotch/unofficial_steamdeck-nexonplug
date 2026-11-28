"""Temporary host URL bridge for the official login callback.

The bridge is active only while the user has started the login flow. It writes
a short-lived marker and a handler that validates the URL before passing it to
the official NGM/NexonPlug. No token is stored or logged.
"""

from __future__ import annotations

import os
import shlex
import tempfile
import time
from pathlib import Path
from typing import Any

from .callback import host_target
from .status import (
    DATA_REL,
    applications_dir,
    find_prefix,
    find_proton,
    find_runtime,
    find_steam_root,
    mimeapps_path,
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
    apps_dir = applications_dir(home)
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
            f"cleanup() {{ rm -f \"$marker\" {desktops} \"$0\"; }}",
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


def _strip_handler_entries(text: str, names: set[str]) -> str:
    result: list[str] = []
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        ending = line[len(body):]
        key, separator, value = body.partition("=")
        if not separator or not key.startswith("x-scheme-handler/"):
            result.append(line)
            continue
        parts = value.split(";")
        kept = [part for part in parts if part not in names]
        if kept == parts:
            result.append(line)
            continue
        replacement = ";".join(kept)
        if replacement:
            result.append(f"{key}={replacement}{ending}")
    return "".join(result)


def _remove_mimeapps_defaults(home: Path) -> None:
    names = set(DESKTOP_FILES.values())
    paths = {
        mimeapps_path(home),
        home / ".config/mimeapps.list",
        home / ".local/share/applications/mimeapps.list",
    }
    for path in paths:
        if path.is_symlink() or not path.is_file():
            continue
        try:
            if path.stat().st_size > 1024 * 1024:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            mode = path.stat().st_mode & 0o777
        except OSError:
            continue
        updated = _strip_handler_entries(text, names)
        if updated == text:
            continue
        try:
            _atomic_write(path, updated, mode)
        except OSError:
            continue


def _mimeapps_has_default(home: Path, filename: str, scheme: str) -> bool:
    path = mimeapps_path(home)
    if path.is_symlink() or not path.is_file():
        return False
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    key = f"x-scheme-handler/{scheme}"
    in_defaults = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            in_defaults = stripped == "[Default Applications]"
            continue
        if not in_defaults or "=" not in stripped:
            continue
        name, _, value = stripped.partition("=")
        if name.strip() == key and filename in {part for part in value.split(";") if part}:
            return True
    return False


def _set_default(home: Path, filename: str, scheme: str) -> bool:
    path = mimeapps_path(home)
    try:
        if path.is_symlink():
            return False
        text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        mode = path.stat().st_mode & 0o777 if path.is_file() else 0o600
    except OSError:
        return False

    key = f"x-scheme-handler/{scheme}"
    value = f"{filename};"
    output: list[str] = []
    in_defaults = False
    section_found = False
    replaced = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            in_defaults = stripped == "[Default Applications]"
            section_found = section_found or in_defaults
            output.append(line)
            continue
        if in_defaults and "=" in stripped and stripped.partition("=")[0].strip() == key:
            if not replaced:
                output.append(f"{key}={value}")
                replaced = True
            continue
        output.append(line)

    if not replaced:
        if section_found:
            for index, line in enumerate(output):
                if line.strip() == "[Default Applications]":
                    output.insert(index + 1, f"{key}={value}")
                    break
        else:
            output.extend(["[Default Applications]", f"{key}={value}"])

    try:
        _atomic_write(path, "\n".join(output) + "\n", mode)
    except OSError:
        return False
    return _mimeapps_has_default(home, filename, scheme)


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
    apps_dir = applications_dir(home)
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
        if not _set_default(home, filename, scheme):
            for cleanup in DESKTOP_FILES.values():
                (apps_dir / cleanup).unlink(missing_ok=True)
            _remove_mimeapps_defaults(home)
            return {
                "ok": False,
                "error": "Could not register the callback scheme in mimeapps.list.",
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
    apps_dir = applications_dir(home)
    (data_dir / MARKER_NAME).unlink(missing_ok=True)
    (data_dir / HANDLER_NAME).unlink(missing_ok=True)
    for filename in DESKTOP_FILES.values():
        (apps_dir / filename).unlink(missing_ok=True)
    _remove_mimeapps_defaults(home)
    return {"ok": True}


def callback_status(home: Path | None = None) -> dict[str, Any]:
    home = home or user_home()
    marker = home / DATA_REL / MARKER_NAME
    if marker.is_symlink() or not marker.is_file():
        return {"active": False, "expires_at": None}
    try:
        started = int(marker.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return {"active": False, "expires_at": None}
    expires = started + TTL_SECONDS
    return {"active": expires > int(time.time()), "expires_at": expires}
