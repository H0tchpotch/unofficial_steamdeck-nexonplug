import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from nexonplug.bridge import (
    DESKTOP_FILES,
    MARKER_NAME,
    TTL_SECONDS,
    begin_callback,
    build_handler_script,
    callback_status,
    end_callback,
)


def make_home(home: Path) -> Path:
    prefix = home / ".local/share/nexonplug-decky/compatdata"
    for relative in (
        "pfx/drive_c/Nexon/NexonPlug/NexonPlug.exe",
        "pfx/drive_c/ProgramData/Nexon/NGM/NGM.exe",
    ):
        target = prefix / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"MZ")

    steam = home / ".steam/steam"
    proton = steam / "steamapps/common/Proton 11.0"
    proton.mkdir(parents=True)
    (proton / "proton").write_text("#!/bin/sh\n")
    runtime = steam / "steamapps/common/SteamLinuxRuntime_4/_v2-entry-point"
    runtime.parent.mkdir(parents=True)
    runtime.write_text("#!/bin/sh\n")
    return prefix


class BridgeTests(unittest.TestCase):
    def test_handler_script_has_validation_and_marker(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            prefix = make_home(home)
            script = build_handler_script(
                home,
                prefix,
                home / ".steam/steam",
                home / ".steam/steam/steamapps/common/Proton 11.0",
                home / ".steam/steam/steamapps/common/SteamLinuxRuntime_4/_v2-entry-point",
            )
            self.assertIn(MARKER_NAME, script)
            self.assertIn("16384", script)
            self.assertIn("NGM.exe", script)
            self.assertIn("NexonPlug.exe", script)
            self.assertIn("STEAM_COMPAT_DATA_PATH", script)
            self.assertIn("trap cleanup EXIT", script)
            self.assertIn("callback scheme=", script)
            self.assertIn("umask 077", script)
            self.assertIn("export PATH=/usr/bin:/bin", script)
            self.assertGreater(
                script.index("trap cleanup EXIT"),
                script.index('[ -f "$marker" ]'),
            )

    @patch("nexonplug.bridge._set_default", return_value=True)
    def test_begin_and_end_callback(self, _set_default):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            make_home(home)
            result = begin_callback(home)
            self.assertTrue(result["ok"])
            self.assertTrue((home / ".local/share/nexonplug-decky" / MARKER_NAME).is_file())
            for filename in DESKTOP_FILES.values():
                self.assertTrue((home / ".local/share/applications" / filename).is_file())
            self.assertTrue(callback_status(home)["active"])
            end_callback(home)
            self.assertFalse(callback_status(home)["active"])
            for filename in DESKTOP_FILES.values():
                self.assertFalse((home / ".local/share/applications" / filename).exists())

    def test_callback_status_ttl_boundary(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            marker = home / ".local/share/nexonplug-decky" / MARKER_NAME
            marker.parent.mkdir(parents=True)
            now = int(time.time())
            marker.write_text(str(now - TTL_SECONDS + 1), encoding="utf-8")
            self.assertTrue(callback_status(home)["active"])
            marker.write_text(str(now - TTL_SECONDS), encoding="utf-8")
            self.assertFalse(callback_status(home)["active"])

    def test_begin_requires_both_targets(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            prefix = home / ".local/share/nexonplug-decky/compatdata"
            exe = prefix / "pfx/drive_c/Nexon/NexonPlug/NexonPlug.exe"
            exe.parent.mkdir(parents=True)
            exe.write_bytes(b"MZ")
            result = begin_callback(home)
            self.assertFalse(result["ok"])
            self.assertIn("target", result["error"].lower())

    @patch("nexonplug.bridge._set_default", return_value=False)
    def test_begin_cleans_up_when_xdg_mime_fails(self, _set_default):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            make_home(home)
            result = begin_callback(home)
            self.assertFalse(result["ok"])
            for filename in DESKTOP_FILES.values():
                self.assertFalse((home / ".local/share/applications" / filename).exists())

    def test_end_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            self.assertTrue(end_callback(home)["ok"])
            self.assertTrue(end_callback(home)["ok"])


if __name__ == "__main__":
    unittest.main()
