"""Pencerelerin ortak tabani. GTK ve tema yalniz bu pencereler acilinca yuklenir (motorlar GTK'siz)."""
import os, sys, threading

import gi
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from .._ortak import yeni_yol  # noqa: F401  (pencereler buradan alir)

try:
    import canos_ortak
except ImportError:  # tema yoksa (gelistirme ortami) duz GTK gorunumu
    canos_ortak = None


def etiket(metin, *siniflar, x=0.0):
    e = Gtk.Label(label=metin, xalign=x, wrap=True)
    for s in siniflar:
        e.get_style_context().add_class(s)
    return e


class Pencere(Gtk.ApplicationWindow):
    def __init__(self, uyg, baslik, alt, genis=860, yuksek=620):
        super().__init__(application=uyg, title=baslik, default_width=genis, default_height=yuksek, window_position=Gtk.WindowPosition.CENTER,
                         icon_name="applications-multimedia")
        if canos_ortak:
            canos_ortak.tema_uygula(self)
            self._girdi_css()
        self.kutu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin=22)
        self.add(self.kutu)
        bas = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        bas.pack_start(etiket(alt.upper(), "altbaslik"), False, False, 0)
        bas.pack_start(etiket(baslik, "baslik"), False, False, 0)
        self.kutu.pack_start(bas, False, False, 0)
        self.durum = etiket("", "soluk")

    @staticmethod
    def _girdi_css():
        from gi.repository import Gdk
        css = Gtk.CssProvider()
        try:
            css.load_from_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "yapim.css"))
        except GLib.Error:
            return
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)

    def bitir(self):
        """Alt satir (durum) en sona konur."""
        self.kutu.pack_end(self.durum, False, False, 0)
        self.show_all()

    def mesaj(self, m):
        self.durum.set_text(m)
        return False

    def satir(self, *parcalar, aralik=8):
        k = Gtk.Box(spacing=aralik)
        for p in parcalar:
            gen = isinstance(p, Gtk.Entry)
            k.pack_start(p, gen, gen, 0)
        self.kutu.pack_start(k, False, False, 0)
        return k

    def dugme(self, yazi, islem, ana=False):
        d = Gtk.Button(label=yazi)
        if ana:
            d.get_style_context().add_class("ana")
        d.connect("clicked", lambda _d: islem())
        return d

    def arka(self, is_, bitti):
        """is_() ayri is parcaciginda calisir; bitti(sonuc, hata) ana parcacikta cagrilir."""
        def kos():
            try:
                s, h = is_(), None
            except Exception as e:
                s, h = None, e
            GLib.idle_add(lambda: bitti(s, h) and False)
        threading.Thread(target=kos, daemon=True).start()

    def sor(self, soru):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO, text=soru)
        sonuc = d.run() == Gtk.ResponseType.YES
        d.destroy()
        return sonuc

    def dosya_sec(self, baslik, kaydet=False, klasor=False, coklu=False):
        eylem = Gtk.FileChooserAction.SAVE if kaydet else Gtk.FileChooserAction.SELECT_FOLDER if klasor else Gtk.FileChooserAction.OPEN
        d = Gtk.FileChooserDialog(title=baslik, transient_for=self, action=eylem)
        d.add_buttons("İptal", Gtk.ResponseType.CANCEL, "Tamam", Gtk.ResponseType.OK)
        d.set_select_multiple(coklu and not kaydet)
        if kaydet:
            d.set_do_overwrite_confirmation(True)
        yanit = d.run()
        sonuc = (d.get_filenames() if coklu else d.get_filename()) if yanit == Gtk.ResponseType.OK else None
        d.destroy()
        return sonuc

    def hata_metni(self, e):
        return str(e) or e.__class__.__name__
