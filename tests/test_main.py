import asyncio
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

# main.py imports decky; provide a minimal stub for local tests.
decky = types.ModuleType("decky")
decky.DECKY_USER_HOME = str(Path.home())
decky.logger = SimpleNamespace(
    info=lambda *args, **kwargs: None,
    warning=lambda *args, **kwargs: None,
    exception=lambda *args, **kwargs: None,
)
sys.modules.setdefault("decky", decky)

import main  # noqa: E402


class MainTests(unittest.TestCase):
    def test_exposed_surface_is_minimal(self):
        plugin = main.Plugin()
        for name in (
            "get_status",
            "get_log_tail",
            "prepare_launch_script",
            "get_shortcut_state",
            "set_shortcut_state",
            "end_callback",
        ):
            self.assertTrue(callable(getattr(plugin, name)))

    def test_unload_cleans_bridge(self):
        plugin = main.Plugin()
        with patch("main.end_callback_bridge") as cleanup:
            asyncio.run(plugin._unload())
        cleanup.assert_called_once()

    def test_uninstall_cleans_bridge(self):
        plugin = main.Plugin()
        with patch("main.end_callback_bridge") as cleanup:
            asyncio.run(plugin._uninstall())
        cleanup.assert_called_once()


if __name__ == "__main__":
    unittest.main()
