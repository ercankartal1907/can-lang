"""liste_yap ve ekle: büyüyen listeler (2.8.0, decision 0105) ve yeni kütüphane işlevleri."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from can import yardimci
from can.bytecode import VM, compile_module
from can.bytecode_format import decode, encode
from can.errors import CANError
from can.ir import IREvaluator, IRRuntimeError, dumps, loads
from can.lower import LowerError, lower_source
from can.runtime import Interpreter

KOK = Path(__file__).resolve().parent.parent
SRC = """
fn kareler(n: tam): liste[tam]
    let xs: liste[tam] = liste_yap(0, 0)
    let i: tam = 1
    iken i <= n
        xs = liste_ekle(xs, i * i)
        i = i + 1
    son
    döndür xs
son
fn doldur(n: tam): liste[metin]
    let xs: liste[metin] = liste_yap(n, "-")
    xs[0] = "a"
    döndür xs
son
fn kopya(): liste[tam]
    let a = [1, 2]
    let b = liste_ekle(a, 3)
    döndür a
son
"""


def calistir(kaynak, engine):
    with tempfile.TemporaryDirectory() as d:
        yol = Path(d) / "p.can"
        yol.write_text(kaynak, encoding="utf-8")
        return subprocess.run([sys.executable, "-m", "can", str(yol), "--engine", engine], cwd=KOK,
                              capture_output=True, text=True, encoding="utf-8")


class ListeBuyutTests(unittest.TestCase):
    def test_all_engines_agree(self):
        modul = lower_source(SRC)
        ir = IREvaluator(modul)
        vm = VM(compile_module(modul))
        vm2 = VM(decode(encode(compile_module(loads(dumps(modul))))))
        for ad, args, beklenen in (("kareler", [5], [1, 4, 9, 16, 25]), ("doldur", [3], ["a", "-", "-"]),
                                   ("kopya", [], [1, 2]), ("kareler", [0], [])):
            for motor in (ir, vm, vm2):
                self.assertEqual(motor.call(ad, list(args)), beklenen, (ad, type(motor).__name__))

    def test_interpreter_and_cli(self):
        kaynak = SRC + "yazdır(kareler(4))\nyazdır(doldur(2))\nyazdır(kopya())\nyazdır(liste_yap(2, 1.5))\n"
        for motor in ("interp", "vm"):
            r = calistir(kaynak, motor)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.splitlines(), ["[1, 4, 9, 16]", "['a', '-']", "[1, 2]", "[1.5, 1.5]"])

    def test_english_aliases(self):
        r = calistir("let xs = make_list(2, 7)\nyazdır(append(xs, 8))\n", "vm")
        self.assertEqual(r.stdout.split("\n")[0], "[7, 7, 8]")

    def test_type_errors_are_reported(self):
        for kaynak in ('yazdır(liste_ekle([1], "a"))', 'yazdır(liste_ekle(3, 3))', 'yazdır(liste_yap("a", 0))'):
            for motor in ("interp", "vm"):
                with self.subTest(kaynak=kaynak, motor=motor):
                    r = calistir(kaynak + "\n", motor)
                    self.assertNotEqual(r.returncode, 0)

    def test_size_limits(self):
        r = calistir("yazdır(uzunluk(liste_yap(100000000, 0)))\n", "interp")
        self.assertNotEqual(r.returncode, 0)
        r = calistir("yazdır(uzunluk(liste_yap(100000000, 0)))\n", "vm")
        self.assertNotEqual(r.returncode, 0)
        r = calistir("yazdır(liste_yap(0 - 1, 0))\n", "vm")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("eksi", r.stderr + r.stdout)

    def test_wasm_refuses_cleanly(self):
        r = calistir("yazdır(liste_ekle([1], 2))\n", "wasm")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("desteklemiyor", r.stderr + r.stdout)

    def test_corrupt_bytecode_is_rejected(self):
        bc = compile_module(lower_source(SRC))
        sayac = 0
        for fn in bc.functions:
            for k, ins in enumerate(fn.code):
                if ins[0] == "LGROW":
                    fn.code[k] = ("LGROW", "yanlis")
                    sayac += 1
        self.assertGreater(sayac, 0)
        with self.assertRaises(Exception):
            decode(encode(bc))


LIB = '''içe_aktar "std/liste.can"
içe_aktar "std/metin.can"
içe_aktar "std/ondalik.can"
yazdır(liste_araligi(2, 6))
yazdır(liste_birlestir([1, 2], [3]))
yazdır(liste_dilim([1, 2, 3, 4], 1, 3))
yazdır(liste_tekrarsiz([1, 2, 1, 3, 2]))
yazdır(liste_sil_yer([1, 2, 3], 1))
yazdır(liste_ekle_yer([1, 2, 3], 1, 9))
yazdır(liste_topla_cift([1, 2], [10, 20]))
yazdır(liste_cift_olanlar([1, 2, 3, 4]))
yazdır(liste_kareleri([1, 2, 3]))
yazdır(kes("merhaba", 1, 4))
yazdır(metin_ara("merhaba", "ha"))
yazdır(ayir("a,b,c", ","))
yazdır(kelimeler("  bir  iki üç "))
yazdır(birlestir(["a", "b"], "-"))
yazdır(degistir("elma armut elma", "elma", "kiraz"))
yazdır(metin_liste_sirala(["z", "a", "m"]))
yazdır(en_uzun_metin(["a", "abc", "ab"]))
yazdır(harfleri("can"))
yazdır(yuvarla(2.567, 2))
yazdır(daire_alani(2.0))
yazdır(ondalik_ortalama([1.0, 2.0, 4.5]))
yazdır(ondalik_sirala([3.5, 1.5, 2.5]))
yazdır(ondalik_listesi([1, 2]))
'''
LIB_BEKLENEN = ["[2, 3, 4, 5]", "[1, 2, 3]", "[2, 3]", "[1, 2, 3]", "[1, 3]", "[1, 9, 2, 3]", "[11, 22]", "[2, 4]", "[1, 4, 9]",
                "erh", "3", "['a', 'b', 'c']", "['bir', 'iki', 'üç']", "a-b", "kiraz armut kiraz", "['a', 'm', 'z']", "abc",
                "['c', 'a', 'n']", "2.57", "12.566370614359172", "2.5", "[1.5, 2.5, 3.5]", "[1.0, 2.0]"]


class YeniKutuphaneTests(unittest.TestCase):
    def test_new_library_functions_on_both_engines(self):
        for motor in ("interp", "vm"):
            r = calistir(LIB, motor)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.splitlines(), LIB_BEKLENEN, motor)

    def test_edge_cases(self):
        r = calistir('içe_aktar "std/metin.can"\nyazdır(ayir("", ","))\nyazdır(ayir("abc", ""))\nyazdır(ayir(",a,", ","))\n'
                     'yazdır(kes("abc", 0 - 2, 9))\nyazdır(metin_ara("abc", "z"))\n', "vm")
        self.assertEqual(r.stdout.splitlines(), ["['']", "['abc']", "['', 'a', '']", "abc", "-1"])


class PlanTests(unittest.TestCase):
    def test_compound_request_is_split_into_steps(self):
        metin = yardimci.plan_metni("kullanıcıdan isim al ve ekrana yaz sonra listeyi sırala")
        self.assertIn("adımlara", metin)
        self.assertIn('içe_aktar "std/liste.can"', metin)
        self.assertIn("--allow console.read", metin)
        self.assertEqual(len(yardimci.plan("asal sayı bul ve ortalamasını hesapla")), 2)

    def test_single_request_falls_back(self):
        self.assertNotIn("adımlara", yardimci.plan_metni("asal sayıları bul"))

    def test_new_intents(self):
        self.assertEqual(yardimci.oner("listeye eleman ekle")[0].oge.ad, "liste_ekle")
        self.assertEqual(yardimci.oner("metni virgülden böl")[0].oge.ad, "tarif: metni parçala")
        self.assertEqual(yardimci.oner("dairenin alanı")[0].oge.ad, "tarif: daire alanı")


if __name__ == "__main__":
    unittest.main()
