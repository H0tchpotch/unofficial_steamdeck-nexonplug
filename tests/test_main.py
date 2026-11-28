import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

# main.py imports decky; provide a minimal stub for local tests.
decky = types.ModuleType("decky")
decky.DECKY_USER_HOME = str(Path.home())
decky.logger = SimpleNamespace(info=lambda *args, **kwargs: None,
                               warning=lambda *args, **kwargs: None,
                               exception=lambda *args, **kwargs: None)
sys.modules.setdefault("decky", decky)

import main  # noqa: E402


def make_home(home: Path) -> None:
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


class MainTests(unittest.TestCase):
    def test_callback_env_sanitizes_python_and_wine_debug(self):
        with patch.dict(
            "os.environ",
            {
                "LD_LIBRARY_PATH_ORIG": "/orig",
                "LD_LIBRARY_PATH": "/bad",
                "PYTHONPATH": "/python",
                "BASH_ENV": "/evil",
                "LD_PRELOAD": "/evil.so",
                "WINEDEBUG": "+all",
            },
            clear=False,
        ):
            env = main._callback_env(Path("/prefix"), Path("/steam"))
        self.assertEqual(env["LD_LIBRARY_PATH"], "/orig")
        for name in ("PYTHONPATH", "BASH_ENV", "LD_PRELOAD"):
            self.assertNotIn(name, env)
        self.assertEqual(env["WINEDEBUG"], "-all")
        self.assertEqual(env["PROTON_LOG"], "0")
        self.assertEqual(env["PATH"], "/usr/bin:/bin")

    def test_invalid_callback_is_rejected_without_subprocess(self):
        with patch("main.subprocess.run") as run:
            result = main._deliver_callback("https://example.com/")
        self.assertFalse(result["ok"])
        run.assert_not_called()

    def test_whitespace_callback_is_rejected_without_subprocess(self):
        with patch("main.subprocess.run") as run:
            for value in (" ngm://login", "ngm://login ", "ngm://log in"):
                result = main._deliver_callback(value)
                self.assertFalse(result["ok"], value)
        run.assert_not_called()

    def test_callback_uses_official_target_and_env(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            make_home(home)
            with patch("main.user_home", return_value=home), patch(
                "main.subprocess.run", return_value=SimpleNamespace(returncode=0)
            ) as run:
                result = main._deliver_callback("ngm://login?state=abc")
        self.assertTrue(result["ok"])
        args = run.call_args.args[0]
        self.assertTrue(args[0].endswith("_v2-entry-point"))
        self.assertIn("--verb=waitforexitandrun", args)
        self.assertTrue(args[-2].endswith("NGM.exe"))
        self.assertEqual(args[-1], "ngm://login?state=abc")
        self.assertEqual(run.call_args.kwargs["env"]["WINEDEBUG"], "-all")

    def test_callback_failure_does_not_return_process_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            make_home(home)
            with patch("main.user_home", return_value=home), patch(
                "main.subprocess.run",
                return_value=SimpleNamespace(returncode=1, stdout="token=secret", stderr="x"),
            ):
                result = main._deliver_callback("nexonplug://auth?code=abc")
        self.assertFalse(result["ok"])
        self.assertNotIn("secret", result["error"])


if __name__ == "__main__":
    unittest.main()
