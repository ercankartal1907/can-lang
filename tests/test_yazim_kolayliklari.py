"""Shorter ways to write common things (2.18.19, decision 0146): `x += 1`, `yoksa eğer`, f"...", `her i içinde 0:5`, `yazdır(a, b)`.
All of them were syntax errors before, so no older program changes its meaning."""
import unittest

from can.engine import run_program
from can.errors import CANError
from can.yardimci import kontrol_metni
from tests import test_dil_eksikleri as dil

GRANT = dil.GRANT


class ShortFormTests(unittest.TestCase):
    check = dil.LanguageTests.check

    def test_change_in_place(self):
        self.check("""let x = 10
x += 5
x -= 3
x *= 4
x //= 5
x %= 7
yazdır(x)
let y = 1.5
y /= 0.5
yazdır(y)
let s = "a"
s += "b" + "c"
yazdır(s)
let l = [1, 2, 3]
l[1] += 40
l[uzunluk(l) - 1] *= 2
yazdır(l)
""", ["2", "3.0", "abc", "[1, 42, 6]"])

    def test_change_in_place_deep(self):
        self.check("""kayıt Can
  x: tam
  l: liste[tam]
son
fn sıra(): tam
  yazdır("bir kez")
  döndür 1
son
let o = Can(1, [5, 6])
o.x += 1
o.l[1] -= 7
yazdır(o)
let h = [o, o]
h[sıra()].x *= 10
h[0].l[0] += h[1].x
yazdır(h)
""", ["Can(x: 2, l: [5, -1])", "bir kez", "[Can(x: 2, l: [25, -1]), Can(x: 20, l: [5, -1])]"])

    def test_else_if_needs_one_end(self):
        src = """fn not_(p: tam): metin
  eğer p >= 85
    döndür "pekiyi"
  yoksa eğer p >= 70
    döndür "iyi"
  elif p >= 50
    döndür "geçer"
  değilse
    döndür "kaldı"
  son
son
her p içinde [90, 70, 55, 10]
  yazdır(not_(p))
son
eğer yanlış
  yazdır("a")
yoksa eğer yanlış
  yazdır("b")
son
eğer yanlış
  yazdır("c")
değilse eğer doğru
  yazdır("eski yazım")
son
son
let elif = 3
eğer doğru
  elif = 4
son
yazdır(elif)
"""
        self.check(src, ["pekiyi", "iyi", "geçer", "kaldı", "eski yazım", "4"])

    def test_text_with_values(self):
        self.check("""let ad = "Çınar"
let p = 3
let l = [1, 2]
yazdır(f"{ad}: {p + 1} puan, {l[1]} {{süslü}} {l} {'iç ' + ad} {ad[0:2]}\\\\n")
yazdır(f"düz")
yazdır(f"{p}" + "!")
let f = 5
yazdır(f)
yazdır(f"{f"{p}"}" == "3")
""".replace('{f"{p}"}', "{f'{p}'}"), ["Çınar: 4 puan, 2 {süslü} [1, 2] iç Çınar Çı\\n", "düz", "3!", "5", "True"])

    def test_text_with_values_errors(self):
        for src, word in (('let a = 1\nyazdır(f"{a")\n', "2. satır"), ('yazdır(f"{}")\n', "1. satır"), ('yazdır(f"a } b")\n', "}}"), ('\nyazdır(f"{yok}")\n', "2. satır"), ('let a = 1\nyazdır(f"{a b}")\n', "2. satır")):
            with self.assertRaisesRegex(CANError, word, msg=src): run_program(src, GRANT, output=lambda s: None, engine="vm")

    def test_counting_loops(self):
        self.check("""let n = 3
her i içinde 0:n
  yazdır(i)
  n = 1
son
her i içinde 1:10:4
  eğer i == 5
    devam
  son
  yazdır(i)
son
her i içinde 3:0:-1
  yazdır(i)
son
her i içinde 5:5
  yazdır("yok")
son
for i in 0:100
  eğer i == 2
    kır
  son
  yazdır(i * 100)
son
""", [str(x) for x in (0, 1, 2, 1, 9, 3, 2, 1, 0, 100)])
        with self.assertRaisesRegex(CANError, "adım"): run_program("let a = 2\nher i içinde 0:5:a\nson\n", GRANT)
        with self.assertRaisesRegex(CANError, "adım"): run_program("her i içinde 0:5:0\nson\n", GRANT)

    def test_print_several(self):
        self.check('yazdır("Puan:", 5, 1.5, [1])\nyazdır("tek")\nprint(1, 2)\n', ["Puan: 5 1.5 [1]", "tek", "1 2"])

    def test_checker_warns_about_a_lost_result(self):
        self.assertIn("l = liste_ekle(l", kontrol_metni("let l = [1]\nliste_ekle(l, 5)\nyazdır(l)\n"))
        self.assertIn("yolunda", kontrol_metni("let l = [1]\nl = liste_ekle(l, 5)\nyazdır(l)\n"))
        self.assertIn("yolunda", kontrol_metni('let a = 2\nyazdır(f"{a}")\n'))


if __name__ == "__main__":
    unittest.main()
