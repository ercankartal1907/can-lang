"""Lists, maps, results, text[i], biter and küçük_harf in the native x86 back end (2.18.16, decision 0140).

Every program runs on the VM and as a 32-bit Linux program with the same output or the same error text."""
import base64
import binascii
import decimal
import math
import random
import struct
import unittest
import zlib
from unittest import mock

from can.engine import load_program, lower_statements, run_program
from can.errors import CANError
from can.ir.eval import turkish_lower, turkish_upper
from can.native.x86 import X86Error, generate_assembly, run_x86
try:
    from test_x86 import FACTOR, GRANT, HAVE, native_run, same, vm_run
except ImportError:
    from tests.test_x86 import FACTOR, GRANT, HAVE, native_run, same, vm_run


def t(text):
    """A CAN text literal."""
    return '"' + "".join({"\\": "\\\\", '"': '\\"', "\n": "\\n", "\t": "\\t", "\r": "\\r"}.get(c, c) for c in text) + '"'


def same_with_library(test, src):
    """Like `same`, for a program that imports from std/."""
    src = 'içe_aktar "std/kodlama.can"\n' + src
    out = []
    run_x86(lower_statements(load_program(src, ".")), GRANT, out.append)
    want = []
    run_program(src, grants=GRANT, output=want.append, engine="vm", root=".")
    test.assertEqual(want, out)
    return out


def leaks(src):
    """The program's output, and whether a list, map or result block was still held when it ended."""
    def assembly(module, grants, platform):
        text = generate_assembly(module, grants, platform)
        for old, new in [("\n__new:", "\n__new:\n    inc dword [held]"), ("\n__drop:", "\n__drop:\n    cmp dword [eax-8], 1\n    jne .count\n    dec dword [held]\n.count:"),
                         ("\nfree_blocks:", "\nheld: dd 0\nfree_blocks:"), ("    xor ebx, ebx\n    mov eax, 1\n", "    mov ebx, [held]\n    shl ebx, 1\n    mov eax, 1\n")]:
            assert text.count(old) >= 1, old
            text = text.replace(old, new, 1)
        return text
    out = []
    with mock.patch("can.native.x86.generate_assembly", assembly):
        try: run_x86(lower_statements(load_program(src)), GRANT, out.append)
        except X86Error: return out, True
    return out, False


@unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
class TextTests(unittest.TestCase):
    def test_upper_case(self):
        chars = [chr(c) for c in range(1, 0x110000) if not 0xD800 <= c <= 0xDFFF and turkish_upper(chr(c)) != chr(c)]
        rng = random.Random(147)
        lines = [f"yazdır(büyük_harf({t(''.join(chars[k:k + 400]))}))" for k in range(0, len(chars), 400)]
        lines += [f"yazdır(büyük_harf({t(''.join(rng.choice('aiıIİşßŉΐ😀zÖ 9ς{') for _ in range(rng.randint(0, 9))))}))" for _ in range(40)]
        lines.append(f"yazdır(uzunluk(büyük_harf({t('ßa' * 9)})))")
        self.assertIsNone(same(self, "\n".join(lines) + "\n")[1])

    def test_trim_starts_contains(self):
        rng, lines = random.Random(148), []
        spaces = "".join(chr(c) for c in range(0x3001) if chr(c).isspace() and c not in (10, 13, 0x1C, 0x1D, 0x1E, 0x85, 0x2028, 0x2029)) + "\n\r"
        for _ in range(60 * FACTOR):
            word = lambda n: "".join(rng.choice("aaabÇ😀") for _ in range(rng.randint(0, n)))
            pad = lambda: "".join(rng.choice(spaces) for _ in range(rng.randint(0, 3)))
            a, b = word(8), word(3)
            lines += [f'yazdır("[" + kırp({t(pad() + a + pad() + b + pad())}) + "]")', f"yazdır(içerir({t(a)}, {t(b)}))", f"yazdır(başlar({t(a)}, {t(b)}))"]
        self.assertIsNone(same(self, "\n".join(lines) + "\n")[1])

    def test_slices(self):
        rng, lines = random.Random(149), []
        for _ in range(80 * FACTOR):
            s = "".join(rng.choice(rng.choice(["abc", "aÇ€😀"])) for _ in range(rng.randint(0, 9)))
            a, b = rng.randint(0, 10), rng.choice([rng.randint(0, 11), 1 << 32, (1 << 63) - 1])
            lines += [f'yazdır({t(s)}[{a}:{b}] + "|")', f"yazdır({[len(s), 7, 8, 9]}[{a}:{b}])"]
        self.assertIsNone(same(self, "\n".join(lines) + "\n")[1])
        for line in ('let i = -1\nyazdır("abc"[i:2])', "let i = -5\nyazdır([1][0:i])", "let i = -4294967296\nyazdır([1][i:1])"): self.assertIn("sınır dışı", same(self, line + "\n")[1])

    def test_a_long_slice_takes_room_once(self):
        # the native heap is never given back for text: a slice must not leave one text per character behind
        self.assertIsNone(same(self, "let s = \"ab\"\niken uzunluk(s) < 60000\n  s = s + s\nson\nlet i = 0\nlet n = 0\niken i < 40\n  n = n + uzunluk(s[i:50000])\n  i = i + 1\nson\nyazdır(n)\n")[1])

    def test_index(self):
        lines = []
        for s in ("abc", "çay", "a€b", "x😀y", "ığüşöç😀ÇĞ"):
            lines.append(f"değişken m{len(lines)} = {t(s)}")
            name = f"m{len(lines) - 1}"
            lines += [f"yazdır({name}[{i}])" for i in range(len(s))] + [f'yazdır({name}[{len(s) - 1}] == {t(s[-1])})']
        out, err = same(self, "\n".join(lines) + "\n")
        self.assertIsNone(err)
        for s, i in (("abc", 3), ("abc", -1), ("ç", 1), ("", 0), ("abc", 4294967296), ("abc", -4294967296)):
            out, err = same(self, f"değişken m = {t(s)}\nyazdır(m[{i}])\n")
            self.assertIn(f"Liste indeksi sınır dışı: {i}", err)

    def test_loop_over_text(self):
        same(self, 'değişken n = 0\nher c içinde "şeker çay😀"\n  yazdır(c)\n  eğer c == "ç"\n    n = n + 1\n  son\nson\nyazdır(n)\n')

    def test_ends(self):
        pairs = [("dosya.txt", ".txt"), ("dosya.txt", ".tx"), ("a", "ba"), ("", ""), ("abc", ""), ("", "a"), ("çay", "y"),
                 ("say", "ay"), ("kaç", "ç"), ("kaç", "c"), ("a😀", "😀"), ("aa", "aa")]
        out, err = same(self, "".join(f"yazdır(biter({t(a)}, {t(b)}))\n" for a, b in pairs))
        self.assertEqual(out, [str(a.endswith(b)) for a, b in pairs])

    def test_lower(self):
        texts = ["", "abc", "ABC XYZ", "ISPARTA İZMİR", "ÇĞİÖŞÜIı", "😀A€", "ΑΣ", "ΑΣΑ", "Σ", "ΟΔΟΣ ΟΔΟΣ", "Α.Σ.", "Α'ΣΑ", "1Σ", "ẞǅᏣ𐐀",
                 "K\u212a\u2126"]
        out, err = same(self, "".join(f"yazdır(küçük_harf({t(s)}))\n" for s in texts))
        self.assertEqual(out, [turkish_lower(s) for s in texts])

    def test_lower_over_the_unicode_range(self):
        points = [c for c in range(0x20, 0x20000 if FACTOR == 1 else 0x110000) if not 0xD800 <= c <= 0xDFFF and chr(c) not in '"\\']
        points = [c for c in points if turkish_lower(chr(c)) != chr(c)] + points[::97]
        chunks = ["".join(map(chr, points[i:i + 200])) for i in range(0, len(points), 200)]
        out, err = native_run("".join(f"yazdır(küçük_harf({t(s)}))\n" for s in chunks))
        self.assertIsNone(err)
        self.assertEqual("\n".join(out), "\n".join(turkish_lower(s) for s in chunks))

    def test_random_sigma_context(self):
        rng = random.Random(140)
        for _ in range(4 * FACTOR):
            texts = ["".join(rng.choice("ΣΣΣaA .'\u00ad\u0301-1ςσ:\u02b0İI") for _ in range(rng.randint(1, 9))) for _ in range(60)]
            out, err = native_run("".join(f"yazdır(küçük_harf({t(s)}))\n" for s in texts))
            self.assertEqual((out, err), ([turkish_lower(s) for s in texts], None))


@unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
class ListTests(unittest.TestCase):
    def test_make_get_set_len_append(self):
        out, err = same(self, "değişken a = [3, 1, 2]\nyazdır(a)\nyazdır(uzunluk(a))\na[1] = 7\nyazdır(a[1])\nyazdır(a)\n"
                              "değişken b = a\nb[0] = -5\nyazdır(a)\nyazdır(b)\na = liste_ekle(a, 9223372036854775807)\nyazdır(a)\nyazdır(b)\n"
                              'değişken m = ["x", "ç\'", "a\\"b", "a\\"b\'", "satır\\n\\t\\\\", "😀"]\nyazdır(m)\nyazdır([doğru, yanlış])\n'
                              "değişken bos: liste[tam] = liste_yap(0, 0)\nyazdır(bos)\nyazdır(liste_yap(3, \"ab\"))\n")
        self.assertIsNone(err)

    def test_nested(self):
        same(self, "değişken a = [[1, 2], [3]]\ndeğişken b = a\ndeğişken s = a[0]\ns[1] = 9\nyazdır(a)\na[0] = s\nyazdır(a)\nyazdır(b)\ndeğişken c = [[0, 0], [0, 0], [0, 0]]\n"
                   "s = c[1]\ns[0] = 5\nc[1] = s\nyazdır(c)\nc[2] = c[1]\ns[1] = 6\nc[1] = s\nyazdır(c)\nyazdır(c == [[0, 0], [5, 6], [5, 0]])\nyazdır(a != b)\nyazdır(uzunluk(a[1]))\n")

    def test_errors(self):
        for src in ["değişken a = [1]\nyazdır(a[1])\n", "değişken a = [1]\nyazdır(a[-1])\n", "değişken a = [1]\na[5] = 2\n",
                    "yazdır(liste_yap(-1, 0))\n", "yazdır(liste_yap(10001, 0))\n", "yazdır(uzunluk(liste_yap(10000, 0)))\n",
                    "değişken a = liste_yap(10000, 1)\na = liste_ekle(a, 2)\n", "yazdır(liste_yap(4294967296, 0))\n"]:
            same(self, src)

    def test_functions_keep_their_own_copy(self):
        same(self, "fn doldur(a: liste[tam], n: tam): liste[tam]\n  değişken i = 0\n  iken i < n\n    a[i] = i * i\n    i = i + 1\n  son\n  döndür a\nson\n"
                   "değişken x = liste_yap(5, 0)\ndeğişken y = doldur(x, 5)\nyazdır(x)\nyazdır(y)\nx = doldur(x, 3)\nyazdır(x)\n"
                   "fn sec(a: liste[metin], k: mantıksal): liste[metin]\n  eğer k\n    döndür a\n  son\n  döndür [\"yok\"]\nson\n"
                   'yazdır(sec(["v"], doğru))\nyazdır(sec(["v"], yanlış))\n')

    def test_memory_is_given_back(self):
        """Each round makes 80 KB lists; without freeing this needs 160 MB, the heap is 32 MB."""
        out, err = native_run("değişken i = 0\ndeğişken s = 0\niken i < 2000\n  değişken a = liste_yap(10000, i)\n  değişken b = a\n  b[0] = 1\n"
                              "  s = s + a[9999] + b[0]\n  i = i + 1\nson\nyazdır(s)\n")
        self.assertEqual((out, err), ([str(sum(range(2000)) + 2000)], None))
        out, err = native_run("değişken a: liste[liste[tam]] = [[0]]\ndeğişken i = 0\niken i < 200000\n  a[0] = [i, i + 1]\n  i = i + 1\nson\nyazdır(a)\n")
        self.assertEqual((out, err), (["[[199999, 200000]]"], None))


@unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
class MapTests(unittest.TestCase):
    def test_basics(self):
        out, err = same(self, 'değişken d: sözlük[metin, tam] = {}\nyazdır(d)\nd["bir"] = 1\nd["iki"] = 2\nd["üç"] = 3\nd["bir"] = 11\nyazdır(d)\n'
                              'yazdır(d["üç"])\nyazdır(uzunluk(d))\nyazdır(anahtar_var(d, "iki"))\nyazdır(anahtar_var(d, "ik"))\n'
                              'değişken e = d\ne = anahtar_sil(e, "iki")\ne = anahtar_sil(e, "yok")\nyazdır(d)\nyazdır(e)\nyazdır(anahtarlar(e))\nyazdır(değerler(e))\n'
                              'yazdır(d == e)\ne["iki"] = 2\nyazdır(d == e)\nyazdır(e)\n'
                              'değişken s = {1: "a", -2: "b\'", 4294967297: ""}\nyazdır(s)\nyazdır(s[4294967297] == "")\nyazdır(anahtar_var(s, 0))\n'
                              'değişken n: sözlük[metin, liste[tam]] = {"x": [1]}\ndeğişken l = n["x"]\nl[0] = 5\nn["y"] = l\nl[0] = 6\nn["z"] = l\nyazdır(n)\n'
                              'değişken k: sözlük[tam, sözlük[tam, mantıksal]] = {1: {2: doğru}}\nyazdır(k)\nyazdır(değerler(k))\n')
        self.assertIsNone(err)

    def test_errors(self):
        for src in ['değişken d = {"a": 1}\nyazdır(d["b\'\\n"])\n', "değişken d = {5: 1}\nyazdır(d[-7])\n", 'değişken k = "a"\nyazdır({"a": 1, k: 2})\n',
                    "değişken k = 3\nyazdır({3: 1, k: 2})\n", 'değişken d = {"a": 1}\nyazdır(d["ç\u200b😀\\u0001"])\n'.replace("\\u0001", "\x01"),
                    "değişken d: sözlük[tam, tam] = {}\ndeğişken i = 0\niken i < 10000\n  d[i] = i\n  i = i + 1\nson\nd[5] = 1\nyazdır(uzunluk(d))\n"]:
            same(self, src)
        out, err = native_run("değişken d: sözlük[tam, tam] = {}\ndeğişken i = 0\niken i < 10001\n  d[i] = i\n  i = i + 1\nson\n")
        self.assertEqual((out, err), ([], "Sözlük eleman sayısı sınırı aşıldı."))

    def test_random_scripts(self):
        rng = random.Random(141)
        for _ in range(6 * FACTOR):
            keys = ["a", "b", "ab", "ç", "çç", ""]
            lines = ["değişken d: sözlük[metin, tam] = {}", "değişken e = d"]
            for _ in range(60):
                k, c = t(rng.choice(keys)), rng.random()
                if c < 0.45: lines.append(f"d[{k}] = {rng.randint(-99, 99)}")
                elif c < 0.6: lines.append(f"d = anahtar_sil(d, {k})")
                elif c < 0.7: lines.append("e = d")
                elif c < 0.8: lines.append(f"e[{k}] = {rng.randint(-99, 99)}")
                elif c < 0.9: lines += ["yazdır(d == e)", f"yazdır(anahtar_var(e, {k}))"]
                else: lines += ["yazdır(d)", "yazdır(e)", "yazdır(anahtarlar(d))", "yazdır(değerler(e))"]
            out, err = same(self, "\n".join(lines) + "\nyazdır(d)\nyazdır(e)\n")
            self.assertIsNone(err)


@unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
class ResultTests(unittest.TestCase):
    def test_basics(self):
        out, err = same(self, 'fn bol(a: tam, b: tam): sonuç[tam]\n  eğer b == 0\n    döndür hata("sıfır")\n  son\n  döndür tamam(a % b)\nson\n'
                              'değişken x = bol(7, 4)\nyazdır(başarılı(x))\nyazdır(değer(x))\nyazdır(x)\ndeğişken y = bol(7, 0)\nyazdır(başarılı(y))\n'
                              'yazdır(hata_metni(y))\nyazdır(y)\nyazdır(x == y)\nyazdır(x == bol(3, 4))\nyazdır(y == bol(1, 0))\nyazdır(x != y)\n'
                              'değişken z: sonuç[metin] = tamam("a\'b")\nyazdır(z)\nyazdır(değer(z))\nz = hata("k")\nyazdır(z)\n'
                              'değişken b: sonuç[mantıksal] = tamam(doğru)\nyazdır(b)\n')
        self.assertIsNone(err)

    def test_errors(self):
        for src in ['değişken y: sonuç[tam] = hata("bozuk veri")\nyazdır(değer(y))\n', "değişken y: sonuç[tam] = tamam(1)\nyazdır(hata_metni(y))\n"]:
            same(self, src)

    def test_value_as_text(self):
        same(self, 'değişken y: sonuç[tam] = tamam(1)\nyazdır(metin_yap(y) + "!")\nyazdır(metin_yap([1, 2]) + metin_yap({"a": [doğru]}))\n')


class Script:
    """A random program over ints, texts, lists, maps, results and records, nested in each other, with branches, loops and functions."""
    TYPES = {"i": "tam", "t": "metin", "L": "liste[tam]", "S": "liste[metin]", "N": "liste[liste[tam]]", "M": "sözlük[metin, tam]",
             "K": "sözlük[tam, liste[tam]]", "R": "sonuç[tam]", "D": "liste[sözlük[metin, tam]]",
             "P": "Nokta", "Q": "Kutu", "V": "liste[Kutu]", "W": "sözlük[metin, Nokta]",
             "F": "ondalık", "G": "liste[ondalık]"}

    def __init__(self, rng):
        self.rng, self.lines, self.count = rng, [], 0

    def pick(self, kind): return f"{kind}{self.rng.randrange(2)}"

    def value(self, kind, deep=0):
        r = self.rng
        if deep > 2 or r.random() < 0.4: return self.pick(kind)
        v = lambda k: self.value(k, deep + 1)
        make = {"i": [lambda: str(r.randint(-5, 99)), lambda: f"uzunluk({self.pick(r.choice('LSNMKDtVW'))})", lambda: f"({v('i')} + 1)"],
                "t": [lambda: t("".join(r.choice("abÇİ'\\\"") for _ in range(r.randint(0, 3)))), lambda: f"küçük_harf({v('t')})", lambda: f"büyük_harf({self.pick('t')})[0:40]", lambda: f"kırp(\" \" + {v('t')} + \"\\t\")",
                      lambda: f"{self.pick('t')}[{r.randint(0, 3)}:{r.randint(0, 6)}]"],
                "L": [lambda: f"{self.pick('L')}[{r.randint(0, 3)}:{r.randint(0, 6)}]", lambda: f"[{v('i')}, {v('i')}]", lambda: f"liste_ekle({v('L')}, {v('i')})", lambda: f"değerler({v('M')})", lambda: f"f{r.randrange(2)}({v('L')}, {v('N')})", lambda: f"liste_yap(3, {v('i')})"],
                "S": [lambda: f"[{v('t')}]", lambda: f"anahtarlar({v('M')})", lambda: f"liste_ekle({v('S')}, {v('t')})"],
                "N": [lambda: f"{self.pick('N')}[{r.randint(0, 2)}:{r.randint(0, 4)}]", lambda: f"[{v('L')}, {v('L')}]", lambda: f"liste_ekle({v('N')}, {v('L')})", lambda: f"değerler({v('K')})"],
                "M": [lambda: f"{{{t(r.choice('ab'))}: {v('i')}, \"c\": {v('i')}}}", lambda: f"anahtar_sil({v('M')}, {t(r.choice('abc'))})"],
                "K": [lambda: f"{{1: {v('L')}}}", lambda: f"anahtar_sil({v('K')}, {r.randint(0, 3)})"],
                "R": [lambda: f"r0({v('i')})", lambda: "r0(-1)", lambda: f"tam_dene({v('t')})", lambda: f"tam_dene(metin_yap({v('i')}))"],
                "P": [lambda: f"Nokta({v('i')}, {t(r.choice(['', 'ş', 'uç']))})", lambda: f"{self.pick('Q')}.ilk"],
                "Q": [lambda: f"Kutu({v('P')}, {v('L')}, {self.pick('i')} > 3, {v('S')})", lambda: f"büyüt({v('Q')}, {v('i')})"],
                "F": [lambda: f"({v('F')} {r.choice('+-*')} {v('F')})", lambda: f"ondalık_sayı({v('i')})", lambda: r.choice(["0.1", "2.5", "-3.0"])],
                "G": [lambda: f"[{v('F')}, {v('F')}]", lambda: f"liste_ekle({v('G')}, {v('F')})"],
                "V": [lambda: f"[{v('Q')}]", lambda: f"liste_ekle({v('V')}, {v('Q')})"],
                "W": [lambda: f"{{{t(r.choice('ab'))}: {v('P')}}}", lambda: f"anahtar_sil({v('W')}, {t(r.choice('abc'))})"],
                "D": [lambda: f"[{v('M')}]", lambda: f"liste_ekle({v('D')}, {v('M')})"]}
        if kind == "t":
            k = r.choice("iLSNMKRDPQVWFG")
            make["t"].append(lambda: f"metin_yap({self.pick(k)} == {self.pick(k)})")
        return r.choice(make[kind])()

    def line(self, depth, text): self.lines.append("  " * depth + text)

    def statements(self, depth, n):
        r = self.rng
        for _ in range(n):
            c = r.random()
            if c < 0.45:
                k = r.choice("iLSNMKRDtPQVWFG"); self.line(depth, f"{self.pick(k)} = {self.value(k)}")
            elif c < 0.6:
                k, e = r.choice([("L", "i"), ("S", "t"), ("N", "L"), ("D", "M"), ("V", "Q"), ("G", "F")]); x = self.pick(k)
                self.line(depth, f"eğer uzunluk({x}) > 0"); self.line(depth + 1, f"{x}[uzunluk({x}) - 1] = {self.value(e)}")
                self.line(depth + 1, f"{self.pick(e)} = {x}[0]"); self.line(depth, "son")
            elif c < 0.72:
                k, key, e = r.choice([("M", t(r.choice("abcd")), "i"), ("K", str(r.randint(0, 4)), "L"), ("W", t(r.choice("abc")), "P")]); x = self.pick(k)
                self.line(depth, f"{x}[{key}] = {self.value(e)}")
                self.line(depth, f"eğer anahtar_var({x}, {key})"); self.line(depth + 1, f"{self.pick(e)} = {x}[{key}]"); self.line(depth, "son")
            elif c < 0.8:
                x = self.pick("R"); self.line(depth, f"eğer başarılı({x})"); self.line(depth + 1, f"{self.pick('i')} = değer({x})")
                self.line(depth, "değilse"); self.line(depth + 1, f"{self.pick('t')} = hata_metni({x})"); self.line(depth, "son")
            elif c < 0.85:
                x = self.pick("Q"); self.line(depth, r.choice([f"{x}.ilk.x = {self.value('i')}", f"{x}.liste = {self.value('L')}", f"{self.pick('i')} = {x}.ilk.x",
                                                               f"{self.pick('P')} = {x}.ilk", f"{self.pick('L')} = {x}.liste", f"{x}.ilk = {self.value('P')}"]))
            elif c < 0.92 and depth < 3:
                self.count += 1; i = f"s{self.count}"
                self.line(depth, f"değişken {i} = 0"); self.line(depth, f"iken {i} < {r.randint(1, 4)}"); self.line(depth + 1, f"{i} = {i} + 1")
                self.statements(depth + 1, r.randint(1, 4))
                if r.random() < 0.3: self.line(depth + 1, f"eğer uzunluk({self.pick('L')}) > 3"); self.line(depth + 2, r.choice(["kır", "devam"])); self.line(depth + 1, "son")
                self.line(depth, "son")
            else: self.line(depth, f"yazdır({self.pick(r.choice('iLSNMKRDtPQVWFG'))})")

    def text(self):
        self.lines += ["kayıt Nokta", "  x: tam", "  ad: metin", "son", "kayıt Kutu", "  ilk: Nokta", "  liste: liste[tam]", "  açık: bool", "  adlar: liste[metin]", "son",
                       "fn büyüt(k: Kutu, n: tam): Kutu", "  k.ilk.x = n", "  k.liste = liste_ekle(k.liste, n)", "  döndür k", "son"]
        for k in range(2):
            self.lines += [f"fn f{k}(a: liste[tam], b: liste[liste[tam]]): liste[tam]", "  eğer uzunluk(b) > 1", f"    döndür b[{k}]", "  son",
                           *(["  a = liste_ekle(a, uzunluk(b))"] if k else []), "  döndür a", "son"]
        self.lines += ["fn r0(n: tam): sonuç[tam]", "  eğer n < 0", '    döndür hata("eksi")', "  son", "  döndür tamam(n)", "son"]
        start = {"i": "1", "t": '"İlk"', "L": "[1]", "S": '["x"]', "N": "[[1], [2, 3]]", "M": '{"a": 1}', "K": "{1: [4]}", "R": "r0(5)", "D": '[{"b": 2}]',
                 "P": 'Nokta(1, "n")', "Q": 'Kutu(Nokta(1, "n"), [7], doğru, ["q"])', "V": '[Kutu(Nokta(3, "v"), [], yanlış, [])]', "W": '{"a": Nokta(2, "w")}', "F": "0.5", "G": "[1.5]"}
        self.lines += [f"değişken {k}{n}: {self.TYPES[k]} = {v}" for k, v in start.items() for n in range(2)]
        self.statements(0, 25)
        self.lines += [f"yazdır({k}{n})" for k in start for n in range(2)]
        return "\n".join(self.lines) + "\n"


@unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
class NumberTests(unittest.TestCase):
    """`tam_dene` and `tam_sayı` on a text, against the VM (Python's `int`)."""
    FIXED = ["", " ", "0", "-0", "+7", "007", "12_3", "_1", "1_", "1__2", "+_1", "- 1", "--1", "1 2", " 42 ", "\t5\n", "1.0", "0x10", "abc", "9223372036854775807",
             "9223372036854775808", "-9223372036854775808", "-9223372036854775809", "18446744073709551616", "36893488147419103232", "-18446744073709551615",
             "0" * 120 + "12345678", "0" * 121 + "12345678", "9" * 128, "9" * 130, "٣٤", "１２", "٣x", "\u00a05\u2003", "5\x1c", "\u00a05\x1c", "²", "१_२", "5\u200b", "😀", "+", "-", "𝟗"]

    def programs(self, texts):
        src = "".join(f"yazdır(tam_dene({t(s)}))\n" for s in texts)
        out, err = same(self, src)
        self.assertIsNone(err)
        for s in texts: same(self, f"yazdır(1)\nyazdır(tam_sayı({t(s)}) + 1)\n")

    def test_fixed(self): self.programs(self.FIXED)

    def test_random(self):
        rng = random.Random(144)
        texts = ["".join(rng.choice("0123456789999__+- \t٣") for _ in range(rng.randint(1, 5))) for _ in range(60 * FACTOR)]
        texts += [str(rng.choice([-1, 1]) * rng.randrange(1 << rng.randint(60, 66))) for _ in range(60 * FACTOR)]
        out, err = same(self, "".join(f"yazdır(tam_dene({t(s)}))\n" for s in texts))
        self.assertIsNone(err)


@unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
class DecimalTests(unittest.TestCase):
    """Decimal numbers against the VM (Python's `float`): text in both directions is exact."""
    SPECIAL = ["0", "-0.0", "1", "0.1", "1e15", "1e16", "9999999999999998", "1e17", "1e22", "1e23", "0.0001", "0.00001", "123456.789", "5e-324", "2.4703282292062327e-324",
               "2.4703282292062328e-324", "2.2250738585072014e-308", "2.225073858507201e-308", "1.7976931348623157e308", "9007199254740993", "9007199254740992.9999999999999999999",
               "9007199254740993.00000000000000000000000000000000000000001", "9007199254740995", "0.3", "2e-3", "1e-7", "8.5", "4503599627370496.5", "4503599627370497.5"]
    ODD = ["", " ", ".", "e5", "1e", "1e+", "1_", "_1", "1__0", "1_e5", "1e_5", "1e1_0", "1_0.0_1", "1._5", "1_.5", ".5", "5.", "+.5e-1", "- 1", "1 2", "0x1p3", "inf", "-INF", "nan", "infinity",
           "infinit", "1e309", "-1e400", "1e-400", "1e99999999999", "0e99999999999", "1e-99999999999", "٣.٥", "\u00a01.5\u2003", "1,5", "ı", "1.5\x1c", "0" * 100 + "1.5", "1" * 128, "1" * 129,
           "0." + "0" * 110 + "123e100", "1.7976931348623159e308", "1.7976931348623158e308"]

    def both(self, lines):
        out, err = same(self, "\n".join(lines) + "\n")
        self.assertIsNone(err)
        return out

    def test_reading_and_writing(self):
        self.assertEqual(self.both([f'yazdır(ondalık_sayı("{s}"))' for s in self.SPECIAL]), [str(float(s)) for s in self.SPECIAL])
        self.both([f"yazdır(ondalık_dene({t(s)}))" for s in self.ODD])
        for s in self.ODD: same(self, f"yazdır(1)\nyazdır(ondalık_sayı({t(s)}))\n")

    def test_random_numbers(self):
        rng, texts = random.Random(145), []
        for _ in range(150 * FACTOR):
            x = struct.unpack("<d", rng.randbytes(8))[0]
            if not math.isfinite(x): continue
            texts += [repr(x), repr(math.nextafter(2.0 ** rng.randint(-1070, 1023), rng.choice([0, math.inf]))), repr(2.0 ** rng.randint(-1074, 1023)), repr(round(rng.uniform(-1e4, 1e4), rng.randint(0, 5)))]
            halfway = (decimal.Decimal(x) + decimal.Decimal(math.nextafter(x, math.inf))) / 2   # up to 128 characters say which side it is on
            texts += [f"{halfway:.110e}", "".join(rng.choice("0123456789") for _ in range(rng.randint(1, 40))) + f".{rng.randrange(10 ** 9)}e{rng.randint(-340, 300)}"]
        for k in range(0, len(texts), 300):
            part = texts[k:k + 300]
            want = [f"tamam({float(s)})" if math.isfinite(float(s)) else "hata('Ondalık sayıya dönüştürülemedi.')" for s in part]
            self.assertEqual(self.both([f'yazdır(ondalık_dene("{s}"))' for s in part]), want)

    def test_arithmetic(self):
        rng = random.Random(146)
        for _ in range(4 * FACTOR):
            lines = []
            for _ in range(60):
                a, b = (rng.choice([0.0, -0.0, 1.0, rng.uniform(-9, 9), rng.uniform(-1, 1) * 10.0 ** rng.randint(-150, 150), float(rng.randint(-9, 9))]) for _ in range(2))
                op = rng.choice(["+", "-", "*", "/", "<", "<=", ">", ">=", "==", "!="])
                if op == "/" and b == 0: b = 3.0
                lines.append(f'yazdır(ondalık_sayı("{a}") {op} ondalık_sayı("{b}"))')
            for _ in range(20):
                n = rng.choice([-1, 1]) * rng.randrange(1 << rng.randint(1, 63))
                lines += [f"yazdır(ondalık_sayı({n}))", f'yazdır(tam_sayı(ondalık_sayı("{n / 2.0 ** rng.randint(0, 60)}")))']
            self.both(lines)

    def test_stops(self):
        for line in ['yazdır(ondalık_sayı("1e308") * 10.0)', 'yazdır(1.0 / ondalık_sayı("-0.0"))', 'yazdır(tam_sayı(ondalık_sayı("9223372036854775808")))', 'yazdır(tam_sayı(ondalık_sayı("-9223372036854777856")))']:
            self.assertIsNotNone(same(self, line + "\n")[1])
        self.both(['yazdır(tam_sayı(ondalık_sayı("-9223372036854775808")))', 'yazdır(ondalık_sayı(doğru))', "yazdır(-1.5)"])

    def test_inside_other_values(self):
        self.both(["kayıt Ölçü", "  ad: metin", "  değer: ondalık", "  hepsi: liste[ondalık]", "son", 'değişken a = Ölçü("boy", 1.75, [0.5, 2.0])', "değişken b = a", "b.hepsi = [0.5, 0.0]",
                   "a.hepsi = [0.5, 0.0 * -1.0]", "yazdır(a)", "yazdır(a == b)", "b.değer = b.değer + 0.25", "yazdır(a == b)", "yazdır([a, b])", 'yazdır({"x": 1.5}["x"] * 2.0)', "yazdır([0.1] == [0.1])",
                   "yazdır(metin_yap([1.0, 2.5]))", "yazdır(değerler({1: 0.1, 2: 0.2}))", "yazdır(liste_yap(3, 0.5))", "yazdır(tamam(2.5))", "yazdır(değer(ondalık_dene(\"2.5\")))"])


@unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
class RecordTests(unittest.TestCase):
    KINDS = "kayıt Nokta\n  x: tam\n  ad: metin\nson\nkayıt Kutu\n  ilk: Nokta\n  liste: liste[tam]\n  açık: bool\nson\n"

    def test_make_read_change_print_and_compare(self):
        out, err = same(self, self.KINDS + """değişken a = Nokta(-5, "çay \\"tatlı\\"")
değişken b = a
b.x = b.x + 1
yazdır(a)
yazdır(b.ad)
yazdır(a == b)
b.x = -5
yazdır(a == b)
değişken k = Kutu(a, [1, 2], doğru)
değişken eski = k
k.ilk.ad = "yeni"
k.liste = liste_ekle(k.liste, 3)
yazdır(k)
yazdır(eski)
yazdır(metin_yap(k) + "!")
yazdır(k != eski)
yazdır([k, eski][1].ilk.x)
yazdır({"a": a}["a"] == eski.ilk)
""")
        self.assertIsNone(err)
        self.assertEqual(out[-1], "True")

    def test_in_functions(self):
        out, err = same(self, self.KINDS + """fn taşı(n: Nokta, kaç: tam): Nokta
  n.x = n.x + kaç
  döndür n
son
fn bul(l: liste[Nokta], ad: metin): liste[Nokta]
  değişken i = 0
  iken i < uzunluk(l)
    eğer l[i].ad == ad
      döndür [l[i]]
    son
    i = i + 1
  son
  döndür []
son
değişken l = [Nokta(1, "a"), Nokta(2, "b")]
l[1] = taşı(l[1], 40)
yazdır(l)
yazdır(bul(l, "b"))
yazdır(bul(l, "c"))
yazdır(bul(l, "b")[0].x)
""")
        self.assertIsNone(err)
        self.assertEqual(out[-1], "42")


@unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
class MemoryTests(unittest.TestCase):
    def test_random_programs_match_the_vm_and_give_everything_back(self):
        rng = random.Random(142)
        for _ in range(12 * FACTOR):
            src = Script(rng).text()
            out, err = same(self, src)
            self.assertIsNone(err, src)
            self.assertEqual(leaks(src), (out, False), src)

    def test_the_leak_check_sees_a_leak(self):
        src = "değişken a = [1]\na = liste_ekle(a, 2)\nyazdır(a)\n"
        self.assertEqual(leaks(src), (["[1, 2]"], False))
        with mock.patch("can.native.x86_heap.Structures.drop_var", lambda self, name: None):
            self.assertEqual(leaks(src), (["[1, 2]"], True))


@unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
class LibraryTests(unittest.TestCase):
    TEXTS = ["", "a", "ab", "abc", "123456789", "Merhaba CAN OS", "ÇĞİÖŞÜçğıöşü", "a€b", "😀", "Selam çino 😀 ığüşöç", "".join(map(chr, range(32, 127)))]

    def test_kodlama_against_python(self):
        lines, want = [], []
        for s in self.TEXTS:
            raw = s.encode()
            h, b = binascii.hexlify(raw).decode(), base64.b64encode(raw).decode()
            lines += [f"yazdır(kodlama_hex_kodla(kodlama_baytlar({t(s)})))", f"yazdır(kodlama_base64_kodla({t(s)}))", f"yazdır(kodlama_crc32({t(s)}))",
                      f"yazdır(kodlama_metin(kodlama_hex_coz({t(h.upper())})))", f"yazdır(kodlama_base64_coz({t(b)}))"]
            want += [h, b, str(zlib.crc32(raw)), s, s]
        self.assertEqual(same_with_library(self, "\n".join(lines) + "\n"), want)

    def test_kodlama_broken_input(self):
        calls = [f"kodlama_hex_coz({t(s)})" for s in ("a", "0g", "41 0", "zz")] + [f"kodlama_base64_baytlar({t(s)})" for s in ("QQ", "Q?AA", "ç===", "QUJ")] \
            + [f"kodlama_metin([{b}])" for b in ("255", "195", "195, 40", "226, 130", "128, 65")]
        out = same_with_library(self, "".join(f"yazdır({c})\n" for c in calls))
        self.assertEqual(out[:8], ["[]"] * 8)

    def test_unused_functions_may_use_more_than_native_has(self):
        same(self, "fn sor(x: metin): metin\n  döndür x + satır_oku()\nson\nyazdır(1)\n")
        with self.assertRaises(X86Error):
            generate_assembly(lower_statements(load_program("fn sor(x: metin): metin\n  döndür x + satır_oku()\nson\nyazdır(sor(\"a\"))\n")), GRANT)


if __name__ == "__main__":
    unittest.main()
