import os
from gi.repository import Gtk
from .. import kurgu as motor
from .taban import Pencere as Taban, etiket, yeni_yol


class Pencere(Taban):
    def __init__(self, uyg, istek=""):
        super().__init__(uyg, "Video Kurgu", "Yapım Stüdyosu", yuksek=420)
        self.girdi = Gtk.Entry(placeholder_text="Video dosyası", hexpand=True, editable=False)
        self.satir(self.girdi, self.dugme("Video seç…", self.sec))
        self.bas = Gtk.SpinButton.new_with_range(0, 36000, 0.5); self.bit = Gtk.SpinButton.new_with_range(0, 36000, 0.5); self.bit.set_value(10)
        self.satir(etiket("Başlangıç (sn)", "soluk"), self.bas, etiket("Bitiş (sn)", "soluk"), self.bit, self.dugme("Kes", self.kes_tikla, ana=True))
        self.satir(self.dugme("Altyazıyı otomatik ekle (Türkçe)", self.altyazi_tikla), self.dugme("Başka videolarla birleştir…", self.birlestir_tikla))
        self.kutu.pack_start(etiket("Girdi dosyan değişmez; sonuç yanına yeni adla yazılır. Oyun açıksa iş, oyun kapanınca başlar.", "soluk"), False, False, 0)
        self.bitir()

    def sec(self):
        yol = self.dosya_sec("Video seç")
        if yol:
            self.girdi.set_text(yol)

    def _gir(self):
        g = self.girdi.get_text()
        if not g:
            self.mesaj("Önce bir video seç.")
        return g

    def _is(self, ad, is_, cikti):
        self.mesaj(f"{ad}… (oyun açıksa oyun kapanınca başlar)")
        self.arka(is_, lambda s, h: self.bitti(cikti, h))

    def bitti(self, cikti, hata):
        if isinstance(hata, motor.Beklemede):
            return self.mesaj(str(hata))
        self.mesaj("Hata: " + self.hata_metni(hata) if hata else "Bitti: " + cikti)

    def kes_tikla(self):
        g = self._gir()
        if g:
            c = yeni_yol(g, "kesit", ".mp4"); b, e = self.bas.get_value(), self.bit.get_value()
            self._is("Kesiliyor", lambda: motor.kes(g, b, e, c), c)

    def altyazi_tikla(self):
        g = self._gir()
        if g:
            c = yeni_yol(g, "altyazili", ".mp4")
            self._is("Konuşma yazıya çevriliyor ve altyazı ekleniyor", lambda: motor.altyazi_yaz(g, motor.altyazi_cikar(g), c), c)

    def birlestir_tikla(self):
        g = self._gir()
        ek = g and self.dosya_sec("Eklenecek videoları seç (sırayla)", coklu=True)
        if ek:
            c = yeni_yol(g, "birlesik", ".mp4")
            self._is("Birleştiriliyor", lambda: motor.birlestir([g] + list(ek), c), c)
