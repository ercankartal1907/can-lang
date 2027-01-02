"""Ne değişti? penceresi. Metin /usr/share/canos/yenilikler.json içinde, en yeni sürüm başta; "birlikte": true olan bölümler aynı güncellemeyle geldi, açık durur. Kapanınca bellekte bir şey kalmaz."""
import json, shutil, subprocess, sys
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gio, GLib, Gtk, Pango
sys.path.insert(0, "/usr/lib/python3/dist-packages")
import canos_ortak


def yazi(m, *sinif, sar=52):
    e = Gtk.Label(label=m, xalign=0, wrap=True, max_width_chars=sar, wrap_mode=Pango.WrapMode.WORD_CHAR)
    for s in sinif: e.get_style_context().add_class(s)
    return e


def dugme(m, f, *sinif):
    b = Gtk.Button(label=m, valign=Gtk.Align.CENTER); b.connect("clicked", lambda _b: f())
    for s in sinif: b.get_style_context().add_class(s)
    return b


def maddeler(S):
    k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    for m in S["maddeler"]:
        b = Gtk.Box(spacing=16); b.get_style_context().add_class("serit"); r = Gtk.Image.new_from_icon_name(m["simge"], Gtk.IconSize.DIALOG); r.set_pixel_size(36); b.pack_start(r, False, False, 0)
        y = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER); y.pack_start(yazi(m["ad"], "deger"), False, False, 0); y.pack_start(yazi(m["yazi"], "soluk"), False, False, 0); b.pack_start(y, True, True, 0)
        if m.get("komut") and shutil.which(m["komut"][0]): b.pack_end(dugme("Aç", lambda c=m["komut"]: subprocess.Popen(c, start_new_session=True)), False, False, 0)
        k.pack_start(b, False, False, 0)
    return k


class Uyg(Gtk.Application):
    def do_activate(self):
        if self.get_active_window(): return self.get_active_window().present()
        with open("/usr/share/canos/yenilikler.json", encoding="utf-8") as f: L = json.load(f)
        p = Gtk.ApplicationWindow(application=self, title="Ne değişti?", icon_name="canos", default_width=640, default_height=640, window_position=Gtk.WindowPosition.CENTER); canos_ortak.tema_uygula(p)
        ana = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); p.add(ana); k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin=24); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.add(k); ana.pack_start(s, True, True, 0)
        k.pack_start(yazi("Bu sürümde ne değişti?", "baslik"), False, False, 0); k.pack_start(yazi("CAN OS " + L[0]["surum"] + (": " + L[0]["baslik"] if L[0].get("baslik") else ""), "altbaslik"), False, False, 0); k.pack_start(maddeler(L[0]), False, False, 0)
        for S in L[1:]:
            i = maddeler(S)
            if S.get("birlikte"): k.pack_start(yazi(S["baslik"], "altbaslik"), False, False, 0); k.pack_start(i, False, False, 0); continue
            e = Gtk.Expander(label=f"Önceki sürüm: {S['surum']}", margin_top=6); i.set_margin_top(10); e.add(i); k.pack_start(e, False, False, 0)
        b = dugme("Tamam", p.destroy, "ana"); b.set_halign(Gtk.Align.END); b.set_margin_top(14); b.set_margin_bottom(14); b.set_margin_end(24); ana.pack_start(b, False, False, 0); p.show_all(); b.grab_focus()


GLib.set_prgname("canos-yenilik"); sys.exit(Uyg(application_id="org.canos.Yenilik").run([]))
