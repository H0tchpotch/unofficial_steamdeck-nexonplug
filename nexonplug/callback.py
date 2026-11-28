"""Official callback targets inside the Nexon Plug prefix."""

from __future__ import annotations

from pathlib import Path

TARGETS = {
    "ngm": r"C:\ProgramData\Nexon\NGM\NGM.exe",
    "nexonplug": r"C:\Nexon\NexonPlug\NexonPlug.exe",
}


def windows_target(scheme: str) -> str | None:
    return TARGETS.get(scheme.lower())


def host_target(prefix: Path, scheme: str) -> Path | None:
    windows_path = windows_target(scheme)
    if not windows_path:
        return None
    root = prefix / "pfx" if (prefix / "pfx").is_dir() else prefix
    relative = windows_path.split(":", 1)[1].lstrip("\\").replace("\\", "/")
    return root / "drive_c" / relative
