"""The desktop (2.2.0, decision 0081): kernel/ana_gui.can boots into an 800x600 desktop; windows, menu, calculator, drag."""
import json
import unittest
from pathlib import Path

from can.cli import _load_module
from can.native import emulate
from can.native.bare import build_image
from tests.test_apps import HAVE_NASM

KERNEL = Path(__file__).resolve().parent.parent / "kernel"
GRANTS = frozenset({"console.write", "hardware.memory", "hardware.port", "hardware.cpu"})
_IMAGE = []

GUI_ACIK, GUI_PEN, GUI_HES, GUI_SIRA, GUI_MENU = 0x9A1000, 0x9A1080, 0x9A1200, 0x9A1050, 0x9A1034
DUMP = [(0x9A1000, 0x40), (0x9A1050, 0x40), (0x9A1080, 0xC0), (0x9A1200, 0x20), (0x1900000 + 82 * 380, 380)]


def _image():
    if not _IMAGE:
        _IMAGE.append(build_image(_load_module(KERNEL / "ana_gui.can", GRANTS), GRANTS))
    return _IMAGE[0]


class Session:
    """Scripted mouse and keyboard for the desktop; positions are tracked so moves can be relative."""
    def __init__(self):
        self.x, self.y, self.keys = 400, 300, [(3000, "", "")]

    def move(self, x, y):
        while (self.x, self.y) != (x, y):
            dx, dy = max(-100, min(100, x - self.x)), max(-100, min(100, y - self.y))
            self.x, self.y = self.x + dx, self.y + dy
            self.keys.append((120, "\x02" + json.dumps({"d": [dx, dy]}), ""))

    def click(self, x, y, hold=False):
        self.move(x, y)
        self.keys.append((150, "\x02" + json.dumps({"b": [1, 0, 0]}), ""))
        if not hold:
            self.release()

    def release(self):
        self.keys.append((150, "\x02" + json.dumps({"b": [0, 0, 0]}), ""))

    def type(self, text):
        self.keys.append((250, text, ""))

    def menu(self, item):
        self.click(30, 585)
        self.click(40, 383 + 22 * item)

    def run(self, seconds=60, frame=False):
        self.keys.append((700, "", ""))
        return emulate.boot(_image(), seconds=seconds, keys=self.keys, mem=DUMP, frame=frame)


def word(r, address, index=0):
    return emulate.read_u32(r, 0x9A1000 if address < 0x9A1050 else 0x9A1050 if address < 0x9A1080 else 0x9A1080 if address < 0x9A1200 else 0x9A1200, address, index)


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class DesktopTests(unittest.TestCase):
    def test_boots_into_the_800x600_desktop_with_the_shell_in_a_window(self):
        r = Session().run(30)
        self.assertEqual(r["svga"], [800, 600, 8, True])
        self.assertIn("masaustu acik", r["serial"])
        self.assertEqual(word(r, GUI_ACIK), 1)
        self.assertEqual(word(r, GUI_PEN + 4 * 4), 1)          # the terminal window is open
        self.assertEqual(word(r, GUI_PEN + 32 + 16), 0)        # the others are closed

    def test_menu_opens_windows_and_the_calculator_works(self):
        s = Session()
        s.menu(2)                                                  # Hesap
        s.click(571, 191); s.click(709, 191); s.click(663, 235); s.click(663, 323)   # 7 / 6 =
        s.menu(1)                                                  # Dosyalar
        r = s.run(60)
        self.assertEqual(word(r, GUI_PEN + 2 * 32 + 16), 1)
        self.assertEqual(word(r, GUI_PEN + 1 * 32 + 16), 1)
        self.assertEqual(word(r, GUI_HES), 1)                      # 7 / 6 = 1 (integer)
        self.assertEqual(word(r, GUI_SIRA + 20), 1)                # the last opened window is in front

    def test_paint_window_draws_with_the_chosen_colour(self):
        s = Session()
        s.menu(5)                                                  # Cizim at (70,60)
        s.click(70 + 10 + 28 * 2 + 10, 60 + 40)                    # the red swatch (index 12)
        s.click(150, 200, hold=True); s.move(250, 250); s.release()
        r = s.run(60)
        row = emulate.read_mem(r, 0x1900000 + 82 * 380)
        self.assertEqual(row[70], 12)                              # stroke start (150-80, 200-118)
        self.assertEqual(row[0], 15)                               # the rest stays white

    def test_clock_window_opens(self):
        s = Session()
        s.menu(4)
        r = s.run(40)
        self.assertEqual(word(r, GUI_PEN + 4 * 32 + 16), 1)

    def test_calculator_multiplies(self):
        s = Session()
        s.menu(2)
        s.click(571, 191); s.click(709, 235); s.click(663, 235); s.click(663, 323)   # 7 * 6 =
        r = s.run(60)
        self.assertEqual(word(r, GUI_HES), 42)

    def test_a_window_can_be_dragged_and_closed(self):
        s = Session()
        s.menu(3)                                                  # Sistem at (300,280) 330x230
        s.click(400, 290, hold=True); s.move(500, 200); s.release()
        r = s.run(60)
        self.assertEqual((word(r, GUI_PEN + 3 * 32), word(r, GUI_PEN + 3 * 32 + 4)), (400, 190))
        s = Session()
        s.menu(3)
        s.click(300 + 330 - 13, 280 + 11)                          # the close button
        r = s.run(60)
        self.assertEqual(word(r, GUI_PEN + 3 * 32 + 16), 0)

    def test_files_window_opens_a_file_in_the_editor_inside_the_terminal(self):
        s = Session()
        s.type("ornekler\n"); s.keys.append((1500, "", ""))
        s.menu(1)
        s.click(300, 148)                                          # ornek/yilan
        s.click(172, 360)                                          # Ac
        r = s.run(60)
        self.assertIn("edit /ornek/yilan", r["serial"])

    def test_graphics_program_returns_to_the_desktop(self):
        s = Session()
        s.type("klavyeus\n")                                      # tests type US key positions
        s.type("ornekler\n"); s.keys.append((1500, "", ""))
        s.type("calistir ornek/genis\n"); s.keys.append((3500, "", ""))
        s.type("x"); s.keys.append((2500, "", ""))
        s.type("yanki geri\n")
        r = s.run(60)
        self.assertIn("genis kapandi", r["serial"])
        self.assertIn("\ngeri\n", r["serial"])
        self.assertEqual(r["svga"], [800, 600, 8, True])
        self.assertEqual(word(r, GUI_ACIK), 1)

    def test_text_shell_is_one_menu_entry_away(self):
        s = Session()
        s.menu(6)                                                  # Metin kabugu
        s.keys.append((1500, "", ""))                              # a key typed before the click is handled closes the menu
        s.type("klavyeus\n")                                      # tests type US key positions
        s.type("yanki metin\n")
        r = s.run(40)
        self.assertEqual(word(r, GUI_ACIK), 0)
        self.assertIn("metin\n", r["serial"])
        self.assertFalse(r["svga"][3])


if __name__ == "__main__":
    unittest.main()
