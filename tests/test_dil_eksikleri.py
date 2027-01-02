"""Language gaps closed in 2.18.18 (decision 0143): `//`, `m[a:b]`, short-circuit ve/veya, typed empty lists, larger step budget."""
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from can.bytecode import VM, compile_module
from can.bytecode_format import decode, encode
from can.engine import load_program, run_program
from can.errors import CANError
from can.lower import TOPLEVEL, lower_statements
from can.native.wasm import NODE as NODE_PATH
from can.native.x86 import run_x86
from tests.test_x86 import HAVE as NATIVE

ROOT = Path(__file__).resolve().parent.parent
GRANT = frozenset({"console.write"})
NODE = os.path.exists(NODE_PATH)


def every_engine(src, wasm=True, native=True):
    """{engine: (printed lines, error text or None)} for every engine that can run here."""
    out = {}

    def note(name, run):
        lines = []
        try: run(lines.append)
        except CANError as exc: out[name] = lines, str(exc).split(": ", 1)[-1] if "satır" in str(exc) else str(exc)
        else: out[name] = lines, None
    module = lower_statements(load_program(src))
    note("interp", lambda put: run_program(src, GRANT, output=put, engine="interp"))
    note("vm", lambda put: VM(compile_module(module), granted=GRANT, output=put).call(TOPLEVEL, []))
    note("loop", lambda put: VM(compile_module(module), granted=GRANT, output=put, fast=False).call(TOPLEVEL, []))
    note("file", lambda put: VM(decode(encode(compile_module(module))), granted=GRANT, output=put).call(TOPLEVEL, []))
    if wasm and NODE: note("wasm", lambda put: run_program(src, GRANT, output=put, engine="wasm"))
    if native and NATIVE: note("native", lambda put: run_x86(module, GRANT, put))
    return out


class LanguageTests(unittest.TestCase):
    def check(self, src, want, error=None, **engines):
        for name, (lines, stopped) in every_engine(src, **engines).items():
            self.assertEqual([str(x) for x in lines], want, (name, src, stopped))
            if error is None: self.assertIsNone(stopped, (name, src))
            elif name != "interp": self.assertIn(error, stopped or "", (name, src))
            else: self.assertIsNotNone(stopped, (name, src))

    def test_whole_division_rounds_down_like_python(self):
        rng, pairs = random.Random(3), [(7, 2), (-7, 2), (7, -2), (-7, -2), (6, 3), (-6, 3), (0, 5), (9223372036854775807, 1), (-9223372036854775807, 3), (1, 9223372036854775807)]
        pairs += [(rng.randint(-10 ** 18, 10 ** 18), rng.choice([-1, 1]) * rng.randint(1, 10 ** rng.randint(1, 18))) for _ in range(30)]
        src = "fn b(a: tam, c: tam): tam\n  döndür a // c\nson\n" + "".join(f"yazdır(b({a}, {c}))\n" for a, c in pairs) + "yazdır(17 // 5 * 2 + 17 % 5)\n"
        self.check(src, [str(a // c) for a, c in pairs] + ["8"])

    def test_whole_division_traps(self):
        self.check("let a = 5\nlet b = 0\nyazdır(a // b)\n", [], "Sıfıra bölme")
        self.check("let a = -9223372036854775807 - 1\nlet b = -1\nyazdır(1)\nyazdır(a // b)\n", ["1"], "taşma")

    def test_slash_on_whole_numbers_says_what_to_write(self):
        for engine in ("interp", "vm"):
            with self.assertRaisesRegex(CANError, r"//"):
                run_program("yazdır(7 / 2)\n", GRANT, output=lambda s: None, engine=engine)
        with self.assertRaises(CANError):
            run_program("yazdır(7.0 // 2.0)\n", GRANT, output=lambda s: None)

    DEEP = """kayıt Can
  x: tam
  ad: metin
son
kayıt Oyun
  baş: Can
  hepsi: liste[Can]
  harita: liste[liste[tam]]
son
"""

    def test_assignments_several_levels_deep(self):
        self.check(self.DEEP + """let o = Oyun(Can(1, "a"), [Can(2, "b"), Can(3, "c")], [[0, 0], [0, 0]])
let eski = o
let i = 0
iken i < 2
  o.hepsi[i].x = o.hepsi[i].x * 10
  o.harita[i][1 - i] = i + 5
  i = i + 1
son
o.baş.x = 7
yazdır(o.hepsi)
yazdır(o.harita)
yazdır(eski.hepsi)
let h = o.harita
h[1][0] = h[1][0] + 1
yazdır(h)
let l = o.hepsi
l[1].ad = "yeni" + l[0].ad
yazdır(l[1].ad)
fn değiştir(k: liste[Can], n: tam): liste[Can]
  k[n].x = 0 - n
  döndür k
son
yazdır(değiştir(l, 1)[1].x)
""", ["[Can(x: 20, ad: 'b'), Can(x: 30, ad: 'c')]", "[[0, 5], [6, 0]]", "[Can(x: 2, ad: 'b'), Can(x: 3, ad: 'c')]", "[[0, 5], [7, 0]]", "yenib", "-1"])
        self.check('let s = {"a": [1, 2]}\ns["a"][1] = 9\nyazdır(s)\n', ["{'a': [1, 9]}"])

    def test_an_index_is_worked_out_once(self):
        self.check("""fn sıra(n: tam): tam
  yazdır(n)
  döndür n
son
let m = [[1, 2], [3, 4]]
m[sıra(1)][sıra(0)] = sıra(9)
yazdır(m)
""", ["1", "0", "9", "[[1, 2], [9, 4]]"])

    def test_deep_assignment_errors(self):
        self.check("let m = [[1], [2]]\nm[1][3] = 5\n", [], "Liste indeksi sınır dışı")
        with self.assertRaisesRegex(CANError, "2. satır, 1. sütun"): run_program("let m = [[1]]\nm[0][0] = \"a\"\n", GRANT, output=lambda s: None, engine="vm")
        for src in ("let m = [[1]]\nm[0][0]\n", "let m = [[1]]\nm[0].\n", self.DEEP + 'let l = [Can(1, "a")]\nl[0].yok = 5\n'):
            for engine in ("interp", "vm"):
                with self.assertRaises(CANError, msg=src): run_program(src, GRANT, output=lambda s: None, engine=engine)

    def test_text_slices(self):
        text, lines, want = "Merhaba çığ 😀!", [], []
        n = len(text)
        for a in (None, 0, 1, 7, n - 1, n, n + 5):
            for b in (None, 0, 1, 8, n, n + 9):
                lines.append(f"yazdır(m[{'' if a is None else a}:{'' if b is None else b}] + \"|\")"); want.append(text[a:b] + "|")
        self.check(f'let m = "{text}"\n' + "\n".join(lines) + "\n", want)

    def test_list_slices(self):
        src = ("let xs = [1, 2, 3, 4, 5]\nlet ys = xs[1:4]\nys[0] = 9\nyazdır(ys)\nyazdır(xs)\nyazdır(xs[:2])\nyazdır(xs[3:])\nyazdır(xs[4:2])\nyazdır(xs[9:])\n"
               'let zs = [["a"], ["b", "c"], ["d"]]\nyazdır(zs[1:])\nyazdır(zs[1:][0][1][0:1])\nyazdır(uzunluk(zs[:0]))\n')
        self.check(src, ["[9, 3, 4]", "[1, 2, 3, 4, 5]", "[1, 2]", "[4, 5]", "[]", "[]", "[['b', 'c'], ['d']]", "c", "0"], wasm=False)

    def test_slice_errors(self):
        self.check('let i = -3\nlet m = "abc"\nyazdır(m[i:])\n', [], "-3")
        self.check('let i = -1\nlet xs = [1]\nyazdır(xs[0:i])\n', [], "-1", wasm=False)
        for bad in ("yazdır(5[1:2])\n", 'yazdır("abc"["a":2])\n', 'let s = {"a": 1}\nyazdır(s[0:1])\n'):
            for engine in ("interp", "vm"):
                with self.assertRaises(CANError): run_program(bad, GRANT, output=lambda s: None, engine=engine)

    def test_right_side_of_and_or_runs_only_when_needed(self):
        src = ('let xs = [1, 2]\nlet i = 5\nlet z = 0\nlet big = 9223372036854775807\neğer i < uzunluk(xs) ve xs[i] > 0\n  yazdır("yanlış")\nson\neğer i > 3 veya xs[i] == 1\n  yazdır("a")\nson\n'
               'eğer z != 0 ve 10 % z == 1\n  yazdır("yanlış")\nson\neğer z == 0 veya 10 // z == 1\n  yazdır("b")\nson\neğer z == 1 ve big + 1 > 0\n  yazdır("yanlış")\nson\n'
               'let s = {"k": 1}\neğer anahtar_var(s, "yok") ve s["yok"] == 1\n  yazdır("yanlış")\nson\nyazdır(doğru veya xs[9] == 1)\nyazdır(i < 2 ve (xs[i] == 1 veya xs[i + 1] == 2))\n')
        self.check(src, ["a", "b", "True", "False"])

    def test_empty_lists_take_their_type_from_the_context(self):
        src = ("kayıt Kutu\n  ad: metin\n  içi: liste[tam]\nson\nfn yok(): liste[metin]\n  döndür []\nson\nfn say(xs: liste[liste[tam]]): tam\n  döndür uzunluk(xs)\nson\n"
               'let a: liste[tam] = []\na = liste_ekle(a, 3)\nyazdır(a)\na = []\nyazdır(a)\nyazdır(yok())\nyazdır(say([]))\nyazdır(say([[], [1]]))\nlet k = Kutu("x", [])\nyazdır(k)\n'
               'let s: sözlük[metin, liste[tam]] = {}\ns["a"] = []\nyazdır(s)\nlet ks: liste[Kutu] = []\nks = liste_ekle(ks, k)\nyazdır(uzunluk(ks))\n')
        want = ["[3]", "[]", "[]", "0", "2", "Kutu(ad: 'x', içi: [])", "{'a': []}", "1"]
        self.check(src, want, wasm=False, native=False)
        self.assertEqual(run_program(src, GRANT, output=lambda s: None), "vm")                  # not the slow interpreter any more
        self.check("fn f(): liste[tam]\n  döndür []\nson\nlet a: liste[metin] = []\na = liste_ekle(a, \"x\")\nyazdır(a)\nyazdır(f())\n", ["['x']", "[]"], wasm=False)

    def test_an_empty_list_without_a_type_still_runs(self):
        out = []
        self.assertEqual(run_program("yazdır([])\n", GRANT, output=out.append), "interp")
        self.assertEqual(out, ["[]"])

    def test_the_libraries_that_returned_empty_lists_now_reach_the_vm(self):
        for name in ("cizge", "dogrusal", "karar", "metin_ai"):
            self.assertEqual(run_program(f'içe_aktar "std/{name}.can"\nyazdır(1)\n', GRANT, output=lambda s: None, root=ROOT), "vm", name)

    def test_the_same_helper_in_two_libraries(self):
        out = []
        run_program('içe_aktar "std/oyun.can"\niçe_aktar "std/matematik.can"\nyazdır(sinirla(9, 1, 5))\n', GRANT, output=out.append, root=ROOT)
        self.assertEqual(out, ["5"])
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.can").write_text("fn f(x: tam): tam\n  döndür x + 1\nson\n", encoding="utf-8")
            Path(d, "b.can").write_text("fn f(x: tam): tam\n  döndür x + 2\nson\n", encoding="utf-8")
            with self.assertRaisesRegex(CANError, "iki kez"):                                    # different bodies: still an error
                run_program('içe_aktar "a.can"\niçe_aktar "b.can"\nyazdır(f(1))\n', GRANT, output=out.append, root=d)


class CommandLineTests(unittest.TestCase):
    def test_an_empty_first_line_counts(self):
        from can.sinama import _fark
        self.assertIsNone(_fark("\nTrue\n", "\nTrue", None))
        self.assertIsNotNone(_fark("True\n", "\nTrue", None))
        self.assertIsNone(_fark("HATA: x\n", "", "x"))

    def can(self, *args, cwd=ROOT):
        return subprocess.run([sys.executable, "-m", "can", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=120,
                              env={**os.environ, "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"})

    def test_a_long_loop_finishes_and_an_endless_one_stops(self):
        with tempfile.TemporaryDirectory() as d:
            uzun, sonsuz = Path(d, "uzun.can"), Path(d, "sonsuz.can")
            uzun.write_text("let t = 0\nlet i = 0\niken i < 2000000\n  i = i + 1\n  t = t + i % 3\nson\nyazdır(t)\n", encoding="utf-8")
            sonsuz.write_text("iken doğru\nson\n", encoding="utf-8")
            r = self.can(str(uzun))
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "2000001"), r.stderr)
            self.assertIn("bütçesi", self.can(str(sonsuz)).stderr)

    def test_a_stop_names_its_line_and_says_what_to_check(self):
        cases = [('let xs = [1]\nlet i = 1\n\nyazdır(xs[i])\n', "4. satır: Liste indeksi sınır dışı: 1", "uzunluk"),
                 ('fn f(a: tam): tam\n  let b = a - 1\n  döndür 10 // b\nson\nyazdır(1)\nyazdır(f(1))\n', "3. satır: Sıfıra bölme.", ""),
                 ('iken doğru\nson\n', "1. satır: İşlem bütçesi aşıldı.", "bitmiyor"),
                 ('içe_aktar "std/liste.can"\nlet xs = [3]\nyazdır(liste_sil_yer(liste_yap(0, 0), 0))\nyazdır(liste_en_buyuk(liste_yap(0, 0)))\n', "4. satır: liste_en_buyuk içinde: ", "uzunluk"),
                 ('yazdır("a" + 1)\n', "1. satır", "metin_yap")]
        with tempfile.TemporaryDirectory() as d:
            for n, (source, message, hint) in enumerate(cases):
                p = Path(d, f"p{n}.can"); p.write_text(source, encoding="utf-8")
                err = self.can(str(p)).stderr
                self.assertIn("CAN Hatası: " + message, err); self.assertIn(hint, err, source)

    def test_can_test(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "topla.can").write_text("fn topla(a: tam, b: tam): tam\n  döndür a + b\nson\n", encoding="utf-8")
            Path(d, "topla_test.can").write_text('içe_aktar "topla.can"\nfn test_iki(): mantıksal\n  döndür topla(1, 1) == 2\nson\nfn test_kotu(): mantıksal\n  döndür topla(1, 1) == 3\nson\n'
                                                 "fn test_patlar(): mantıksal\n  let xs = [1]\n  döndür xs[topla(1, 1)] == 0\nson\nfn yardimci(): tam\n  döndür 1\nson\n", encoding="utf-8")
            Path(d, "belge.md").write_text('# x\n```can\nyazdır("çok " + metin_yap(2))\n```\n\n```text\nçok 2\n```\n```can\nyazdır(1)\n```\n```text\n2\n```\n```can\nyazdır(3)\n```\n', encoding="utf-8")
            Path(d, "soru.can").write_text("let a = tam_oku()\nyazdır(a * 2)\n", encoding="utf-8")
            Path(d, "soru.girdi").write_text("21\n", encoding="utf-8"); Path(d, "soru.beklenen").write_text("42\n", encoding="utf-8")
            r = self.can("test", ".", cwd=d)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("3 geçti, 3 kaldı", r.stdout)
            for text in ("topla_test.can test_kotu", "Liste indeksi", "belge.md", "beklenen", "2"): self.assertIn(text, r.stdout)
            self.assertNotIn("yardimci", r.stdout)
            r = self.can("test", "soru.can", cwd=d)
            self.assertEqual((r.returncode, r.stdout.strip().splitlines()[-1]), (0, "1 geçti, 0 kaldı"), r.stderr)
            self.assertEqual(self.can("test", "yok.can", cwd=d).returncode, 2)


if __name__ == "__main__":
    unittest.main()
