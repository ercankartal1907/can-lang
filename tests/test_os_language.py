"""Functions, arrays and text values in the in-OS language (0.105.0, decision 0046), in the v86 emulator.

The interpreter in `kernel/yorumlayici.can` is CAN code running on the kernel; these programs are typed into the OS
with `duzenle` and run with `calistir`."""
import json
import unittest

from can.native import emulate
try:
    from test_programs import _run
    from test_x86 import HAVE_NASM
except ImportError:
    from tests.test_programs import _run
    from tests.test_x86 import HAVE_NASM


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class OsLanguageTests(unittest.TestCase):
    def test_functions_recursion_and_globals(self):
        out = _run({"f": ["fn kare(x)", "  return x * x", "end", "fn fib(n)", "  if n < 2", "    return n", "  end",
                          "  return fib(n - 1) + fib(n - 2)", "end", "yaz kare(7), fib(15)",
                          "fn selam(ad)", '  yaz "merhaba " + ad + "!"', "end", 'selam("can")',
                          "g = 5", "fn artir()", "  g = 100", "  return g + 1", "end", "yaz artir(), g",
                          "fn say(n)", "  if n == 0", "    return 0", "  end", "  return say(n - 1) + 1", "end", "yaz say(60)"]},
                   ["f"])
        # inside a function an assignment makes a local; reading falls back to the globals
        self.assertIn("49 610\nmerhaba can!\n101 5\n60\n[bitti]", out)

    def test_arrays(self):
        out = _run({"d": ["a = [3, 1, 2]", "ekle(a, 10)", "a[1] = 7", "yaz a, uzunluk(a), a[3]", "b = dizi(3)", "i = 0",
                          "while i < 3", "b[i] = i * i", "i = i + 1", "end", "yaz b", 'm = [[1, 2], ["x", "y"]]',
                          "m[1][0] = 9", 'm[0][0] = "z"', "yaz m, m[0][1]", "c = a", "c[0] = 0", "yaz a[0]", "e = []", "i = 0",
                          "while i < 100", "ekle(e, i)", "i = i + 1", "end", "yaz uzunluk(e), e[99]"]}, ["d"])
        self.assertIn('[3, 7, 2, 10] 4 10\n[0, 1, 4]\n[["z", 2], [9, "y"]] 2\n0\n100 99\n[bitti]', out)

    def test_text_values_and_logic(self):
        out = _run({"s": ['s = "merhaba"', 'yaz uzunluk(s), s[0], parca(s, 3, 4), s + " dunya", "n=" + 42',
                          'yaz kod("A"), karakter(66), sayi("-12") + 1, metin(5) + metin(6)',
                          'if s == "merhaba" and not (s != "merhaba")', '  yaz "esit"', "end",
                          "i = 5", "if i < 10 or tanimsiz[100] == 1", '  yaz "kisa devre"', "end",
                          'if i > 10 and tanimsiz(1)', '  yaz "olmaz"', "degilse", '  yaz "ve de kisa"', "end",
                          't = ""', "k = 0", "while k < 3", 't = t + "ab"', "k = k + 1", "end", "yaz t, uzunluk(t)"]},
                   ["s"])
        self.assertIn("7 m haba merhaba dunya n=42\n65 B -11 56\nesit\nkisa devre\nve de kisa\nababab 6\n[bitti]", out)

    def test_bubble_sort_function(self):
        out = _run({"srt": ["fn sirala(a)", "  n = uzunluk(a)", "  i = 0", "  while i < n", "    j = 0",
                            "    while j < n - 1 - i", "      if a[j] > a[j + 1]", "        t = a[j]",
                            "        a[j] = a[j + 1]", "        a[j + 1] = t", "      end", "      j = j + 1", "    end",
                            "    i = i + 1", "  end", "  return a", "end", "yaz sirala([5, 2, 9, 1, 7])"]}, ["srt"])
        self.assertIn("[1, 2, 5, 7, 9]\n[bitti]", out)

    def test_errors(self):
        out = _run({"e1": ["fn f(x)", "return f(x + 1)", "end", "yaz f(1)"], "e2": ['yaz "a" * 2'],
                    "e3": ["a = [1]", "yaz a[5]"], "e4": ["yaz nope(1)"], "e5": ["return 1"],
                    "e6": ["fn g(a, b)", "return a", "end", "x = 1", "yaz g(1)"], "e7": ['yaz "acik']},
                   ["e1", "e2", "e3", "e4", "e5", "e6", "e7"])
        for expected in ["hata (satir 2): cok derin cagri", "hata (satir 1): tur uyusmuyor",
                         "hata (satir 2): sira disi", "hata (satir 1): tanimsiz fonksiyon",
                         "hata (satir 1): return yalniz fonksiyon icinde", "hata (satir 5): arguman sayisi",
                         "hata (satir 1): ')' ya da ']' ya da tirnak eksik"]:
            self.assertIn(expected, out)
        self.assertNotIn("PANIK", out)



@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class LoopsAndFilesTests(unittest.TestCase):
    """0.106.0, decision 0047."""
    def test_for_break_continue(self):
        out = _run({"fr": ["t = 0", "for i in 5", "t = t + i", "end", "yaz t", "for x in [3, 4]", "yaz x * 2", "end",
                           'for c in "abc"', "harf kod(c) - 32", "end", "yaz", "for i in aralik(1, 20)", "if i % 2 == 0",
                           "continue", "end", "if i > 9", "break", "end", "yaz i", "end", "n = 0", "while 1", "n = n + 1",
                           "if n == 3", "break", "end", "end", "yaz n", "for i in 0", "yaz 999", "end", "for i in 3",
                           "for j in 2", "yaz i * 10 + j", "end", "end"],
                    "fb": ["fn ilk(a)", "for x in a", "if x > 2", "return x", "end", "end", "return 0 - 1", "end",
                           "yaz ilk([1, 5, 7]), ilk([1])", "break"]}, ["fr", "fb"])
        self.assertIn("10\n6\n8\nABC\n1\n3\n5\n7\n9\n3\n0\n1\n10\n11\n20\n21\n[bitti]", out)
        self.assertIn("5 -1\nhata (satir 10): break / continue yalniz dongu icinde", out)

    def test_files_and_text_helpers(self):
        out = _run({"fl": ['dosya_yaz("not", "bir,iki,uc")', 'dosya_ekle("not", ",dort")', 's = dosya_oku("not")',
                           'yaz s, dosya_var("not"), dosya_var("yok")', 'p = bol(s, ",")',
                           'yaz p, uzunluk(p), bul(s, "iki"), bul(s, "x")', "r = rastgele(10)",
                           "yaz r >= 0 and r < 10", 'yaz dosya_oku("yok")']}, ["fl"])
        self.assertIn('bir,iki,uc,dort 1 0\n["bir", "iki", "uc", "dort"] 4 4 -1\n1\nhata (satir 9): dosya yok', out)



@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class ExampleAppsTests(unittest.TestCase):
    """0.107.0, decision 0048: screen, keys and the example programs written in the in-OS language."""
    def test_examples_and_snake(self):
        try:
            from test_apps import _boot
        except ImportError:
            from tests.test_apps import _boot
        down = "\x01" + json.dumps([0xE0, 0x50, 0xE0, 0xD0])
        r = _boot(["ornekler\n", "calistir ornek/asal\n", "calistir ornek/tahmin\n", "50\n", "\n", "cd ornek\n",
                   "calistir notlar\n", "ilk not\n", "ikinci\n", "\n", "calistir notlar\n", "\n",
                   "calistir yilan\n", down, "q"], until="oyun bitti")
        out, screen = r["serial"], r["screen"].splitlines()
        self.assertIn("[2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97]\n25  asal", out)
        self.assertIn("1 ile 100 arasinda bir sayi tuttum.\ntahmin?\n50\n", out)
        self.assertIn("--- eski notlar ---\n* ilk not\n* ikinci\n", out)
        self.assertIn("oyun bitti, puan: 0", out)
        self.assertEqual(screen[0], "#" * 40)
        self.assertEqual(screen[19], "#" * 40)
        self.assertIn("puan: 0   (q: cik)", screen[20])
        self.assertEqual(sum(row.count("O") for row in screen[1:19]), 3)      # the snake, three cells long
        self.assertEqual(sum(row.count("*") for row in screen[1:19]), 1)      # the food

    def test_sleep_waits(self):
        out = _run({"z": ["bekle(300)", 'yaz "uyandi"', "t = tus()", "yaz t"]}, ["z"])
        self.assertIn("uyandi\n0\n[bitti]", out)



@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class DictTests(unittest.TestCase):
    """0.111.0, decision 0052."""
    def test_dictionaries(self):
        out = _run({"s": ['d = {"ad": "can", "yas": 3}', 'd["dil"] = "turkce"', 'd["yas"] = d["yas"] + 1',
                          'yaz d, uzunluk(d), d["yas"]', "for k in d", 'yaz k + "=" + metin(d[k])', "end",
                          'yaz anahtarlar(d), degerler(d), icerir(d, "ad"), icerir(d, "x")', 'sil(d, "ad")', "yaz d",
                          "e = {}", "e[1] = [1, 2]", "e[1][0] = 9", "yaz e, e[1][1]", "sayac = {}", 'for c in "merhaba"',
                          "if icerir(sayac, c)", "sayac[c] = sayac[c] + 1", "degilse", "sayac[c] = 1", "end", "end",
                          "yaz sayac", 'yaz icerir("merhaba", "hab"), icerir([1, 2, 3], 2), icerir([1], 5)', 'yaz d["yok"]'],
                    "t": ["yaz {1 2}"]}, ["s", "t"])
        self.assertIn('{"ad": "can", "yas": 4, "dil": "turkce"} 3 4\nad=can\nyas=4\ndil=turkce\n'
                      '["ad", "yas", "dil"] ["can", 4, "turkce"] 1 0\n{"yas": 4, "dil": "turkce"}\n{1: [9, 2]} 2\n'
                      '{"m": 1, "e": 1, "r": 1, "h": 1, "a": 2, "b": 1}\n1 1 0\n'
                      "hata (satir 25): sozlukte boyle bir anahtar yok", out)
        self.assertIn("hata (satir 1): ':' beklendi", out)



@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class StdlibTests(unittest.TestCase):
    """0.116.0, decision 0057."""
    def test_standard_library(self):
        out = _run({"s": ['d = [5, 0 - 2, 9, 1, 5]', 'yaz sirala(d), d, ters(d), ters("abc")',
                          'yaz sirala(["elma", "armut", "ayva", "el"])', 'yaz birlestir([1, 2, 3], ", "), birlestir(["a", "b"])',
                          'yaz buyuk("Merhaba 1"), kucuk("CAN Os"), "[" + kirp("  x y \t") + "]"',
                          'yaz baslar("merhaba", "mer"), baslar("me", "mer"), biter("dosya.txt", ".txt"), biter("a", "b")',
                          'yaz degistir("bir iki bir", "bir", "uc"), degistir("aaa", "a", "")',
                          'yaz mutlak(0 - 7), karekok(17), karekok(1000000), us(2, 10), us(3, 0)',
                          'yaz en_kucuk(4, 0 - 1, 8), en_buyuk([3, 9, 2]), en_buyuk("b", "a")',
                          'dosya_yaz("x.txt", "1")', "yaz dosya_listesi()",
                          'yaz dosya_sil("x.txt"), dosya_sil("x.txt"), dosya_listesi()', 'yaz sirala([1, "a"])']}, ["s"])
        self.assertIn('[-2, 1, 5, 5, 9] [5, -2, 9, 1, 5] [5, 1, 9, -2, 5] cba\n["armut", "ayva", "el", "elma"]\n'
                      "1, 2, 3 ab\nMERHABA 1 can os [x y]\n1 0 1 0\nuc iki uc \n7 4 1000 1024 1\n-1 9 b\n"
                      '["s", "x.txt"]\n1 0 ["s"]\nhata (satir 13): arguman sayisi ya da turu yanlis', out)



@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class LibraryTests(unittest.TestCase):
    """0.117.0, decision 0058: `kullan "ad"` loads the functions of another file."""
    def test_libraries(self):
        out = _run({"mat": ["# matematik kitapligi", 'yaz "bu satir calismaz"', "fn kare(x)", "  return x * x", "end",
                            "fn bolum(a, b)", "  return a / b", "end"],
                    "geo": ['kullan "mat"', "fn alan(r)", "  return 3 * kare(r)", "end"],
                    "p": ['kullan "geo"', "kullan = 5", "yaz alan(2), kare(3), kullan", "yaz bolum(1, 0)"],
                    "q": ['kullan "yok"', "yaz 1"]}, ["p", "q"])
        self.assertIn("12 9 5\nhata (mat satir 7): sifira bolme\ncan> calistir q\nhata (satir 1): dosya yok", out)
        self.assertNotIn("bu satir calismaz", out)


if __name__ == "__main__":
    unittest.main()
