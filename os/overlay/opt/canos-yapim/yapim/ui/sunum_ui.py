import os
from gi.repository import Gtk
from .. import sunum as motor, tarif
from .taban import Pencere as Taban, etiket


class Pencere(Taban):
    def __init__(self, uyg, istek=""):
        super().__init__(uyg, "Sunum Stüdyosu", "Yapım Stüdyosu")
        self.konu = Gtk.Entry(text=istek, placeholder_text="Sunumun konusu", hexpand=True)
        self.sayi = Gtk.SpinButton.new_with_range(1, 30, 1); self.sayi.set_value(6)
        self.satir(self.konu, etiket("slayt", "soluk"), self.sayi, self.dugme("Taslağı yaz (AI)", self.taslak_iste, ana=True), self.dugme("Boş taslak", self.iskelet_koy))
        self.kutu.pack_start(etiket("Taslağı burada düzenleyebilirsin. '# Başlık' yeni slayt, '- madde' madde.", "soluk"), False, False, 0)
        self.metin = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD, left_margin=10, right_margin=10, top_margin=8, bottom_margin=8)
        kay = Gtk.ScrolledWindow(); kay.add(self.metin); self.kutu.pack_start(kay, True, True, 0)
        self.satir(self.dugme(".pptx olarak kaydet", self.kaydet_tikla, ana=True))
        self.bitir()

    def taslak(self):
        b = self.metin.get_buffer()
        return motor.metinden_taslak(b.get_text(b.get_start_iter(), b.get_end_iter(), False))

    def metni_koy(self, taslak):
        self.metin.get_buffer().set_text(motor.taslak_metne(taslak))

    def iskelet_koy(self):
        self.metni_koy(motor.iskelet(self.konu.get_text().strip() or "Başlık", int(self.sayi.get_value())))
        self.mesaj("Boş taslak hazır; başlıkları ve maddeleri kendin yaz.")

    def taslak_iste(self):
        konu, n = self.konu.get_text().strip(), int(self.sayi.get_value())
        if not konu:
            return self.mesaj("Önce konuyu yaz.")
        self.mesaj("Yerel model taslağı yazıyor…")
        self.arka(lambda: motor.taslak_yaz(konu, n), self.taslak_geldi)

    def taslak_geldi(self, taslak, hata):
        if isinstance(hata, tarif.ModelYok):
            self.iskelet_koy()
            return self.mesaj(str(hata) + " Şimdilik boş taslakla devam edebilirsin.")
        if hata:
            return self.mesaj(self.hata_metni(hata))
        self.metni_koy(taslak); self.mesaj("Taslak hazır. Düzenleyip kaydedebilirsin.")

    def kaydet_tikla(self):
        yol = self.dosya_sec("Sunumu kaydet", kaydet=True)
        if yol:
            self.kaydet(yol if yol.endswith(".pptx") else yol + ".pptx")

    def kaydet(self, yol):
        t = self.taslak()
        if not t:
            return self.mesaj("Taslak boş.")
        try:
            motor.pptx_yaz(t, yol)
        except Exception as e:
            return self.mesaj("Kaydedilemedi: " + self.hata_metni(e))
        self.mesaj("Kaydedildi: " + yol)
