"""Donanimi okur ve oyun ayarini ona gore secer. Belirli bir ekran karti varsayilmaz."""
import glob, json, os, re, subprocess
import canos_ortak


def _oku(yol):
    try:
        with open(yol) as f:
            return f.read().strip()
    except OSError:
        return ""


def ekran_kartlari():
    """[(ad, vram_mb, surucu)], once en cok bellegi olan. Bellek bilinmiyorsa 0."""
    kartlar = []
    for y in sorted(glob.glob("/sys/class/drm/card[0-9]*/device")):
        surucu = os.path.basename(os.path.realpath(y + "/driver"))
        if surucu in ("driver", "nvidia") or not _oku(y + "/vendor"):
            continue
        vram = _oku(y + "/mem_info_vram_total")
        ad = {"0x1002": "AMD", "0x8086": "Intel", "0x10de": "NVIDIA"}.get(_oku(y + "/vendor"), "Genel")
        kartlar.append((ad, int(vram) // 1048576 if vram.isdigit() else 0, surucu))
    try:
        c = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=5)
        if c.returncode == 0:
            for satir in c.stdout.strip().splitlines():
                ad, vram = satir.rsplit(",", 1)
                kartlar.append((ad.strip(), int(float(vram)), "nvidia"))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return sorted(kartlar, key=lambda k: -k[1])


def ekran_guclu_kartta(surucu):
    """Goruntuyu zaten bu surucunun karti veriyorsa yonlendirme gerekmez."""
    for y in glob.glob("/sys/class/drm/card[0-9]*/device"):
        if _oku(y + "/boot_vga") == "1":
            return os.path.basename(os.path.realpath(y + "/driver")) == surucu
    return False


def bellek_mb():
    m = re.search(r"MemTotal:\s+(\d+)", _oku("/proc/meminfo"))
    return int(m.group(1)) // 1024 if m else 0


def ekran_kipleri():
    """(ekran adi, simdiki kip, [kipler]); kip = (genislik, yukseklik, Hz). Oyunun acilacagi ekran, yani birincil olan; secilmemisse
    sol ustteki. Hicbir yerde saklanmaz, her oyun acilisinda yeniden okunur. Okunamazsa ad bos."""
    try:
        c = subprocess.run(["xrandr", "--current"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        c = ""
    ekranlar = []
    for bolum in re.split(r"^(?=\S)", c, flags=re.M):
        yer = re.match(r"(\S+) connected (primary )?\d+x\d+\+(\d+)\+(\d+)", bolum)
        kipler, simdi = [], None
        for g, y, hizlar in re.findall(r"^\s+(\d+)x(\d+)(?=\s)(.*)$", bolum, re.M):
            for hz, isaret in re.findall(r"(\d+\.\d+)(\*?)", hizlar):
                kipler.append((int(g), int(y), float(hz)))
                simdi = kipler[-1] if isaret else simdi
        if yer and simdi:
            ekranlar.append((not yer[2], int(yer[3]) + int(yer[4]), yer[1], simdi, kipler))
    return min(ekranlar, default=(0, 0, "", (0, 0, 0.0), []))[2:]


def ekran_en_hizli():
    """Bu çözünürlükte ekranın bildirdiği en yüksek hız."""
    _, (g, y, hz), kipler = ekran_kipleri()
    return round(max((k[2] for k in kipler if k[:2] == (g, y)), default=hz))


def ekran():
    """(genislik, yukseklik, Hz). Okunamazsa boyut 0, hiz 60."""
    g, y, hz = ekran_kipleri()[1]
    return g, y, round(hz) if hz >= 23 else 60


def kucuk_kipler(simdi, kipler):
    """Oyun icin secilebilecek daha kucuk cozunurlukler: ayni en-boy orani, en az 720 satir, ekrani yavaslatmayan. {(g, y): Hz}"""
    g, y, hz = simdi
    uygun = {}
    for a, b, h in kipler:
        if 720 <= b < y and abs(a * y - g * b) <= 0.01 * g * b and h >= min(hz, 60) - 1:
            uygun[a, b] = max(h, uygun.get((a, b), 0))
    return uygun


AYAR = canos_ortak.ayar("oyun-ayarlari.json")
MODLAR = {kod: m["ad"] for kod, m in AYAR["modlar"].items()}
FSR = {"quality": ("Kalite", 1.5), "performance": ("Performans", 2.0)}
ARA_KARE_HZ = 100  # daha yavas ekranda gercek kare 50'nin altina iner, oyun akmaz
NV_KATMAN = "/usr/share/vulkan/implicit_layer.d/nvidia_layers.json"
PROFIL = os.path.expanduser("~/.config/can-os/oyun-profilleri.json")
# Oyuna ozel ayar, Steam'e verilmis genel ayarin yerine gecer: burada olup profilde olmayan degisken kaldirilir
YONETILEN = {"DXVK_FRAME_RATE", "NVPRESENT_ENABLE_SMOOTH_MOTION", "WINE_FULLSCREEN_FSR", "WINE_FULLSCREEN_FSR_MODE", "ENABLE_VKBASALT", "VKBASALT_CONFIG_FILE"}.union(
    *(m.get("ortam", {}) for m in AYAR["modlar"].values()))


def profiller():
    """{"steam-APPID": {"mod": ..., "kare": 0 | sayi, "fsr": "quality" | "performance", "ara": 1, "goster": 1, "boy": "1920x1080"}}; olmayan alan genel ayara uyar."""
    try:
        with open(PROFIL, encoding="utf-8") as f:
            p = json.load(f)
        return {k: v for k, v in p.items() if isinstance(v, dict)} if isinstance(p, dict) else {}
    except (OSError, ValueError):
        return {}


def profil_yaz(anahtar, profil):
    p = profiller()
    p.pop(anahtar, None)
    if profil:
        p[anahtar] = profil
    os.makedirs(os.path.dirname(PROFIL), exist_ok=True)
    with open(PROFIL + ".yeni", "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False, indent=1)
    os.replace(PROFIL + ".yeni", PROFIL)


def ara_kare_uygun(kartlar):
    """NVIDIA Smooth Motion: RTX 40 ve sonrasi, surucunun Vulkan katmani kuruluysa."""
    if not kartlar or kartlar[0][2] != "nvidia":
        return False
    m = re.search(r"RTX\s+(\d+)0[5-9]0\b", kartlar[0][0])
    return bool(m) and int(m.group(1)) >= 4 and "VK_LAYER_NV_present" in _oku(NV_KATMAN)


KESKIN = {"hafif": ("Hafif", .3), "guclu": ("Güçlü", .7)}
VKBASALT = "/usr/share/vulkan/implicit_layer.d/vkBasalt.json"


def keskin_ortam(kod):
    """vkBasalt ile keskinlestirme (CAS). Dosya evde durur: Steam'in kapsayicisi /usr'yi oyuna gostermez."""
    if kod not in KESKIN or not os.path.exists(VKBASALT):
        return {}
    yol = os.path.expanduser(f"~/.config/can-os/keskin-{kod}.conf")
    try:
        os.makedirs(os.path.dirname(yol), exist_ok=True)
        with open(yol, "w") as f:
            f.write(f"effects = cas\ncasSharpness = {KESKIN[kod][1]}\ntoggleKey = Home\nenableOnLaunch = True\n")
    except OSError:
        return {}
    return {"ENABLE_VKBASALT": "1", "VKBASALT_CONFIG_FILE": yol}


def fsr_onerisi(vram, piksel):
    """Ekran bu kart icin buyukse onerilen FSR modu; kart yetiyorsa ya da bilgi yoksa bos. Kaba bir tahmindir."""
    if not vram or vram / (piksel / 1e6 or 1) >= AYAR["fsr_mb_megapiksel"]:
        return ""
    return next((kod for kod, (_, oran) in FSR.items()
                 if vram / (piksel / oran ** 2 / 1e6) >= AYAR["fsr_mb_megapiksel"]), "performance")


def ayar_sec(mod, kartlar, hz, guclu_kartta=False, profil=None):
    """(ortam degiskenleri, kullaniciya gosterilen aciklama). profil: tek oyuna ozel ayar."""
    profil = profil or {}
    if profil.get("mod") in MODLAR:
        mod = profil["mod"]
    ortam = {}
    vram = kartlar[0][1] if kartlar else 0
    if len(kartlar) > 1 and not guclu_kartta:  # iki kartli dizustu: guclu olani kullan
        if kartlar[0][2] == "nvidia":
            ortam.update(__NV_PRIME_RENDER_OFFLOAD="1", __GLX_VENDOR_LIBRARY_NAME="nvidia",
                         __VK_LAYER_NV_optimus="NVIDIA_only")
        else:
            ortam["DRI_PRIME"] = "1"
    # Derlenmis golgelendiriciler silinmesin: ayni sahnede ikinci kez takilma olmaz (diskte birkac GB tutabilir)
    if any(k[2] == "nvidia" for k in kartlar):
        ortam["__GL_SHADER_DISK_CACHE_SKIP_CLEANUP"] = "1"
    if any(k[2] != "nvidia" for k in kartlar):
        ortam["MESA_SHADER_CACHE_MAX_SIZE"] = "5G"
    sinir = AYAR["modlar"][mod]["kare_siniri"]
    if isinstance(profil.get("kare"), int):
        sinir = profil["kare"]
    sinir = {"ekran": hz, "yari": max(hz // 2, 45)}.get(sinir, sinir)
    if sinir:
        sinir = min(sinir, hz)  # ekranin gosterebildiginden cok kare uretmek bos yere isitir
        ortam["DXVK_FRAME_RATE"] = str(sinir)
    if profil.get("ara") and hz >= ARA_KARE_HZ and ara_kare_uygun(kartlar):  # surucu her karenin arasina bir kare uretir
        ortam["NVPRESENT_ENABLE_SMOOTH_MOTION"] = "1"
        if sinir:  # oyun yarisini cizer, ekranda sinir kadar kare gorunur
            ortam["DXVK_FRAME_RATE"] = str(max(sinir // 2, 1))
    ortam.update(AYAR["modlar"][mod].get("ortam", {}))
    if profil.get("fsr") in FSR:
        ortam.update(WINE_FULLSCREEN_FSR="1", WINE_FULLSCREEN_FSR_MODE=profil["fsr"])
    ortam.update(keskin_ortam(profil.get("keskin")))
    doku = next(ad for gb, ad in AYAR["doku"] if vram < gb * 1000) if vram else "Orta"
    return ortam, {"fps": f"{sinir} FPS" if sinir else "Sınırsız", "doku": doku}


def mod_oku():
    try:
        with open(os.path.expanduser("~/.config/can-os/oyun-modu")) as f:
            mod = f.read().strip()
    except OSError:
        mod = ""
    return mod if mod in MODLAR else AYAR["varsayilan"]


if __name__ == "__main__":
    import shlex, sys
    kartlar = ekran_kartlari()
    if "--kart" in sys.argv:
        print(", ".join(k[0] + (f" ({k[1] / 1024:.0f} GB)" if k[1] else "") for k in kartlar) or "Bulunamadı")
    elif "--ortam" in sys.argv or "--oyun" in sys.argv:
        oyun = "--oyun" in sys.argv
        guclu = bool(kartlar) and ekran_guclu_kartta(kartlar[0][2])
        profil = profiller().get(sys.argv[-1], {}) if oyun else {}
        ad, simdi, kipler = ekran_kipleri()
        hz = round(simdi[2]) if simdi[2] >= 23 else 60
        kucuk = {f"{g}x{y}": h for (g, y), h in kucuk_kipler(simdi, kipler).items()}.get(profil.get("boy"))
        if kucuk:  # canos-oyun-ayar oyun acikken ekrani buna gecirir, kapaninca ikinciye doner
            hz = round(kucuk)
            print("CANOS_KIP=" + shlex.quote(f"--output {ad} --mode {profil['boy']} --rate {kucuk:.2f}"))
            print("CANOS_ESKI=" + shlex.quote(f"--output {ad} --mode {simdi[0]}x{simdi[1]} --rate {simdi[2]:.2f}"))
        ortam = ayar_sec(mod_oku(), kartlar, hz, guclu, profil)[0]
        if oyun:  # Steam acildigindan beri ekran ya da mod degismis olabilir
            print("unset", *sorted(YONETILEN - set(ortam)))
        for ad, deger in ortam.items():
            print(f"export {ad}={shlex.quote(deger)}")
