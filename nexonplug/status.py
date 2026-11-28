"""Read-only status detection for the Decky backend."""

from __future__ import annotations

import os
import re
import shutil
import stat
from pathlib import Path
from typing import Any

DATA_REL = Path(".local/share/nexonplug-decky")
HOST_HANDLERS = (
    "nexonplug-decky-ngm.desktop",
    "nexonplug-decky-nexonplug.desktop",
)
PROTON_NAMES = ("Proton 11.0", "Proton 10.0", "Proton - Experimental")
RUNTIME_FALLBACKS = (
    "SteamLinuxRuntime_4",
    "SteamLinuxRuntime_sniper",
    "SteamLinuxRuntime_soldier",
)
RUNTIME_BY_APPID = {
    "4183110": "SteamLinuxRuntime_4",
    "1628350": "SteamLinuxRuntime_sniper",
    "1391110": "SteamLinuxRuntime_soldier",
}
BROWSER_BINARIES = ("firefox", "chromium", "google-chrome", "brave-browser")


def user_home() -> Path:
    try:
        import decky  # type: ignore

        return Path(decky.DECKY_USER_HOME)
    except Exception:
        return Path.home()


def _xdg_dir(variable: str, fallback: Path) -> Path:
    value = os.environ.get(variable)
    if value:
        candidate = Path(value)
        if candidate.is_absolute():
            return candidate
    return fallback


def applications_dir(home: Path) -> Path:
    return _xdg_dir("XDG_DATA_HOME", home / ".local/share") / "applications"


def mimeapps_path(home: Path) -> Path:
    return _xdg_dir("XDG_CONFIG_HOME", home / ".config") / "mimeapps.list"


def find_steam_root(home: Path) -> Path | None:
    for root in (home / ".steam/steam", home / ".local/share/Steam", home / ".steam/root"):
        if (root / "steamapps").is_dir():
            return root
    return None


def find_prefix(home: Path) -> Path | None:
    candidates = (
        home / DATA_REL / "compatdata",
        home / "Games/nexonplug",
        home / "Games/NexonPlug",
    )
    for candidate in candidates:
        if (candidate / "pfx/drive_c/Nexon/NexonPlug/NexonPlug.exe").is_file():
            return candidate
        if (candidate / "drive_c/Nexon/NexonPlug/NexonPlug.exe").is_file():
            return candidate

    steam = find_steam_root(home)
    if steam:
        for prefix in sorted((steam / "steamapps/compatdata").glob("*/pfx")):
            if (prefix / "drive_c/Nexon/NexonPlug/NexonPlug.exe").is_file():
                return prefix.parent
    return None


def _compatibility_tools(steam: Path) -> list[Path]:
    root = steam / "compatibilitytools.d"
    try:
        tools = [directory for directory in root.glob("*") if (directory / "proton").is_file()]
    except OSError:
        return []
    def mtime(directory: Path) -> float:
        try:
            return directory.stat().st_mtime
        except OSError:
            return 0.0
    tools.sort(key=mtime, reverse=True)
    return tools


def _ge_version(name: str) -> tuple[int, int]:
    match = re.match(r"GE-Proton(\d+)-(\d+)", name, re.IGNORECASE)
    if not match:
        return (0, 0)
    return (int(match.group(1)), int(match.group(2)))


def find_proton(steam: Path | None) -> tuple[str, Path] | None:
    if not steam:
        return None
    tools = _compatibility_tools(steam)
    ge = [directory for directory in tools if "ge-proton" in directory.name.lower()]
    if ge:
        best = max(ge, key=lambda directory: _ge_version(directory.name))
        if _ge_version(best.name)[0] >= 11:
            return best.name, best
    common = steam / "steamapps/common"
    for name in PROTON_NAMES:
        directory = common / name
        if (directory / "proton").is_file():
            return name, directory
    for directory in tools:
        return directory.name, directory
    return None


def _required_runtime_name(proton_name: str, proton_dir: Path) -> str | None:
    if "Proton 11" in proton_name or "Proton11" in proton_name:
        return "SteamLinuxRuntime_4"
    if "Proton 10" in proton_name or "Proton10" in proton_name:
        return "SteamLinuxRuntime_sniper"
    manifest = proton_dir / "toolmanifest.vdf"
    try:
        if manifest.is_symlink() or not manifest.is_file() or manifest.stat().st_size > 65536:
            return None
        text = manifest.read_text(errors="replace")
    except OSError:
        return None
    match = re.search(r'"require_tool_appid"\s*"(\d+)"', text)
    if not match:
        return None
    return RUNTIME_BY_APPID.get(match.group(1))


def find_runtime(steam: Path | None, proton: tuple[str, Path] | None) -> tuple[str, Path] | None:
    if not steam or not proton:
        return None
    common = steam / "steamapps/common"
    preferred = _required_runtime_name(proton[0], proton[1])
    names = [preferred] if preferred else list(RUNTIME_FALLBACKS)
    for name in names:
        entry = common / name / "_v2-entry-point"
        if entry.is_file():
            return name, entry
    return None


def browser_status() -> dict[str, Any]:
    binaries = [name for name in BROWSER_BINARIES if shutil.which(name)]
    return {
        "xdg_open": bool(shutil.which("xdg-open")),
        "binaries": binaries,
    }


def collect_status(home: Path | None = None) -> dict[str, Any]:
    home = home or user_home()
    data_dir = home / DATA_REL
    prefix = find_prefix(home)
    steam = find_steam_root(home)
    proton = find_proton(steam)
    runtime = find_runtime(steam, proton)
    nexon_plug = bool(
        prefix
        and (
            (prefix / "pfx/drive_c/Nexon/NexonPlug/NexonPlug.exe").is_file()
            or (prefix / "drive_c/Nexon/NexonPlug/NexonPlug.exe").is_file()
        )
    )
    applications = applications_dir(home)
    return {
        "home": str(home),
        "data_dir": str(data_dir),
        "prefix": str(prefix) if prefix else None,
        "nexon_plug_installed": nexon_plug,
        "steam_root": str(steam) if steam else None,
        "proton": {"name": proton[0], "path": str(proton[1])} if proton else None,
        "runtime": {"name": runtime[0], "path": str(runtime[1])} if runtime else None,
        "browser": browser_status(),
        "host_handlers": [name for name in HOST_HANDLERS if (applications / name).is_file()],
        "logs_dir": str(data_dir / "logs"),
    }


_URL_RE = re.compile(r"(?i)\b(?:ngm|nexonplug)://[^\s\"']+")
_PARAM_RE = re.compile(
    r"(?i)\b(?:access_token|refresh_token|id_token|authorization|sessionid|password|passwd|cookie|token|auth|code|state|session|pwd|key)=[^&\s]+"
)


def redact_log(text: str) -> str:
    text = _URL_RE.sub("[redacted callback]", text)
    text = _PARAM_RE.sub("[redacted param]", text)
    return text


def read_log_tail(lines: int = 30, home: Path | None = None) -> str:
    home = home or user_home()
    log_dir = home / DATA_REL / "logs"
    if log_dir.is_symlink() or not log_dir.is_dir():
        return "로그 파일이 없습니다."
    root = log_dir.resolve()
    files: list[Path] = []
    for path in log_dir.glob("*.log"):
        if path.is_symlink():
            continue
        try:
            resolved = path.resolve()
            resolved.relative_to(root)
        except (OSError, ValueError):
            continue
        if resolved.is_file():
            files.append(resolved)
    try:
        files.sort(key=lambda path: path.stat().st_mtime, reverse=True)
    except OSError:
        return "로그 파일이 없습니다."
    if not files:
        return "로그 파일이 없습니다."
    lines = max(1, min(int(lines), 200))
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        descriptor = os.open(files[0], flags)
    except OSError:
        return "로그 파일이 없습니다."
    with os.fdopen(descriptor, "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode):
            return "로그 파일이 없습니다."
        handle.seek(0, 2)
        size = handle.tell()
        handle.seek(max(0, size - 262144))
        text = handle.read().decode("utf-8", errors="replace")
    tail = "\n".join(text.splitlines()[-lines:])
    return redact_log(tail)
