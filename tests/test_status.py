import os
import tempfile
import unittest
from pathlib import Path

from nexonplug.status import collect_status, find_proton, find_runtime, read_log_tail


class StatusTests(unittest.TestCase):
    def test_detects_prefix_and_runtime(self):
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

            status = collect_status(home)
            self.assertEqual(status["prefix"], str(prefix))
            self.assertTrue(status["nexon_plug_installed"])
            self.assertEqual(status["proton"]["name"], "Proton 11.0")
            self.assertEqual(status["runtime"]["name"], "SteamLinuxRuntime_4")

    def test_log_tail_redacts_callback(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            log_dir = home / ".local/share/nexonplug-decky/logs"
            log_dir.mkdir(parents=True)
            (log_dir / "launch.log").write_text(
                "start\nngm://login/callback?token=secret-value\nend\n"
            )
            text = read_log_tail(30, home)
            self.assertIn("start", text)
            self.assertNotIn("secret-value", text)
            self.assertIn("[redacted callback]", text)

    def test_log_tail_redacts_other_secret_params(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            log_dir = home / ".local/share/nexonplug-decky/logs"
            log_dir.mkdir(parents=True)
            (log_dir / "launch.log").write_text(
                "refresh_token=refresh-secret\n"
                "id_token=id-secret\n"
                "cookie=cookie-secret\n"
                "authorization=authorization-secret\n",
                encoding="utf-8",
            )
            text = read_log_tail(30, home)
            for secret in ("refresh-secret", "id-secret", "cookie-secret", "authorization-secret"):
                self.assertNotIn(secret, text)

    def test_runtime_selection_boundaries(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            common = home / "steamapps/common"
            for name, runtime in (
                ("Proton 10.0", "SteamLinuxRuntime_sniper"),
                ("Proton 11.0", "SteamLinuxRuntime_4"),
            ):
                proton = common / name
                proton.mkdir(parents=True)
                (proton / "proton").write_text("#!/bin/sh\n")
                entry = common / runtime / "_v2-entry-point"
                entry.parent.mkdir(parents=True)
                entry.write_text("#!/bin/sh\n")
                found = find_runtime(home, (name, proton))
                self.assertEqual(found[0], runtime)

    def test_proton_prefers_11(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            common = home / "steamapps/common"
            for name in ("Proton 10.0", "Proton 11.0"):
                proton = common / name
                proton.mkdir(parents=True)
                (proton / "proton").write_text("#!/bin/sh\n")
            found = find_proton(home)
            self.assertEqual(found[0], "Proton 11.0")

    def test_ge_proton_11_is_preferred(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            official = home / "steamapps/common/Proton 11.0"
            official.mkdir(parents=True)
            (official / "proton").write_text("#!/bin/sh\n")
            ge = home / "compatibilitytools.d/GE-Proton11-3"
            ge.mkdir(parents=True)
            (ge / "proton").write_text("#!/bin/sh\n")
            found = find_proton(home)
            self.assertEqual(found[0], "GE-Proton11-3")

    def test_ge_proton_11_14_beats_11_3(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            for name in ("GE-Proton11-3", "GE-Proton11-14"):
                ge = home / "compatibilitytools.d" / name
                ge.mkdir(parents=True)
                (ge / "proton").write_text("#!/bin/sh\n")
            found = find_proton(home)
            self.assertEqual(found[0], "GE-Proton11-14")

    def test_ge_proton_10_does_not_override_official_11(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            official = home / "steamapps/common/Proton 11.0"
            official.mkdir(parents=True)
            (official / "proton").write_text("#!/bin/sh\n")
            ge = home / "compatibilitytools.d/GE-Proton10-25"
            ge.mkdir(parents=True)
            (ge / "proton").write_text("#!/bin/sh\n")
            found = find_proton(home)
            self.assertEqual(found[0], "Proton 11.0")

    def test_missing_required_runtime_is_not_substituted(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            common = home / "steamapps/common"
            proton = common / "Proton 11.0"
            proton.mkdir(parents=True)
            (proton / "proton").write_text("#!/bin/sh\n")
            entry = common / "SteamLinuxRuntime_sniper/_v2-entry-point"
            entry.parent.mkdir(parents=True)
            entry.write_text("#!/bin/sh\n")
            self.assertIsNone(find_runtime(home, ("Proton 11.0", proton)))

    def test_experimental_runtime_uses_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            proton = home / "steamapps/common/Proton - Experimental"
            proton.mkdir(parents=True)
            (proton / "proton").write_text("#!/bin/sh\n")
            (proton / "toolmanifest.vdf").write_text(
                '"require_tool_appid" "4183110"\n', encoding="utf-8"
            )
            entry = home / "steamapps/common/SteamLinuxRuntime_4/_v2-entry-point"
            entry.parent.mkdir(parents=True)
            entry.write_text("#!/bin/sh\n")
            found = find_runtime(home, ("Proton - Experimental", proton))
            self.assertEqual(found[0], "SteamLinuxRuntime_4")

    def test_log_tail_line_clamp(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            log_dir = home / ".local/share/nexonplug-decky/logs"
            log_dir.mkdir(parents=True)
            (log_dir / "launch.log").write_text(
                "\n".join(f"line-{index}" for index in range(300)) + "\n",
                encoding="utf-8",
            )
            self.assertEqual(len(read_log_tail(0, home).splitlines()), 1)
            self.assertEqual(len(read_log_tail(999, home).splitlines()), 200)

    def test_log_tail_ignores_symlinks(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            log_dir = home / ".local/share/nexonplug-decky/logs"
            log_dir.mkdir(parents=True)
            target = home / "outside.txt"
            target.write_text("secret-outside\n", encoding="utf-8")
            try:
                os.symlink(target, log_dir / "evil.log")
            except OSError:
                self.skipTest("symlinks are not available")
            self.assertNotIn("secret-outside", read_log_tail(30, home))


if __name__ == "__main__":
    unittest.main()
