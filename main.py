import asyncio
import os
import subprocess
import sys
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parent
if str(PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(PLUGIN_DIR))

import decky  # noqa: E402

from nexonplug.bridge import (  # noqa: E402
    begin_callback as begin_callback_bridge,
    callback_status as callback_bridge_status,
    end_callback as end_callback_bridge,
)
from nexonplug.callback import host_target, windows_target  # noqa: E402
from nexonplug.launch import prepare_launch_script as prepare_launch  # noqa: E402
from nexonplug.state import (  # noqa: E402
    get_shortcut_appid,
    get_shortcut_state,
    set_shortcut_appid,
    set_shortcut_state,
)
from nexonplug.status import (  # noqa: E402
    collect_status,
    find_prefix,
    find_proton,
    find_runtime,
    find_steam_root,
    read_log_tail,
    user_home,
)
from nexonplug.validation import redact_url, validate_callback_url  # noqa: E402


def _callback_env(prefix: Path, steam: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = str(steam)
    env["STEAM_COMPAT_DATA_PATH"] = str(prefix)
    env["WINEDEBUG"] = "-all"
    env["PROTON_LOG"] = "0"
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
    if "LD_LIBRARY_PATH_ORIG" in env:
        env["LD_LIBRARY_PATH"] = env.pop("LD_LIBRARY_PATH_ORIG")
    else:
        env.pop("LD_LIBRARY_PATH", None)
    return env


def _deliver_callback(url: str) -> dict:
    ok, error = validate_callback_url(url)
    if not ok:
        return {"ok": False, "error": error}

    scheme = url.split(":", 1)[0].lower()
    home = user_home()
    prefix = find_prefix(home)
    if not prefix:
        return {"ok": False, "error": "Nexon Plug prefix not found."}

    steam = find_steam_root(home)
    proton = find_proton(steam)
    runtime = find_runtime(steam, proton)
    if not steam or not proton or not runtime:
        return {"ok": False, "error": "Proton or Steam Linux Runtime not found."}

    target = host_target(prefix, scheme)
    if not target or not target.is_file():
        return {"ok": False, "error": "The official callback target was not found."}

    windows_path = windows_target(scheme)
    if not windows_path:
        return {"ok": False, "error": "Unsupported URL scheme."}

    args = [
        str(runtime[1]),
        "--verb=waitforexitandrun",
        "--",
        str(proton[1] / "proton"),
        "waitforexitandrun",
        windows_path,
        url,
    ]
    try:
        result = subprocess.run(
            args,
            env=_callback_env(prefix, steam),
            cwd=str(prefix),
            timeout=45,
            capture_output=True,
            text=True,
            errors="replace",
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Callback delivery timed out."}
    except OSError as error:
        return {"ok": False, "error": f"Callback delivery failed: {error.__class__.__name__}"}

    if result.returncode != 0:
        return {"ok": False, "error": f"Callback delivery failed (exit {result.returncode})."}
    return {"ok": True, "redacted": redact_url(url)}


class Plugin:
    async def _main(self):
        decky.logger.info("Nexon Plug for Deck loaded")

    async def _unload(self):
        await asyncio.to_thread(end_callback_bridge)
        decky.logger.info("Nexon Plug for Deck unloaded")

    async def _uninstall(self):
        await asyncio.to_thread(end_callback_bridge)
        decky.logger.info("Nexon Plug for Deck uninstalled")

    async def get_status(self):
        """Read-only diagnostics. Does not modify the prefix or client."""
        return collect_status()

    async def get_log_tail(self, lines: int = 30):
        return read_log_tail(lines)

    async def validate_callback(self, url: str):
        """Validate a pasted callback URL without storing or logging it."""
        ok, error = validate_callback_url(url)
        return {
            "ok": ok,
            "error": error,
            "redacted": redact_url(url) if ok else "invalid",
        }

    async def prepare_launch_script(self):
        """Write a wrapper script that launches the official Nexon Plug."""
        return await asyncio.to_thread(prepare_launch)

    async def get_shortcut_appid(self):
        return await asyncio.to_thread(get_shortcut_appid)

    async def set_shortcut_appid(self, appid: int):
        await asyncio.to_thread(set_shortcut_appid, appid)
        return True

    async def get_shortcut_state(self):
        return await asyncio.to_thread(get_shortcut_state)

    async def set_shortcut_state(self, appid: int, config_hash: str):
        await asyncio.to_thread(set_shortcut_state, appid, config_hash)
        return True

    async def begin_callback(self):
        """Register a temporary host URL bridge for the login callback."""
        return await asyncio.to_thread(begin_callback_bridge)

    async def end_callback(self):
        """Remove the temporary host URL bridge."""
        return await asyncio.to_thread(end_callback_bridge)

    async def callback_status(self):
        return await asyncio.to_thread(callback_bridge_status)

    async def submit_callback(self, url: str):
        """Pass a validated official callback URL to the official launcher."""
        result = await asyncio.to_thread(_deliver_callback, url)
        if result.get("ok"):
            decky.logger.info("callback delivered: %s", result.get("redacted"))
        else:
            decky.logger.warning("callback failed: %s", result.get("error"))
        return result
