import os
from gi.repository import Gtk
from .. import tarif as motor
from .taban import Pencere as Taban, etiket


class Pencere(Taban):
    def __init__(self, uyg, istek=""):
        super().__init__(uyg, "Tarif", "Yapım Stüdyosu", yuksek=640)
        self.istek = Gtk.Entry(text=istek, placeholder_text="Ne yapılsın? (birkaç adım olabilir)", hexpand=True)
        self.satir(self.istek, self.dugme("Tarifi yaz (AI)", self.yaz_iste, ana=True))
        self.kutu.pack_start(etiket("AI isteğini bir CAN programına çevirir; CAN çalıştırmadan denetler. Çalıştırmadan önce sana sorulur.", "soluk"), False, False, 0)
        self.kod = Gtk.TextView(monospace=True, wrap_mode=Gtk.WrapMode.WORD, left_margin=10, top_margin=8)
        kay = Gtk.ScrolledWindow(); kay.add(self.kod); self.kutu.pack_start(kay, True, True, 0)
        self.dokun = Gtk.Entry(placeholder_text="Dokunabileceği dosya/klasörler, virgülle (çalışmadan önce yedeklenir)", hexpand=True)
        self.satir(self.dokun)
        self.satir(self.dugme("Denetle", self.denetle), self.dugme("Çalıştır…", self.calistir_tikla, ana=True))
        self.cikti = etiket("", "soluk"); self.kutu.pack_start(self.cikti, False, False, 0)
        self.bitir()

    def kaynak(self):
        b = self.kod.get_buffer(); return b.get_text(b.get_start_iter(), b.get_end_iter(), False)

    def yaz_iste(self):
        t = self.istek.get_text().strip()
        if not t:
            return self.mesaj("Önce ne yapılacağını yaz.")
        self.mesaj("Yerel model tarifi yazıyor, CAN denetliyor…")
        self.arka(lambda: motor.tarif_yaz(t), self.yazildi)

    def yazildi(self, kaynak, hata):
        if hata:
            return self.mesaj(self.hata_metni(hata))
        self.kod.get_buffer().set_text(kaynak); self.mesaj("Tarif hazır ve denetimden geçti.")

    def denetle(self):
        h = motor.tarif_denetle(self.kaynak())
        self.mesaj("Denetim temiz." if not h else "Denetim hatası: " + h[0])

    def yollar(self):
        return [os.path.expanduser(p.strip()) for p in self.dokun.get_text().split(",") if p.strip()]

    def calistir_tikla(self):
        k = self.kaynak()
        if not k.strip():
            return self.mesaj("Çalıştırılacak tarif yok.")
        if motor.tarif_denetle(k):
            return self.mesaj("Önce denetimden geçmeli: " + motor.tarif_denetle(k)[0])
        y = self.yollar()
        if not self.sor("Bu tarif çalışacak" + (f" ve şu dosyalara dokunabilir: {', '.join(y)}" if y else "") + ". Devam edilsin mi?"):
            return self.mesaj("Çalıştırılmadı.")
        self.mesaj("Çalışıyor…")
        self.arka(lambda: motor.tarif_calistir(k, lambda s: True, y), self.bitti)

    def bitti(self, cikti, hata):
        self.mesaj("Hata: " + self.hata_metni(hata) if hata else "Bitti.")
        self.cikti.set_text(cikti or "")
