"""WASM text functions (0.89.0, decision 0031).

Every program runs on the VM and on WASM with the same output (or the same error text), and after a normal
end the WASM heap must hold no blocks (`live == 0`). The big sweeps compare with Python's own functions."""
import os
import random
import struct
import unittest

from can.engine import load_program, lower_statements, run_program
from can.errors import CANError
from can.ir.eval import turkish_lower, turkish_upper
from can.native.wasm import NativeError, run_wasm

FACTOR = int(os.environ.get("CAN_FUZZ_FACTOR", "1"))
GRANT = frozenset({"console.write"})


def lit(text):
    """A CAN text literal for any text (CAN literals use Python's escapes)."""
    return '"' + "".join(c if (c.isascii() and c.isprintable() and c not in '"\\') else f"\\U{ord(c):08x}" for c in text) + '"'


def wasm_run(src):
    out, stats = [], {}
    try:
        run_wasm(lower_statements(load_program(src)), GRANT, out.append, stats=stats)
        return out, None, stats
    except CANError as exc:
        return out, str(exc), stats


def vm_run(src):
    out = []
    try:
        run_program(src, grants=GRANT, output=out.append, engine="vm")
        return out, None
    except CANError as exc:
        return out, str(exc)


def same(test, src):
    out, err, stats = wasm_run(src)
    test.assertEqual(vm_run(src), (out, err), src[:300])
    return out, err, stats


def no_leak(test, src):
    out, err, stats = same(test, src)
    test.assertIsNone(err, src[:300])
    test.assertEqual(stats.get("live"), 0, src[:300])
    return out, stats


def str_list(name, items):
    return f"değişken {name}: liste[metin] = [" + ", ".join(lit(x) for x in items) + "]\n"


ALPHABET = ["a", "b", "ç", "İ", "ı", "i", "I", "ß", "😀", " ", "ş", "Σ", "ǅ", "\u00a0", "\n"]


class Search(unittest.TestCase):
    def test_the_three_functions(self):
        out, _ = no_leak(self, 'yazdır(içerir("kalem", "ale"))\nyazdır(içerir("Kalem", "Ale"))\nyazdır(içerir("kalem", ""))\n'
                               'yazdır(içerir("", ""))\nyazdır(içerir("", "a"))\nyazdır(içerir("ka", "kalem"))\n'
                               'yazdır(başlar("kalem", "ka"))\nyazdır(başlar("kalem", "al"))\nyazdır(başlar("kalem", ""))\n'
                               'yazdır(biter("kalem", "em"))\nyazdır(biter("kalem", "le"))\nyazdır(biter("kalem", "kalem"))\n'
                               'yazdır(biter("kalem", "ekalem"))\nyazdır(contains("aab", "ab"))\nyazdır(starts("aab", "aa"))\nyazdır(ends("aab", "b"))\n')
        self.assertEqual(out[:6], ["True", "False", "True", "True", "False", "False"])

    def test_unicode_and_partial_matches(self):
        no_leak(self, 'yazdır(içerir("çay çaycı çaycıbaşı", "çaycıb"))\nyazdır(içerir("a😀b", "😀"))\nyazdır(biter("a😀", "😀"))\n'
                      'yazdır(başlar("😀a", "😀"))\nyazdır(içerir("aaaaab", "aaab"))\nyazdır(içerir("abababc", "ababc"))\n'
                      'yazdır(içerir("ç", "\\xc3"))\n')

    def test_literal_arguments_and_results_in_loops(self):
        no_leak(self, 'değişken l: liste[metin] = ["elma", "armut", "kiraz"]\ndeğişken n: tam = 0\nfor x in l\n'
                      '  eğer içerir(x, "r") ve başlar(x, "a") ve değil biter(x, "z")\n    n = n + 1\n  son\nson\nyazdır(n)\n')

    def test_random_pairs(self):
        rng = random.Random(89)
        for _ in range(3 * FACTOR):
            lines = []
            for _ in range(250):
                h = "".join(rng.choice(ALPHABET[:6]) for _ in range(rng.randint(0, 9)))
                if rng.random() < 0.5 and h:
                    a = rng.randint(0, len(h)); b = rng.randint(a, len(h)); n = h[a:b]
                else:
                    n = "".join(rng.choice(ALPHABET[:6]) for _ in range(rng.randint(0, 3)))
                lines.append(f"yazdır(içerir({lit(h)}, {lit(n)}))\nyazdır(başlar({lit(h)}, {lit(n)}))\nyazdır(biter({lit(h)}, {lit(n)}))\n")
            no_leak(self, "".join(lines))


class Trim(unittest.TestCase):
    def test_examples(self):
        no_leak(self, 'yazdır("[" + kırp("  kalem \\n") + "]")\nyazdır("[" + kırp("") + "]")\nyazdır("[" + kırp("   ") + "]")\n'
                      'yazdır("[" + kırp("a b") + "]")\nyazdır("[" + kırp("\\t\\n x \\r\\n") + "]")\nyazdır(uzunluk(kırp("  çay  ")))\n'
                      'yazdır("[" + kırp("\\u00a0\\u3000ç ş\\u2003\\u2028") + "]")\nyazdır(trim("  a  "))\n')

    def test_every_code_point_against_the_vm(self):
        """Each character as the whole text, as a prefix and as a suffix: white space or not, the VM decides."""
        step = 1 if FACTOR >= 5 else 7
        chars = [chr(c) for c in list(range(0, 0x3200, step)) + list(range(0x3200, 0x3400, 31)) + [0x10000, 0x1F600, 0x10FFFF]
                 if not 0xD800 <= c <= 0xDFFF]
        # every white-space character and its neighbours are always tested
        chars += [chr(c) for c in range(0x20000) if chr(c).isspace()]
        for c in range(0x84, 0x87): chars.append(chr(c))
        chars = sorted(set(chars))
        for start in range(0, len(chars), 800):
            part = chars[start:start + 800]
            src = str_list("l", part) + ('değişken acc: metin = ""\nfor x in l\n  acc = acc + "[" + kırp(x) + "|" + kırp(x + "y") + "|" + kırp("y" + x + "ç" + x)'
                                         ' + "|" + kırp(x + x + "ş" + x) + "]"\nson\nyazdır(acc)\n')
            out, _ = no_leak(self, src)
            expected = "".join("[" + x.strip() + "|" + (x + "y").strip() + "|" + ("y" + x + "ç" + x).strip() + "|" + (x + x + "ş" + x).strip() + "]" for x in part)
            self.assertEqual(out, [expected])

    def test_random_texts(self):
        rng = random.Random(7)
        spaces = [" ", "\t", "\n", "\u00a0", "\u2003", "\u3000", "\x1c", "\x85", "\u200b", "\ufeff"]
        for _ in range(2 * FACTOR):
            items = ["".join(rng.choice(spaces + ["a", "ç", "😀"]) for _ in range(rng.randint(0, 8))) for _ in range(300)]
            out, _ = no_leak(self, str_list("l", items) + 'for x in l\n  yazdır("<" + kırp(x) + ">")\nson\n')
            self.assertEqual(out, ["<" + x.strip() + ">" for x in items])


class Case(unittest.TestCase):
    def test_turkish_rules(self):
        out, _ = no_leak(self, 'yazdır(büyük_harf("iıİI"))\nyazdır(küçük_harf("IİıiK"))\nyazdır(upper("kayak ışık"))\nyazdır(lower("İSTANBUL"))\n'
                               'yazdır(büyük_harf(""))\nyazdır(küçük_harf("ÇŞĞÜÖ"))\nyazdır(büyük_harf("çşğüö"))\nyazdır(büyük_harf("straße ﬃ ŉ"))\n')
        self.assertEqual(out[:3], ["İIİI", "ıiıik", "KAYAK IŞIK"])

    def test_final_sigma_and_context(self):
        words = ["ΑΣ", "ΑΣ ΒΣ", "Σ", "ΣΑ", "ΑΣΑ", "Α.Σ", "Α.Σ.Α", "Α'Σ", "ΑΣ'", "Α\u0301Σ", "ΑΣ\u0301", "ΑΣ\u0301Β", "ΑΣΣ", "ΑΣΣΑ", "1Σ",
                 "Σ.Α", "ΑΣ.", "ΑΣ-Β", "aΣ", "ǅΣ", "ΑΣ😀", "😀Σ", "ΑΣ\u00ad", "ΑΣ\u00adΑ", "ΑΣ2", "ΑΣ٣"]
        out, _ = no_leak(self, str_list("l", words) + 'for x in l\n  yazdır(küçük_harf(x))\nson\n')
        self.assertEqual(out, [turkish_lower(w) for w in words])

    def test_special_expansions(self):
        words = ["ß", "ŉ", "ǰ", "ΐ", "ﬃ", "ﬗ", "և", "ᾳ", "ᾼ", "ǆ", "ǅ", "Ǆ", "ẞ", "ΰ", "ᾷ", "ῼ", "ŀ", "ƛ"]
        out, _ = no_leak(self, str_list("l", words) + 'for x in l\n  yazdır(büyük_harf(x) + " " + küçük_harf(x))\nson\n')
        self.assertEqual(out, [turkish_upper(w) + " " + turkish_lower(w) for w in words])

    def test_whole_unicode_against_python(self):
        """Every code point on its own, in chunks (the whole range when CAN_FUZZ_FACTOR is 10 or more)."""
        top = 0x110000 if FACTOR >= 10 else 0x20000
        chars = [chr(c) for c in range(top) if not 0xD800 <= c <= 0xDFFF]
        for start in range(0, len(chars), 6000):
            part = chars[start:start + 6000]
            src = str_list("l", part) + ('değişken u: metin = ""\ndeğişken d: metin = ""\nfor x in l\n  u = u + büyük_harf(x) + "|"\n'
                                         '  d = d + küçük_harf(x) + "|"\nson\nyazdır(u)\nyazdır(d)\n')
            out, err, stats = wasm_run(src)
            self.assertIsNone(err)
            self.assertEqual(stats["live"], 0)
            self.assertEqual(out, ["".join(turkish_upper(x) + "|" for x in part), "".join(turkish_lower(x) + "|" for x in part)], start)

    def test_random_texts(self):
        rng = random.Random(11)
        pool = [chr(c) for c in range(0x20, 0x180)] + ["Σ", "ς", "σ", "İ", "ı", "ß", "😀", "ǅ", "\u0301", "'"]
        for _ in range(2 * FACTOR):
            items = ["".join(rng.choice(pool) for _ in range(rng.randint(0, 10))) for _ in range(300)]
            out, _ = no_leak(self, str_list("l", items) + 'for x in l\n  yazdır(büyük_harf(x))\n  yazdır(küçük_harf(x))\nson\n')
            expected = []
            for x in items: expected += [turkish_upper(x), turkish_lower(x)]
            self.assertEqual(out, expected)

    def test_the_length_limit(self):
        src = ('değişken s: metin = "ß"\nwhile uzunluk(s) < 400000\n  s = s + s\nson\nyazdır(uzunluk(s))\nyazdır(uzunluk(büyük_harf(s)))\n')
        out, err, _ = wasm_run(src)
        self.assertEqual(err, "Metin dönüşümü sınırı aşıldı.")
        self.assertEqual(out, ["524288"])
        self.assertEqual(vm_run(src), (out, err))
        short = ('değişken s: metin = "ß"\nwhile uzunluk(s) < 200000\n  s = s + s\nson\nyazdır(uzunluk(büyük_harf(s)))\nyazdır(uzunluk(küçük_harf(s)))\n')
        out, err, stats = wasm_run(short)
        self.assertEqual((out, err, stats["live"]), (["524288", "262144"], None, 0))
        self.assertEqual(vm_run(short), (out, err))


class NumbersToText(unittest.TestCase):
    def test_integers_bools_and_text(self):
        out, _ = no_leak(self, 'yazdır(metin_yap(5))\nyazdır(metin_yap(0 - 12))\nyazdır(metin_yap(9223372036854775807))\n'
                               'yazdır(metin_yap(0 - 9223372036854775807 - 1))\nyazdır(metin_yap(doğru))\nyazdır(metin_yap(yanlış))\n'
                               'yazdır(metin_yap("çay"))\nyazdır(to_string(1) + to_string(2))\nyazdır(uzunluk(metin_yap(12345)))\n'
                               'değişken b: u8 = u8(200)\nyazdır(metin_yap(b))\nyazdır(metin_yap(tam_sayı(b) + 100))\n'
                               'değişken c: i8 = i8(0 - 100)\nyazdır(metin_yap(c))\nyazdır(metin_yap(5 < 6))\n')
        self.assertEqual(out[:6], ["5", "-12", "9223372036854775807", "-9223372036854775808", "True", "False"])

    def test_floats_like_python_repr(self):
        values = ["0.0", "1.0", "2.5", "0.1", "0.5", "100.0", "1e15", "1e16", "9999999999999998.0", "1e22", "1.5e300", "1e-4", "1e-5", "0.00012",
                  "1.5e-7", "123456789.123456789", "3.141592653589793", "5e-324", "1.7976931348623157e308", "12345678901234567.0", "0.30000000000000004",
                  "4.35", "2.675", "1e23", "8.41e21", "5e-5", "123e-9"]
        lines = "".join(f"yazdır(metin_yap({v}))\nyazdır(metin_yap(0.0 - {v}))\n" for v in values)
        lines += "yazdır(metin_yap(0.1 + 0.2))\nyazdır(metin_yap(1.0 / 3.0))\nyazdır(metin_yap(2.0 * 1e150))\nyazdır(metin_yap(0.0 * (0.0 - 1.0)))\n"
        out, _ = no_leak(self, lines)
        self.assertEqual(out[0:2], ["0.0", "0.0"])
        self.assertEqual(out[4], "2.5")
        self.assertEqual(out[-1], "-0.0")

    def test_random_floats_against_python(self):
        rng = random.Random(5)
        values = []
        while len(values) < 400 * FACTOR:
            x = struct.unpack("<d", struct.pack("<Q", rng.getrandbits(64)))[0]
            if x == x and abs(x) != float("inf"): values.append(x)
        values += [rng.uniform(-1000, 1000) for _ in range(200 * FACTOR)] + [round(rng.uniform(0, 100), rng.randint(0, 6)) for _ in range(200 * FACTOR)]
        values += [10.0 ** rng.randint(-30, 30) * rng.randint(1, 9) for _ in range(100 * FACTOR)]
        for start in range(0, len(values), 400):
            part = values[start:start + 400]
            src = "değişken l: liste[ondalık] = [" + ", ".join(f"(0.0 - {abs(x)!r})" if x < 0 else repr(x) for x in part) + "]\nfor x in l\n  yazdır(metin_yap(x))\nson\n"
            out, err, stats = wasm_run(src)
            self.assertIsNone(err)
            self.assertEqual(stats["live"], 0)
            self.assertEqual(out, [repr(x) for x in part])


class Indexing(unittest.TestCase):
    def test_characters_and_for_each(self):
        out, _ = no_leak(self, 'değişken k: metin = "çiçek ve çay 😀 İş"\ndeğişken n: tam = 0\nfor c içinde k\n  eğer c == "ç"\n    n = n + 1\n  son\nson\n'
                               'yazdır(n)\nyazdır(k[0])\nyazdır(k[uzunluk(k) - 1])\nyazdır(k[11])\ndeğişken s: metin = ""\nfor c içinde k\n  s = c + s\nson\nyazdır(s)\n'
                               'yazdır("abc"[1] + "x"[0])\nyazdır(uzunluk(k[2]))\n')
        self.assertEqual(out[1:3], ["ç", "ş"])

    def test_errors_have_the_vm_messages(self):
        for src in ['yazdır("abc"[3])\n', 'yazdır("abc"[0 - 1])\n', 'yazdır(""[0])\n', 'değişken k: metin = "çç😀"\nyazdır(k[2])\nyazdır(k[3])\n',
                    'değişken i: tam = 9223372036854775807\nyazdır("ab"[i])\n']:
            with self.subTest(src=src):
                out, err, _ = same(self, src)
                self.assertIn("Liste indeksi sınır dışı", err)

    def test_long_texts_and_the_a_trap_after_new_texts(self):
        src = ('değişken s: metin = "çay "\nwhile uzunluk(s) < 20000\n  s = s + s\nson\ndeğişken n: tam = 0\nfor c içinde s\n  eğer c == "ç"\n    n = n + 1\n  son\nson\n'
               'yazdır(n)\nyazdır(s[uzunluk(s) - 2])\n')
        out, err, stats = wasm_run(src)
        self.assertEqual((out, err, stats["live"]), (["8192", "y"], None, 0))
        self.assertLess(stats["heap_top"], 200 * 1024)
        out, err, _ = same(self, 'değişken s: metin = "çay" + "x"\nyazdır(s[1])\nyazdır(s[9])\n')
        self.assertEqual(out, ["a"])

    def test_random_indexing(self):
        rng = random.Random(3)
        for _ in range(FACTOR):
            texts = ["".join(rng.choice(ALPHABET) for _ in range(rng.randint(1, 12))) for _ in range(150)]
            lines = "".join(f"yazdır({lit(t)}[{rng.randrange(len(t))}])\n" for t in texts)
            no_leak(self, lines)


class Parsing(unittest.TestCase):
    INTS = ["12", " 12 ", "+5", "-0", "1_000", "١٢٣", "９８", "9223372036854775807", "-9223372036854775808", "9223372036854775808",
            "-9223372036854775809", "99999999999999999999999", "", " ", "abc", "1.5", "0x10", "1__0", "_1", "1_", "+-1", "--1", "007", "\u00a05\u3000",
            "1e3", "٣x", "5\n", "\t7"]
    FLOATS = ["1.5", "  2  ", "1e5", ".5", "5.", "1_0.5", "-.5e-3", "+1E+2", "inf", "-Infinity", "nan", "NaN", "1e400", "-1e400", "1e-400", "0.0", "-0.0",
              "", "abc", "1.2.3", "1e", "e5", "0x1p3", "١.٥", "1__0", "_1.0", "1_.0", "1._0", "1.0_", "   ", "1,5", "123456789012345678901234567890.5"]

    def test_integers_from_text(self):
        for item in self.INTS:
            with self.subTest(item=item):
                out, err, stats = same(self, f"yazdır(tam_sayı({lit(item)}))\n")
                if err is None: self.assertEqual(stats["live"], 0)

    def test_floats_from_text(self):
        for item in self.FLOATS:
            with self.subTest(item=item):
                same(self, f"yazdır(ondalık_sayı({lit(item)}))\n")

    def test_length_limit(self):
        for n in (127, 128, 129, 130):
            with self.subTest(n=n):
                same(self, f'yazdır(tam_sayı({lit("1" * n)}))\n')
                same(self, f'yazdır(ondalık_sayı({lit("0." + "1" * (n - 2))}))\n')
                same(self, f'yazdır(tam_sayı({lit(" " * (n - 1) + "7")}))\n')

    def test_try_functions_still_agree_with_the_new_status_codes(self):
        for item in self.INTS + self.FLOATS:
            with self.subTest(item=item):
                same(self, f'yazdır(tam_dene({lit(item)}))\nyazdır(ondalık_dene({lit(item)}))\n')

    def test_sums_after_parsing_and_loops(self):
        no_leak(self, 'değişken l: liste[metin] = ["1", " 2", "3 ", "4_0"]\ndeğişken t: tam = 0\nfor x in l\n  t = t + tam_sayı(kırp(x))\nson\nyazdır(t)\n'
                      'yazdır(ondalık_sayı(metin_yap(2.5)) * 2.0)\nyazdır(tam_sayı(metin_yap(0 - 77)) + 1)\n')


class Memory(unittest.TestCase):
    def test_loops_free_the_texts_they_make(self):
        src = ('değişken i: tam = 0\ndeğişken toplam: tam = 0\nwhile i < 4000\n  değişken s: metin = kırp("  " + metin_yap(i) + "  ")\n'
               '  değişken u: metin = büyük_harf(s + "ı")\n  eğer içerir(u, "7") ve başlar(u, "1") ve biter(u, "I")\n    toplam = toplam + tam_sayı(s)\n  son\n'
               '  toplam = toplam + uzunluk(küçük_harf(u)) + uzunluk(u[0])\n  i = i + 1\nson\nyazdır(toplam)\n')
        out, err, stats = wasm_run(src)
        self.assertIsNone(err)
        self.assertEqual(stats["live"], 0)
        self.assertLess(stats["heap_top"], 64 * 1024)
        expected = 0
        for i in range(4000):
            s = ("  " + str(i) + "  ").strip(); u = turkish_upper(s + "ı")
            if "7" in u and u.startswith("1") and u.endswith("I"): expected += int(s)
            expected += len(turkish_lower(u)) + 1
        self.assertEqual(out, [str(expected)])

    def test_texts_inside_containers_and_through_calls(self):
        no_leak(self, 'kayıt K\n  ad: metin\n  etiketler: liste[metin]\nson\n'
                      'fonksiyon temiz(x: metin): metin\n  döndür büyük_harf(kırp(x))\nson\n'
                      'değişken k: K = K(temiz("  ali "), ["x" + "y", temiz(" b ")])\nyazdır(k)\nk.ad = k.ad + metin_yap(1.5)\n'
                      'değişken e: liste[metin] = k.etiketler\ne[0] = temiz(e[1] + "çı ")\nk.etiketler = e\nyazdır(k)\n'
                      'değişken d: sözlük[metin, metin] = {temiz(" a "): metin_yap(1), "b": k.ad[0]}\nd[temiz("c ")] = d["A"] + "!"\nyazdır(d)\n'
                      'değişken r: sonuç[tam] = tam_dene(kırp(" 12 "))\nyazdır(r)\nyazdır(metin_yap(değer(r)))\n')

    def test_metin_yap_of_a_heap_text_keeps_a_reference(self):
        out, _ = no_leak(self, 'değişken a: metin = "x" + "y"\ndeğişken b: metin = metin_yap(a)\nyazdır(a + b)\n'
                               'değişken l: liste[metin] = [a, b]\nl[0] = "z"\nyazdır(b + l[0])\n'
                               'fonksiyon f(t: metin): metin\n  döndür metin_yap(t)\nson\nyazdır(f(a + "!") + f(b))\n')
        self.assertEqual(out, ["xyxy", "xyz", "xy!xy"])

    def test_a_trap_after_new_texts(self):
        out, err, stats = same(self, 'yazdır(büyük_harf(kırp(" a ")))\nyazdır(tam_sayı(kırp(" x ")))\n')
        self.assertEqual((out, err), (["A"], "Tam sayıya dönüştürülemedi."))


class Programs(unittest.TestCase):
    def test_the_decision_example_runs_on_every_engine(self):
        from pathlib import Path
        text = (Path(__file__).resolve().parent.parent / "docs" / "decisions" / "0031-wasm-text-functions.md").read_text(encoding="utf-8")
        src = "\n".join(line[4:] for line in text.splitlines() if line.startswith("    ") and line.strip()) + "\n"
        out, stats = no_leak(self, src)
        self.assertEqual(out, ["[AYŞE]", "True", "0.30000000000000004", "43", "a"])

    def test_random_expression_trees(self):
        rng = random.Random(2026)
        words = ["", " ", "a", "Ab", "çay", " İşte ", "ıSIK", "ΑΣ", "😀x", "  kalem\n", "AA", "abab", "ß"]

        def text(depth):
            if depth == 0 or rng.random() < 0.3:
                return lit(rng.choice(words))
            kind = rng.randrange(7)
            if kind == 0: return f"büyük_harf({text(depth - 1)})"
            if kind == 1: return f"küçük_harf({text(depth - 1)})"
            if kind == 2: return f"kırp({text(depth - 1)})"
            if kind == 3: return f"({text(depth - 1)} + {text(depth - 1)})"
            if kind == 4: return f"metin_yap(uzunluk({text(depth - 1)}))"
            if kind == 5: return f"metin_yap({rng.choice(['1.5', '0.1 + 0.2', '1e20', '7', 'doğru', '1.0 / 3.0'])})"
            return text(depth - 1)

        def boolean(depth):
            f = rng.choice(["içerir", "başlar", "biter"])
            return f"{f}({text(depth)}, {text(depth)})"

        for _ in range(FACTOR):
            lines = []
            for _ in range(120):
                lines.append(f"yazdır({text(3)})\nyazdır({boolean(2)})\nyazdır(uzunluk({text(3)}))\n")
            no_leak(self, "".join(lines))

    def test_acceptance_style_program(self):
        no_leak(self, 'fonksiyon baş_harf(s: metin): metin\n  değişken t: metin = kırp(s)\n  eğer uzunluk(t) == 0\n    döndür ""\n  son\n'
                      '  değişken kalan: metin = ""\n  değişken i: tam = 1\n  while i < uzunluk(t)\n    kalan = kalan + t[i]\n    i = i + 1\n  son\n'
                      '  döndür büyük_harf(t[0]) + küçük_harf(kalan)\nson\n'
                      'for ad in ["  ayşe ", "İBRAHİM", "ıspanak", "", "ça"]\n  yazdır("[" + baş_harf(ad) + "]")\nson\n')


if __name__ == "__main__":
    unittest.main()
