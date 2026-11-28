import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from nexonplug.bridge import (
    DESKTOP_FILES,
    MARKER_NAME,
    TTL_SECONDS,
    _set_default,
    begin_callback,
    build_handler_script,
    callback_status,
    cleanup_stale_bridge,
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
            self.assertIn("unset BASH_ENV", script)
            self.assertIn('started=$(head -c 32 "$marker"', script)
            self.assertNotIn("stat -c", script)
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
            desktop = (
                home / ".local/share/applications" / DESKTOP_FILES["ngm"]
            ).read_text(encoding="utf-8")
            self.assertIn("/usr/bin/env -u BASH_ENV", desktop)
            self.assertIn("-u LD_LIBRARY_PATH", desktop)
            self.assertIn('"', desktop)
            end_callback(home)
            self.assertFalse(callback_status(home)["active"])
            self.assertFalse((home / ".local/share/nexonplug-decky/callback-handler.sh").exists())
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

    def test_callback_status_rejects_future_marker(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            marker = home / ".local/share/nexonplug-decky" / MARKER_NAME
            marker.parent.mkdir(parents=True)
            marker.write_text(str(int(time.time()) + 120), encoding="utf-8")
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
    def test_begin_cleans_up_when_registration_fails(self, _set_default):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            make_home(home)
            result = begin_callback(home)
            self.assertFalse(result["ok"])
            for filename in DESKTOP_FILES.values():
                self.assertFalse((home / ".local/share/applications" / filename).exists())

    def test_set_default_updates_only_the_scheme(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            mimeapps = home / ".config/mimeapps.list"
            mimeapps.parent.mkdir(parents=True)
            mimeapps.write_text(
                "[Default Applications]\n"
                "x-scheme-handler/http=firefox.desktop;\n"
                "x-scheme-handler/ngm=old.desktop;\n"
                "[Added Associations]\n"
                "text/plain=editor.desktop;\n",
                encoding="utf-8",
            )
            self.assertTrue(_set_default(home, "nexonplug-decky-ngm.desktop", "ngm"))
            text = mimeapps.read_text(encoding="utf-8")
            self.assertIn("x-scheme-handler/ngm=nexonplug-decky-ngm.desktop;", text)
            self.assertNotIn("old.desktop", text)
            self.assertIn("x-scheme-handler/http=firefox.desktop;", text)
            self.assertIn("text/plain=editor.desktop;", text)

    def test_begin_reuses_active_bridge(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            make_home(home)
            first = begin_callback(home)
            second = begin_callback(home)
            self.assertTrue(first["ok"])
            self.assertTrue(second["ok"])
            self.assertTrue(second.get("reused"))

    def test_end_restores_previous_default(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            make_home(home)
            mimeapps = home / ".config/mimeapps.list"
            mimeapps.parent.mkdir(parents=True)
            mimeapps.write_text(
                "[Default Applications]\nx-scheme-handler/ngm=official-ngm.desktop;\n",
                encoding="utf-8",
            )
            self.assertTrue(begin_callback(home)["ok"])
            self.assertIn("nexonplug-decky-ngm.desktop", mimeapps.read_text(encoding="utf-8"))
            end_callback(home)
            text = mimeapps.read_text(encoding="utf-8")
            self.assertIn("x-scheme-handler/ngm=official-ngm.desktop;", text)
            self.assertNotIn("nexonplug-decky", text)

    def test_cleanup_stale_removes_files_without_marker(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            apps = home / ".local/share/applications"
            apps.mkdir(parents=True)
            for filename in DESKTOP_FILES.values():
                (apps / filename).write_text("[Desktop Entry]\n", encoding="utf-8")
            result = cleanup_stale_bridge(home)
            self.assertFalse(result["skipped"])
            for filename in DESKTOP_FILES.values():
                self.assertFalse((apps / filename).exists())

    def test_cleanup_stale_keeps_active_bridge(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            make_home(home)
            self.assertTrue(begin_callback(home)["ok"])
            result = cleanup_stale_bridge(home)
            self.assertTrue(result["skipped"])
            self.assertTrue(callback_status(home)["active"])

    def test_end_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            self.assertTrue(end_callback(home)["ok"])
            self.assertTrue(end_callback(home)["ok"])

    def test_end_removes_mimeapps_entries(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            mimeapps = home / ".config/mimeapps.list"
            mimeapps.parent.mkdir(parents=True)
            mimeapps.write_text(
                "[Default Applications]\n"
                "x-scheme-handler/ngm=nexonplug-decky-ngm.desktop;\n"
                "x-scheme-handler/http=firefox.desktop;\n"
                "x-scheme-handler/nexonplug=other.desktop;nexonplug-decky-nexonplug.desktop\n",
                encoding="utf-8",
            )
            end_callback(home)
            text = mimeapps.read_text(encoding="utf-8")
            self.assertNotIn("nexonplug-decky", text)
            self.assertIn("x-scheme-handler/http=firefox.desktop;", text)
            self.assertIn("x-scheme-handler/nexonplug=other.desktop", text)


if __name__ == "__main__":
    unittest.main()
