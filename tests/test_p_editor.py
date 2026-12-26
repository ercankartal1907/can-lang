"""1.4.0, decision 0073: editor search (Ctrl+F), go to line (Ctrl+G) and the line count in the status line (v86)."""
import unittest

try:
    from test_apps import _boot, _sc, ESC
    from test_x86 import HAVE_NASM
except ImportError:
    from tests.test_apps import _boot, _sc, ESC
    from tests.test_x86 import HAVE_NASM
from can.native import emulate

CTRL_F = _sc(0x1D, 0x21, 0xA1, 0x9D)
CTRL_G = _sc(0x1D, 0x22, 0xA2, 0x9D)
TEXT = "elma armut\nkiraz\nbir elma daha\nson satir\n"


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class EditorSearchTests(unittest.TestCase):
    def test_search_wraps_to_the_first_match_and_ctrl_f_again_repeats(self):
        # the cursor is at the end after typing; Ctrl+F "elma" wraps to line 1 ("1" typed there); Ctrl+F twice
        # (the second one accepts the remembered text) goes on to the match in line 3
        out = _boot(["edit q\n", TEXT, CTRL_F, "elma\n", "1", CTRL_F, CTRL_F, "2", ESC, "goster q\n"])["serial"]
        self.assertIn("goster q\n1elma armut\nkiraz\nbir 2elma daha\nson satir\n", out)

    def test_goto_line(self):
        out = _boot(["edit q\n", TEXT, CTRL_G, "3\n", "X", CTRL_G, "99\n", "Y", ESC, "goster q\n"])["serial"]
        self.assertIn("goster q\nelma armut\nkiraz\nXbir elma daha\nson satir\nY\n", out)

    def test_not_found_message_and_line_count(self):
        screen = _boot(["edit q\n", TEXT, CTRL_F, "zzz\n"], until="bulunamadi")["screen"]
        self.assertIn("bulunamadi", screen)
        self.assertIn("5 satir", screen)


if __name__ == "__main__":
    unittest.main()
