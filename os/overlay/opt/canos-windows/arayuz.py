"""Windows Programları penceresi, sorular ve parça kurma. Kapanınca arkada hiçbir şey kalmaz."""
import hashlib, json, os, subprocess, tempfile, threading, urllib.error, urllib.parse, urllib.request
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gio, GLib, Gtk, Pango
import canos_ortak, incele, kum

MS = "Microsoft'un kendi kurulum penceresi açılacak. Koşullarını orada okuyup onaylarsan kurulur."


def parcalar(): return canos_ortak.ayar("windows-parcalari.json")["parcalar"]


def net_parcasi(n, bit):
    """Yeni .NET sürümü için parça. Adres ve doğrulama özeti Microsoft'un sürüm listesinden gelir."""
    v = n[1]; web = n[0] == "Microsoft.AspNetCore.App"
    return {"kimlik": f"net{v}-{bit}", "ad": f".NET {v}" + (" (web)" if web else ""), "aciklama": "", "mb": 60, "sahip": "Microsoft", "net": (v, "x64" if bit == 64 else "x86", web), "dosya": [], "var": []}


def soru(baslik, yazi, *dugme, ust=None):
    """Düğme sırasını döndürür; kapatılırsa 0'dan küçük"""
    p = Gtk.MessageDialog(text=baslik, secondary_text=yazi, title="Windows programı", icon_name="wine", transient_for=ust, modal=bool(ust), buttons=Gtk.ButtonsType.NONE, window_position=Gtk.WindowPosition.CENTER)
    canos_ortak.tema_uygula(p)
    for i, m in enumerate(dugme): b = p.add_button(m, i)
    if len(dugme) > 1: b.get_style_context().add_class("ana"); p.set_default_response(len(dugme) - 1)
    c = p.run(); p.destroy()
    while Gtk.events_pending(): Gtk.main_iteration()
    return c


def sec(ust=None):
    d = Gtk.FileChooserNative.new("Windows programını seç", ust, Gtk.FileChooserAction.OPEN, "Aç", "Vazgeç"); f = Gtk.FileFilter(); f.set_name("Windows programı (.exe, .msi)")
    for x in ("exe", "msi", "bat"): f.add_pattern("*." + x); f.add_pattern("*." + x.upper())
    d.add_filter(f); i = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
    if i: d.set_current_folder(i)
    return d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None


class Is(Gtk.Dialog):
    """Uzun iş: arkada yürür, çubuk ilerler, Vazgeç ile durur"""
    def __init__(s, baslik, ust, f):
        super().__init__(title="Windows programı", icon_name="wine", transient_for=ust, modal=True, resizable=False, window_position=Gtk.WindowPosition.CENTER)
        canos_ortak.tema_uygula(s); s.dur = threading.Event(); s.son = None; k = s.get_content_area(); k.set_spacing(12); k.set_border_width(22)
        b = Gtk.Label(label=baslik, xalign=0); b.get_style_context().add_class("deger"); s.yazi = Gtk.Label(xalign=0, wrap=True, max_width_chars=52, width_chars=46); s.yazi.get_style_context().add_class("soluk")
        s.cubuk = Gtk.ProgressBar()
        for w in (b, s.yazi, s.cubuk): k.add(w)
        s.vaz = s.add_button("Vazgeç", 0); s.connect("response", lambda *_: s.dur.set()); s.connect("delete-event", lambda *_: s.dur.set() or True)
        s.atan = GLib.timeout_add(120, lambda: s.cubuk.pulse() or True); s.show_all()

        def yurut():
            try: s.son = f(s)
            except Durdu: s.son = "durdu"
            except Exception as h: s.son = str(h) or type(h).__name__
            GLib.idle_add(Gtk.main_quit)
        threading.Thread(target=yurut, daemon=True).start(); Gtk.main()
        if s.atan: GLib.source_remove(s.atan)
        s.destroy()
        while Gtk.events_pending(): Gtk.main_iteration()

    def de(s, m, oran=None, dursun=True):
        def y():
            s.yazi.set_text(m); s.vaz.set_sensitive(dursun)
            if oran is not None:
                if s.atan: GLib.source_remove(s.atan); s.atan = None
                s.cubuk.set_fraction(min(oran, 1))
            elif not s.atan: s.atan = GLib.timeout_add(120, lambda: s.cubuk.pulse() or True)
        GLib.idle_add(y)


class Durdu(Exception): pass


SITE = (".microsoft.com", ".winehq.org", ".visualstudio.com", "//aka.ms")


def resmi(u):
    p = urllib.parse.urlsplit(u); return p.scheme == "https" and ("//" + (p.hostname or "")).endswith(SITE)


class Yonlendir(urllib.request.HTTPRedirectHandler):
    def redirect_request(s, istek, fp, kod, m, h, yeni):
        if not resmi(yeni): raise OSError("İndirme adresi yapımcının sitesi dışına gidiyor, durduruldu.")
        return super().redirect_request(istek, fp, kod, m, h, yeni)


def ac(u):
    if not resmi(u): raise OSError("İndirme adresi yapımcının sitesi değil, durduruldu.")
    return urllib.request.build_opener(Yonlendir).open(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}), timeout=30)


def indir(d, hedef, de, dur):
    oz = hashlib.new("sha512" if d.get("sha512") else "sha256"); al = 0
    with ac(d["url"]) as r, open(hedef, "wb") as f:
        top = int(r.headers.get("Content-Length") or 0)
        while b := r.read(1 << 18):
            if dur.is_set(): raise Durdu
            f.write(b); oz.update(b); al += len(b); de(al, top)
    if top and al != top: raise OSError("İndirme yarım kaldı.")
    bek = d.get("sha512") or d.get("sha256")
    if bek and oz.hexdigest() != bek.lower(): raise OSError("İnen dosya beklenenle aynı değil, güvenlik için kurulmadı.")


def net_dosyasi(v, mimari, web):
    with ac(f"https://builds.dotnet.microsoft.com/dotnet/release-metadata/{v}/releases.json") as r: j = json.load(r)
    for s in j["releases"]:
        for bolum in (["aspnetcore-runtime"] if web else ["windowsdesktop"]):
            for f in (s.get(bolum) or {}).get("files", []):
                if f["name"] == f"{'aspnetcore' if web else 'windowsdesktop'}-runtime-win-{mimari}.exe": return [{"url": f["url"], "sha512": f["hash"]}]
    raise OSError("Microsoft'un listesinde bu sürüm bulunamadı.")


def kur(p, ust=None):
    """Parçayı indirir ve kurar. Kurulduysa True"""
    def yap(s):
        if not kum.hazir(): s.de("Windows klasörü hazırlanıyor. Yalnız ilk seferde olur.", dursun=False); kum.hazirla() or _hata("Windows klasörü hazırlanamadı. Diskte yer kaldığını denetle.")
        s.de("Bağlanılıyor…")
        with tempfile.TemporaryDirectory(prefix=".indirilen-", dir=kum.KOK) as g:
            l = net_dosyasi(*p["net"]) if p.get("net") else p["dosya"]; y = []
            for i, d in enumerate(l):
                y.append(f"{g}/{i}-{os.path.basename(urllib.parse.urlsplit(d['url']).path)}")
                indir(d, y[-1], lambda a, t, i=i: s.de(f"İndiriliyor: {a / 1e6:.0f} MB" + (f" / {t / 1e6:.0f} MB" if t else "") + (f"  ({i + 1}. dosya, toplam {len(l)})" if len(l) > 1 else ""), a / t if t else None), s.dur)
            for a in y:
                s.de("Kuruluyor…" if a.endswith(".msi") else "Microsoft'un penceresinde onayını bekliyor.", dursun=False)
                r, _, h = kum.calistir(["wine", "msiexec", "/i", a, "/qn"] if a.endswith(".msi") else ["wine", a])
        return ""
    i = Is(p["ad"] + " kuruluyor", ust, yap)
    if i.son == "durdu": return False
    tamam = incele.net_kurulu(("Microsoft.AspNetCore.App" if p["net"][2] else "Microsoft.WindowsDesktop.App", p["net"][0]), 64 if p["net"][1] == "x64" else 32, kum.C) if p.get("net") else incele.kurulu(p, kum.C)
    if not i.son and tamam: return True
    ag = i.son and ("urlopen" in i.son or "timed out" in i.son)
    soru(f"{p['ad']} kurulamadı", "İnternete ulaşılamadı. Bağlantını denetleyip yeniden dene." if ag else i.son or "Kurulum bitmeden kapandı ya da onaylanmadı. İstediğin zaman “Windows Programları” penceresinden yeniden deneyebilirsin.", "Tamam", ust=ust)
    return False


def _hata(m): raise OSError(m)


def iste(ad, neden, p, ust=None):
    """Eksik parçayı sorar ve kurar: "kur", "yine" (kurmadan dene) ya da None"""
    yazi = f"{neden}\n\nYaklaşık {p['mb']} MB, {p['sahip']} sitesinden iner." + (f" {MS}" if p["sahip"] == "Microsoft" else " Açık kaynaklı, ücretsizdir.")
    c = soru(f"{ad} için bir parça eksik", yazi, "Vazgeç", "Kurmadan dene", "Kur ve aç", ust=ust)
    return ("kur" if kur(p, ust) else None) if c == 2 else "yine" if c == 1 else None


def etiket(m, *s):
    w = Gtk.Label(label=m, xalign=0, ellipsize=Pango.EllipsizeMode.END)
    for x in s: w.get_style_context().add_class(x)
    return w


class Pencere(Gtk.Window):
    def __init__(s, dosya_ac):
        super().__init__(title="Windows Programları", icon_name="wine", default_width=620, default_height=640, window_position=Gtk.WindowPosition.CENTER); canos_ortak.tema_uygula(s); s.dosya_ac = dosya_ac
        d = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, border_width=24); b = Gtk.Box(spacing=12); y = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        y.add(etiket("Windows Programları", "baslik")); y.add(etiket("Bir .exe dosyasına çift tıklaman yeter. Kurduğun programlar burada ve Başlat'ta durur.", "soluk")); b.pack_start(y, True, True, 0)
        d.pack_start(b, False, False, 0); k = Gtk.Box(spacing=10)
        for m, f, c in (("Program aç…", s.sec, "ana"), ("Program kaldır", lambda: s.arac("uninstaller"), ""), ("Takılanı kapat", s.kapat, "")):
            x = Gtk.Button(label=m); x.connect("clicked", lambda _b, f=f: f()); x.get_style_context().add_class(c) if c else None; k.add(x)
        d.pack_start(k, False, False, 0); s.ic = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); r = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); r.add(s.ic); d.pack_start(r, True, True, 0)
        s.add(d); s.doldur(); s.connect("destroy", Gtk.main_quit); s.show_all()

    def satir(s, simge, ad, alt, dugme, f):
        k = Gtk.Box(spacing=12); k.get_style_context().add_class("serit"); g = Gtk.Image()
        if simge:
            if simge.startswith("/"):
                try: g.set_from_gicon(Gio.FileIcon.new(Gio.File.new_for_path(simge)), Gtk.IconSize.DND)
                except GLib.Error: pass
            else: g.set_from_icon_name(simge, Gtk.IconSize.DND)
            g.set_pixel_size(32); k.add(g)
        y = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER); y.add(etiket(ad, "deger"))
        if alt: y.add(etiket(alt, "soluk"))
        k.pack_start(y, True, True, 0)
        if f: b = Gtk.Button(label=dugme, valign=Gtk.Align.CENTER); b.get_accessible().set_name(f"{ad}: {dugme}"); b.connect("clicked", lambda _b: f()); k.add(b)
        else: k.add(etiket(dugme, "soluk"))
        s.ic.add(k)

    def doldur(s):
        for w in s.ic.get_children(): w.destroy()
        l = kum.kurulu_programlar()
        if l:
            s.ic.add(etiket("KURDUKLARIN", "altbaslik"))
            for ad, simge, y in l: s.satir(simge, ad, "", "Aç", lambda y=y: Gio.DesktopAppInfo.new_from_filename(y).launch([], None))
        s.ic.add(etiket("YARDIMCI PARÇALAR", "altbaslik"))
        for p in parcalar():
            v = incele.kurulu(p, kum.C); s.satir("", p["ad"], p["aciklama"] + ("" if v else f"  ·  ~{p['mb']} MB"), "Kurulu" if v else "Kur", None if v else lambda p=p: s.kur(p))
        s.ic.show_all()

    def kur(s, p):
        if p["sahip"] == "Microsoft" and soru(p["ad"], MS, "Vazgeç", "İndir", ust=s) != 1: return
        kur(p, s); s.doldur()

    def sec(s):
        y = sec(s)
        if y: s.dosya_ac(y)

    def arac(s, ad):
        if not kum.hazir(): return soru("Henüz kurulu Windows programı yok", "", "Tamam", ust=s)
        s.set_sensitive(False)
        def is_(): kum.calistir(["wine", ad]); kum.menu(); GLib.idle_add(lambda: (s.set_sensitive(True), s.doldur()) and False)
        threading.Thread(target=is_, daemon=True).start()

    def kapat(s):
        if soru("Açık Windows programları kapatılsın mı?", "Kaydedilmemiş işler gider.", "Vazgeç", "Kapat", ust=s) == 1: subprocess.run([kum.WINE + "/bin/wineserver", "-k"], env=kum.ortam())


def pencere(dosya_ac): Pencere(dosya_ac); Gtk.main()
