from gi.repository import Gtk
from .. import marka as motor
from .taban import Pencere as Taban, etiket


class Pencere(Taban):
    def __init__(self, uyg, istek=""):
        super().__init__(uyg, "Marka Paketi", "Yapım Stüdyosu", yuksek=420)
        m = motor.yukle()
        self.alan = {}
        izgara = Gtk.Grid(column_spacing=12, row_spacing=10)
        for i, (ad, anahtar, deger) in enumerate((("Marka adı", "ad", m.ad), ("Logo dosyası", "logo", m.logo or ""), ("Ana renk (#rrggbb)", "r1", m.renkler[0]),
                                                  ("Zemin rengi (#rrggbb)", "r2", m.renkler[1] if len(m.renkler) > 1 else "#0b1f3a"), ("Yazı tipi", "yazi", m.yazi_tipi))):
            izgara.attach(etiket(ad, "soluk"), 0, i, 1, 1)
            e = Gtk.Entry(text=deger, hexpand=True); self.alan[anahtar] = e; izgara.attach(e, 1, i, 1, 1)
        self.kutu.pack_start(izgara, False, False, 0)
        self.satir(self.dugme("Kaydet", self.kaydet, ana=True))
        self.kutu.pack_start(etiket("Sunumlar bu renkleri ve yazı tipini kullanır.", "soluk"), False, False, 0)
        self.bitir()

    def kaydet(self):
        a = {k: e.get_text().strip() for k, e in self.alan.items()}
        try:
            motor.kaydet(motor.Marka(a["ad"], a["logo"] or None, [a["r1"], a["r2"]], a["yazi"] or "DejaVu Sans", None))
        except ValueError as e:
            return self.mesaj(str(e))
        self.mesaj("Kaydedildi.")
