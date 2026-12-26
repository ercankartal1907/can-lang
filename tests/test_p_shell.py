"""Fork B: `agac` and `bul` shell commands."""
import unittest

try:
    from tests.test_apps import _boot, HAVE_NASM, emulate
except ImportError:
    from test_apps import _boot, HAVE_NASM, emulate


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class TreeAndFindTests(unittest.TestCase):
    def test_tree_and_find(self):
        out = _boot(["mkdir a\n", "mkdir a/b\n", "dosya a/x.txt 1\n", "dosya a/b/xyz 2\n", "dosya k 3\n",
                     "agac\n", "agac a\n", "bul x\n", "bul yok\n", "agac a/x.txt\n", "cd a\n", "agac\n", "bul\n"])["serial"]
        self.assertIn("can> agac\na/\n  b/\n    xyz\n  x.txt\nk\n", out)
        self.assertIn("can> agac a\nb/\n  xyz\nx.txt\n", out)
        self.assertIn("can> bul x\na/x.txt\na/b/xyz\n2 sonuc\n", out)
        self.assertIn("can> bul yok\n0 sonuc\n", out)
        self.assertIn("hata: dizin yok\n", out)
        self.assertIn("can> agac\nb/\n  xyz\nx.txt\n", out.split("can> cd a")[1])
        self.assertIn("hata: kullanim: bul AD\n", out)


if __name__ == "__main__":
    unittest.main()
