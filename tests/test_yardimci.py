"""CAN yardımcısı ve standart kütüphane (2.7.0, decision 0104)."""
import tempfile
import unittest
from pathlib import Path

from can import yardimci

STD = ["matematik", "metin", "liste", "ondalik", "web", "tarih", "json", "yapay", "dosya", "pencere", "cizim", "oyun", "sayi"]
PROGRAM = '''içe_aktar "std/matematik.can"
içe_aktar "std/metin.can"
içe_aktar "std/liste.can"
yazdır(mutlak(-7))
yazdır(kuvvet(2, 10))
yazdır(faktoriyel(10))
yazdır(ebob(12, 18))
yazdır(ekok(4, 6))
yazdır(asal_mi(97))
yazdır(asal_mi(91))
yazdır(fibonacci(20))
yazdır(karekok(50))
yazdır(basamak_toplami(12345))
yazdır(sayi_ters(1230))
yazdır(ters_metin("kalem"))
yazdır(palindrom_mu("kayak"))
yazdır(tekrarla("ab", 3))
yazdır(sol_doldur("7", 3, "0"))
yazdır(kelime_say("merhaba  güzel dünya"))
yazdır(sesli_say("merhaba"))
yazdır(ilk_harf_buyuk("ankara"))
yazdır(say_metin_icinde("abababa", "aba"))
yazdır(liste_topla([1, 2, 3, 4]))
yazdır(liste_ortalama([1, 2, 3, 4]))
yazdır(liste_en_buyuk([3, 9, 2]))
yazdır(liste_ara([5, 6, 7], 7))
yazdır(liste_sirala([5, 2, 9, 1]))
yazdır(liste_ters([1, 2, 3]))
yazdır(liste_sirali_mi([1, 2, 3]))
'''
BEKLENEN = ["7", "1024", "3628800", "6", "12", "True", "False", "6765", "7", "15", "321", "melak", "True", "ababab",
            "007", "3", "3", "Ankara", "3", "10", "2.5", "9", "2", "[1, 2, 5, 9]", "[3, 2, 1]", "True"]


class StdlibTests(unittest.TestCase):
    def test_every_stdlib_file_ships(self):
        for ad in STD:
            self.assertTrue((yardimci.STDLIB_DIR / f"{ad}.can").is_file(), ad)

    def test_stdlib_runs_the_same_on_interpreter_and_vm(self):
        import subprocess, sys
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "p.can"
            yol.write_text(PROGRAM, encoding="utf-8")
            kok = Path(__file__).resolve().parent.parent
            for engine in ("interp", "vm"):
                r = subprocess.run([sys.executable, "-m", "can", str(yol), "--engine", engine], cwd=kok,
                                   capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(r.stdout.split(), " ".join(BEKLENEN).split(), engine)

    def test_unknown_std_file_is_a_clear_error(self):
        import subprocess, sys
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "p.can"
            yol.write_text('içe_aktar "std/yok.can"\n', encoding="utf-8")
            r = subprocess.run([sys.executable, "-m", "can", str(yol)], cwd=Path(__file__).resolve().parent.parent,
                               capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("standart kütüphane", r.stderr + r.stdout)

    def test_std_path_cannot_escape(self):
        import subprocess, sys
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "p.can"
            yol.write_text('içe_aktar "std/../cli.py"\n', encoding="utf-8")
            r = subprocess.run([sys.executable, "-m", "can", str(yol)], cwd=Path(__file__).resolve().parent.parent,
                               capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(r.returncode, 0)


class OnerTests(unittest.TestCase):
    def en_iyi(self, istek):
        return yardimci.oner(istek)[0].oge.ad

    def test_intents(self):
        self.assertEqual(self.en_iyi("asal sayıları bul"), "tarif: asal sayıları bul")
        self.assertEqual(self.en_iyi("listeyi küçükten büyüğe sırala"), "tarif: listeyi sırala")
        self.assertEqual(self.en_iyi("dosyaya kaydetmek istiyorum"), "tarif: dosyaya kaydet ve oku")
        self.assertEqual(self.en_iyi("kullanıcıdan isim al"), "tarif: kullanıcıdan isim al")
        self.assertIn("tarif: faktöriyel hesapla", [p.oge.ad for p in yardimci.oner("faktöriyel", 2)])
        self.assertEqual(self.en_iyi("metni büyük harf yap"), "büyük_harf")
        self.assertEqual(self.en_iyi("sort a list"), "tarif: listeyi sırala")
        self.assertEqual(self.en_iyi("ekrana yaz"), "tarif: ekrana yazdır")

    def test_suggestion_names_import_and_permission(self):
        metin = yardimci.oner_metni("dosyaya kaydet")
        self.assertIn("--allow", metin)
        self.assertIn('içe_aktar "std/matematik.can"', yardimci.oner_metni("asal sayı"))

    def test_nonsense_gets_a_polite_answer(self):
        self.assertIn("anlayamadım", yardimci.oner_metni("xqzv wkj"))

    def test_every_recipe_runs(self):
        import subprocess, sys
        kok = Path(__file__).resolve().parent.parent
        for t in yardimci.TARIFLER:
            if (t.izin and "console.read" in t.izin) or "hazır proje" in t.ad or "yapay zekaya" in t.ad or "web sitesi" in t.ad or "internetten" in t.ad or "web'de" in t.ad:
                continue  # girdi bekler / sunucu gerektirir
            with self.subTest(tarif=t.ad), tempfile.TemporaryDirectory() as d:
                yol = Path(d) / "p.can"
                yol.write_text(t.ornek + "\n", encoding="utf-8")
                izin = t.izin or "console.write"
                r = subprocess.run([sys.executable, "-m", "can", str(yol), "--allow", izin, "--sandbox", d], cwd=kok,
                                   capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(r.returncode, 0, r.stderr + r.stdout)

    def test_every_library_example_is_valid(self):
        import subprocess, sys
        kok = Path(__file__).resolve().parent.parent
        for o in yardimci.KUTUPHANE:
            if o.izin == "network.connect":
                continue  # ağ ister; sahte sunucuyla tests/test_yapay_dosya.py sınar
            with self.subTest(islev=o.ad), tempfile.TemporaryDirectory() as d:
                yol = Path(d) / "p.can"
                yol.write_text(f'içe_aktar "{o.ice_aktar}"\nyazdır({o.ornek.split("#")[0].strip()})\n', encoding="utf-8")
                r = subprocess.run([sys.executable, "-m", "can", str(yol)], cwd=kok, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(r.returncode, 0, r.stderr + r.stdout)

    def test_every_library_function_is_documented(self):
        import re
        belgeli = {o.ad for o in yardimci.KUTUPHANE}
        for ad in STD:
            kaynak = (yardimci.STDLIB_DIR / f"{ad}.can").read_text(encoding="utf-8")
            for fn in re.findall(r"^fn ([^_\W]\w*)", kaynak, re.M):
                self.assertIn(fn, belgeli, f"{fn} yardımcıda tanıtılmamış")


class TamamlaKontrolTests(unittest.TestCase):
    def test_completion(self):
        self.assertIn("uzunluk", yardimci.tamamla("uz"))
        self.assertIn("liste_sirala", yardimci.tamamla("liste_s"))
        self.assertEqual(yardimci.tamamla(""), [])

    def test_typo_suggestion(self):
        mesaj = yardimci.kontrol_metni("yazdır(uzunlk([1]))\n")
        self.assertIn("uzunluk", mesaj)

    def test_missing_import_and_permission_hints(self):
        mesaj = yardimci.kontrol_metni('yazdır(asal_mi(7))\nyazdır(dosya_oku("a"))\n')
        self.assertIn('içe_aktar "std/matematik.can"', mesaj)
        self.assertIn("filesystem.read", mesaj)

    def test_clean_program_and_strings_are_quiet(self):
        kaynak = 'içe_aktar "std/matematik.can"\nfn f(x: tam): tam\n    döndür kare(x)\nson\nyazdır("uzunlk(1)")  # uzunlk(\nyazdır(f(2))\n'
        self.assertIn("yolunda", yardimci.kontrol_metni(kaynak))

    def test_every_function_of_an_imported_library_is_known(self):
        self.assertIn("yolunda", yardimci.kontrol_metni('içe_aktar "std/takvim.can"\nyazdır(takvim_ay_ekle(zaman_yap(2024, 1, 31, 0, 0, 0), 1))\n'))
        self.assertIn("tanımsız", yardimci.kontrol_metni('içe_aktar "std/takvim.can"\nyazdır(takvim_ay_ekl(0, 1))\n'))

    def test_all_stdlib_and_examples_pass_the_checker(self):
        kok = Path(__file__).resolve().parent.parent
        for yol in (kok / "examples").glob("*.can"):
            with self.subTest(dosya=yol.name):
                for no, mesaj in yardimci.kontrol(yol.read_text(encoding="utf-8")):
                    self.assertNotIn("tanımsız", mesaj, f"{yol.name}:{no} {mesaj}")


class YapayZekaTests(unittest.TestCase):
    def test_without_key_falls_back_offline(self):
        self.assertIn("ANTHROPIC_API_KEY", yardimci.yapay_zeka("asal sayı", anahtar=""))

    def test_request_shape_and_reply(self):
        gorulen = {}

        def sahte(govde):
            gorulen.update(govde)
            return {"content": [{"type": "text", "text": "```can\nyazdır(1)\n```"}]}
        cevap = yardimci.yapay_zeka("bir yazdır", anahtar="x", gonder=sahte)
        self.assertIn("yazdır(1)", cevap)
        self.assertEqual(gorulen["model"], "claude-sonnet-5-5")
        self.assertIn("std/matematik.can", gorulen["system"])
        self.assertIn("asal_mi", gorulen["system"])

    def test_network_failure_never_crashes(self):
        def bozuk(_):
            raise OSError("ağ yok")
        self.assertIn("Çevrimdışı", yardimci.yapay_zeka("sırala", anahtar="x", gonder=bozuk))


if __name__ == "__main__":
    unittest.main()


class HataIpucuTests(unittest.TestCase):
    def test_hint_function_typo(self):
        self.assertIn("uzunluk", yardimci.hata_ipucu("2. satır: Tanımsız fonksiyon: uzunlk"))

    def test_hint_variable_typo_from_source(self):
        self.assertIn("sayilar", yardimci.hata_ipucu("Tanımsız değişken: sayilr", "let sayilar = [1]\n"))

    def test_hint_missing_import_and_unrelated_error(self):
        self.assertIn('içe_aktar "std/matematik.can"', yardimci.hata_ipucu("Tanımsız fonksiyon: asal_mi"))
        self.assertEqual(yardimci.hata_ipucu("Sıfıra bölme hatası."), "")

    def test_cli_prints_hint(self):
        import subprocess, sys, tempfile
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "p.can"
            yol.write_text("yazdır(uzunlk([1]))\n", encoding="utf-8")
            r = subprocess.run([sys.executable, "-m", "can", str(yol)], cwd=Path(__file__).resolve().parent.parent,
                               capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("İpucu", r.stderr)
