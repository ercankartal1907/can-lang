"""USB host driver (2.6.0, decision 0085): kernel/usb.can (xHCI, HID boot keyboard and mouse) runs inside the Unicorn
x86 emulator against a fake xHCI controller written from the specification (tests/xhci_fake.py). It checks the whole
path: PCI discovery, BIOS handoff, reset, rings, slot/address/configure commands, descriptors, reports -> scancodes and
PS/2 mouse packets. Not a test of real hardware."""
import unittest
from pathlib import Path

try:
    import unicorn  # noqa: F401
    HAVE_UNICORN = True
except ImportError:
    HAVE_UNICORN = False

from can.cli import _load_module
from can.native.bare import build_kernel
from tests.test_apps import HAVE_NASM

KERNEL = Path(__file__).resolve().parent.parent / "kernel"
GRANTS = frozenset({"console.write", "hardware.memory", "hardware.port", "hardware.cpu"})
_KERNEL = []


def _build():
    if not _KERNEL:
        _KERNEL.append(build_kernel(_load_module(KERNEL / "ana_usb_deneme.can", GRANTS), GRANTS))
    return _KERNEL[0]


def run(reports, slices=80, slice_size=40000):
    from tests.xhci_fake import FakeXhci, FakeDevice, kbd_config, mouse_config
    kbd = FakeDevice("kbd", 2, 8, kbd_config())                      # low speed, EP0 max packet 8 (forces Evaluate Context)
    mouse = FakeDevice("mouse", 1, 64, mouse_config())
    fake = FakeXhci([kbd, mouse])
    fake.uc.mem_write(0x100000, _build())
    pc = 0x100000
    pending = list(reports)
    for n in range(slices):
        pc = fake.run(pc, slice_size)
        if b"bitti" in fake.serial: break
        if pending and b"usb 0" in fake.serial:                                    # after initialisation: feed one report per slice
            dev, rep = pending.pop(0)
            (kbd if dev == "kbd" else mouse).queue.append(bytes(rep))
            fake.deliver(kbd if dev == "kbd" else mouse)
    return fake, kbd, mouse


@unittest.skipUnless(HAVE_UNICORN and HAVE_NASM, "unicorn or nasm is not available")
class UsbHostTests(unittest.TestCase):
    def test_enumeration_finds_the_keyboard_and_the_mouse(self):
        fake, kbd, mouse = run([], slices=300)
        text = fake.serial.decode("latin-1")
        self.assertEqual(fake.errors, [])
        self.assertIn("usb 0 xHCI var: 4 port, klavye 1, fare 1", text)
        for dev in (kbd, mouse):
            self.assertTrue(dev.addressed and dev.configured, dev.name)
            self.assertIn((0x00, 9, 1, 0, 0), dev.setups)               # SET_CONFIGURATION 1
            self.assertIn((0x21, 0x0B, 0, 0, 0), dev.setups)            # SET_PROTOCOL (boot)
        self.assertEqual(kbd.mps_in_ctx, 8)                            # Evaluate Context fixed the 64-byte guess
        self.assertEqual(mouse.mps_in_ctx, 64)
        self.assertEqual(fake.os_owned, 1)                             # BIOS handoff
        self.assertEqual(fake.bios_owned, 0)

    def test_keyboard_reports_become_scancodes(self):
        reports = [("kbd", [0, 0, 4, 0, 0, 0, 0, 0]),                 # 'a' down
                   ("kbd", [0, 0, 0, 0, 0, 0, 0, 0]),                 # up
                   ("kbd", [2, 0, 5, 0, 0, 0, 0, 0]),                 # shift + 'b'
                   ("kbd", [2, 0, 0, 0, 0, 0, 0, 0]),
                   ("kbd", [0, 0, 40, 0, 0, 0, 0, 0]),                # Enter
                   ("kbd", [0, 0, 0, 0, 0, 0, 0, 0]),
                   ("kbd", [0, 0, 79, 0, 0, 0, 0, 0]),                # right arrow
                   ("kbd", [0, 0, 0, 0, 0, 0, 0, 0])]
        fake, kbd, mouse = run(reports, slices=500)
        text = fake.serial.decode("latin-1")
        self.assertEqual(fake.errors, [])
        keys = [int(line[1:]) for line in text.splitlines() if line.startswith("k")]
        self.assertEqual(keys, [0x1E, 0x9E, 0x2A, 0x30, 0xB0, 0xAA, 0x1C, 0x9C, 0x4D, 0xCD])

    def test_mouse_reports_become_ps2_packets(self):
        reports = [("mouse", [1, 5, 0xFE]), ("mouse", [0, 0xFB, 3])]
        fake, kbd, mouse = run(reports, slices=500)
        text = fake.serial.decode("latin-1")
        self.assertEqual(fake.errors, [])
        got = [int(line[1:]) for line in text.splitlines() if line.startswith("m")]
        self.assertEqual(got, [9, 5, 2, 24 + 32, 251, 253])

    def test_many_reports_wrap_the_ring(self):
        reports = [("kbd", [0, 0, 4 + (i % 20), 0, 0, 0, 0, 0]) if i % 2 == 0 else ("kbd", [0] * 8) for i in range(60)]
        fake, kbd, mouse = run(reports, slices=900)
        text = fake.serial.decode("latin-1")
        self.assertEqual(fake.errors, [])
        keys = [int(line[1:]) for line in text.splitlines() if line.startswith("k")]
        self.assertEqual(len(keys), 60)


if __name__ == "__main__":
    unittest.main()
