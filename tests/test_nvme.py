"""NVMe driver (2.9.0, decision 0107): kernel/nvme.can through disk.can, in Unicorn against tests/nvme_fake.py."""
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
class NvmeTests(unittest.TestCase):
    def test_identify_write_read_roundtrip(self):
        from tests.nvme_fake import FakeNvme
        fake = FakeNvme()
        fake.run(build_kernel(_load_module(KERNEL / "ana_nvme_deneme.can", GRANTS), GRANTS))
        text = fake.serial.decode("latin-1")
        self.assertEqual(fake.errors, [])
        self.assertIn("var 1 boyut 4096", text)
        self.assertIn("yaz 0", text)
        self.assertIn("oku 0", text)
        self.assertIn("fark 0", text)
        self.assertIn("oku0 0 78", text)                            # 'N' of the prefilled sector 0
        self.assertIn("bitti", text)
        self.assertEqual(bytes(fake.disk[77 * 512:77 * 512 + 4]), bytes([3, 10, 17, 24]))
        self.assertIn((1, 1, 77), fake.log)                         # I/O write at LBA 77
        self.assertIn((1, 0, 0), fake.log)                          # flush after the write

    def test_no_nvme_falls_back_to_ide(self):
        from tests.nvme_fake import FakeNvme
        fake = FakeNvme()
        fake.pci_cmd = 0
        fake.cf8 = 0
        orig = fake._in
        # hide the controller: PCI reads return 0xFFFFFFFF everywhere
        fake._slot = lambda: False
        fake.run(build_kernel(_load_module(KERNEL / "ana_nvme_deneme.can", GRANTS), GRANTS), count=30000000)
        text = fake.serial.decode("latin-1")
        self.assertIn("var 0", text)                                # no IDE disk behind the fake ports either
        self.assertEqual(fake.log, [])


if __name__ == "__main__":
    unittest.main()
