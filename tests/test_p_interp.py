"""Native file builtins (fork C): dosya_satirlar, dosya_satir, dosya_sozler, dosya_ara and the faster lib/buyuk."""
import unittest

try:
    from test_apps import _boot, ESC, F5, HAVE_NASM, emulate
except ImportError:
    from tests.test_apps import _boot, ESC, F5, HAVE_NASM, emulate


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class NativeFileBuiltinTests(unittest.TestCase):
    def test_builtins_on_a_small_file(self):
        prog = ('yaz dosya_satirlar("m"), dosya_sozler("m"), dosya_satir("m", 0), dosya_satir("m", 2), "[" + dosya_satir("m", 9) + "]"\n'
                'yaz dosya_ara("m", "elma"), uzunluk(dosya_ara("m", "yok")), dosya_satirlar("yokyok")\n')
        out = _boot(["edit m\n", "elma armut\nkiraz\nbir elma daha\n", ESC, "edit t\n", prog, F5])["serial"]
        self.assertIn("3 6 elma armut bir elma daha []\n", out)
        self.assertIn("[1, 3] 0", out)

    def test_big_file_example_is_fast_and_unchanged(self):
        lines = [f"satir {i}: hizli kahverengi tilki tembel kopegin ustunden atladi\n" for i in range(60)]
        total = sum(len(l) for l in lines) * 15
        words = sum(len(l.split()) for l in lines) * 15
        out = _boot(["ornekler\n", "calistir ornek/buyuk\n", "calistir ornek/buyuk\n"])["serial"]
        self.assertIn(f"boyut: {total} bayt\nsatir: 900\nsozcuk: {words}\n500. satir: satir 19: hizli", out)
        self.assertIn(f"kopya: {total} bayt", out)


if __name__ == "__main__":
    unittest.main()
