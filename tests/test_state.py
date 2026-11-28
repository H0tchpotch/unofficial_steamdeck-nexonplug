import os
import tempfile
import unittest
from pathlib import Path

from nexonplug.state import (
    get_shortcut_appid,
    get_shortcut_state,
    read_state,
    set_shortcut_appid,
    set_shortcut_state,
)


class StateTests(unittest.TestCase):
    def test_shortcut_appid_round_trip(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            self.assertIsNone(get_shortcut_appid(home))
            set_shortcut_appid(123456, home)
            self.assertEqual(get_shortcut_appid(home), 123456)
            self.assertEqual(read_state(home)["shortcut_appid"], 123456)
            if os.name != "nt":
                state = home / ".local/share/nexonplug-decky/state.json"
                self.assertEqual(state.stat().st_mode & 0o777, 0o600)
                self.assertEqual(state.parent.stat().st_mode & 0o777, 0o700)

    def test_rejects_invalid_appid(self):
        with tempfile.TemporaryDirectory() as temporary:
            for value in (0, -1, 1.5, "1"):
                with self.assertRaises(ValueError):
                    set_shortcut_appid(value, Path(temporary))  # type: ignore[arg-type]

    def test_shortcut_state_round_trip(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            digest = "a" * 64
            set_shortcut_state(98765, digest, home)
            self.assertEqual(
                get_shortcut_state(home),
                {"appid": 98765, "configHash": digest},
            )

    def test_shortcut_state_rejects_empty_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(ValueError):
                set_shortcut_state(1, "", Path(temporary))

    def test_shortcut_state_rejects_bad_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            for value in ("A" * 64, "a" * 63, "g" * 64, "a" * 4096):
                with self.assertRaises(ValueError):
                    set_shortcut_state(1, value, Path(temporary))

    def test_state_symlink_is_ignored(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            state = home / ".local/share/nexonplug-decky/state.json"
            state.parent.mkdir(parents=True)
            outside = home / "outside.json"
            outside.write_text('{"shortcut_appid": 5}', encoding="utf-8")
            try:
                os.symlink(outside, state)
            except OSError:
                self.skipTest("symlinks are not available")
            self.assertEqual(read_state(home), {})

    def test_oversized_state_is_ignored(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            state = home / ".local/share/nexonplug-decky/state.json"
            state.parent.mkdir(parents=True)
            state.write_text('{"shortcut_appid": 5, "pad": "' + "x" * 70000 + '"}', encoding="utf-8")
            self.assertEqual(read_state(home), {})

    def test_corrupt_state_is_ignored(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            state = home / ".local/share/nexonplug-decky/state.json"
            state.parent.mkdir(parents=True)
            state.write_text("{not-json", encoding="utf-8")
            self.assertEqual(read_state(home), {})
            self.assertIsNone(get_shortcut_appid(home))


if __name__ == "__main__":
    unittest.main()
