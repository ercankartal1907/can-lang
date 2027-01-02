"""Studio belge güvenliği (2.18.6, decision 0131): açma/kaydetme/kurtarma/satır numarası, ikili_ara."""
import os, stat, tempfile, unittest
from pathlib import Path
from can import studio_core
from can.belge import Belge, BelgeHatasi, DiskteDegisti, Kurtarma, satir_numarasi


class BelgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_failed_open_changes_nothing(self):
        b = Belge("eski")
        (self.d / "ikili.can").write_bytes(b"\xff\xfe\x00bozuk")
        for yol in (self.d / "yok.can", self.d / "ikili.can", self.d):
            with self.assertRaises(BelgeHatasi):
                b.ac(yol)
            self.assertIsNone(b.yol)            # yol atanmadı: Ctrl+S dosyayı boşaltamaz
            self.assertEqual(b.kayitli, "eski")
        with self.assertRaises(BelgeHatasi):
            b.kaydet("yeni")                    # yolsuz belge sessizce hiçbir yere yazmaz

    def test_open_save_roundtrip_is_atomic_and_keeps_mode(self):
        f = self.d / "a.can"
        f.write_text("bir\n", encoding="utf-8")
        os.chmod(f, 0o640)
        b = Belge()
        self.assertEqual(b.ac(f), "bir\n")
        self.assertFalse(b.degisti_mi("bir\n"))
        self.assertTrue(b.degisti_mi("iki\n"))
        b.kaydet("iki ç\n")
        self.assertEqual(f.read_text(encoding="utf-8"), "iki ç\n")
        self.assertEqual(stat.S_IMODE(f.stat().st_mode), 0o640)
        self.assertEqual([p.name for p in self.d.iterdir()], ["a.can"])  # geçici dosya kalmadı
        self.assertFalse(b.degisti_mi("iki ç\n"))

    def test_external_change_is_detected_and_can_be_forced(self):
        f = self.d / "a.can"
        f.write_text("bir", encoding="utf-8")
        b = Belge()
        b.ac(f)
        f.write_text("başkası değiştirdi", encoding="utf-8")
        with self.assertRaises(DiskteDegisti):
            b.kaydet("benim")
        self.assertEqual(f.read_text(encoding="utf-8"), "başkası değiştirdi")  # hiçbir şey yazılmadı
        b.kaydet("benim", zorla=True)
        self.assertEqual(f.read_text(encoding="utf-8"), "benim")
        b.kaydet("benim 2")  # artık güncel: soru yok
        f.unlink()
        with self.assertRaises(DiskteDegisti):
            b.kaydet("silinmişti")
        b.kaydet("silinmişti", zorla=True)
        self.assertEqual(f.read_text(encoding="utf-8"), "silinmişti")

    def test_save_as_does_not_overwrite_silently(self):
        hedef = self.d / "var.can"
        hedef.write_text("dokunma", encoding="utf-8")
        b = Belge("x")
        with self.assertRaises(DiskteDegisti):
            b.kaydet("x", hedef)
        self.assertEqual(hedef.read_text(encoding="utf-8"), "dokunma")
        yeni = self.d / "yeni.can"
        self.assertEqual(b.kaydet("x", yeni), yeni.resolve())
        self.assertEqual(b.yol, yeni.resolve())

    def test_failed_write_keeps_old_file_and_cleans_up(self):
        f = self.d / "a.can"
        f.write_text("sağlam", encoding="utf-8")
        b = Belge()
        b.ac(f)
        from unittest import mock
        with mock.patch("can.belge.os.replace", side_effect=OSError(28, "Aygıtta yer kalmadı")):
            with self.assertRaises(BelgeHatasi):
                b.kaydet("yeni")
        self.assertEqual(f.read_text(encoding="utf-8"), "sağlam")
        self.assertEqual([p.name for p in self.d.iterdir()], ["a.can"])
        self.assertTrue(b.degisti_mi("yeni"))  # hâlâ kaydedilmemiş

    def test_example_has_no_path(self):
        b = Belge()
        b.ornek_olarak("x")
        self.assertIsNone(b.yol)
        self.assertFalse(b.degisti_mi("x"))

    def test_line_numbers(self):
        self.assertEqual(satir_numarasi("5", 10), 5)
        self.assertEqual(satir_numarasi(" 99 ", 10), 10)
        for kotu in ("0", "-3", "x", "", None, "1.5"):
            self.assertIsNone(satir_numarasi(kotu, 10))
        self.assertIsNone(satir_numarasi("1", 0))


class KurtarmaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name) / "durum"

    def tearDown(self):
        self.tmp.cleanup()

    def test_writes_only_when_changed_and_cleans_up(self):
        k = Kurtarma(self.d, pid=os.getpid())
        self.assertTrue(k.yaz("/a.can", "metin"))
        self.assertFalse(k.yaz("/a.can", "metin"))   # aynı içerik: disk yazımı yok
        self.assertTrue(k.yaz("/a.can", "metin 2"))
        self.assertEqual(stat.S_IMODE(k.dosya.stat().st_mode), 0o600)
        k.temizle()
        self.assertFalse(k.dosya.exists())
        k.temizle()  # ikinci temizlik hata vermez

    def test_orphans_found_but_not_live_or_own(self):
        olu = Kurtarma(self.d, pid=999_999_999)       # böyle bir süreç yok
        olu.yaz(None, "çökmeden önceki metin")
        canli = Kurtarma(self.d, pid=os.getppid())    # çalışan başka süreç
        canli.yaz(None, "başka pencere")
        benim = Kurtarma(self.d, pid=os.getpid())
        benim.yaz(None, "kendi")
        bulunan = benim.yetimler()
        self.assertEqual([k["metin"] for k in bulunan], ["çökmeden önceki metin"])

    def test_garbage_and_oversize_are_ignored(self):
        self.d.mkdir(parents=True)
        (self.d / "kurtarma-1.json").write_text("{bozuk", encoding="utf-8")
        (self.d / "kurtarma-2.json").write_text('{"pid": "x"}', encoding="utf-8")
        k = Kurtarma(self.d, pid=os.getpid())
        self.assertEqual(k.yetimler(), [])
        self.assertFalse(k.yaz(None, "a" * 2_100_000))
        self.assertEqual(Kurtarma(self.d / "yok", pid=1).yetimler(), [])

    def test_unwritable_folder_never_raises(self):
        dosya = Path(self.tmp.name) / "dosya"
        dosya.write_text("x")
        self.assertFalse(Kurtarma(dosya / "alt", pid=1).yaz(None, "x"))


class IkiliAraTests(unittest.TestCase):
    def test_binary_search_both_engines(self):
        import subprocess, sys
        kok = Path(__file__).resolve().parent.parent
        k = ('içe_aktar "std/sayi.can"\nlet v: liste[tam] = [1, 4, 4, 7, 9, 15, 22]\n'
             'yazdır(ikili_ara(v, 4))\nyazdır(ikili_ara(v, 1))\nyazdır(ikili_ara(v, 22))\nyazdır(ikili_ara(v, 10))\nyazdır(ikili_ara(v, 0))\n'
             'yazdır(ikili_ara(v, 99))\nyazdır(alt_sinir(v, 10))\nyazdır(alt_sinir(v, 100))\nyazdır(sirali_icinde_mi(v, 7))\n'
             'yazdır(sirali_icinde_mi(v, 8))\nyazdır(ikili_ara(liste_yap(0, 0), 1))\nyazdır(ikili_ara([5], 5))\nyazdır(ikili_ara(liste_yap(3, 2), 2))\n')
        beklenen = ["1", "0", "6", "-1", "-1", "-1", "5", "7", "True", "False", "-1", "0", "0"]
        for m in ("interp", "vm"):
            with tempfile.TemporaryDirectory() as d:
                y = Path(d) / "p.can"
                y.write_text(k, encoding="utf-8")
                r = subprocess.run([sys.executable, "-m", "can", str(y), "--engine", m], cwd=kok, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(r.stdout.splitlines(), beklenen, (m, r.stderr))

    def test_matches_python_bisect_on_many_lists(self):
        import bisect, random, subprocess, sys
        kok = Path(__file__).resolve().parent.parent
        rnd = random.Random(7)
        satirlar, beklenen = ['içe_aktar "std/sayi.can"'], []
        for _ in range(25):
            v = sorted(rnd.randint(0, 12) for _ in range(rnd.randint(1, 9)))
            h = rnd.randint(-1, 13)
            yer = bisect.bisect_left(v, h)
            beklenen.append(str(yer if yer < len(v) and v[yer] == h else -1))
            satirlar.append(f"yazdır(ikili_ara({v!r}, {h}))")
        with tempfile.TemporaryDirectory() as d:
            y = Path(d) / "p.can"
            y.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
            r = subprocess.run([sys.executable, "-m", "can", str(y), "--engine", "vm"], cwd=kok, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.stdout.splitlines(), beklenen, r.stderr)

    def test_example_in_menu(self):
        self.assertIn("12. İkili arama", [g for g, _ in studio_core.ornekler()])
