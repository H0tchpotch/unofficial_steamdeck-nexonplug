"""Small persistent state for the managed Steam shortcut."""

from __future__ import annotations

import json
import os
import re
import stat
import tempfile
from pathlib import Path
from typing import Any

from .status import DATA_REL, user_home

MAX_STATE_BYTES = 64 * 1024
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")


def _state_path(home: Path) -> Path:
    return home / DATA_REL / "state.json"


def read_state(home: Path | None = None) -> dict[str, Any]:
    path = _state_path(home or user_home())
    if path.is_symlink():
        return {}
    try:
        info = path.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_STATE_BYTES:
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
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


def get_shortcut_state(home: Path | None = None) -> dict[str, Any]:
    state = read_state(home)
    appid = state.get("shortcut_appid")
    config_hash = state.get("shortcut_config_hash")
    return {
        "appid": appid if isinstance(appid, int) and appid > 0 else None,
        "configHash": config_hash if isinstance(config_hash, str) and config_hash else None,
    }


def set_shortcut_state(appid: int, config_hash: str, home: Path | None = None) -> None:
    if not isinstance(appid, int) or appid <= 0:
        raise ValueError("appid must be a positive integer")
    if not isinstance(config_hash, str) or not _HASH_RE.match(config_hash):
        raise ValueError("config hash must be 64 lowercase hex characters")
    state = read_state(home)
    state["shortcut_appid"] = appid
    state["shortcut_config_hash"] = config_hash
    write_state(state, home)
