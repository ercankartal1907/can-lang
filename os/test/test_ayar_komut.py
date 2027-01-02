"""python3 -B test/test_ayar_komut.py : hicbir komut calistirilmaz"""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../overlay/opt/can-asistan"))
import ayar_komut as a

YAP = {
    "sesi kıs": ["wpctl set-mute", "10%-"], "Sesi aç": ["10%+"], "sesi yüzde elli yap": ["50%"], "sesi 30 yap": ["30%"], "sesi yirmi beşe": None, "sesi kapat": ["set-mute @DEFAULT_AUDIO_SINK@ 1"],
    "mikrofonu kapat": ["SOURCE@ 1"], "yazıları büyüt": ["canos-ekran buyut"], "ekranı küçült": ["canos-ekran kucult"], "yazıları normal boyuta getir": ["canos-ekran normal"],
    "ekranı hızlandır": ["canos-ekran hizlan"], "arka planı değiştir": ["canos-arkaplan"], "arka planı saate göre değiştir": ["canos-arkaplan saat"],
    "rahatsız etmeyi aç": ["-s true"], "bildirimleri kapat": ["-s true"], "bildirimleri aç": ["-s false"], "Wi-Fi'yi aç": ["wifi on"], "bluetooth'u aç": ["power on"],
    "steam'i aç": ["canos-steam"], "Yapım Stüdyosu'nu aç": ["canos-yapim"], "tarayıcıyı aç": ["canos-tarayici"], "hesap makinesini aç": ["gnome-calculator"],
    "CAN Studio'yu aç": ["can-studio"], "ekranı kilitle": ["xflock4"], "Uygulama mağazasını aç": ["canos-magaza"]}
SOR = {"bilgisayarı kapat": "poweroff", "Bilgisayarı yeniden başlat": "reboot", "wifi kapat": "wifi off", "BLUETOOTH KAPAT": "power off", "pc'yi kapat": "poweroff"}
MODELE = ["ses nasıl kısılır?", "bilgisayarı kapatma", "sesi açma", "bana bir hesap makinesi programı yaz", "bilgisayar nedir", "bilgisayarım neden yavaş", "merhaba", "telefon numaramı unuttum",
          "internetten bir şarkı bulup sesini mp3 dosyası olarak kaydeder misin acaba", "ekranı kapat", "bana masal anlat", "steam kaç yılında kuruldu", "seslendirme yap", "sesli kitap öner"]


class Ayar(unittest.TestCase):
    def setUp(self):
        self.k = []; kay = lambda *k, **_: self.k.append(" ".join(k)) or ""
        a.calis = kay; a.ac = kay

    def test_yapilanlar(self):
        for c, b in YAP.items():
            if b is None: continue
            with self.subTest(c):
                self.k.clear(); i = a.coz(c); self.assertIsNotNone(i); self.assertEqual(i.soru, ""); i.calistir()
                for p in b: self.assertIn(p, " | ".join(self.k))
                if b == ["canos-arkaplan"]: self.assertEqual(self.k, b)

    def test_turkce_harfsiz(self):
        d = str.maketrans("ışçğöü", "iscgou")
        for c, b in [*YAP.items(), *((c, [b]) for c, b in SOR.items())]:
            if b is None: continue
            with self.subTest(c): self.k.clear(); i = a.coz(c.translate(d)); self.assertIsNotNone(i); i.calistir(); [self.assertIn(p, " | ".join(self.k)) for p in b]
        for c in MODELE:
            with self.subTest(c): self.assertIsNone(a.coz(c.translate(d)))

    def test_onemliler_once_sorar(self):
        for c, b in SOR.items():
            with self.subTest(c): i = a.coz(c); self.assertTrue(i and i.soru); self.assertEqual(self.k, []); i.calistir(); self.assertIn(b, self.k.pop())

    def test_emin_degilse_modele_birakir(self):
        for c in MODELE:
            with self.subTest(c): self.assertIsNone(a.coz(c))


if __name__ == "__main__": unittest.main()
