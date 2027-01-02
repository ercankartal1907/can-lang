"""Graphics mode, mouse and the desktop (0.100.0, decision 0041).

The drawing and mouse code is checked on the VM against the simulated machine's RAM; the whole desktop runs in the
v86 emulator in VGA mode 13h, driven by emulated mouse and keyboard, and the frame it shows is read back."""
import json
import unittest
from pathlib import Path

from can.engine import run_program
from can.ir.machine import Machine
from can.native import emulate
try:
    from test_x86 import HAVE_NASM
except ImportError:
    from tests.test_x86 import HAVE_NASM

ROOT = Path(__file__).resolve().parent.parent
KERNEL = ROOT / "kernel"
GRANTS = frozenset({"console.write", "hardware.memory", "hardware.port"})
BUFFER = 0x300000


def run_vm(body, machine=None):
    machine = machine or Machine()
    out = []
    run_program('içe_aktar "masaustu.can"\n' + body, grants=GRANTS, output=out.append, engine="vm", machine=machine,
                root=KERNEL, max_steps=20_000_000)
    return out, machine


def pixel(machine, x, y):
    return machine.ram[BUFFER + y * 320 + x]


class Drawing(unittest.TestCase):
    def test_rectangle_is_clipped_to_the_screen(self):
        _, m = run_vm("dikdortgen(0 - 3, 198, 10, 5, 4)\ndikdortgen(318, 0 - 2, 9, 4, 9)\n")
        self.assertEqual([pixel(m, 0, 198), pixel(m, 6, 198), pixel(m, 7, 198), pixel(m, 0, 199)], [4, 4, 0, 4])
        self.assertEqual([pixel(m, 318, 0), pixel(m, 319, 1), pixel(m, 319, 2)], [9, 9, 0])
        self.assertEqual(sum(1 for i in range(64000) if m.ram[BUFFER + i]), 7 * 2 + 2 * 2)   # nothing leaked outside

    def test_frame_and_pixel_bounds(self):
        _, m = run_vm("nokta(0 - 1, 5, 7)\nnokta(320, 5, 7)\nnokta(5, 200, 7)\nnokta(319, 199, 7)\ncerceve(10, 10, 4, 3, 2)\n")
        self.assertEqual(pixel(m, 319, 199), 7)
        self.assertEqual(sum(1 for i in range(64000) if m.ram[BUFFER + i]), 1 + 10)       # the frame of a 4x3 box has 10 cells
        self.assertEqual([pixel(m, 11, 11), pixel(m, 12, 11), pixel(m, 13, 12)], [0, 0, 2])
        self.assertEqual(sum(m.ram[BUFFER + 64000:BUFFER + 64400]), 0)                       # nothing written behind the frame buffer
        self.assertEqual(sum(m.ram[BUFFER - 400:BUFFER]), 0)

    def test_screen_copy_and_palette(self):
        _, m = run_vm("nokta(3, 2, 15)\nekrana_kopyala()\npalet_hazirla()\n")
        self.assertEqual(m.ram[0xA0000 + 2 * 320 + 3], 15)
        # 19 colours of three bytes written to the DAC data port after selecting index 0
        writes = [v for p, w, v in m.port_log if p == 0x3C9]
        self.assertEqual(len(writes), 19 * 3)
        self.assertEqual(writes[45:48], [63, 63, 63])                                         # colour 15 is white


class MouseDecoding(unittest.TestCase):
    def packets(self, *packets, start=(160, 100)):
        body = f"fare_hazirla()\nbellek_yaz32(FARE_X, {start[0]})\nbellek_yaz32(FARE_Y, {start[1]})\n"
        for p in packets:
            body += "".join(f"fare_bayti({b})\n" for b in p)
        body += "yazdır(bellek_oku32(FARE_X))\nyazdır(bellek_oku32(FARE_Y))\nyazdır(bellek_oku32(FARE_DUGME))\n"
        return run_vm(body)[0]

    def test_moves_buttons_and_negative_deltas(self):
        self.assertEqual(self.packets([0x09, 10, 5]), ["170", "95", "1"])            # right 10, up 5 (y grows downwards), left button
        self.assertEqual(self.packets([0x38, 246, 251]), ["150", "105", "0"])         # sign bits set: dx = -10, dy = -5
        self.assertEqual(self.packets([0x08, 0, 0], [0x09, 3, 0], [0x08, 0, 0]), ["163", "100", "0"])

    def test_position_is_clamped(self):
        self.assertEqual(self.packets([0x08, 127, 127], [0x08, 127, 127], start=(310, 5)), ["319", "0", "0"])
        self.assertEqual(self.packets([0x38, 128, 128], [0x38, 128, 128], start=(5, 195)), ["0", "199", "0"])

    def test_a_byte_without_the_sync_bit_is_dropped(self):
        self.assertEqual(self.packets([0x00], [0x08, 1, 1]), ["161", "99", "0"])

    def test_input_poll_tells_mouse_from_keyboard(self):
        machine = Machine()
        machine.mouse = [0x09, 1, 1]
        machine.keys = [0x23, 0xA3, 1]
        out, _ = run_vm("yazdır(girdi_yokla())\nyazdır(girdi_yokla())\nyazdır(girdi_yokla())\nyazdır(girdi_yokla())\n"
                        "yazdır(girdi_yokla())\nyazdır(girdi_yokla())\n", machine)
        # three mouse bytes (the packet ends on the third: 1), the key h (2 + 104), its release (1000), escape (1001), nothing (0)
        self.assertEqual(out, ["0", "0", "1", str(2 + 104), "1000", "1001"])


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class Desktop(unittest.TestCase):
    BLUE, TEAL = (40, 80, 184), (0, 112, 168)

    @staticmethod
    def mouse(d=None, b=None):
        return "\x02" + json.dumps({k: v for k, v in (("d", d), ("b", b)) if v})

    def test_a_window_can_be_dragged_and_typed_into(self):
        from can.cli import _load_module
        from can.native.bare import build_image
        image = build_image(_load_module(KERNEL / "masaustu_ana.can", GRANTS), GRANTS, graphics=True)
        m = self.mouse
        keys = [(1500, m(d=[-100, -60]), ""), (250, m(d=[-40, -23]), ""), (250, m(b=[1, 0, 0]), ""),
                (200, m(d=[60, 30]), ""), (250, m(d=[40, 20]), ""), (250, m(b=[0, 0, 0]), ""), (250, "hi", "")]
        r = emulate.boot(image, 15, keys=keys)
        w, h, rows = emulate.frame_pixels(r)
        self.assertEqual((w, h), (320, 200))
        self.assertEqual(rows[17][20], self.TEAL)             # the Notlar title bar was here (window at 10,14), now bare desktop
        self.assertEqual(rows[68][200], self.BLUE)            # ... the window is 100 right and 50 down now; blue means it has focus
        self.assertEqual(rows[199][2], (168, 168, 168))       # the task bar
        # the typed letters are black pixels inside the moved window's white area
        black = sum(1 for y in range(78, 90) for x in range(114, 140) if rows[y][x] == (0, 0, 0))
        self.assertGreater(black, 15)
        emulate.save_png(r, "/tmp/can_desktop_test.png")


if __name__ == "__main__":
    unittest.main()
