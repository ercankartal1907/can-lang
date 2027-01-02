"""Directories (0.103.0, decision 0044) in the v86 emulator, including a reboot from the saved disk."""
import unittest
from pathlib import Path

from can.cli import _load_module
from can.native import emulate
from can.native.bare import build_image
try:
    from test_x86 import HAVE_NASM
except ImportError:
    from tests.test_x86 import HAVE_NASM

KERNEL = Path(__file__).resolve().parent.parent / "kernel"
GRANTS = frozenset({"console.write", "hardware.memory", "hardware.port", "hardware.cpu"})


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class DirectoryTests(unittest.TestCase):
    def boot(self, cmds, disk=None):
        keys = [(300 if i == 0 else 120, c + "\n", "can> ") for i, c in enumerate(cmds)]
        image = build_image(_load_module(KERNEL / "ana.can", GRANTS), GRANTS)
        return emulate.boot(image, seconds=50, keys=keys, disk=disk)

    def test_nested_directories_relative_and_absolute_paths(self):
        out = self.boot(["mkdir a", "cd a", "pwd", "ekle x merhaba", "mkdir b", "dizin", "cd b", "ekle y 1", "pwd",
                         "cd ..", "goster x", "sil b", "cd /", "dizin", "goster a/x", "goster a/b/y", "mkdir q/z",
                         "cd yok", "mkdir a", "pwd"])["serial"]
        for expected in ("/a\n", "x  7 bayt\nb/  dizin\n2 dosya\n", "/a/b\n", "merhaba\n", "hata: dizin bos degil\n",
                         "a/  dizin\n1 dosya\n", "hata: ust dizin yok\n", "hata: dizin yok\n", "hata: zaten var\n"):
            self.assertIn(expected, out)
        self.assertEqual(out.count("merhaba\n"), 3)
        self.assertIn("can> goster a/b/y\n1\n", out)
        self.assertTrue(out.rstrip().endswith("/\ncan>"), out[-40:])

    def test_programs_run_from_a_directory_and_directories_survive_a_reboot(self):
        first = self.boot(["mkdir app", "cd app", "duzenle p", "yaz 6 * 7", ".", "kaydet", "dur"], bytes(2048 * 512))
        self.assertTrue(first["ended"], first)
        second = self.boot(["yukle", "cd app", "pwd", "dizin", "calistir p", "cd /", "calistir app/p", "dur"], first["disk"])
        out = second["serial"]
        self.assertIn("/app\n", out)
        self.assertIn("p  ", out)
        self.assertEqual(out.count("42\n[bitti]\n"), 2)


if __name__ == "__main__":
    unittest.main()
