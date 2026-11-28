import tempfile
import unittest
from pathlib import Path

from nexonplug.state import get_shortcut_appid, read_state, set_shortcut_appid


class StateTests(unittest.TestCase):
    def test_shortcut_appid_round_trip(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            self.assertIsNone(get_shortcut_appid(home))
            set_shortcut_appid(123456, home)
            self.assertEqual(get_shortcut_appid(home), 123456)
            self.assertEqual(read_state(home)["shortcut_appid"], 123456)

    def test_rejects_invalid_appid(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(ValueError):
                set_shortcut_appid(0, Path(temporary))


if __name__ == "__main__":
    unittest.main()
