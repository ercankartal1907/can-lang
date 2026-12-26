"""USB stick / hard disk boot (2.4.0, decision 0083): MBR + second stage + the kernel from LBA 64, a real VBE
framebuffer handed over at 0x500 (8 or 32 bits per pixel, pitch, centring), ROM font. v86 boots it as a hard disk."""
import unittest
from pathlib import Path

from can.cli import _load_module
from can.native import emulate
from can.native.bare import build_hdd_image
from tests.test_apps import HAVE_NASM

KERNEL = Path(__file__).resolve().parent.parent / "kernel"
GRANTS = frozenset({"console.write", "hardware.memory", "hardware.port", "hardware.cpu"})
CACHE = {}


def _image(**kw):
    key = tuple(sorted(kw.items()))
    if key not in CACHE:
        CACHE[key] = build_hdd_image(_load_module(KERNEL / "ana_gui.can", GRANTS), GRANTS, **kw)
    return CACHE[key]


def _info(r):
    d = emulate.read_mem(r, 0x500)
    return [int.from_bytes(d[i:i + 4], "little") for i in range(0, 28, 4)]


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class UsbBootTests(unittest.TestCase):
    def test_layout(self):
        img = _image()
        self.assertEqual(img[510:512], b"\x55\xaa")
        self.assertEqual(img[446], 0x80)                       # an active partition entry
        self.assertEqual(len(img) % 512, 0)

    def test_boots_from_a_hard_disk_into_the_8bit_desktop(self):
        r = emulate.boot(_image(), seconds=40, hd=True, mem=[(0x500, 32)])
        self.assertEqual(r["svga"], [800, 600, 8, True])
        self.assertIn("masaustu acik", r["serial"])
        magic, lfb, pitch, w, h, bpp, flags = _info(r)
        self.assertEqual((magic, w, h, bpp, pitch, flags), (0x464E4143, 800, 600, 8, 800, 1))

    def test_32_bit_framebuffer_with_a_pitch(self):
        r = emulate.boot(_image(prefer32=True), seconds=60, hd=True, mem=[(0x500, 32)], keys=[(3000, "", ""), (250, "yanki dort\n", ""), (800, "", "")])
        self.assertEqual(r["svga"], [800, 600, 32, True])
        self.assertIn("dort\n", r["serial"])
        self.assertEqual(_info(r)[5], 32)

    def test_bigger_mode_centres_the_desktop(self):
        r = emulate.boot(_image(min_size=(1024, 768)), seconds=60, hd=True, mem=[(0x500, 32)])
        self.assertEqual(r["svga"], [1024, 768, 8, True])
        self.assertIn("masaustu acik", r["serial"])

    def test_floppy_boot_still_ignores_the_framebuffer_block(self):
        # the floppy image (QEMU -fda) has no loader: 0x500 holds no 'CANF' and the Bochs VBE path is used
        from can.native.bare import build_image
        img = build_image(_load_module(KERNEL / "ana_gui.can", GRANTS), GRANTS)
        r = emulate.boot(img, seconds=40, mem=[(0x500, 32)])
        self.assertEqual(r["svga"], [800, 600, 8, True])
        self.assertNotEqual(_info(r)[0], 0x464E4143)


if __name__ == "__main__":
    unittest.main()
