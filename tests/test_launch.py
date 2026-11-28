import os
import tempfile
import unittest
from pathlib import Path, PurePosixPath
from unittest.mock import patch

from nexonplug.launch import build_launch_script, prepare_launch_script


class LaunchScriptTests(unittest.TestCase):
    def test_build_script_quotes_paths_and_uses_proton_binary(self):
        script = build_launch_script(
            PurePosixPath("/home/deck/nexon plug/compatdata"),
            PurePosixPath("/home/deck/.steam/steam"),
            PurePosixPath("/home/deck/.steam/steam/steamapps/common/Proton 11.0"),
            PurePosixPath(
                "/home/deck/.steam/steam/steamapps/common/SteamLinuxRuntime_4/_v2-entry-point"
            ),
        )
        self.assertIn("STEAM_COMPAT_DATA_PATH='/home/deck/nexon plug/compatdata'", script)
        self.assertIn("Proton 11.0/proton", script)
        self.assertIn("NexonPlug.exe", script)
        self.assertIn('"$@"', script)
        self.assertIn("bridge_cli.py", script)
        self.assertIn("begin", script)
        self.assertIn("trap ", script)
        self.assertIn("umask 077", script)
        self.assertIn("export PATH=/usr/bin:/bin", script)
        self.assertIn("unset BASH_ENV", script)
        self.assertIn("python_bin=/usr/bin/python3", script)
        self.assertIn("SteamAppId=%s SteamGameId=%s", script)
        self.assertIn("export SteamGameId=", script)

    def test_prepare_launch_script(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            prefix = home / ".local/share/nexonplug-decky/compatdata"
            exe = prefix / "pfx/drive_c/Nexon/NexonPlug/NexonPlug.exe"
            exe.parent.mkdir(parents=True)
            exe.write_bytes(b"MZ")

            steam = home / ".steam/steam"
            proton = steam / "steamapps/common/Proton 11.0"
            proton.mkdir(parents=True)
            (proton / "proton").write_text("#!/bin/sh\n")
            runtime = steam / "steamapps/common/SteamLinuxRuntime_4/_v2-entry-point"
            runtime.parent.mkdir(parents=True)
            runtime.write_text("#!/bin/sh\n")

            result = prepare_launch_script(home)
            self.assertTrue(result["ok"])
            self.assertEqual(result["target"], str(exe))
            self.assertEqual(result["startDir"], str(exe.parent))
            self.assertEqual(len(result["configHash"]), 64)
            script = Path(result["path"])
            self.assertTrue(script.is_file())
            self.assertIn(str(prefix), script.read_text(encoding="utf-8"))
            if os.name != "nt":
                self.assertTrue(script.stat().st_mode & 0o111)

    def test_prepare_requires_nexon_plugin(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = prepare_launch_script(Path(temporary))
            self.assertFalse(result["ok"])
            self.assertIn("prefix", result["error"].lower())

    @patch("nexonplug.launch.BRIDGE_CLI", Path("/missing/bridge_cli.py"))
    def test_prepare_requires_bridge_cli(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            prefix = home / ".local/share/nexonplug-decky/compatdata"
            exe = prefix / "pfx/drive_c/Nexon/NexonPlug/NexonPlug.exe"
            exe.parent.mkdir(parents=True)
            exe.write_bytes(b"MZ")
            result = prepare_launch_script(home)
            self.assertFalse(result["ok"])
            self.assertIn("bridge_cli", result["error"])

    def test_quote_in_path_is_shell_quoted(self):
        script = build_launch_script(
            PurePosixPath("/home/deck/it's here/prefix"),
            PurePosixPath("/home/deck/steam"),
            PurePosixPath("/home/deck/Proton 11.0"),
            PurePosixPath("/home/deck/SteamLinuxRuntime_4/_v2-entry-point"),
        )
        self.assertIn("'\"'\"'", script)


if __name__ == "__main__":
    unittest.main()
