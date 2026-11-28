import os
import tempfile
import unittest
from pathlib import Path, PurePosixPath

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
        self.assertIn('exec "$@"', script)
        self.assertIn("exec ", script)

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
            script = Path(result["path"])
            self.assertTrue(script.is_file())
            self.assertIn(str(prefix), script.read_text(encoding="utf-8"))
            if os.name != "nt":
                self.assertTrue(script.stat().st_mode & 0o111)


if __name__ == "__main__":
    unittest.main()
