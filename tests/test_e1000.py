"""Intel e1000 network card (2.10.0, decision 0110): kernel/e1000.can through ag.can in Unicorn against tests/e1000_fake.py."""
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


@unittest.skipUnless(HAVE_UNICORN and HAVE_NASM, "unicorn or nasm is not available")
class E1000Tests(unittest.TestCase):
    def test_init_send_and_receive(self):
        from tests.e1000_fake import FakeE1000, MAC
        fake = FakeE1000()
        frame = bytes(range(100, 160))
        fake.inject(frame)                                             # waits until the driver has set up the ring
        fake.rx_queue.clear()
        fake.uc.mem_write(0x100000, build_kernel(_load_module(KERNEL / "ana_e1000_deneme.can", GRANTS), GRANTS))
        # run in slices; deliver one frame as soon as the driver has enabled reception
        pc, injected = 0x100000, False
        for _ in range(400):
            fake.uc.emu_start(pc, 0xFFFFFFFF, count=200000)
            pc = fake.uc.reg_read(__import__("unicorn.x86_const", fromlist=["UC_X86_REG_EIP"]).UC_X86_REG_EIP)
            if not injected and fake.regs.get(0x100, 0) & 2:
                fake.inject(frame)
                injected = True
            if b"bitti" in fake.serial: break
        text = fake.serial.decode("latin-1")
        self.assertEqual(fake.errors, [])
        self.assertIn(f"ag 0 mac {MAC[0]}:{MAC[5]}", text)
        self.assertEqual(fake.sent[0][:70], bytes(range(1, 71)))
        self.assertEqual(len(fake.sent[0]), 70)
        self.assertEqual(len(fake.sent[1]), 60)                       # short frames are padded
        self.assertIn("al 60 100 159", text)
        self.assertTrue(fake.reset_done)


if __name__ == "__main__":
    unittest.main()
