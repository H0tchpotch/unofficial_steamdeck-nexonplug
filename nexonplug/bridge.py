"""Temporary host URL bridge for the official login callback.

The bridge is active only while the user has started the login flow. It writes
a short-lived marker and a handler that validates the URL before passing it to
the official NGM/NexonPlug. No token is stored or logged.
"""

from __future__ import annotations

import json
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
PREVIOUS_NAME = "bridge-previous.json"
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
            "unset BASH_ENV ENV CDPATH GLOBIGNORE LD_PRELOAD LD_AUDIT LD_DEBUG PYTHONSTARTUP PYTHONINSPECT PYTHONHOME PYTHONPATH GIT_SSH_COMMAND",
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
            'started=$(head -c 32 "$marker" 2>/dev/null || echo 0)',
            'case "$started" in ""|*[!0-9]*) started=0 ;; esac',
            f'if [ "$started" -gt "$((now + 60))" ] || [ $((now - started)) -gt {TTL_SECONDS} ]; then rm -f "$marker" {desktops} "$0"; exit 1; fi',
            'case "$url" in',
            f"  [Nn][Gg][Mm]:*) target={shlex.quote(WINDOWS_TARGETS['ngm'])} ;;",
            f"  *) target={shlex.quote(WINDOWS_TARGETS['nexonplug'])} ;;",
            "esac",
            'log_dir="$HOME/.local/share/nexonplug-decky/logs"',
            '[ -L "$log_dir" ] && rm -f "$log_dir"',
            'mkdir -p "$log_dir"',
            'log="$log_dir/bridge.log"',
            '[ -L "$log" ] && rm -f "$log"',
            f"cleanup() {{ rm -f \"$marker\" {desktops} \"$0\"; }}",
            "trap cleanup EXIT",
            'printf \'%s callback scheme=%s length=%s\\n\' "$(date -Is)" "${url%%:*}" "${#url}" >> "$log" 2>/dev/null || true',
            "env -u LD_LIBRARY_PATH -u LD_PRELOAD -u LD_AUDIT -u LD_DEBUG "
            "WINEDEBUG=-all PROTON_LOG=0 "
            f"STEAM_COMPAT_CLIENT_INSTALL_PATH={shlex.quote(str(steam))} "
            f"STEAM_COMPAT_DATA_PATH={shlex.quote(str(prefix))} "
            f"{shlex.quote(str(runtime_entry))} --verb=waitforexitandrun -- "
            f"{shlex.quote(str(proton_dir / 'proton'))} waitforexitandrun "
            '"$target" "$url"',
            "",
        ]
    )


def _desktop_entry(name: str, handler: Path, scheme: str) -> str:
    sanitized = " ".join(
        f"-u {name}"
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
            "LD_LIBRARY_PATH",
        )
    )
    return "\n".join(
        [
            "[Desktop Entry]",
            "Type=Application",
            f"Name={name}",
            f'Exec=/usr/bin/env {sanitized} "{handler}" %u',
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


def _safe_unlink(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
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
        if path.stat().st_size > 1024 * 1024:
            return False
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
        if name.strip() == key:
            parts = [part for part in value.split(";") if part]
            return bool(parts) and parts[0] == filename
    return False


def _write_default(home: Path, scheme: str, value: str) -> bool:
    path = mimeapps_path(home)
    try:
        if path.is_symlink():
            return False
        if path.is_file() and path.stat().st_size > 1024 * 1024:
            return False
        text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        mode = path.stat().st_mode & 0o777 if path.is_file() else 0o600
    except OSError:
        return False

    key = f"x-scheme-handler/{scheme}"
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
    return True


def _set_default(home: Path, filename: str, scheme: str) -> bool:
    if not _write_default(home, scheme, f"{filename};"):
        return False
    return _mimeapps_has_default(home, filename, scheme)


def _read_default(home: Path, scheme: str) -> str | None:
    path = mimeapps_path(home)
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 1024 * 1024:
            return None
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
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
        if name.strip() == key:
            return value.strip()
    return None


def _without_ours(value: str) -> str:
    names = set(DESKTOP_FILES.values())
    parts = [part for part in value.split(";") if part and part not in names]
    return ";".join(parts) + ";" if parts else ""


def _snapshot_defaults(home: Path) -> bool:
    path = home / DATA_REL / PREVIOUS_NAME
    if path.is_file() or path.is_symlink():
        return True
    previous: dict[str, str] = {}
    for scheme in DESKTOP_FILES:
        value = _read_default(home, scheme)
        if not value:
            continue
        cleaned = _without_ours(value)
        if cleaned:
            previous[scheme] = cleaned
    if not previous:
        return True
    try:
        _atomic_write(path, json.dumps(previous), 0o600)
    except OSError:
        return False
    return True


def _restore_defaults(home: Path) -> None:
    path = home / DATA_REL / PREVIOUS_NAME
    previous: dict[str, str] = {}
    try:
        if path.is_file() and not path.is_symlink() and path.stat().st_size <= 65536:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                previous = {
                    scheme: value
                    for scheme, value in data.items()
                    if scheme in DESKTOP_FILES
                    and isinstance(value, str)
                    and value
                    and len(value) <= 4096
                    and "\n" not in value
                    and "\r" not in value
                }
    except (OSError, ValueError, RecursionError):
        previous = {}

    names = set(DESKTOP_FILES.values())
    for scheme in DESKTOP_FILES:
        current = _read_default(home, scheme)
        if not current:
            continue
        parts = {part for part in current.split(";") if part}
        if not (parts & names):
            continue
        previous_value = previous.get(scheme)
        if previous_value:
            _write_default(home, scheme, previous_value)
    _safe_unlink(path)
    _remove_mimeapps_defaults(home)


def _cleanup_bridge(home: Path) -> None:
    data_dir = home / DATA_REL
    apps_dir = applications_dir(home)
    _safe_unlink(data_dir / MARKER_NAME)
    _safe_unlink(data_dir / HANDLER_NAME)
    for filename in DESKTOP_FILES.values():
        _safe_unlink(apps_dir / filename)
    _restore_defaults(home)


def _bridge_ready(home: Path) -> int | None:
    status = callback_status(home)
    expires = status.get("expires_at")
    if not status.get("active") or not isinstance(expires, int):
        return None
    data_dir = home / DATA_REL
    apps_dir = applications_dir(home)
    if not (data_dir / HANDLER_NAME).is_file():
        return None
    for scheme, filename in DESKTOP_FILES.items():
        if not (apps_dir / filename).is_file():
            return None
        if not _mimeapps_has_default(home, filename, scheme):
            return None
    return expires


def begin_callback(home: Path | None = None) -> dict[str, Any]:
    home = home or user_home()
    ready = _bridge_ready(home)
    if ready:
        return {
            "ok": True,
            "expires_at": ready,
            "handler": str(home / DATA_REL / HANDLER_NAME),
            "reused": True,
        }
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
    handler = data_dir / HANDLER_NAME
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        apps_dir.mkdir(parents=True, exist_ok=True)
        try:
            data_dir.chmod(0o700)
        except OSError:
            pass

        if not _snapshot_defaults(home):
            _cleanup_bridge(home)
            return {"ok": False, "error": "Could not save the previous URL handler."}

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
                _cleanup_bridge(home)
                return {
                    "ok": False,
                    "error": "Could not register the callback scheme in mimeapps.list.",
                }

        now = int(time.time())
        marker = data_dir / MARKER_NAME
        _atomic_write(marker, str(now), 0o600)
    except OSError as error:
        _cleanup_bridge(home)
        return {"ok": False, "error": f"Bridge setup failed: {error.__class__.__name__}"}

    return {
        "ok": True,
        "expires_at": now + TTL_SECONDS,
        "handler": str(handler),
    }


def end_callback(home: Path | None = None) -> dict[str, Any]:
    home = home or user_home()
    _cleanup_bridge(home)
    return {"ok": True}


def cleanup_stale_bridge(home: Path | None = None) -> dict[str, Any]:
    home = home or user_home()
    status = callback_status(home)
    if status.get("active"):
        return {"ok": True, "skipped": True}
    _cleanup_bridge(home)
    return {"ok": True, "skipped": False}


def callback_status(home: Path | None = None) -> dict[str, Any]:
    home = home or user_home()
    marker = home / DATA_REL / MARKER_NAME
    if marker.is_symlink() or not marker.is_file():
        return {"active": False, "expires_at": None}
    try:
        if marker.stat().st_size > 64:
            return {"active": False, "expires_at": None}
        started = int(marker.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return {"active": False, "expires_at": None}
    now = int(time.time())
    expires = started + TTL_SECONDS
    active = started <= now + 60 and expires > now
    return {"active": active, "expires_at": expires}
