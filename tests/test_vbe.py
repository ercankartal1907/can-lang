"""High resolution (1.8.0, decision 0077): grafik(0, genislik, yukseklik) uses Bochs VBE with a linear frame buffer."""
import unittest

from can.native import emulate
from tests.test_apps import HAVE_NASM, _boot


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class VbeTests(unittest.TestCase):
    def _prog(self, text, until):
        # the file is typed with the full-screen editor so newlines are real
        from tests.test_apps import ESC
        return _boot(["edit p\n", text, ESC, "calistir p\n"], until=until)

    def test_800x600_draws_and_reads_back(self):
        r = self._prog("grafik(0, 800, 600)\nkutu(0, 0, 800, 600, 4)\nkutu(700, 500, 100, 100, 2)\n"
                       "yaz genislik() * 1000 + yukseklik()\nyaz nokta_oku(799, 599) * 100 + nokta_oku(10, 10)\ntus_bekle()\n",
                       until="204")
        self.assertIn("800600", r["serial"])
        self.assertIn("204", r["serial"])
        self.assertEqual(r["svga"][:3], [800, 600, 8])

    def test_640x480_with_back_buffer_and_return_to_text(self):
        r = self._prog("grafik(1, 640, 480)\nkutu(5, 5, 50, 50, 9)\ngoster()\nx = nokta_oku(6, 6)\nmetin_modu()\n"
                       "yaz x\nyaz genislik()\n", until="320")
        self.assertIn("\n9\n320", r["serial"])

    def test_bad_size_is_an_error(self):
        r = self._prog("grafik(0, 700, 500)\n", until="cozunurluk")
        self.assertIn("bu cozunurluk yok", r["serial"])


if __name__ == "__main__":
    unittest.main()
