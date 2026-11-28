import sys
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parent
if str(PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(PLUGIN_DIR))

import decky  # noqa: E402

from nexonplug.status import collect_status, read_log_tail  # noqa: E402
from nexonplug.validation import redact_url, validate_callback_url  # noqa: E402


class Plugin:
    async def _main(self):
        decky.logger.info("Nexon Plug for Deck loaded")

    async def _unload(self):
        decky.logger.info("Nexon Plug for Deck unloaded")

    async def _uninstall(self):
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
