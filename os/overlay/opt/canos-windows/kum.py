"""Windows programlarının çalıştığı kapalı alan, Wine klasörü ve programın başlatılması.
Program belgeleri, indirilenleri, resimleri ve USB'yi görür. Tarayıcı parolaları, ayarlar, anahtarlar, yönetici yetkisi ona kapalıdır."""
import filecmp, glob, hashlib, os, re, subprocess, time

WINE, DX = "/opt/canos-wine", "/opt/canos-windows/dx"
EV = os.path.expanduser("~"); KOK = os.environ.get("WINEPREFIX") or EV + "/.wine"; C = KOK + "/drive_c"
CALISMA = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
DXDLL = ["d3d8", "d3d9", "d3d10core", "d3d11", "dxgi", "d3d12", "d3d12core"]
EK = ["icu", "icuuc", "icuin"]          # Windows 10 ile gelen dil kitaplığı; Wine'da yok, yeni Qt programları ister
UYG = EV + "/.local/share/applications"; ON = "canos-win-"


def ortam(dx=False, **ek):
    o = {k: v for k, v in os.environ.items() if not k.startswith(("DBUS_", "SSH_", "GPG_", "GNOME_KEYRING", "SUDO_"))}
    mod = ";".join(f"{d}={'n,b' if dx else 'b'}" for d in DXDLL)
    o.update(WINEPREFIX=KOK, PATH=WINE + "/bin:/usr/local/bin:/usr/bin:/bin", WINEDEBUG=os.environ.get("WINEDEBUG", "-all,err+module,err+seh"), XDG_DATA_HOME=KOK + "/menu", XDG_CACHE_HOME=KOK + "/onbellek",
             WINEDLLOVERRIDES=mod + ";winedbg.exe=d" + (";" + o["WINEDLLOVERRIDES"] if o.get("WINEDLLOVERRIDES") else ""), DXVK_LOG_LEVEL="none", VKD3D_DEBUG="none", VKD3D_SHADER_DEBUG="none", VKD3D_SHADER_CACHE_PATH=KOK + "/onbellek", **ek)
    o.setdefault("QSG_RHI_BACKEND", "opengl")                                                     # Qt Quick programlarında Direct3D 11 ilk kareden sonra donuyordu (Qt 6.12, Wine 11)
    return o


def kum(*komut):
    """bwrap: her şey görünür, kişisel nokta klasörleri boş görünür; sudo işlemez (no_new_privs)"""
    for d in (KOK, KOK + "/onbellek", KOK + "/menu"): os.makedirs(d, exist_ok=True)
    k = ["bwrap", "--dev-bind", "/", "/"]; gercek = os.path.realpath(KOK)
    for f in sorted(os.scandir(EV), key=lambda f: f.name):
        if not f.name.startswith(".") or os.path.realpath(f.path) == gercek or f.is_symlink(): continue
        k += ["--tmpfs", f.path] if f.is_dir() else ["--ro-bind", "/dev/null", f.path]
    for y in (EV + "/.Xauthority", EV + "/.config/user-dirs.dirs"):
        if os.path.exists(y): k += ["--ro-bind", y, y]
    k += ["--bind", KOK + "/onbellek", EV + "/.cache"] if os.path.isdir(EV + "/.cache") else []
    # Oyun Merkezi'nin bu oyun için hazırladığı iki yer: keskinlik ayarı (okunur) ve FPS kaydı
    e = os.environ; y = e.get("VKBASALT_CONFIG_FILE", ""); m = re.search(r"output_folder=([^,]+)", e.get("MANGOHUD_CONFIG", ""))
    if y.startswith(EV + "/.config/can-os/keskin-") and os.path.isfile(y): k += ["--ro-bind", y, y]
    if m and "/can-os/fps/" in m[1] and os.path.isdir(m[1]): k += ["--bind", m[1], m[1]]
    if os.path.isdir(CALISMA):
        k += ["--tmpfs", CALISMA]
        for a in ("pulse", "pipewire-0", "wayland-0"):
            if os.path.exists(f"{CALISMA}/{a}"): k += ["--bind", f"{CALISMA}/{a}", f"{CALISMA}/{a}"]
        x = os.environ.get("XAUTHORITY", "")
        if x.startswith(CALISMA) and os.path.exists(x): k += ["--ro-bind", x, x]
    return k + ["--", *komut]


def ekran_karti():
    """Oyunların hızlı çizim yolu (DXVK) Vulkan 1.3 bilen gerçek ekran kartı ister. Açılış boyunca bir kez sorulur."""
    y = CALISMA + "/canos-windows-kart"
    try: return open(y).read() == "1"
    except OSError: pass
    try: t = subprocess.run(["vulkaninfo", "--summary"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired): t = ""
    var = any("TYPE_CPU" not in b and (v := re.search(r"apiVersion\s*=\s*(\d+)\.(\d+)", b)) and (int(v[1]), int(v[2])) >= (1, 3) for b in re.split(r"\nGPU\d+:", t)[1:])
    try: open(y, "w").write("1" if var else "0")
    except OSError: pass
    return var


def surum(): return open(WINE + "/surum").read().strip()


def hazir():
    try: return open(KOK + "/.canos-surum").read() == surum() and os.path.exists(C + "/windows/system32/kernel32.dll")
    except OSError: return False


def hazirla():
    """İlk kullanım ve Wine yenilenince: klasörü kurar. Kopyalanan sistem dosyaları bağlantıya çevrilir, yoksa USB'de yüzlerce MB yer tutar."""
    o = ortam(); o["WINEDLLOVERRIDES"] += ";mscoree,mshtml="                                       # Mono ve Gecko'yu şimdi sorma, gereken program isteyince kurulur
    subprocess.run(kum("sh", "-c", "wineboot -u; wineserver -w"), env=o, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not os.path.exists(C + "/windows/system32/kernel32.dll"): return False
    for d, m, x in (("system32", "x86_64-windows", "x64"), ("syswow64", "i386-windows", "x32")):
        k = f"{C}/windows/{d}"
        for yol, _, l in os.walk(k):
            for f in l:
                y, a = f"{yol}/{f}", f"{WINE}/lib/wine/{m}/{f}"
                if re.fullmatch(r"dll[0-9a-f]{1,4}\.tmp", f): os.remove(y); continue                     # kurulum sırasında kullanımda olan dosyanın artık kopyası
                if os.path.isfile(a) and not os.path.islink(y) and filecmp.cmp(y, a, False): os.remove(y); os.symlink(a, y)
        for f in DXDLL + EK:
            a, y = f"{DX}/{x}/{f}.dll", f"{k}/{f}.dll"
            if os.path.exists(a) and not (os.path.lexists(y) and not os.path.islink(y)):
                if os.path.lexists(y): os.remove(y)
                os.symlink(a, y)
    with open(KOK + "/.canos-surum", "w") as f: f.write(surum())
    return True


def hizlandir():
    """Wine 11 çekirdekteki ntsync'i kullanır (çok çekirdekli oyunlarda daha az takılma). Modül açılışta değil, ilk program açılınca yüklenir."""
    if not os.path.exists("/dev/ntsync"): subprocess.run(["sudo", "-n", "modprobe", "ntsync"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def komut(y):
    u = y.lower()
    if u.endswith(".msi"): return ["wine", "msiexec", "/i", y]
    if u.endswith((".bat", ".cmd")): return ["wine", "cmd", "/c", y]
    if u.endswith(".lnk"): return ["wine", "start", "/wait", y] if "\\" in y else ["wine", "start", "/wait", "/unix", y]
    return ["wine", y]


def calistir(k, klasor=None):
    """Programı çalıştırır, kapanmasını bekler: (çıkış kodu, süre, Wine'ın hata satırları)"""
    hizlandir(); g = f"{CALISMA}/canos-windows-{os.getpid()}.log"; t = time.monotonic()
    try:
        with open(g, "wb") as f: r = subprocess.run(kum(*k), env=ortam(ekran_karti()), cwd=klasor, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=f).returncode
        with open(g, encoding="utf-8", errors="replace") as f: return r, time.monotonic() - t, f.read(1 << 20)
    finally:
        try: os.remove(g)
        except OSError: pass


# --- Kurulan programlar Başlat menüsüne ve masaüstüne ---
def _coz(s):
    s = s.replace("\\\\", "\\").strip(); s = s[1:-1] if s[:1] == s[-1:] == '"' else s
    return re.sub(r"\\(.)", r"\1", s)


def _oku(y):
    with open(y, encoding="utf-8", errors="replace") as f: return dict(s.rstrip("\n").split("=", 1) for s in f if "=" in s)


def _cevir(y, hedef=None):
    """Wine'ın yazdığı kısayolu kapalı alandan açılan kısayola çevirir"""
    d = _oku(y); m = re.search(r" wine(?: start)? (?:/unix )?(.+)$", d.get("Exec", ""))
    if not m: return None
    w = _coz(m[1]); i = d.get("Icon", ""); s = [f for f in glob.glob(f"{glob.escape(KOK)}/menu/icons/hicolor/*/apps/{glob.escape(i)}.png")] if i else []
    s = max(s, key=lambda f: int(re.search(r"/(\d+)x", f)[1])) if s else "wine"
    kac = re.sub(r'(["`$\\])', r"\\\1", w).replace("\\", "\\\\").replace("%", "%%")
    metin = f'[Desktop Entry]\nType=Application\nName={d.get("Name", "Windows programı")}\nComment=Windows programı\nIcon={s}\nExec=canos-exe "{kac}"\nCategories=X-CanosWindows;\nTerminal=false\nX-Canos-Windows={os.path.basename(y)}\n'
    if d.get("StartupWMClass"): metin += f'StartupWMClass={d["StartupWMClass"]}\n'
    if hedef:
        with open(hedef, "w", encoding="utf-8") as f: f.write(metin)
    return metin


def menu():
    """Başlat'taki kısayolları yeniler: yeni kurulan gelir, kaldırılan gider. Yeni gelenlerin adlarını döndürür."""
    eski = set(glob.glob(f"{glob.escape(UYG)}/{ON}*.desktop")); yeni, olan = [], set()
    for y in glob.glob(KOK + "/menu/applications/wine/**/*.desktop", recursive=True):
        ad = os.path.basename(y)[:-8]
        if re.search(r"uninstal|kald[ıi]r|read ?me|benioku|licen[sc]e|website|web site|release notes|changelog", ad, re.I): continue
        h = f"{UYG}/{ON}{hashlib.sha1(y.encode()).hexdigest()[:12]}.desktop"; olan.add(h)
        if h not in eski:
            os.makedirs(UYG, exist_ok=True)
            if _cevir(y, h): yeni.append(ad)
    for y in eski - olan: os.remove(y)
    m = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True).stdout.strip()
    for y in glob.glob(f"{glob.escape(m)}/*.desktop") if m and m != EV else []:
        try:
            if not re.search(r'^Exec=.*WINEPREFIX=.* wine ', open(y, encoding="utf-8", errors="replace").read(), re.M): continue
            t = _cevir(y, y); os.chmod(y, 0o755)
            subprocess.run(["gio", "set", "-t", "string", y, "metadata::xfce-exe-checksum", hashlib.sha256(t.encode()).hexdigest()], capture_output=True)
        except (OSError, TypeError): pass
    return yeni


def kurulu_programlar():
    l = []
    for y in glob.glob(f"{glob.escape(UYG)}/{ON}*.desktop"):
        try: d = _oku(y); l.append((d["Name"], d["Icon"], y))
        except (OSError, KeyError): pass
    return sorted(l, key=lambda x: x[0].lower())
