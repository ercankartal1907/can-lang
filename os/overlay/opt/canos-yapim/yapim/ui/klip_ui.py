import os
from gi.repository import Gtk
from .. import kurgu, klip as motor, oyunklip
from .taban import Pencere as Taban, etiket, yeni_yol


class Pencere(Taban):
    def __init__(self, uyg, istek=""):
        super().__init__(uyg, "Shorts ve Oyun Filmi", "Yapım Stüdyosu", yuksek=440)
        self.girdi = Gtk.Entry(placeholder_text="Uzun video ya da oyun kaydı", hexpand=True, editable=False)
        self.satir(self.girdi, self.dugme("Video seç…", self.sec))
        self.sayi = Gtk.SpinButton.new_with_range(1, 10, 1); self.sayi.set_value(3)
        self.sure = Gtk.SpinButton.new_with_range(5, 60, 1); self.sure.set_value(25)
        self.alt = Gtk.CheckButton(label="Türkçe altyazı ekle")
        self.satir(etiket("Klip sayısı", "soluk"), self.sayi, etiket("Her biri (sn)", "soluk"), self.sure, self.alt, self.dugme("Shorts yap (dikey)", self.shorts_tikla, ana=True))
        self.hedef = Gtk.SpinButton.new_with_range(20, 300, 5); self.hedef.set_value(60)
        self.satir(etiket("Oyun filmi süresi (sn)", "soluk"), self.hedef, self.dugme("En iyi anlardan film yap", self.film_tikla, ana=True))
        self.kutu.pack_start(etiket("En iyi anlar sesin ve görüntünün hareketliliğine bakılarak seçilir; konuşmayı anlamaz. Girdi dosyan değişmez, sonuçlar yanına yazılır. Oyun açıksa iş oyun kapanınca başlar.", "soluk"), False, False, 0)
        a = oyunklip.ayar_oku()
        self.kutu.pack_start(etiket("Oyun klibi (son anları kaydet)", "baslik"), False, False, 0)
        self.klip_acik = Gtk.CheckButton(label="Açık: oyun sırasında son birkaç saniye RAM'de tutulur (kapalıyken hiçbir şey kaydedilmez)"); self.klip_acik.set_active(a["acik"])
        self.klip_acik.connect("toggled", lambda c: self.klip_ayar())
        self.klip_sn = Gtk.SpinButton.new_with_range(10, 120, 5); self.klip_sn.set_value(a["sure_sn"]); self.klip_sn.connect("value-changed", lambda c: self.klip_ayar())
        self.satir(self.klip_acik, etiket("Son (sn)", "soluk"), self.klip_sn)
        self.satir(self.dugme("Şimdi son anları kaydet", self.klip_kaydet_tikla, ana=True), self.dugme("Kaydı elle başlat (deneme)", self.klip_baslat_tikla), self.dugme("Kaydı durdur", self.klip_durdur_tikla))
        self.kutu.pack_start(etiket("Sesi kaydetmez. Oyunu biraz yorar (ekran kartı kodlayıcısı varsa az, yoksa işlemci): gerçek maliyeti oyununda sen de dene. Tuşa bağlamak için: canos-klip kaydet. Klipler: ~/Videolar/Oyun klipleri", "soluk"), False, False, 0)
        self.bitir()

    def klip_ayar(self):
        oyunklip.ayar_yaz(acik=self.klip_acik.get_active(), sure_sn=int(self.klip_sn.get_value()))
        if not self.klip_acik.get_active():
            oyunklip.durdur()
        self.mesaj("Oyun klibi " + ("AÇIK: bir sonraki oyunda kayıt başlar." if self.klip_acik.get_active() else "kapalı."))

    def klip_baslat_tikla(self):
        if not oyunklip.ayar_oku()["acik"]:
            return self.mesaj("Önce 'Açık' kutusunu işaretle.")
        try:
            oyunklip.baslat(zorla=True)
        except oyunklip.KlipHatasi as e:
            return self.mesaj("Hata: " + str(e))
        self.mesaj("Kayıt başladı (RAM'de dönüyor). Bitirince 'Kaydı durdur' de.")

    def klip_durdur_tikla(self):
        self.mesaj("Kayıt durduruldu, geçici parçalar silindi." if oyunklip.durdur() else "Zaten kayıt yapılmıyordu.")

    def klip_kaydet_tikla(self):
        try:
            self.mesaj("Kaydedildi: " + oyunklip.son_kaydet())
        except oyunklip.KlipHatasi as e:
            self.mesaj(str(e))

    def sec(self):
        y = self.dosya_sec("Video seç")
        if y:
            self.girdi.set_text(y)

    def _gir(self):
        g = self.girdi.get_text()
        if not g:
            self.mesaj("Önce bir video seç.")
        return g

    def bitti(self, sonuc, hata):
        if isinstance(hata, kurgu.Beklemede):
            return self.mesaj(str(hata))
        if hata:
            return self.mesaj("Hata: " + self.hata_metni(hata))
        self.mesaj("Bitti: " + (", ".join(os.path.basename(s) for s in sonuc) if isinstance(sonuc, list) else os.path.basename(sonuc)))

    def shorts_tikla(self):
        g = self._gir()
        if g:
            n, s, a = int(self.sayi.get_value()), self.sure.get_value(), self.alt.get_active()
            self.mesaj("En iyi anlar aranıyor, dikey klipler yapılıyor… (oyun açıksa oyun kapanınca başlar)")
            self.arka(lambda: motor.shorts_yap(g, n, s, a), self.bitti)

    def film_tikla(self):
        g = self._gir()
        if g:
            c = yeni_yol(g, "film", ".mp4"); h = self.hedef.get_value()
            self.mesaj("En iyi anlar aranıyor, film birleştiriliyor… (oyun açıksa oyun kapanınca başlar)")
            self.arka(lambda: motor.film_yap(g, c, h), self.bitti)
