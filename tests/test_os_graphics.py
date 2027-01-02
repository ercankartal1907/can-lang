"""Graphics from programs inside the OS (0.112.0, decision 0053), in the v86 emulator.

`grafik()` switches the VGA card from 80x25 text to 320x200 with 256 colours by writing its registers directly (the
kernel runs in protected mode, without the BIOS); the frame is read back from the emulator's video memory."""
import json
import unittest

from can.native import emulate
try:
    from test_programs import _run, _IMAGE, KERNEL, GRANTS
    from test_x86 import HAVE_NASM
except ImportError:
    from tests.test_programs import _run, _IMAGE, KERNEL, GRANTS
    from tests.test_x86 import HAVE_NASM
from can.cli import _load_module
from can.native.bare import build_image


def _image():
    if not _IMAGE:
        _IMAGE.append(build_image(_load_module(KERNEL / "ana.can", GRANTS), GRANTS))
    return _IMAGE[0]


def _program(lines, extra=(), until="", seconds=60):
    keys = [(300, "duzenle g\n", "can>")] + [(150, line + "\n", "") for line in lines] + [(150, ".\n", ""),
                                                                                          (300, "calistir g\n", "")]
    return emulate.boot(_image(), seconds=seconds, keys=keys + list(extra), until=until)


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class OsGraphicsTests(unittest.TestCase):
    def test_drawing_in_320x200(self):
        r = _program(["grafik()", "kutu(10, 10, 50, 30, 4)", "cerceve(100, 10, 50, 30, 14)", "cizgi(0, 199, 319, 0, 15)",
                      "dolu_daire(200, 100, 20, 2)", "daire(260, 100, 20, rgb(255, 255, 0))", 'yazi(10, 150, "CAN OS", 15)',
                      "nokta(5, 5, 9)", "yaz nokta_oku(5, 5), nokta_oku(10, 10), nokta_oku(0, 0), rgb(255, 0, 0)",
                      'yaz "hazir"'], until="hazir")
        self.assertIn("9 4 0 196\nhazir", r["serial"])
        size = emulate.frame_pixels(r)
        self.assertIsNotNone(size, "the card did not switch to 320x200")
        w, h, rows = size
        self.assertEqual((w, h), (320, 200))
        self.assertEqual(rows[20][30], (168, 0, 0))            # filled box, colour 4
        self.assertEqual(rows[10][120], (255, 255, 87))       # top edge of the outline, colour 14
        self.assertEqual(rows[20][120], (0, 0, 0))            # inside the outline
        self.assertEqual(rows[100][200], (0, 168, 0))         # filled circle, colour 2
        self.assertEqual(rows[100][280], (255, 255, 0))       # circle outline, rgb(255, 255, 0)
        self.assertEqual(rows[100][260], (0, 0, 0))           # inside the outline circle
        self.assertEqual(rows[199][0], (255, 255, 255))       # both ends of the line
        self.assertEqual(rows[0][319], (255, 255, 255))
        text = sum(1 for y in range(150, 166) for x in range(10, 58) if rows[y][x] == (255, 255, 255))
        self.assertGreater(text, 40)                          # "CAN OS" drawn with the saved 8x16 font

    def test_back_to_text_mode(self):
        r = _program(["grafik()", "kutu(0, 0, 10, 10, 4)", 'yaz "hazir"'],
                     [(500, "x", "hazir"), (500, "yanki bitis\n", "[bitti]")], until="\nbitis\n")
        self.assertIsNone(r["frame"])
        self.assertIn("hazir\n[bitti]\ncan> yanki bitis", r["serial"])
        self.assertIn("[bitti]", r["screen"])                 # the text screen works again
        r = _program(["nokta(1, 1, 1)", "grafik()", "metin_modu()", 'yaz "geri"'],
                     [(500, "yanki bitis\n", "")], until="\nbitis\n")
        self.assertIn("hata (satir 1): once grafik() cagrilmali", r["serial"])
        r = _program(["grafik()", "metin_modu()", 'yaz "geri"', "nokta(1, 1, 1)"], [(500, "yanki bitis\n", "")],
                     until="\nbitis\n")
        self.assertIn("geri\nhata (satir 4): once grafik() cagrilmali", r["serial"])
        self.assertIn("geri", r["screen"])

    def test_example_picture_and_ball(self):
        r = emulate.boot(_image(), seconds=25, keys=[(300, "ornekler\n", "can>"), (300, "calistir ornek/resim\n", "yazildi")])
        w, h, rows = emulate.frame_pixels(r)
        self.assertEqual(rows[40][260], (255, 255, 87))       # the sun
        self.assertEqual(rows[180][10], (0, 152, 0))          # grass
        r = emulate.boot(_image(), seconds=60, keys=[(300, "ornekler\n", "can>"), (300, "calistir ornek/top\n", "yazildi"),
                                                     (3000, "x", ""), (500, "yanki bitis\n", "top durdu")],
                         until="\nbitis\n")
        self.assertIn("calistir ornek/top\ntop durdu\n[bitti]", r["serial"])


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class BrickGameTests(unittest.TestCase):
    """0.118.0, decision 0059: the brick-breaking example `ornek/tugla`."""
    RIGHT = "\x01" + json.dumps([0xE0, 0x4D, 0xE0, 0xCD])

    def test_start_screen_has_forty_bricks_and_a_paddle(self):
        keys = [(300, "ornekler\n", "can>"), (300, "calistir ornek/tugla\n", "yazildi")]
        r = emulate.boot(_image(), seconds=30, keys=keys)
        w, h, rows = emulate.frame_pixels(r)
        for row, colour in enumerate([(168, 0, 0), (168, 87, 0), (255, 255, 87), (0, 168, 0), (0, 0, 168)]):
            for col in range(8):
                self.assertEqual(rows[28 + row * 12][12 + col * 38], colour, (row, col))
        self.assertEqual(rows[190][150], (255, 255, 255))     # paddle
        self.assertEqual(rows[190][20], (0, 0, 0))
        self.assertEqual(rows[184][160], (255, 255, 255))     # ball sits on the paddle until a key is pressed
        self.assertGreater(sum(1 for y in range(0, 20) for x in range(0, 200) if rows[y][x] == (255, 255, 255)), 40)

    def test_arrow_keys_move_the_paddle_and_q_quits(self):
        keys = [(300, "ornekler\n", "can>"), (300, "calistir ornek/tugla\n", "yazildi"),
                (800, self.RIGHT, ""), (400, self.RIGHT, ""), (400, self.RIGHT, "")]
        r = emulate.boot(_image(), seconds=30, keys=keys)
        w, h, rows = emulate.frame_pixels(r)
        self.assertEqual(rows[193][200], (255, 255, 255))     # the paddle moved 48 pixels to the right
        self.assertEqual(rows[193][140], (0, 0, 0))
        self.assertEqual(rows[184][208], (255, 255, 255))     # the ball moves with the paddle while waiting
        keys = keys[:3] + [(400, "x", ""), (500, "q", ""), (500, "yanki bitis\n", "tugla bitti")]
        r = emulate.boot(_image(), seconds=60, keys=keys, until="\nbitis\n")
        self.assertIn("calistir ornek/tugla\ntugla bitti, puan: ", r["serial"])
        self.assertIn("[bitti]", r["serial"])



def _mouse(d, b=(0, 0, 0)):
    return "\x02" + json.dumps({"d": list(d), "b": list(b)})


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class OsMouseAndBufferTests(unittest.TestCase):
    """0.113.0, decision 0054: back buffer (`grafik(1)`, `goster()`) and the mouse for programs."""
    def test_mouse_and_back_buffer(self):
        r = _program(["grafik(1)", "while fare_tus() == 0", "  kutu(0, 0, 320, 200, 1)",
                      "  dolu_daire(fare_x(), fare_y(), 5, 14)", "  goster()", "end", "yaz fare_x(), fare_y()", 'yaz "hazir"'],
                     [(2000, _mouse((50, 30)), ""), (1000, _mouse((0, 0), (1, 0, 0)), ""), (500, _mouse((0, 0)), "")],
                     until="hazir")
        self.assertIn("calistir g\n210 130\nhazir", r["serial"])   # starts at (160, 100); dy > 0 is down
        w, h, rows = emulate.frame_pixels(r)
        self.assertEqual(rows[130][210], (255, 255, 87))
        self.assertEqual(rows[10][10], (0, 0, 168))

    def test_mouse_bytes_do_not_become_keys(self):
        r = _program(["x = fare_x()", "t = 0", "i = 0", "while i < 20000", "  t = t + tus()", "  i = i + 1", "end",
                      "yaz t, fare_x() - x"], [(100, _mouse((3, 0)), "") for _ in range(20)] +
                     [(500, "yanki bitis\n", "[bitti]")], until="\nbitis\n", seconds=90)
        self.assertIn("calistir g\n0 60\n[bitti]", r["serial"])

    def test_drawing_before_goster_is_not_shown(self):
        r = _program(["grafik(1)", "kutu(0, 0, 20, 20, 4)", "yaz nokta_oku(5, 5)", 'yaz "hazir"'], until="hazir")
        self.assertIn("calistir g\n4\nhazir", r["serial"])
        w, h, rows = emulate.frame_pixels(r)
        self.assertEqual(rows[5][5], (0, 0, 0))

    def test_paint_example_and_keys_still_work(self):
        keys = [(300, "ornekler\n", "can>"), (300, "calistir ornek/boya\n", "yazildi"), (2000, _mouse((-60, 0)), ""),
                (300, "4", ""), (300, _mouse((0, 0), (1, 0, 0)), "")]
        keys += [(150, _mouse((5, 3), (1, 0, 0)), "") for _ in range(12)] + [(300, _mouse((0, 0)), ""), (500, "q", ""),
                                                                              (500, "yanki bitis\n", "boya kapandi")]
        r = emulate.boot(_image(), seconds=60, keys=keys, until="\nbitis\n")
        self.assertIn("calistir ornek/boya\nboya kapandi\n[bitti]\ncan> yanki bitis", r["serial"])



@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class OsSoundTests(unittest.TestCase):
    """0.114.0, decision 0055: the PC speaker (`ses`, `sessiz`) and the piano example."""
    def test_speaker_and_piano(self):
        probe = ("ms: Date.now() - started, frame, pit: (() => { try { return emu.v86.cpu.devices.pit.counter_reload[2]; }"
                 " catch (e) { return null; } })()}")
        old = emulate.RUNNER
        emulate.RUNNER = old.replace("ms: Date.now() - started, frame}", probe)
        try:
            keys = [(300, "duzenle g\n", "can>"), (150, "ses(440, 100)\n", ""), (150, "yaz 1\n", ""), (150, "ses(5, 10)\n", ""),
                    (150, ".\n", ""), (300, "calistir g\n", ""), (300, "ornekler\n", "calistir g"),
                    (300, "calistir ornek/piyano\n", "yazildi"), (800, "a", ""), (500, "k", ""), (500, "q", ""),
                    (500, "yanki bitis\n", "piyano kapandi")]
            r = emulate.boot(_image(), seconds=60, keys=keys, until="\nbitis\n")
        finally:
            emulate.RUNNER = old
        self.assertIn("calistir g\n1\nhata (satir 3)", r["serial"])
        self.assertIn("calistir ornek/piyano\npiyano kapandi\n[bitti]", r["serial"])
        self.assertIn("do    re    mi    fa    sol   la    si    do", r["screen"])
        if r.get("pit") is not None:
            self.assertEqual(r["pit"], 1193182 // 523)       # the last note played was "k", 523 Hz


if __name__ == "__main__":
    unittest.main()
