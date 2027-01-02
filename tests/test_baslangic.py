"""2.18.3, decision 0129: paket bütünlüğü, Studio başlangıç örneği, hazır örnekler ve klavye girdisi."""
import subprocess, sys, tempfile, unittest
from pathlib import Path
from can import studio_core

KOK = Path(__file__).resolve().parent.parent


class PaketTests(unittest.TestCase):
    def test_no_stray_python_at_the_root(self):
        self.assertEqual(sorted(p.name for p in KOK.glob("*.py")), [], "kök dizinde .py olmamalı (can/ ya da tests/ içinde olmalı)")

    def test_can_yeni_runs_from_an_unpacked_tree(self):
        with tempfile.TemporaryDirectory() as d:
            import os
            env = dict(os.environ, PYTHONPATH=str(KOK))
            r = subprocess.run([sys.executable, "-m", "can", "yeni", "oyun", "x"], cwd=d, env=env, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            self.assertTrue(any(Path(d, "x").iterdir()))


class StudioTests(unittest.TestCase):
    def calistir(self, kaynak, cevaplar=(), grants=frozenset()):
        cikti, sorular = [], []
        it = iter(cevaplar)
        studio_core.run_source(kaynak, grants, output=cikti.append, reader=lambda: next(it), prompt_sink=sorular.append)
        return cikti, sorular

    def test_starting_example_works_and_asks_a_name(self):
        cikti, sorular = self.calistir(studio_core.BASLANGIC, ["Can"])
        self.assertEqual(cikti, ["Merhaba Can!"])
        self.assertEqual(sorular, ["Adın ne? "])
        self.assertNotIn("0.23", studio_core.BASLANGIC)
        self.assertFalse(any(l.startswith(" ") for l in studio_core.BASLANGIC.splitlines()))

    def test_printing_needs_no_manual_permission_but_files_still_do(self):
        cikti, _ = self.calistir('yazdır("a")')
        self.assertEqual(cikti, ["a"])
        cikti, _ = self.calistir('dosya_yaz("a", "b")')
        self.assertIn("filesystem.write", cikti[0])

    def test_all_bundled_examples_run(self):
        girdiler = {"02_isim_sor.can": ["Ayşe"], "03_toplama.can": ["3", "4"], "05_yas_kontrol.can": ["10"],
                    "08_tahmin_oyunu.can": [str(i) for i in range(1, 21)]}
        liste = studio_core.ornekler()
        self.assertGreaterEqual(len(liste), 8)
        for gorunen, dosya in liste:
            with self.subTest(dosya=dosya):
                kaynak = studio_core.ornek_oku(dosya)
                if studio_core.pencere_programi_mi(kaynak):  # pencere programı: görünüm kurulabilmeli, olay çalışmalı
                    from can import pencere
                    p = pencere.PencereProgram(kaynak, studio_core.ORNEK_KLASORU, frozenset({"console.write"}))
                    self.assertTrue(p.arayuz(""), dosya)
                    p.olay("tik", {}, "")
                    continue
                cikti, _ = self.calistir(kaynak, girdiler.get(dosya, []))
                self.assertTrue(cikti, dosya)
                self.assertFalse(any(c.startswith("HATA") for c in cikti), (dosya, cikti))

    def test_example_names_cannot_escape_the_folder(self):
        for kotu in ("../studio.py", "../../etc/passwd", "x.txt"):
            with self.assertRaises((ValueError, OSError)):
                studio_core.ornek_oku(kotu)

    def test_cancelled_input_stops_with_a_message(self):
        def iptal():
            from can.errors import CANError
            raise CANError("Girdi iptal edildi.")
        cikti = []
        studio_core.run_source('let a = istem("x")\nyazdır(a)', output=cikti.append, reader=iptal, prompt_sink=lambda t: None)
        self.assertIn("Girdi iptal edildi", cikti[0])


class CanliAlanTests(unittest.TestCase):
    """2.18.4: renklendirme, hata satırı, kütüphane ekleme, pencere programı algısı (decision 0130)."""

    def test_highlight(self):
        src = '# n\nfn f(a: tam): tam\n    döndür a # x\nson\nyazdır("a\\"b", 3.5)\n'
        t = {(k, l): (b, s) for k, l, b, s in studio_core.renklendir(src)}
        self.assertEqual(t[("yorum", 1)], (0, 3))
        self.assertEqual(t[("fn_adi", 2)], (3, 4))
        self.assertIn(("metin", 5), t)
        self.assertEqual(t[("sayi", 5)][1] - t[("sayi", 5)][0], 3)

    def test_highlight_survives_bad_text_and_is_capped(self):
        studio_core.renklendir('let x = "açık\n@@@ $$$\n')
        uzun = "yazdır(1)\n" * 5000
        self.assertLessEqual(max(l for _, l, _, _ in studio_core.renklendir(uzun)), studio_core.MAX_RENKLENDIRME_SATIRI)

    def test_error_line(self):
        self.assertEqual(studio_core.hata_satiri("HATA: CAN Hatası: 7. satır, 3. sütun: x"), 7)
        self.assertIsNone(studio_core.hata_satiri("HATA: başka"))
        self.assertIsNone(studio_core.hata_satiri(None))

    def test_window_program_detection(self):
        self.assertTrue(studio_core.pencere_programi_mi("fn arayuz(d: metin): metin\n    döndür d\nson\nfn olay(a: metin, v: metin, d: metin): metin\n    döndür d\nson\n"))
        self.assertFalse(studio_core.pencere_programi_mi("fn arayuz(d: metin): metin\n    döndür d\nson\n"))
        self.assertFalse(studio_core.pencere_programi_mi('yazdır("fn olay(")'))
        olay = 'fn olay(a: metin, v: metin, d: metin): metin\n    döndür "yazi|x{}" + d\nson\n'
        self.assertTrue(studio_core.pencere_programi_mi(olay.format("\\nDURUM:")))    # tek işlevli biçim (karar 0142)
        self.assertFalse(studio_core.pencere_programi_mi(olay.format("")))

    def test_library_browser(self):
        hepsi = studio_core.kutuphane_ogeleri()
        self.assertGreater(len(hepsi), 150)
        self.assertTrue(studio_core.kutuphane_ogeleri("ZAR"))  # büyük/küçük harf önemsiz
        self.assertEqual(studio_core.kutuphane_ogeleri("xqzvwk"), [])
        o = studio_core.kutuphane_ogeleri("oyun_sayi")[0]
        kaynak, ornek = studio_core.ekle("# başlık\nyazdır(1)\n", o)
        self.assertEqual(kaynak.splitlines()[:2], ["# başlık", 'içe_aktar "std/oyun.can"'])
        self.assertEqual(studio_core.ekle(kaynak, o)[0], kaynak)  # ikinci kez içe_aktar eklenmez
        cikti, _ = StudioTests.calistir(self, kaynak + ornek)
        self.assertEqual(cikti[-1], "5")

    def test_every_library_item_inserts_valid_code(self):
        for o in studio_core.kutuphane_ogeleri():
            if o.izin:
                continue
            with self.subTest(oge=o.ad):
                kaynak, ornek = studio_core.ekle("", o)
                cikti = []
                studio_core.run_source(kaynak + ornek, output=cikti.append)
                self.assertFalse(any(c.startswith("HATA") for c in cikti), (o.ad, cikti))


class TurkceAdlarTests(unittest.TestCase):
    def test_example_menu_has_turkish_letters(self):
        adlar = [g for g, _ in studio_core.ornekler()]
        for beklenen in ("2. İsim sor", "4. Döngü", "5. Yaş kontrol", "9. Çizim", "11. Ok tuşları oyunu"):
            self.assertIn(beklenen, adlar)
        self.assertEqual(len(adlar), len(studio_core.ORNEK_ADLARI))

    def test_game_over_message_is_short(self):
        from can import pencere
        k = studio_core.ornek_oku("11_ok_tuslari_oyunu.can")
        p = pencere.PencereProgram(k, studio_core.ORNEK_KLASORU, frozenset({"console.write"}))
        for w in p.arayuz("x=20;y=20;ex=250;ey=150;puan=7;bitti=1"):
            if w["tur"] == "yazi":
                self.assertLessEqual(len(w["metin"]), 28, w["metin"])
