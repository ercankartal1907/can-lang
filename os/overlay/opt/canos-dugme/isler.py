"""Düğmelerin kaydı ve işleri. Arayüz yüklemez: düğmeye basılınca yalnız bu dosya çalışır, iş bitince kapanır.
  isler.py calistir KIMLIK     isler.py dene  (düğme JSON olarak girişten okunur)"""
import fcntl, glob, hashlib, json, os, re, subprocess, sys, time
sys.path.insert(0, "/opt/can-asistan")
import ayar_komut

EV = os.path.expanduser("~")
DOSYA = EV + "/.config/can-os/dugmeler.json"
UYG = (os.environ.get("XDG_DATA_HOME") or EV + "/.local/share") + "/applications"
ON = "canos-dugme-"
CANLI = "boot=casper" in open("/proc/cmdline").read()
YOK = object()                                      # bu bilgisayarda o donanım yok: uyarmadan geçilir (USB başka bilgisayara takılabilir)
AK = [("ac", "Aç"), ("kapat", "Kapat")]
SON = {"kapat": ("Bilgisayar kapanacak", "poweroff"), "yeniden": ("Bilgisayar yeniden başlayacak", "reboot"), "uyku": ("Bilgisayar uykuya geçecek", "suspend")}


# ---- kayıt ----
def oku():
    try:
        with open(DOSYA, encoding="utf-8") as f: l = json.load(f)
        return [d for d in l if isinstance(d, dict) and re.fullmatch(r"[a-z0-9]{1,32}", str(d.get("kimlik"))) and isinstance(d.get("isler"), list)]
    except FileNotFoundError: return []
    except (OSError, ValueError, TypeError):
        try: os.replace(DOSYA, DOSYA + ".bozuk")
        except OSError: pass
        return []


def _yaz(yol, metin, izin=0o644):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol + ".yeni", "w", encoding="utf-8") as f: f.write(metin)
    os.chmod(yol + ".yeni", izin); os.replace(yol + ".yeni", yol)


def masaustu():
    try: y = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired): y = ""
    return y if y and os.path.isdir(y) and os.path.realpath(y) != os.path.realpath(EV) else EV + "/Desktop"


def _simge_metni(d):
    ad = " ".join(d["ad"].split()).replace("\\", "\\\\")
    return (f"[Desktop Entry]\nType=Application\nName={ad}\nExec=canos-dugme-calistir {d['kimlik']}\nIcon={d['simge']}\nTerminal=false\n"
            f"StartupNotify=false\nCategories=Utility;\nComment=Kendi düğmen\n")


def masaustunde(d): return os.path.exists(f"{masaustu()}/{ON}{d['kimlik']}.desktop")


def kaydet(d, masa=True):
    l = oku(); i = next((i for i, x in enumerate(l) if x["kimlik"] == d["kimlik"]), None)
    if i is None: l.append(d)
    else: l[i] = d
    _yaz(DOSYA, json.dumps(l, ensure_ascii=False, indent=1))
    m = _simge_metni(d); _yaz(f"{UYG}/{ON}{d['kimlik']}.desktop", m)
    y = f"{masaustu()}/{ON}{d['kimlik']}.desktop"
    if not masa: return _sil(y)
    _yaz(y, m, 0o755)                                # XFCE "güvenilmeyen başlatıcı" diye sormasın
    subprocess.run(["gio", "set", y, "metadata::trusted", "true"], capture_output=True)
    subprocess.run(["gio", "set", "-t", "string", y, "metadata::xfce-exe-checksum", hashlib.sha256(m.encode()).hexdigest()], capture_output=True)


def _sil(y):
    try: os.remove(y)
    except FileNotFoundError: pass


def sil(d):
    _yaz(DOSYA, json.dumps([x for x in oku() if x["kimlik"] != d["kimlik"]], ensure_ascii=False, indent=1))
    _sil(f"{UYG}/{ON}{d['kimlik']}.desktop"); _sil(f"{masaustu()}/{ON}{d['kimlik']}.desktop")


# ---- işler: her biri "" (oldu), hata yazısı ya da YOK döner ----
def baslat(*k, sure=4):
    """Programı bizden ayrı başlatır. Tarayıcı gibi açık kalanlar beklenmez ve kapatılmaz; yalnız hemen çıkan hata yakalanır."""
    try: return subprocess.Popen(k, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True).wait(sure)
    except subprocess.TimeoutExpired: return 0
    except OSError: return 127


def adres(v):
    v = v.strip()
    if not v: return None
    if not re.match(r"(?i)https?://", v): v = None if re.match(r"(?i)[a-z][a-z0-9+-]*:(?!\d)", v) else "https://" + v
    return v if v and re.fullmatch(r"(?i)https?://[^\s/?#]+[^\s]*", v) else None


def uygulama(v):
    if not v: return "uygulama seçilmemiş"
    if v.startswith(ON) or "/" in v: return "düğme başka bir düğmeyi açamaz"
    return "" if baslat("gtk-launch", v) == 0 else "uygulama bulunamadı, silinmiş olabilir"


def site(v):
    a = adres(v)
    return "site adresi yanlış" if not a else "" if baslat("xdg-open", a) == 0 else "site açılamadı"


def dosya(v):
    return "dosya ya da klasör yerinde değil" if not v or not os.path.exists(v) else "" if baslat("xdg-open", v) == 0 else "bunu açacak program yok"


def _xprop(*k):
    try: return subprocess.run(("xprop", *k), capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired): return ""


def pencereler():
    """[(numara, {sınıf adları})] yalnız normal pencereler; görev çubuğu, masaüstü ve bu uygulama sayılmaz"""
    for n in re.findall(r"0x[0-9a-f]+", _xprop("-root", "-notype", "_NET_CLIENT_LIST")):
        t = _xprop("-id", n, "-notype", "WM_CLASS", "_NET_WM_WINDOW_TYPE")
        if re.search(r"TYPE_(DESKTOP|DOCK|SPLASH|NOTIFICATION)", t): continue
        s = {x.lower() for x in re.findall(r'"([^"]*)"', t.split("\n")[0])}
        if not {"canos-dugme", "canos-dugme-soru"} & s: yield int(n, 16), s


def siniflar(kimlik):
    """Uygulamanın pencerelerinde görülebilecek sınıf adları"""
    s = {kimlik.removesuffix(".desktop").lower()}
    for k in (UYG, "/usr/local/share/applications", "/usr/share/applications", "/var/lib/flatpak/exports/share/applications"):
        try: t = open(f"{k}/{kimlik}", encoding="utf-8", errors="replace").read()
        except OSError: continue
        m = re.search(r"^StartupWMClass=(.+)$", t, re.M); e = re.search(r'^Exec="?([^\s"]+)', t, re.M)
        if m: s.add(m[1].strip().lower())
        if e and os.path.basename(e[1]) not in ("env", "sh", "bash", "python3", "flatpak", "xfce4-terminal"): s.add(os.path.basename(e[1]).lower())
        break
    return s | {x.rsplit(".", 1)[-1] for x in s if x.count(".") >= 2}


def _kapat(nolar):
    """Pencereye "kapan" der; kaydedilmemiş işi olan program kendi sorusunu sorar, zorla kapatılmaz."""
    import ctypes as C
    class Ileti(C.Structure):
        _fields_ = [("type", C.c_int), ("serial", C.c_ulong), ("send_event", C.c_int), ("display", C.c_void_p), ("window", C.c_ulong), ("message_type", C.c_ulong), ("format", C.c_int), ("l", C.c_long * 5)]
    class Olay(C.Union): _fields_ = [("i", Ileti), ("bos", C.c_long * 24)]
    X = C.CDLL("libX11.so.6"); X.XOpenDisplay.restype = C.c_void_p; X.XOpenDisplay.argtypes = [C.c_char_p]
    X.XDefaultRootWindow.restype = X.XInternAtom.restype = C.c_ulong; X.XDefaultRootWindow.argtypes = X.XFlush.argtypes = X.XCloseDisplay.argtypes = [C.c_void_p]
    X.XInternAtom.argtypes = [C.c_void_p, C.c_char_p, C.c_int]; X.XSendEvent.argtypes = [C.c_void_p, C.c_ulong, C.c_int, C.c_long, C.POINTER(Olay)]
    d = X.XOpenDisplay(None)
    if not d: return "ekrana ulaşılamadı"
    for n in nolar:
        o = Olay(); o.i.type = 33; o.i.window = n; o.i.message_type = X.XInternAtom(d, b"_NET_CLOSE_WINDOW", 0); o.i.format = 32; o.i.l[1] = 2
        X.XSendEvent(d, X.XDefaultRootWindow(d), 0, 0x180000, C.byref(o))
    X.XFlush(d); X.XCloseDisplay(d)
    return ""


def kapat(v):
    if not v: return "uygulama seçilmemiş"
    s = siniflar(v); n = [x for x, k in pencereler() if k & s]
    return _kapat(n) if n else ""


def hepsini_kapat(_v):
    n = [x for x, _ in pencereler()]
    if not n: return ""
    h = _kapat(n); son = time.monotonic() + 6        # sonraki iş yeni pencere açabilir: önce bunlar gitsin
    while not h and time.monotonic() < son and {x for x, _ in pencereler()} & set(n): time.sleep(.3)
    return h


def yuzde(v):
    try: return max(0, min(100, int(v)))
    except (TypeError, ValueError): return 50


def ses(v):
    if v == "sus": return ayar_komut.ses("set-mute", "@DEFAULT_AUDIO_SINK@", "1") and "ses kapatılamadı"
    return (ayar_komut.ses("set-mute", "@DEFAULT_AUDIO_SINK@", "0") or ayar_komut.ses("set-volume", "@DEFAULT_AUDIO_SINK@", f"{yuzde(v)}%")) and "ses ayarlanamadı, ses aygıtı yok"


def xf(kanal, yol, ac): return ayar_komut.calis("xfconf-query", "-c", kanal, "-p", yol, "-n", "-t", "bool", "-s", "true" if ac else "false") and "ayar değişmedi"


def gece(v):
    try: t = subprocess.run(["xfconf-query", "-c", "xfce4-panel", "-p", "/plugins", "-lv"], capture_output=True, text=True, timeout=6).stdout
    except (OSError, subprocess.TimeoutExpired): t = ""
    m = re.search(r"^(/plugins/plugin-\d+)\s+canos-hizli$", t, re.M)
    return xf("xfce4-panel", m[1] + "/night-light", v == "ac") if m else "gece ışığı yalnız Yeni görünümde var"


def bluetooth(v):
    if not bt_var(): return YOK
    if v == "ac": baslat("rfkill", "unblock", "bluetooth")
    return ayar_komut.calis("bluetoothctl", "power", "on" if v == "ac" else "off") and "Bluetooth değişmedi"


def bekle(v):
    try: time.sleep(max(1, min(120, int(v))))
    except (TypeError, ValueError): pass
    return ""


parlak_var = lambda: bool(glob.glob("/sys/class/backlight/*"))
wifi_var = lambda: bool(glob.glob("/sys/class/net/*/wireless") + glob.glob("/sys/class/net/*/phy80211"))
bt_var = lambda: bool(glob.glob("/sys/class/bluetooth/hci*"))
HEP = lambda: True
# kod: (öbek, ad, simge, değer türü, ilk değer, özet, çalıştır, var mı)
IS = {
    "uygulama": ("Aç", "Uygulama aç", "view-app-grid-symbolic", "uygulama", "", "{} açılır", uygulama, HEP),
    "site": ("Aç", "Site aç", "web-browser-symbolic", "yazi", "", "{} açılır", site, HEP),
    "dosya": ("Aç", "Dosya aç", "text-x-generic-symbolic", "dosya", "", "{} açılır", dosya, HEP),
    "klasor": ("Aç", "Klasör aç", "folder-symbolic", "klasor", "", "{} açılır", dosya, HEP),
    "ses": ("Ayarla", "Ses düzeyi", "audio-volume-high-symbolic", "yuzde", "50", "ses %{}", ses, HEP),
    "sus": ("Ayarla", "Sesi kapat", "audio-volume-muted-symbolic", None, "", "ses kapanır", lambda _v: ses("sus"), HEP),
    "parlaklik": ("Ayarla", "Ekran parlaklığı", "display-brightness-symbolic", "yuzde", "60", "parlaklık %{}", lambda v: ayar_komut.parlaklik(yuzde(v), 0) if parlak_var() else YOK, parlak_var),
    "gece": ("Ayarla", "Gece ışığı", "night-light-symbolic", AK, "ac", "gece ışığı {}", gece, HEP),
    "sessiz": ("Ayarla", "Rahatsız etme", "notifications-disabled-symbolic", AK, "ac", "rahatsız etme {}", lambda v: xf("xfce4-notifyd", "/do-not-disturb", v == "ac"), HEP),
    "oyun": ("Ayarla", "Oyun modu", "applications-games-symbolic", AK, "ac", "oyun modu {}", lambda v: ayar_komut.calis("canos-oyun-an", "basla" if v == "ac" else "bitir") and "oyun modu değişmedi", HEP),
    "wifi": ("Ayarla", "Wi-Fi", "network-wireless-symbolic", AK, "ac", "Wi-Fi {}", lambda v: (ayar_komut.calis("nmcli", "radio", "wifi", "on" if v == "ac" else "off") and "Wi-Fi değişmedi") if wifi_var() else YOK, wifi_var),
    "bluetooth": ("Ayarla", "Bluetooth", "bluetooth-active-symbolic", AK, "ac", "Bluetooth {}", bluetooth, bt_var),
    "resim": ("Ayarla", "Arka plan resmi", "preferences-desktop-wallpaper-symbolic", "resim", "", "arka plan {}", lambda v: ayar_komut.calis("canos-arkaplan", v) and "arka plan değişmedi" if v and os.path.exists(v) else "resim yerinde değil", HEP),
    "kapat": ("Kapat ve bitir", "Uygulama kapat", "window-close-symbolic", "uygulama", "", "{} kapanır", kapat, HEP),
    "hepsi": ("Kapat ve bitir", "Bütün pencereleri kapat", "edit-clear-all-symbolic", None, "", "pencereler kapanır", hepsini_kapat, HEP),
    "bekle": ("Kapat ve bitir", "Biraz bekle", "preferences-system-time-symbolic", "saniye", "5", "{} saniye bekler", bekle, HEP),
    "kilit": ("Kapat ve bitir", "Ekranı kilitle", "system-lock-screen-symbolic", None, "", "ekran kilitlenir", lambda _v: YOK if CANLI else "" if baslat("xflock4") == 0 else "ekran kilitlenemedi", lambda: not CANLI),
    "bitir": ("Kapat ve bitir", "Bilgisayarı kapat", "system-shutdown-symbolic", [("kapat", "Kapat"), ("yeniden", "Yeniden başlat"), ("uyku", "Uyut")], "kapat", "{}", lambda v: ayar_komut.calis("systemctl", SON.get(v, SON["kapat"])[1]) and "bilgisayar buna izin vermedi", HEP),
}


def soru(d):
    """Kapatma işi varsa baştan sorulur, sonra hiç araya girilmez."""
    b = next((x for x in d["isler"] if x.get("is") == "bitir"), None)
    return b and SON.get(b.get("deger"), SON["kapat"])[0] + "." + ("" if b.get("deger") == "uyku" else " Kaydetmediğin işler kaybolur.")


def calistir(d):
    hata = []
    for x in sorted(d["isler"], key=lambda x: x.get("is") == "bitir"):      # kapatma hep en son
        i = IS.get(x.get("is"))
        if not i: hata.append("bilinmeyen iş"); continue
        try: s = i[6](str(x.get("deger", "")))
        except Exception as e: s = f"{type(e).__name__}"
        if s and s is not YOK: hata.append(f"{i[1]}: {s}")
    return hata


def pencere(d, yazi, *dugme):
    """Basılan düğmenin sırası; kapatılırsa 0. GTK yalnız soru ya da hata varken yüklenir."""
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk
    import canos_ortak
    GLib.set_prgname("canos-dugme-soru"); p = Gtk.MessageDialog(text=d["ad"], secondary_text=yazi, title=d["ad"], icon_name=d.get("simge", "dialog-warning"), buttons=Gtk.ButtonsType.NONE, window_position=Gtk.WindowPosition.CENTER)
    canos_ortak.tema_uygula(p); p.add_buttons(*(x for i, m in enumerate(dugme) for x in (m, i))); p.set_default_response(0); p.set_keep_above(True)
    c = p.run(); p.destroy()
    return max(c, 0)


def ana(a):
    if a[0] == "dene": d = json.load(sys.stdin)
    else:
        d = next((x for x in oku() if len(a) > 1 and x["kimlik"] == a[1]), None)
        if not d: pencere({"ad": "Düğmelerim"}, "Bu düğme silinmiş.", "Tamam"); return 1
    k = open(f"{os.environ.get('XDG_RUNTIME_DIR') or '/tmp'}/{ON}{os.getuid()}-{d['kimlik']}", "w")
    try: fcntl.flock(k, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: return 0                         # üst üste tıklandı: aynı düğme iki kez çalışmaz
    os.set_inheritable(k.fileno(), False)
    s = soru(d)
    if s and pencere(d, s, "Vazgeç", "Devam et") != 1: return 0
    h = calistir(d)
    if h: pencere(d, "Şunlar olmadı:\n" + "\n".join(h), "Tamam"); return 1
    if not {x.get("is") for x in d["isler"]} & {"uygulama", "site", "dosya", "klasor", "kilit", "bitir"}:      # gözle görülen bir şey açılmadıysa haber ver
        baslat("notify-send", "-t", "2500", "-h", "int:transient:1", "-i", d["simge"], d["ad"], "Tamam")
    return 0


if __name__ == "__main__": sys.exit(ana(sys.argv[1:]))
