"""Turkish Q keyboard layout (2.13.1, decision 0118): `klavyetr` maps positional scan codes the way a Turkish keyboard prints them."""
import unittest
from pathlib import Path

from can.cli import _load_module
from can.native import emulate
from can.native.bare import build_image
from tests.test_apps import HAVE_NASM

KERNEL = Path(__file__).resolve().parent.parent / "kernel"
BARE = frozenset({"console.write", "hardware.memory", "hardware.port", "hardware.cpu"})


class TurkishKeyboardTests(unittest.TestCase):
    def test_tables_have_one_entry_per_scan_code(self):
        import re
        src = (KERNEL / "klavye_temel.can").read_text(encoding="utf-8")
        for name in ("NORMAL_TR", "DEGISIMLI_TR", "ALTGR_TR"):
            lit = re.search(r'let %s = "(.*)"\n' % name, src).group(1)
            n = len(re.sub(r'\\x[0-9a-f]{2}|\\.', "x", lit))
            self.assertEqual(n, 58, name)

    @unittest.skipUnless(HAVE_NASM and emulate.available(), "no emulator")
    def test_shift_7_is_slash_and_altgr_q_is_at(self):
        # Shift+7 -> '/', key right of m,< ... 0x35 -> '.', 0x34 -> c-cedilla, AltGr+Q -> '@', ISO key 0x56 -> '<'
        raw = "\x01[42,8,136,170,53,181,52,180,56,16,144,184,86,214]"
        keys = [(300, "klavyetr\n", "can> "), (200, raw, "klavye: Turkce"), (200, "\n", ""), (200, "dur\n", "")]
        r = emulate.boot(build_image(_load_module(KERNEL / "ana.can", BARE), BARE), seconds=60, keys=keys)
        self.assertTrue(r["ended"], r)
        self.assertIn("can> /.\u00e7@<", r["serial"])


    @unittest.skipUnless(HAVE_NASM and emulate.available(), "no emulator")
    def test_turkish_letters_are_utf8_in_the_shell_line(self):
        # g-breve (0x1A), s-cedilla (0x27), c-cedilla (0x34), dotless i (0x17), Shift + i key (0x28) = I-dot, then a typed-and-erased o-umlaut
        raw = "\x01[26,154,39,167,52,180,23,151,42,40,168,170,51,179,14,142]"
        keys = [(300, "klavyetr\n", "can> "), (200, raw, "klavye: Turkce"), (200, "\n", ""), (200, "dur\n", "")]
        r = emulate.boot(build_image(_load_module(KERNEL / "ana.can", BARE), BARE), seconds=60, keys=keys)
        self.assertTrue(r["ended"], r)
        self.assertIn("can> \u011f\u015f\u00e7\u0131\u0130", r["serial"])
        self.assertIn("hata: bilinmeyen komut", r["serial"].split("can> \u011f")[1])


    @unittest.skipUnless(HAVE_NASM and emulate.available(), "no emulator")
    def test_editor_edits_turkish_letters_as_whole_characters(self):
        from tests.test_apps import _boot, _sc, ESC
        left = _sc(0xE0, 0x4B, 0xE0, 0xCB)
        typed = _sc(26, 154, 30, 158, 39, 167)                       # g-breve, a, s-cedilla
        back = _sc(0x0E, 0x8E)
        edit_t = _sc(0x12, 0x92, 0x20, 0xA0, 0x28, 0xA8, 0x14, 0x94, 0x39, 0xB9, 0x14, 0x94, 0x1C, 0x9C)   # "edit t" with i on its Turkish-layout key
        steps = ["klavyetr\n", edit_t, typed, left, back, ESC, "goster t\n", "klavyeus\n"]
        out = _boot(steps)["serial"]
        self.assertIn("\n\u011f\u015f\n", out)                       # a was erased, both Turkish letters survive intact
        steps = ["klavyetr\n", edit_t, _sc(26, 154), back, ESC, "goster t\n", "klavyeus\n"]
        self.assertNotIn("\ufffd", _boot(steps)["serial"])           # erasing a two-byte letter leaves no half character


if __name__ == "__main__":
    unittest.main()
