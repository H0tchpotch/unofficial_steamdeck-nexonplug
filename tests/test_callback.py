import tempfile
import unittest
from pathlib import Path

from nexonplug.callback import host_target, windows_target


class CallbackTargetTests(unittest.TestCase):
    def test_windows_targets(self):
        self.assertTrue(windows_target("ngm").endswith(r"NGM.exe"))
        self.assertTrue(windows_target("nexonplug").endswith(r"NexonPlug.exe"))
        self.assertIsNone(windows_target("https"))

    def test_host_target(self):
        with tempfile.TemporaryDirectory() as temporary:
            prefix = Path(temporary)
            (prefix / "pfx").mkdir()
            self.assertEqual(
                host_target(prefix, "ngm"),
                prefix / "pfx/drive_c/ProgramData/Nexon/NGM/NGM.exe",
            )
            self.assertEqual(
                host_target(prefix, "nexonplug"),
                prefix / "pfx/drive_c/Nexon/NexonPlug/NexonPlug.exe",
            )

    def test_host_target_without_pfx_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            prefix = Path(temporary)
            self.assertEqual(
                host_target(prefix, "ngm"),
                prefix / "drive_c/ProgramData/Nexon/NGM/NGM.exe",
            )

    def test_scheme_is_case_insensitive_and_unknown_is_none(self):
        with tempfile.TemporaryDirectory() as temporary:
            prefix = Path(temporary)
            self.assertIsNotNone(host_target(prefix, "NGM"))
            self.assertIsNone(host_target(prefix, "https"))


if __name__ == "__main__":
    unittest.main()
