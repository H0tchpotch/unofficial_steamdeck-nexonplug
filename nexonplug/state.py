"""Small persistent state for the managed Steam shortcut."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .status import DATA_REL, user_home


def _state_path(home: Path) -> Path:
    return home / DATA_REL / "state.json"


def read_state(home: Path | None = None) -> dict[str, Any]:
    path = _state_path(home or user_home())
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_state(state: dict[str, Any], home: Path | None = None) -> None:
    path = _state_path(home or user_home())
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.parent.chmod(0o700)
    except OSError:
        pass
    descriptor, temporary = tempfile.mkstemp(prefix=".state-", dir=str(path.parent))
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False)
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def get_shortcut_appid(home: Path | None = None) -> int | None:
    value = read_state(home).get("shortcut_appid")
    if isinstance(value, int) and value > 0:
        return value
    return None


def set_shortcut_appid(appid: int, home: Path | None = None) -> None:
    if not isinstance(appid, int) or appid <= 0:
        raise ValueError("appid must be a positive integer")
    state = read_state(home)
    state["shortcut_appid"] = appid
    write_state(state, home)
