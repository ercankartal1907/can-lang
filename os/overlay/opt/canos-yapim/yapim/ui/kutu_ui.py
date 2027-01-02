import subprocess
from gi.repository import Gtk
from .. import baglanti, kutu as motor
from .taban import Pencere as Taban, etiket

AD = {"sunum": "Sunum", "kurgu": "Video Kurgu", "klip": "Shorts/Film", "ses": "Seslendirme", "foto": "Fotoğraf", "medya": "Medya", "tarif": "Tarif", "baglanti": "Bağlantılar", "kutu": "İş Kutusu"}


class Pencere(Taban):
    def __init__(self, uyg, istek="", baslat=subprocess.Popen):
        super().__init__(uyg, "İş Kutusu", "Yapım Stüdyosu", yuksek=620)
        self.baslat, self.satirlar = baslat, []
        self.kutu.pack_start(etiket("Buraya düşen hiçbir iş kendiliğinden çalışmaz: sen 'Aç' dersen ilgili pencere yazıyla açılır, sen onaylarsan işlenir. "
                                    "Telefondan gelen yazı konuşmadan çevrildiği için yanlış anlaşılmış olabilir. Arka planda hiçbir şey çalışmaz; liste 'Yenile' deyince alınır.", "soluk"), False, False, 0)
        self.satir(self.dugme("Yenile", self.yenile, ana=True))
        self.liste = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        kay = Gtk.ScrolledWindow(vexpand=True); kay.add(self.liste); self.kutu.pack_start(kay, True, True, 0)
        self.kutu.pack_start(etiket(f"Klasör kaynağı: {motor.klasor_yolu()} (her .txt bir iş). ALO için Bağlantılar'dan 'ALO iş kutusu' açılmalı.", "soluk"), False, False, 0)
        self.bitir(); self.yenile()

    def yenile(self):
        for c in self.liste.get_children():
            self.liste.remove(c)
        try:
            isler, uyari = motor.isler()
        except Exception as e:
            isler, uyari = [], "Hata: " + self.hata_metni(e)
        for i in isler:
            kutu = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            yazi = i["baslik"] + (f"  →  {AD.get(i['modul'], i['modul'])}" if i["modul"] else "  →  ne yapılacağı belli değil")
            if i["sor_once"]:
                yazi += "\n⚠ Silme/gönderme/para/paylaşım geçiyor: açınca her adımı önce sana soracağım."
            kutu.pack_start(etiket(yazi, "deger"), True, True, 0)
            if i["modul"]:
                kutu.pack_start(self.dugme("Aç", lambda x=i: self.ac(x)), False, False, 0)
            kutu.pack_start(self.dugme("Bitti / geç", lambda x=i: self.bitir_is(x)), False, False, 0)
            self.liste.pack_start(kutu, False, False, 0)
        self.liste.show_all()
        self.mesaj(uyari or (f"{len(isler)} iş var." if isler else "Bekleyen iş yok."))

    def ac(self, i):
        try:
            self.baslat(["canos-yapim", i["modul"], "--istek", i["metin"]])
        except OSError as e:
            return self.mesaj("Açılamadı: " + self.hata_metni(e))
        self.mesaj(f"{AD.get(i['modul'], i['modul'])} açılıyor… İşi bitirince 'Bitti / geç' de.")

    def bitir_is(self, i):
        motor.bitti_isaretle(i["kimlik"]); self.yenile()
