import subprocess
from gi.repository import Gtk
from .. import yonlendir
from .taban import Pencere as Taban, etiket, canos_ortak

KARTLAR = [("sunum", "Sunum Stüdyosu", "Konudan slayt, .pptx"), ("kurgu", "Video Kurgu", "Kes, birleştir, altyazı"),
           ("klip", "Shorts ve Oyun Filmi", "En iyi anları bulur, dikey keser"),
           ("ses", "Türkçe Seslendirme", "Metni sese çevirir, videoya ekler"),
           ("foto", "Fotoğraf Atölyesi", "Arka plan sil, büyüt"), ("medya", "Medya Gezgini", "Foto, video, müzik"),
           ("tarif", "Tarif", "Çok adımlı işleri AI yazsın"), ("marka", "Marka Paketi", "Logo, renk, yazı tipi"),
           ("baglanti", "Bağlantılar", "Canva, OpusClip (kapalı gelir)"),
           ("kutu", "İş Kutusu", "Telefondan bıraktığın işler")]


class Pencere(Taban):
    def __init__(self, uyg, istek="", baslat=subprocess.Popen):
        super().__init__(uyg, "Ne yapalım?", "Yapım Stüdyosu", genis=820, yuksek=700)
        self.baslat = baslat
        self.giris = Gtk.Entry(text=istek, placeholder_text="Örn: bu konuda 8 slayt hazırla, videoyu kes, arka planı sil", hexpand=True)
        self.giris.connect("activate", lambda e: self.git())
        self.satir(self.giris, self.dugme("Başla", self.git, ana=True))
        izgara = Gtk.Grid(column_spacing=14, row_spacing=14, column_homogeneous=True)
        self.kartlar = []
        for i, (ad, baslik, ipucu) in enumerate(KARTLAR):
            d = Gtk.Button(); d.get_style_context().add_class("kart")
            ic = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin=16)
            ic.pack_start(etiket(baslik, "deger"), False, False, 0); ic.pack_start(etiket(ipucu, "soluk"), False, False, 0)
            d.add(ic); d.connect("clicked", lambda _d, m=ad: self.ac(m)); izgara.attach(d, i % 3, i // 3, 1, 1); self.kartlar.append(d)
        self.kutu.pack_start(izgara, False, False, 0)
        self.bitir()
        if canos_ortak:
            canos_ortak.belir(self.kartlar)

    def ac(self, modul, istek=""):
        komut = ["canos-yapim", modul] + (["--istek", istek] if istek else [])
        try:
            self.baslat(komut)
        except OSError as e:
            return self.mesaj("Açılamadı: " + self.hata_metni(e))
        self.mesaj(f"{modul} açılıyor…")

    def git(self):
        t = self.giris.get_text().strip()
        if not t:
            return self.mesaj("Ne yapmak istediğini yaz ya da bir karta tıkla.")
        modul = yonlendir.yonlendir(t)
        if modul == "sohbet":
            return self.mesaj("Bu bir sohbet gibi duruyor. CAN Asistan'a yazabilirsin, ya da bir karta tıkla.")
        self.ac(modul, t)
