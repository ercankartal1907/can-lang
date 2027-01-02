import os
from gi.repository import GdkPixbuf, Gtk
from .. import foto as motor, motorlar
from .taban import Pencere as Taban, etiket, yeni_yol


class Pencere(Taban):
    def __init__(self, uyg, istek=""):
        super().__init__(uyg, "Fotoğraf Atölyesi", "Yapım Stüdyosu", yuksek=560)
        self.girdi = Gtk.Entry(placeholder_text="Resim dosyası", hexpand=True, editable=False)
        self.satir(self.girdi, self.dugme("Resim seç…", self.sec))
        self.satir(self.dugme("Arka planı sil", self.sil_tikla, ana=True), self.dugme("2 kat büyüt", lambda: self.buyut_tikla(2)), self.dugme("4 kat büyüt", lambda: self.buyut_tikla(4)))
        self.resim = Gtk.Image(); self.kutu.pack_start(self.resim, True, True, 0)
        self.kutu.pack_start(etiket("Büyütme klasik yöntemdir, yapay zekâ değil. Girdi dosyan değişmez; sonuç yanına yazılır.", "soluk"), False, False, 0)
        self.bitir()

    def sec(self):
        yol = self.dosya_sec("Resim seç")
        if yol:
            self.girdi.set_text(yol); self.goster(yol)

    def goster(self, yol):
        try:
            self.resim.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(yol, 640, 320, True))
        except Exception:
            self.resim.clear()

    def _gir(self):
        g = self.girdi.get_text()
        if not g:
            self.mesaj("Önce bir resim seç.")
        return g

    def bitti(self, cikti, hata):
        if hata:
            return self.mesaj("Hata: " + self.hata_metni(hata))
        self.goster(cikti); self.mesaj("Bitti: " + cikti)

    def buyut_tikla(self, kat):
        g = self._gir()
        if g:
            c = yeni_yol(g, f"{kat}kat", ".png"); self.mesaj("Büyütülüyor…")
            self.arka(lambda: motor.buyut(g, kat, c), lambda s, h: self.bitti(c, h))

    def sil_tikla(self):
        g = self._gir()
        if not g:
            return
        c = yeni_yol(g, "seffaf", ".png")
        yok = motorlar.eksikler("onnxruntime"); model = os.path.isfile(motor.model_yolu())
        mb = motorlar.boyut_mb(yok) + (0 if model else motor.MODEL_MB)
        if mb and not self.sor(f"Arka plan silmek için gereken parça bir kez indirilecek (yaklaşık {mb} MB). İndirilsin mi?"):
            return self.mesaj("Gereken parça indirilmedi, arka plan silinmedi.")
        self.mesaj("Arka plan siliniyor…")
        def is_():
            motorlar.indir(*yok)
            if not model:
                motor.model_indir(lambda s: True)   # onay yukarida ana parcacikta alindi
            return motor.arka_plan_sil(g, c)
        self.arka(is_, lambda s, h: self.bitti(c, h))
