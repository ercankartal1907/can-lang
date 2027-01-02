import importlib.machinery, importlib.util, os, unittest
Y = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../overlay/usr/local/bin/canos-ekran")
s = importlib.util.spec_from_loader("ekran", importlib.machinery.SourceFileLoader("ekran", Y)); ek = importlib.util.module_from_spec(s); s.loader.exec_module(ek)
BAS = "Screen 0: minimum 8 x 8, current 3840 x 2160, maximum 32767 x 32767\n"
EDID = "\tEDID: \n\t\t00ffffffffffff000000000000000000\n\t\t000000000000000000000000000000{:02x}\n\tBorder: 0 \n"
TV = "HDMI-0 connected primary 3840x2160+0+0 (normal left inverted right x axis y axis) 708mm x 398mm\n" + EDID.format(1) + """   3840x2160     30.00*+  29.97    25.00    23.98  
   4096x2160     24.00  
   1920x1080     60.00    59.94    50.00    23.98    60.00  
   1920x1080i    60.00  
   1280x720      60.00  
"""
MON = "DP-0 connected {}2560x1440+{}+0 (normal left inverted right x axis y axis) 597mm x 336mm\n" + EDID.format(2) + "   2560x1440     59.95 + 239.97*  143.97  \n   1920x1080    239.76  \nDP-1 disconnected (normal left)\n"


class Ekran(unittest.TestCase):
    def test_tv_4k30(self):
        e, = ek.ekranlar(BAS + TV)
        self.assertEqual((e["ad"], e["simdi"], len(e["kimlik"])), ("HDMI-0", (3840, 2160, 30.0), 32))
        self.assertEqual(ek.aday(e), (1920, 1080, 60.0))
        self.assertIsNone(ek.aday(e, tek=False))

    def test_monitor(self):
        e, = ek.ekranlar(BAS + MON.format("primary ", 0))
        self.assertIsNone(ek.aday(e))
        e, = ek.ekranlar(BAS + MON.format("", 0).replace("59.95 + 239.97*", "59.95*+ 239.97 "))
        self.assertEqual(ek.aday(e), (2560, 1440, 239.97))
        self.assertEqual(ek.aday(e, tek=False), (2560, 1440, 239.97))

    def test_iki_ekran_ve_bos(self):
        a, b = ek.ekranlar(BAS + TV + MON.format("", 3840))
        self.assertNotEqual(a["kimlik"], b["kimlik"])
        self.assertEqual((a["birincil"], b["birincil"], ek.ekranlar("")), (True, False, []))

    def test_4k60(self):
        e, = ek.ekranlar(BAS + TV.replace("30.00*+", "60.00 + 30.00*"))
        self.assertEqual(ek.aday(e), (3840, 2160, 60.0))

    def akis(self, metin, cevaplar):
        """main'i sahte komutlarla calistirir; (gecilen kipler, sorulan soru sayisi)."""
        import subprocess, tempfile
        gecis, soru = [], []
        def calis(*k):
            if k[:2] == ("xrandr", "--output"): gecis.append(k[4])
            return subprocess.CompletedProcess(k, 1 if "displays" in k else 0, metin if k == ("xrandr", "--prop") else "", "")
        with tempfile.TemporaryDirectory() as d:
            ek.AYAR, ek.calis, ek.time.sleep = d + "/a/e.json", calis, lambda s: None
            ek.calis_uzun = lambda *k: (soru.append(k), cevaplar[len(soru) - 1])[1]
            ek.main(); ek.main()
        return gecis, len(soru)

    def test_cozunurluk_sormadan_dusmez(self):
        self.assertEqual(self.akis(BAS + TV, [1]), ([], 1))          # hayir: hic gecmez, bir daha sormaz
        self.assertEqual(self.akis(BAS + TV, [5]), ([], 1))          # cevap yok: ayni
        self.assertEqual(self.akis(BAS + TV, [0, 0]), (["1920x1080"] * 2, 2))
        self.assertEqual(self.akis(BAS + TV, [0, 5, 1])[0], ["1920x1080", "3840x2160"])
        self.assertEqual(self.akis(BAS + TV.replace("30.00*+", "60.00 + 30.00*"), [0]), (["3840x2160"] * 2, 1))

    def test_boyut(self):
        import subprocess, tempfile
        x = {"/general/theme": "Arc-Dark", "/general/title_font": "Inter Semi-Bold 10", "/panels/panel-1/size": "46"}
        def calis(*k):
            if "-s" in k: x[k[4]] = k[-1]
            return subprocess.CompletedProcess(k, 0, x.get(k[4], ""), "")
        ek.calis = calis
        tv, mon = {"kimlik": "tv", "simdi": (3840, 2160, 60.0)}, {"kimlik": "mon", "simdi": (1920, 1080, 240.0)}
        o = lambda: (x["/Gdk/WindowScalingFactor"], x["/Xft/DPI"], x["/panels/panel-1/size"], x["/general/title_font"][-4:])
        with tempfile.TemporaryDirectory() as d:
            ek.BOYUT, ek.AYAR = d + "/a/b.json", d + "/a/e.json"
            self.assertEqual(ek.olcekle(mon), 100); self.assertNotIn("/Xft/DPI", x)       # degisiklik yok
            self.assertEqual(ek.olcekle(tv), 200); self.assertEqual(o(), ("2", "96", "46", "27px"))
            self.assertEqual(ek.olcekle(tv, 1), 250); self.assertEqual(o(), ("2", "120", "58", "33px"))
            self.assertEqual(ek.olcekle(mon), 100); self.assertEqual(o(), ("1", "96", "46", "d 10"))  # monitor kendi boyunda
            self.assertEqual([ek.olcekle(mon, 1) for _ in range(5)], [125, 150, 175, 175, 175])      # 1080'e 200 sigmaz
            self.assertEqual(ek.olcekle(tv), 250); self.assertEqual(ek.olcekle(mon), 175)
            self.assertEqual(ek.olcekle(mon, 0), 100); self.assertEqual([ek.olcekle(mon, -1) for _ in range(2)], [80, 80])
            self.assertEqual(ek.olcekle(tv, 0), 200)
            x["/Gdk/WindowScalingFactor"] = "1"; self.assertEqual(ek.olcekle(mon), 200)   # Gorunum'den secilene dokunmaz
        with tempfile.TemporaryDirectory() as d:                                           # 3.8.0'dan gelen kayit
            ek.BOYUT, ek.AYAR = d + "/b.json", d + "/e.json"
            ek.yaz(ek.AYAR, {"olcek": "2"}); x["/Gdk/WindowScalingFactor"] = "2"
            self.assertEqual(ek.olcekle(tv), 200); self.assertEqual(ek.olcekle(tv, -1), 175); self.assertEqual(o()[:2], ("1", "168"))

    def test_pencere_yoneticisi_hafif_kalir(self):   # 3.8.1 taslaginda bu satir ezilmis, 15 MB RAM gitmisti
        s = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../overlay/usr/local/bin/xfwm4")).read()
        self.assertIn("--vblank=xpresent", s); self.assertIn("GDK_SCALE=1", s)


unittest.main()
