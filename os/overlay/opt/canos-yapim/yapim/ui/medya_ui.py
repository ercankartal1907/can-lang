import os
from gi.repository import Gtk
from .. import medya as motor
from .taban import Pencere as Taban


class Pencere(Taban):
    def __init__(self, uyg, istek=""):
        super().__init__(uyg, "Medya Gezgini", "Yapım Stüdyosu", yuksek=560)
        self.klasor = Gtk.Entry(hexpand=True, editable=False)
        self.satir(self.klasor, self.dugme("Klasör seç…", self.sec))
        self.depo = Gtk.ListStore(str, str, str, str)
        liste = Gtk.TreeView(model=self.depo)
        for i, ad in enumerate(("Ad", "Tür", "Boyut")):
            liste.append_column(Gtk.TreeViewColumn(ad, Gtk.CellRendererText(), text=i))
        liste.connect("row-activated", lambda v, yol, k: self.ac(self.depo[yol][3]))
        kay = Gtk.ScrolledWindow(); kay.add(liste); self.kutu.pack_start(kay, True, True, 0)
        self.bitir()
        for k in ("Videolar", "Müzik", "Resimler"):
            y = os.path.expanduser("~/" + k)
            if os.path.isdir(y):
                self.yukle(y); break

    def sec(self):
        y = self.dosya_sec("Klasör seç", klasor=True)
        if y:
            self.yukle(y)

    def yukle(self, klasor):
        self.klasor.set_text(klasor); self.depo.clear()
        for d in motor.liste(klasor):
            self.depo.append([os.path.basename(d["yol"]), d["tur"], f"{d['boyut'] / 1048576:.1f} MB", d["yol"]])
        self.mesaj(f"{len(self.depo)} dosya. Açmak için çift tıkla.")

    def ac(self, yol):
        try:
            motor.ac(yol)
        except (ValueError, OSError) as e:
            self.mesaj(self.hata_metni(e))
