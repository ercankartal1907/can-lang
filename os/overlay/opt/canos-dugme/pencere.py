"""Düğmelerim penceresi: düğme yap, düzenle, dene, sil. Pencere kapanınca hiçbir şey çalışmaz."""
import json, os, subprocess, sys, time
import gi
gi.require_version("Gdk", "3.0"); gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango
sys.path[:0] = ["/opt/canos-dugme", "/usr/lib/python3/dist-packages"]
import canos_ortak, isler

CSS = b"""
.dugme .is-satiri { background-color: #171d38; border: 1px solid #222a50; border-radius: 10px; padding: 8px 12px; }
.dugme .kucuk { background-image: none; background-color: transparent; border: none; box-shadow: none; padding: 5px; min-width: 0; min-height: 0; color: #c3c9dc; }
.dugme .kucuk:hover, .dugme .kucuk:focus { background-color: rgba(255,255,255,.10); color: #fff; }
.dugme .kucuk:disabled { opacity: .25; }
.dugme .simge { background-image: none; background-color: #171d38; border: 1px solid #222a50; border-radius: 12px; box-shadow: none; padding: 8px; }
.dugme .simge:hover { border-color: #38427a; }
.dugme .simge:checked { border-color: #ff8c24; background-color: #2a2540; }
.dugme .ikinci { background-image: none; background-color: #1c2347; border: 1px solid #2f3866; color: #e8eaf2; border-radius: 12px; box-shadow: none; text-shadow: none; padding: 9px 18px; }
.dugme .ikinci:hover, .dugme .ikinci:focus { border-color: #ff8c24; }
.dugme entry, .dugme spinbutton { background-image: none; background-color: #0b0f1d; color: #e8eaf2; border: 1px solid #2a3050; border-radius: 9px; box-shadow: none; }
.dugme entry:focus { border-color: #ff8c24; }
.dugme .secili { background-image: none; background-color: #0b0f1d; border: 1px solid #2a3050; border-radius: 9px; box-shadow: none; color: #e8eaf2; padding: 5px 12px; }
.dugme .secili:hover, .dugme .secili:focus { border-color: #ff8c24; }
.dugme scale value { color: #e8eaf2; }
.dugme .grup { font-weight: 600; font-size: 12px; color: #a9b1c9; }
.dugme .hata { color: #ffb0a0; }
"""
SIMGE = ["applications-games", "video-television", "multimedia-video-player", "audio-headphones", "applications-office", "accessories-text-editor", "web-browser", "folder",
         "weather-clear-night", "weather-clear", "face-smile", "emblem-favorite", "starred", "preferences-system", "system-shutdown"]
ORNEK = [("Film gecesi", "multimedia-video-player", [("sessiz", "ac"), ("gece", "kapat"), ("ses", "70"), ("uygulama", "canos-tv.desktop")]),
         ("Oyun zamanı", "applications-games", [("hepsi", ""), ("oyun", "ac"), ("uygulama", "canos-oyun-merkezi.desktop")]),
         ("Ders çalış", "applications-office", [("sessiz", "ac"), ("ses", "20"), ("uygulama", "libreoffice-writer.desktop"), ("uygulama", "canos-tarayici.desktop")]),
         ("Yatıyorum", "weather-clear-night", [("sus", ""), ("bitir", "kapat")])]


def sinif(w, *s):
    for x in s: w.get_style_context().add_class(x)
    return w


def yazi(m, *s, sar=60): return sinif(Gtk.Label(label=m, xalign=0, wrap=True, max_width_chars=sar, wrap_mode=Pango.WrapMode.WORD_CHAR), *s)


def dugme(m, f, *s):
    b = sinif(Gtk.Button(label=m, valign=Gtk.Align.CENTER), *s); b.connect("clicked", lambda _b: f())
    return b


def kucuk(simge, ipucu, f):
    b = sinif(Gtk.Button(image=Gtk.Image.new_from_icon_name(simge, Gtk.IconSize.MENU), tooltip_text=ipucu, valign=Gtk.Align.CENTER), "kucuk"); b.connect("clicked", lambda _b: f())
    b.get_accessible().set_name(ipucu)
    return b


def resim(simge, boy):
    r = Gtk.Image.new_from_icon_name(simge, Gtk.IconSize.DIALOG); r.set_pixel_size(boy)
    return r


def uyg_adi(k):
    try: return Gio.DesktopAppInfo.new(k).get_name()
    except TypeError: return "Silinmiş uygulama"


def ozet(d):
    p = []
    for x in d["isler"]:
        i = isler.IS.get(x.get("is")); v = str(x.get("deger", ""))
        if not i: continue
        if i[3] == "uygulama": v = uyg_adi(v) if v else "?"
        elif isinstance(i[3], list): v = {"ac": "açılır", "kapat": "kapanır"}[v] if i[3] is isler.AK and v in ("ac", "kapat") else {"kapat": "bilgisayar kapanır", "yeniden": "yeniden başlar", "uyku": "uyur"}.get(v, v)
        elif i[3] in ("dosya", "klasor", "resim"): v = os.path.basename(v.rstrip("/")) or v
        p.append(i[5].format(v))
    m = ", ".join(p)
    return m[:1].replace("i", "İ").upper() + m[1:] if m else "Henüz iş eklenmemiş"


class UygSec(Gtk.Dialog):
    def __init__(self, ust):
        super().__init__(title="Uygulama seç", transient_for=ust, modal=True, default_width=420, default_height=520); sinif(self, "canos", "dugme")
        k = self.get_content_area(); k.set_spacing(8); k.set_border_width(12)
        self.ara = Gtk.SearchEntry(placeholder_text="Ara"); k.pack_start(self.ara, False, False, 0)
        self.l = Gtk.ListBox(activate_on_single_click=True); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.add(self.l); k.pack_start(s, True, True, 0)
        self.sec = None; duz = lambda t: t.translate(str.maketrans("ıİIşŞçÇğĞöÖüÜ", "iiissccggoouu")).lower()
        for a in sorted((a for a in Gio.AppInfo.get_all() if a.should_show() and not a.get_id().startswith(isler.ON) and a.get_id() != "canos-dugme.desktop"), key=lambda a: duz(a.get_name())):
            r = Gtk.ListBoxRow(); b = Gtk.Box(spacing=12, margin=6); i = Gtk.Image(gicon=a.get_icon(), pixel_size=28) if a.get_icon() else resim("application-x-executable", 28)
            b.pack_start(i, False, False, 0); b.pack_start(Gtk.Label(label=a.get_name(), xalign=0, ellipsize=Pango.EllipsizeMode.END), True, True, 0); r.add(b); r.kimlik = a.get_id(); r.ad = duz(a.get_name()); self.l.add(r)
        self.l.set_filter_func(lambda r: duz(self.ara.get_text()) in r.ad); self.ara.connect("search-changed", lambda _e: self.l.invalidate_filter())
        self.l.connect("row-activated", lambda _l, r: (setattr(self, "sec", r.kimlik), self.response(1)))
        self.ara.connect("activate", lambda _e: next((r.activate() for r in self.l.get_children() if r.get_child_visible()), None))
        self.show_all()


class Pencere(Gtk.ApplicationWindow):
    def __init__(self, uyg):
        wa = (Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)).get_workarea()
        super().__init__(application=uyg, title="Düğmelerim", icon_name="preferences-desktop-keyboard-shortcuts", default_width=min(780, wa.width - 40), default_height=min(660, wa.height - 60), window_position=Gtk.WindowPosition.CENTER)
        canos_ortak.tema_uygula(self); sinif(self, "dugme"); c = Gtk.CssProvider(); c.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), c, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        self.y = Gtk.Stack(); self.add(self.y); self.d = self.ilk = None
        self.connect("delete-event", lambda *_a: not self.birak()); self.liste(); self.show_all()

    def sayfa(self, ad):
        """(içerik, alt çubuk) döner; eski sayfa silinir"""
        for c in self.y.get_children(): c.destroy()
        ana = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=24)
        s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.add(k); ana.pack_start(s, True, True, 0); alt = Gtk.Box(spacing=10, margin=14, margin_start=24, margin_end=24)
        ana.pack_start(alt, False, False, 0); self.y.add_named(ana, ad); self.kaydir = s
        return k, alt

    def sor(self, m, alt, evet):
        d = Gtk.MessageDialog(transient_for=self, modal=True, buttons=Gtk.ButtonsType.NONE, text=m, secondary_text=alt); d.add_buttons("Vazgeç", 0, evet, 1); t = d.run(); d.destroy()
        return t == 1

    # ---- düğmeler ----
    def liste(self):
        self.d = self.ilk = None; k, _alt = self.sayfa("liste"); L = isler.oku()
        u = Gtk.Box(spacing=16); s = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); s.pack_start(yazi("Düğmelerim", "baslik"), False, False, 0)
        s.pack_start(yazi("Birkaç işi tek düğmede topla. Düğme masaüstünde ve Başlat menüsünde durur.", "soluk", sar=52), False, False, 0)
        u.pack_start(s, True, True, 0); u.pack_end(dugme("Yeni düğme", lambda: self.duzenle(None), "ana"), False, False, 0); k.pack_start(u, False, False, 0)
        for d in L:
            b = sinif(Gtk.Box(spacing=14), "serit"); b.pack_start(resim(d["simge"], 40), False, False, 0); s = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
            s.pack_start(yazi(d["ad"], "deger"), False, False, 0); s.pack_start(yazi(ozet(d), "soluk", sar=46), False, False, 0); b.pack_start(s, True, True, 0)
            b.pack_end(kucuk("user-trash-symbolic", "Sil", lambda d=d: self.sil(d)), False, False, 0); b.pack_end(kucuk("document-edit-symbolic", "Düzenle", lambda d=d: self.duzenle(d)), False, False, 0)
            b.pack_end(dugme("Çalıştır", lambda d=d: subprocess.Popen(["canos-dugme-calistir", d["kimlik"]], start_new_session=True), "ikinci"), False, False, 0); k.pack_start(b, False, False, 0)
        var = {d["ad"] for d in L}; O = [o for o in ORNEK if o[0] not in var]
        if O:
            k.pack_start(sinif(Gtk.Label(label="Hazır örnekler: seç, istediğin gibi değiştir", xalign=0, margin_top=8), "grup"), False, False, 0); g = Gtk.Grid(column_spacing=12, row_spacing=12, column_homogeneous=True); k.pack_start(g, False, False, 0)
            for n, (ad, simge, l) in enumerate(O):
                o = {"ad": ad, "simge": simge, "isler": [{"is": i, "deger": v} for i, v in l]}; b = sinif(Gtk.Button(), "is"); ic = Gtk.Box(spacing=12); ic.pack_start(resim(simge, 32), False, False, 0)
                s = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); s.pack_start(yazi(ad, "deger"), False, False, 0); s.pack_start(yazi(ozet(o), "soluk", sar=30), False, False, 0); ic.pack_start(s, True, True, 0); b.add(ic)
                b.connect("clicked", lambda _b, o=o: self.duzenle(o, False)); g.attach(b, n % 2, n // 2, 1, 1)
        self.show_all()

    def sil(self, d):
        if self.sor(f"“{d['ad']}” silinsin mi?", "Masaüstündeki simgesi de gider. Açtığı uygulamalara ve dosyalara dokunulmaz.", "Sil"): isler.sil(d); self.liste()

    # ---- düzenleme ----
    def duzenle(self, d, kayitli=True):
        self.eski = bool(d and kayitli); self.d = json.loads(json.dumps(d)) if d else {"ad": "", "simge": SIMGE[0], "isler": []}
        self.d.setdefault("kimlik", "d" + format(time.time_ns() // 1000000, "x")); k, alt = self.sayfa("duzenle")
        k.pack_start(yazi("Düğmeyi düzenle" if self.eski else "Yeni düğme", "baslik"), False, False, 0)
        self.ad = Gtk.Entry(text=self.d["ad"], placeholder_text="Düğmenin adı", max_length=40); self.ad.connect("changed", lambda e: (self.d.update(ad=e.get_text()), self.uyar(""))); k.pack_start(self.ad, False, False, 0)
        f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, min_children_per_line=8, max_children_per_line=16, row_spacing=4, column_spacing=4); ilk = None; t = Gtk.IconTheme.get_default()
        for s in [x for x in dict.fromkeys([self.d["simge"], *SIMGE]) if t.has_icon(x)]:
            b = sinif(Gtk.RadioButton.new_from_widget(ilk), "simge"); ilk = ilk or b; b.set_mode(False); b.add(resim(s, 26)); b.set_active(s == self.d["simge"]); b.connect("toggled", lambda b, s=s: b.get_active() and self.d.update(simge=s)); f.add(b)
        k.pack_start(f, False, False, 0); k.pack_start(sinif(Gtk.Label(label="Basınca sırayla şunlar olur", xalign=0, margin_top=4), "grup"), False, False, 0)
        self.k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); k.pack_start(self.k, False, False, 0)
        e = sinif(Gtk.MenuButton(label="İş ekle", halign=Gtk.Align.START, popover=self.ekle_menu()), "ikinci"); k.pack_start(e, False, False, 0); self.e = e
        self.masa = Gtk.CheckButton(label="Masaüstüne koy", active=not self.eski or isler.masaustunde(self.d), margin_top=6); k.pack_start(self.masa, False, False, 0)
        alt.pack_start(dugme("Vazgeç", lambda: self.birak() and self.liste(), "ikinci"), False, False, 0); self.u = yazi("", "hata", sar=34); alt.pack_start(self.u, True, True, 0)
        alt.pack_end(dugme("Kaydet", self.kaydet, "ana"), False, False, 0); alt.pack_end(dugme("Dene", self.dene, "ikinci"), False, False, 0)
        self.ilk = None if d and not kayitli else self.hal(); self.satirlar(); self.show_all(); (self.ad if not self.d["ad"] else e).grab_focus()

    def hal(self): return json.dumps(self.d) + str(self.masa.get_active())

    def birak(self):
        return self.d is None or self.ilk in (None, self.hal()) or self.sor("Değişiklikler kaydedilmedi", "Çıkarsan yaptığın değişiklik gider.", "Kaydetmeden çık")

    def uyar(self, m): self.u.set_text(m)

    def ekle_menu(self):
        p = sinif(Gtk.Popover(), "canos", "dugme"); g = Gtk.Box(spacing=14, margin=10); p.add(g); ob = {}
        for kod, i in isler.IS.items():
            if not i[7](): continue
            if i[0] not in ob: ob[i[0]] = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); ob[i[0]].pack_start(sinif(Gtk.Label(label=i[0], xalign=0, margin=6), "grup"), False, False, 0); g.pack_start(ob[i[0]], False, False, 0)
            b = sinif(Gtk.Button(), "kucuk"); ic = Gtk.Box(spacing=10); ic.pack_start(Gtk.Image.new_from_icon_name(i[2], Gtk.IconSize.MENU), False, False, 0); ic.pack_start(Gtk.Label(label=i[1], xalign=0), True, True, 0); b.add(ic)
            b.connect("clicked", lambda _b, kod=kod: (p.popdown(), self.ekle(kod))); ob[i[0]].pack_start(b, False, False, 0)
        g.show_all()
        return p

    def ekle(self, kod):
        i = isler.IS[kod]; x = {"is": kod, "deger": i[4]}
        if i[3] in ("uygulama", "dosya", "klasor", "resim"):
            x["deger"] = self.sec(i[3])
            if not x["deger"]: return
        L = self.d["isler"]
        if kod == "bitir": L[:] = [y for y in L if y["is"] != "bitir"]
        L.insert(len(L) - 1 if L and L[-1]["is"] == "bitir" else len(L), x); self.uyar(""); self.satirlar(x)
        GLib.timeout_add(80, lambda: self.kaydir.get_vadjustment().set_value(1e6))

    def sec(self, tur):
        if tur == "uygulama":
            d = UygSec(self); d.run(); v = d.sec; d.destroy()
            return v
        d = Gtk.FileChooserDialog(title="Klasör seç" if tur == "klasor" else "Dosya seç", transient_for=self, action=Gtk.FileChooserAction.SELECT_FOLDER if tur == "klasor" else Gtk.FileChooserAction.OPEN); d.add_buttons("Vazgeç", 0, "Seç", 1); d.set_default_response(1)
        if tur == "resim": f = Gtk.FileFilter(); f.set_name("Resimler"); f.add_pixbuf_formats(); d.add_filter(f)
        v = d.get_filename() if d.run() == 1 else None; d.destroy()
        return v

    def satirlar(self, odak=None):
        for c in self.k.get_children(): c.destroy()
        L = self.d["isler"]
        if not L: self.k.pack_start(yazi("Henüz iş yok. “İş ekle”ye bas.", "soluk"), False, False, 0)
        for n, x in enumerate(L):
            i = isler.IS.get(x.get("is"))
            b = sinif(Gtk.Box(spacing=10), "is-satiri"); b.pack_start(Gtk.Image.new_from_icon_name(i[2] if i else "dialog-question-symbolic", Gtk.IconSize.MENU), False, False, 0)
            b.pack_start(Gtk.Label(label=i[1] if i else "Bilinmeyen iş", xalign=0, width_chars=18), False, False, 0); w = self.deger(x, i[3]) if i else None
            if w: w.set_valign(Gtk.Align.CENTER); b.pack_start(w, True, True, 0)
            b.pack_end(kucuk("window-close-symbolic", "Bu işi çıkar", lambda n=n: (L.pop(n), self.satirlar())), False, False, 0)
            sabit = x.get("is") == "bitir"; a = kucuk("go-down-symbolic", "Aşağı al", lambda n=n: self.tasi(n, 1)); a.set_sensitive(not sabit and n + 1 < len(L) and L[n + 1].get("is") != "bitir"); b.pack_end(a, False, False, 0)
            y = kucuk("go-up-symbolic", "Yukarı al", lambda n=n: self.tasi(n, -1)); y.set_sensitive(not sabit and n > 0); b.pack_end(y, False, False, 0); self.k.pack_start(b, False, False, 0)
            if x is odak and isinstance(w, Gtk.Entry): GLib.idle_add(w.grab_focus)
        self.k.show_all()

    def tasi(self, n, y): L = self.d["isler"]; L[n], L[n + y] = L[n + y], L[n]; self.satirlar()

    def deger(self, x, tur):
        koy = lambda v: (x.update(deger=str(v)), self.uyar(""))
        if isinstance(tur, list):
            c = Gtk.ComboBoxText(halign=Gtk.Align.START)
            for a, m in tur: c.append(a, m)
            c.set_active_id(x["deger"]); c.connect("changed", lambda c: koy(c.get_active_id()))
            return c
        if tur == "yazi":
            e = Gtk.Entry(text=x["deger"], placeholder_text="örnek: youtube.com"); e.connect("changed", lambda e: koy(e.get_text()))
            return e
        if tur == "yuzde":
            s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5); s.set_value_pos(Gtk.PositionType.RIGHT); s.connect("format-value", lambda _s, v: f"%{v:.0f}"); s.set_value(isler.yuzde(x["deger"])); s.connect("value-changed", lambda s: koy(int(s.get_value())))
            return s
        if tur == "saniye":
            s = Gtk.SpinButton.new_with_range(1, 120, 1); s.set_halign(Gtk.Align.START); s.set_value(int(x["deger"]) if x["deger"].isdigit() else 5); s.connect("value-changed", lambda s: koy(s.get_value_as_int()))
            return s
        if tur:
            m = lambda: uyg_adi(x["deger"]) if tur == "uygulama" and x["deger"] else os.path.basename(x["deger"].rstrip("/")) or x["deger"] or "Seç"
            b = sinif(Gtk.Button(label=m(), halign=Gtk.Align.START, tooltip_text="Değiştir"), "secili"); b.get_child().set_ellipsize(Pango.EllipsizeMode.MIDDLE); b.get_child().set_max_width_chars(34)
            b.connect("clicked", lambda b: (v := self.sec(tur)) and (koy(v), b.set_label(m()), b.get_child().set_ellipsize(Pango.EllipsizeMode.MIDDLE)))
            return b

    def eksik(self):
        if not self.d["isler"]: return "Önce bir iş ekle."
        return "Site adresi eksik ya da yanlış." if any(x.get("is") == "site" and not isler.adres(x["deger"]) for x in self.d["isler"]) else ""

    def dene(self):
        if h := self.eksik(): return self.uyar(h)
        p = subprocess.Popen(["canos-dugme", "dene"], stdin=subprocess.PIPE, start_new_session=True, text=True); p.stdin.write(json.dumps({**self.d, "ad": self.d["ad"].strip() or "Yeni düğme"})); p.stdin.close()

    def kaydet(self):
        self.d["ad"] = " ".join(self.d["ad"].split())
        if h := "Düğmeye bir ad ver." if not self.d["ad"] else self.eksik(): return self.uyar(h)
        try: isler.kaydet(self.d, self.masa.get_active())
        except OSError as e: return self.uyar(f"Kaydedilemedi: {e.strerror}")
        self.liste()


class Uyg(Gtk.Application):
    def do_activate(self): (self.get_active_window() or Pencere(self)).present()


if __name__ == "__main__": GLib.set_prgname("canos-dugme"); sys.exit(Uyg(application_id="org.canos.Dugme").run([]))
