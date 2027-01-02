"""can pencere + std/pencere.can (2.18.2, decision 0128). Tk penceresi bu sandbox'ta denenemez; çekirdek mantık ve CLI sınanır."""
import subprocess, sys, tempfile, unittest
from pathlib import Path
from can import pencere
from can.errors import CANError
KOK = Path(__file__).resolve().parent.parent
ORNEK = KOK / "examples" / "pencere"


def prog(ad, izin=("console.write",), kok=None):
    y = ORNEK / ad
    return pencere.PencereProgram(y.read_text(encoding="utf-8"), kok or y.parent, frozenset(izin))


class ParseTests(unittest.TestCase):
    def test_all_widgets(self):
        w = pencere.parse_ui("baslik|Merhaba\nyazi|a|b\ngirdi|ad|Adın|Can\nalan|n|Not|x\ndugme|ok|Tamam\nliste|r|Renk|a;b;c|b\nayirici|\n")
        self.assertEqual([x["tur"] for x in w], ["baslik", "yazi", "girdi", "alan", "dugme", "liste", "ayirici"])
        self.assertEqual(w[1]["metin"], "a|b")
        self.assertEqual(w[5]["ogeler"], ["a", "b", "c"])
        self.assertEqual(w[5]["secili"], "b")

    def test_bad_input(self):
        for kotu in ("kutu|x", "dugme|ad", "girdi|a b|E|x", "girdi|a|E|x\ngirdi|a|E|y", "dugme|1|x"):
            with self.subTest(kotu=kotu):
                with self.assertRaises(CANError):
                    pencere.parse_ui(kotu)

    def test_too_many(self):
        with self.assertRaises(CANError):
            pencere.parse_ui("yazi|x\n" * 201)

    def test_values_escape(self):
        self.assertEqual(pencere.degerler_metni({"a": "x&y=z+1\nç"}), "a=x%26y%3Dz%2B1%0Aç")


class ProgramTests(unittest.TestCase):
    def test_counter(self):
        p = prog("sayac.can")
        self.assertIn("Değer: 0", pencere.yazdir_ui(p.arayuz("")))
        d = ""
        for ad in ("art", "art", "art", "azal"):
            d = p.olay(ad, {}, d)
        self.assertEqual(d, "2")
        self.assertIn("Değer: 2", pencere.yazdir_ui(p.arayuz(d)))
        self.assertEqual(p.olay("sifirla", {}, d), "0")

    def test_calculator(self):
        p = prog("hesap.can")
        self.assertEqual(p.olay("hesapla", {"a": "6", "b": "7", "islem": "*"}, ""), "42")
        self.assertEqual(p.olay("hesapla", {"a": "6", "b": "7", "islem": "-"}, ""), "-1")

    def test_notes_need_permission_and_save(self):
        with tempfile.TemporaryDirectory() as d:
            izin = ("console.write", "filesystem.read", "filesystem.write", "filesystem.list")
            p = prog("notlar.can", izin, Path(d))
            self.assertEqual(p.olay("kaydet", {"not": "merhaba ç & a=b"}, ""), "Kaydedildi.")
            self.assertIn("merhaba ç & a=b", pencere.yazdir_ui(p.arayuz("")))
            with self.assertRaises(CANError):
                prog("notlar.can", ("console.write",), Path(d)).arayuz("")

    def test_missing_functions_and_bad_event_name(self):
        p = pencere.PencereProgram('yazdır("x")\n', KOK)
        with self.assertRaises(CANError):
            p.arayuz("")
        with self.assertRaises(CANError):
            prog("sayac.can").olay("x; y", {}, "")

    def test_state_with_quotes_and_unicode(self):
        p = pencere.PencereProgram('fn arayuz(d: metin): metin\n    döndür "yazi|" + d\nson\nfn olay(a: metin, v: metin, d: metin): metin\n    döndür d + a\nson\n', KOK)
        self.assertEqual(p.olay("ek", {}, 'tır"nak\\ç'), 'tır"nak\\çek')


class CliTests(unittest.TestCase):
    def test_cli(self):
        r = subprocess.run([sys.executable, "-m", "can", "pencere", str(ORNEK / "sayac.can"), "--tikla", "art", "--durum", "9"],
                           cwd=KOK, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Değer: 10", r.stdout)


class TuvalTests(unittest.TestCase):
    """2.18.4: tuval, zaman, klavye öğeleri ve çizim/oyun kütüphaneleri."""

    def test_canvas_parse(self):
        w = pencere.parse_ui("tuval|t|200|100|dikdortgen 0 0 10 10 red;yazi 5 5 #ff0000 Merhaba dünya;daire 50 50 5 blue;cizgi 0 0 5 5 black\nzaman|100\nklavye|")
        t = w[0]
        self.assertEqual((t["gen"], t["yuk"], len(t["komutlar"])), (200, 100, 4))
        self.assertEqual(t["komutlar"][1]["metin"], "Merhaba dünya")
        self.assertEqual((w[1]["tur"], w[1]["ms"], w[2]["tur"]), ("zaman", 100, "klavye"))

    def test_canvas_rejects_bad_input(self):
        for kotu in ("tuval|t|200|100|kare 1 2 red", "tuval|t|5|100|", "tuval|t|2000|100|", "tuval|t|a|100|", "zaman|10", "zaman|x",
                     "tuval|t|200|100|daire 1 x 3 red", "tuval|t|200|100|daire 99999 1 3 red", "tuval|t|200|100|daire 1 2 3 not;color",
                     "tuval|t|200|100|daire 1 2 3 red extra"):
            with self.subTest(kotu=kotu):
                with self.assertRaises(CANError):
                    pencere.parse_ui(kotu.replace("\\n", "\n"))

    def test_too_many_commands(self):
        with self.assertRaises(CANError):
            pencere.parse_ui("tuval|t|200|100|" + "daire 1 1 1 red;" * 2001)

    def test_bundled_games_play(self):
        p = prog("11_ok_tuslari_oyunu.can")
        d = ""
        for _ in range(3):
            d = p.olay("tik", {}, d)
        d = p.olay("tus", {"tus": "Right"}, d)
        self.assertIn("x=32", d)
        self.assertIn("klavye", pencere.yazdir_ui(p.arayuz(d)))
        y = prog("10_yakala_oyunu.can")
        self.assertEqual(y.olay("tik", {}, "puan=2"), "puan=2")          # tuval dışı olay durumu bozmaz
        self.assertIn("puan=1", y.olay("sahne", {"x": "110", "y": "90"}, ""))
        self.assertEqual(y.olay("sahne", {"x": "0", "y": "0"}, "x=100;y=80;puan=4"), "x=100;y=80;puan=4")

    def test_example_games_open_and_play(self):
        # bu örneklerde arayuz yok: olay görünümü ve "DURUM:" satırından sonra yeni durumu birlikte verir (karar 0142)
        tuslar = {"uzay": ("Left", "gx=124"), "tetris": ("Left", None), "platform": ("Right", None), "zindan": ("Right", None), "yilan": ("Down", None)}
        for ad in (*tuslar, "ciftlik", "butce", "kelime"):
            with self.subTest(oyun=ad):
                yol = KOK / "examples" / f"ornek_{ad}.can"
                p = pencere.PencereProgram(yol.read_text(encoding="utf-8"), yol.parent)
                ilk = p.arayuz("")
                self.assertEqual(ilk[0]["tur"], "baslik")
                self.assertNotIn("DURUM", pencere.yazdir_ui(ilk))
                if ad not in tuslar: continue
                tus, beklenen = tuslar[ad]
                d1 = p.olay("tik", {}, "")
                g1 = p.arayuz(d1)
                d2 = p.olay("tus", {"tus": tus}, d1)
                self.assertNotEqual(d1, d2)
                if beklenen: self.assertIn(beklenen, d2)
                self.assertTrue([w for w in p.arayuz(d2) if w["tur"] == "tuval"][0]["komutlar"])
                self.assertEqual(p.arayuz(d1), g1)               # son olayınki olmayan bir durum da çizilir

    def test_space_shoots_in_the_space_game(self):
        yol = KOK / "examples" / "ornek_uzay.can"
        p = pencere.PencereProgram(yol.read_text(encoding="utf-8"), yol.parent)
        self.assertIn("ma0=1", p.olay("tus", {"tus": "space"}, ""))      # Tk boşluk tuşuna "space" der

    def test_view_and_state_must_both_come_from_a_single_function_program(self):
        p = pencere.PencereProgram('fn olay(a: metin, v: metin, d: metin): metin\n    eğer a == "x"\n        döndür "yazi|durumsuz"\n    son\n'
                                   '    döndür "yazi|DURUM: " + d + "\\nDURUM:" + d + "!"\nson\nyazdır("yazi|ilk")\n', KOK)
        self.assertEqual(p.arayuz(""), [{"tur": "yazi", "metin": "ilk"}])
        self.assertEqual(p.olay("y", {}, "a"), "a!")
        self.assertEqual(p.arayuz("a!"), [{"tur": "yazi", "metin": "DURUM: a"}])
        with self.assertRaises(CANError):
            p.olay("x", {}, "")

    def test_runtime_error_becomes_canerror(self):
        p = pencere.PencereProgram('fn arayuz(d: metin): metin\n    döndür "yazi|" + d\nson\nfn olay(a: metin, v: metin, d: metin): metin\n    döndür metin_yap(tam_sayı(d))\nson\n', KOK)
        with self.assertRaises(CANError):
            p.olay("x", {}, "abc")
