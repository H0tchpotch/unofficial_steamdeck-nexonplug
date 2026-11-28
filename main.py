import asyncio
import sys
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parent
if str(PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(PLUGIN_DIR))

import decky  # noqa: E402

from nexonplug.bridge import (  # noqa: E402
    cleanup_stale_bridge,
    end_callback as end_callback_bridge,
)
from nexonplug.launch import prepare_launch_script as prepare_launch  # noqa: E402
from nexonplug.state import (  # noqa: E402
    get_shortcut_state,
    set_shortcut_appid,
    set_shortcut_state,
)
from nexonplug.status import collect_status, read_log_tail  # noqa: E402


class Plugin:
    async def _main(self):
        try:
            await asyncio.to_thread(cleanup_stale_bridge)
        except Exception as error:
            decky.logger.warning("stale bridge cleanup failed: %s", error.__class__.__name__)
        decky.logger.info("Nexon Plug for Deck loaded")

    async def _unload(self):
        try:
            await asyncio.to_thread(end_callback_bridge)
        except Exception as error:
            decky.logger.warning("bridge cleanup failed: %s", error.__class__.__name__)
        decky.logger.info("Nexon Plug for Deck unloaded")

    async def _uninstall(self):
        try:
            await asyncio.to_thread(end_callback_bridge)
        except Exception as error:
            decky.logger.warning("bridge cleanup failed: %s", error.__class__.__name__)
        decky.logger.info("Nexon Plug for Deck uninstalled")

    async def get_status(self):
        """Read-only diagnostics. Does not modify the prefix or client."""
        return await asyncio.to_thread(collect_status)

    async def get_log_tail(self, lines: int = 30):
        return await asyncio.to_thread(read_log_tail, lines)

    async def prepare_launch_script(self):
        """Write a wrapper script that launches the official Nexon Plug."""
        return await asyncio.to_thread(prepare_launch)

    async def get_shortcut_state(self):
        return await asyncio.to_thread(get_shortcut_state)

    async def set_shortcut_appid(self, appid: int):
        await asyncio.to_thread(set_shortcut_appid, appid)
        return True

    async def set_shortcut_state(self, appid: int, config_hash: str):
        await asyncio.to_thread(set_shortcut_state, appid, config_hash)
        return True

    async def end_callback(self):
        """Remove the temporary URL bridge."""
        return await asyncio.to_thread(end_callback_bridge)
