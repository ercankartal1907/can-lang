"""Oyuna ozel ayari Steam'e baglar. Steam kapaliyken calisir, cunku Steam kapanirken bu dosyalari kendi bildigiyle ezer.

Steam'in dosyasina ayarin kendisi degil, bir kez canos-oyun-ayar cagrisi yazilir. Ayar her acilista
oyun-profilleri.json'dan okunur, boylece sonraki degisiklikler icin Steam'i kapatmak gerekmez."""
import glob, os, re, shutil, subprocess
import donanim, oyunlar

# Betik sistemde yoksa (eski surume donulmusse) bos kalir ve oyun yine acilir
CAGRI = "$(command -v canos-oyun-ayar) %command%"
UYG = ["UserLocalConfigStore", "Software", "Valve", "Steam", "apps"]
ARAC = ["InstallConfigStore", "Software", "Valve", "Steam", "CompatToolMapping"]
GE_SURUM = "https://api.github.com/repos/GloriousEggroll/proton-ge-custom/releases/latest"
PARCA = re.compile(r'"((?:\\.|[^"\\])*)"|([{}])', re.S)


def _bul(metin, yol):
    """(deger, bas, son, kalan yol). Deger yoksa bas=son: eklenecek yer. Bozuk dosyada ValueError."""
    adim, derinlik, ad, bulunan, yer = 0, 0, None, None, None
    for m in PARCA.finditer(metin):
        if m.group(2) == "{":
            if ad is None:
                raise ValueError("beklenmeyen {")
            if adim == derinlik and adim < len(yol) and ad.lower() == yol[adim].lower() and bulunan is None and yer is None:
                adim += 1
            derinlik, ad = derinlik + 1, None
        elif m.group(2) == "}":
            if ad is not None or not derinlik:
                raise ValueError("beklenmeyen }")
            if adim == derinlik and bulunan is None and yer is None:
                yer = (metin.rfind("\n", 0, m.start()) + 1, yol[adim:], derinlik)
            derinlik -= 1
        elif ad is None:
            ad = m.group(1)
        else:
            if adim == derinlik == len(yol) - 1 and ad.lower() == yol[-1].lower() and bulunan is None and yer is None:
                bulunan = (m.group(1), m.start(1), m.end(1))
            ad = None
    if derinlik or ad is not None:
        raise ValueError("dosya yarım")
    if bulunan:
        return (*bulunan, [], 0)
    if not yer or not yer[1]:
        raise ValueError("beklenen bölüm yok")
    return (None, yer[0], yer[0], yer[1], yer[2])


def vdf_oku(metin, yol):
    d = _bul(metin, yol)[0]
    return d if d is None else re.sub(r"\\(.)", r"\1", d)


def vdf_yaz(metin, yol, deger):
    """Yalniz istenen degeri degistirir ya da ekler, dosyanin kalanina dokunmaz."""
    kacik = deger.replace("\\", "\\\\").replace('"', '\\"')
    _, bas, son, kalan, derinlik = _bul(metin, yol)
    if kalan:
        *bolumler, ad = kalan
        satir = []
        for i, b in enumerate(bolumler):
            satir += ["\t" * (derinlik + i) + f'"{b}"', "\t" * (derinlik + i) + "{"]
        satir.append("\t" * (derinlik + len(bolumler)) + f'"{ad}"\t\t"{kacik}"')
        satir += ["\t" * (derinlik + i) + "}" for i in reversed(range(len(bolumler)))]
        kacik = "\n".join(satir) + "\n"
    return metin[:bas] + kacik + metin[son:]


def _dosya_yaz(yol, metin):
    """Ilk degisiklikte yedek alir, sonra tek hamlede yazar."""
    if not os.path.exists(yol + ".canos-yedek"):
        shutil.copy2(yol, yol + ".canos-yedek")
    with open(yol + ".canos-yeni", "w", encoding="utf-8", newline="") as f:
        f.write(metin)
    shutil.copymode(yol, yol + ".canos-yeni")
    os.replace(yol + ".canos-yeni", yol)


def _oku(yol):
    with open(yol, encoding="utf-8", newline="") as f:
        return f.read()


def _hesap_dosyalari():
    return glob.glob(os.path.join(oyunlar.steam_kok() or "/yok", "userdata/[1-9]*/config/localconfig.vdf"))


def _genel_dosya():
    return os.path.join(oyunlar.steam_kok() or "/yok", "config/config.vdf")


def steam_acik():
    return subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "steam"], stdout=subprocess.DEVNULL).returncode == 0


def bagli(kimlik):
    """Oyun, ayarini acilista okuyacak sekilde baglanmis mi?"""
    dosyalar = _hesap_dosyalari()
    try:
        return bool(dosyalar) and all("canos-oyun-ayar" in (vdf_oku(_oku(d), UYG + [kimlik, "LaunchOptions"]) or "") for d in dosyalar)
    except (OSError, ValueError):
        return False


def uygula():
    """Ayari olan oyunlari ve kullanicinin kendi secenegi olmayan Windows oyunlarini Steam'e baglar, boylece ayar
    oyun acilirken takili olan ekrana gore secilir. Steam aciksa False doner; canos-steam bir sonraki acilista yeniden dener."""
    p = {k[6:]: v for k, v in donanim.profiller().items() if re.fullmatch(r"steam-\d+", k)}
    hepsi = {**{o["id"]: {} for o in oyunlar.steam_oyunlari() if o["proton"]}, **p}
    if not hepsi:
        return True
    if steam_acik():
        return False
    tamam = bool(_hesap_dosyalari())
    for d in _hesap_dosyalari():
        try:
            eski = metin = _oku(d)
            for kimlik in hepsi:
                yol = UYG + [kimlik, "LaunchOptions"]
                var = vdf_oku(metin, yol) or ""
                if "canos-oyun-ayar" not in var and (kimlik in p or not var):  # kullanicinin kendi secenekleri korunur
                    yeni = var.replace("%command%", CAGRI, 1) if "%command%" in var else f"{CAGRI} {var}".strip()
                    metin = vdf_yaz(metin, yol, yeni)
            if metin != eski:
                _dosya_yaz(d, metin)
        except (OSError, ValueError):
            tamam = False
    araclar = {k: v["arac"] for k, v in p.items() if v.get("fsr") and v.get("arac")}
    if araclar:
        try:
            eski = metin = _oku(_genel_dosya())
            for kimlik, arac in araclar.items():
                if not ge_mi(vdf_oku(metin, ARAC + [kimlik, "name"])):
                    for ad, deger in (("name", arac), ("config", ""), ("priority", "250")):
                        metin = vdf_yaz(metin, ARAC + [kimlik, ad], deger)
            if metin != eski:
                _dosya_yaz(_genel_dosya(), metin)
        except (OSError, ValueError):
            tamam = False
    return tamam


def ge_mi(arac):
    return bool(arac) and arac in ge_kurulu()


def ge_kurulu():
    """Kurulu GE-Proton surumleri, en yenisi basta. FSR yalniz bunlarda var, Steam'in kendi Proton'unda yok."""
    k = os.path.join(oyunlar.steam_kok() or "/yok", "compatibilitytools.d")
    s = [os.path.basename(os.path.dirname(y)) for y in glob.glob(os.path.join(k, "GE-Proton*/proton"))]
    return sorted(s, key=lambda a: [int(x) for x in re.findall(r"\d+", a.replace("x86_64", ""))], reverse=True)


def vulkan_uygun():
    """Gercek bir ekran karti Vulkan 1.3 veriyor mu? Guncel Proton bunu ister. Yazilimla cizen sahte kart sayilmaz."""
    try:
        c = subprocess.run(["vulkaninfo", "--summary"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False
    return any((int(a), int(b)) >= (1, 3) and "CPU" not in tur for a, b, tur in
               re.findall(r"apiVersion\s*=\s*(\d+)\.(\d+).*?deviceType\s*=\s*(\S+)", c, re.S))


def ge_indir(bildir=lambda yuzde: None):
    """GE-Proton'un son surumunu indirir, ozetini dogrular, Steam'in arac klasorune koyar. Surum adini dondurur."""
    import hashlib, json, tarfile, tempfile, urllib.request  # yalniz indirirken yuklensin: acilista 6 MB kazandirir
    kok = oyunlar.steam_kok()
    with urllib.request.urlopen(GE_SURUM, timeout=20) as c:
        varlik = {a["name"]: a["browser_download_url"] for a in json.load(c)["assets"]}
    paket = [a for a in varlik if a.endswith(".tar.gz") and not re.search(r"aarch64|arm64", a)]
    paket = next((a for a in paket if "x86_64" in a), paket[0] if paket else None)
    ozet_ad = paket and paket[:-len(".tar.gz")] + ".sha512sum"
    if not paket or ozet_ad not in varlik:
        raise ValueError("indirilecek dosya bulunamadı")
    with urllib.request.urlopen(varlik[ozet_ad], timeout=20) as c:
        beklenen = c.read(4096).decode().split()[0].lower()
    hedef = os.path.join(kok, "compatibilitytools.d")
    os.makedirs(hedef, exist_ok=True)
    gecici = tempfile.mkdtemp(prefix=".canos-", dir=kok)  # Steam'in taradigi klasorun disinda ama ayni diskte
    try:
        dosya, ozet, alinan = os.path.join(gecici, "p.tar.gz"), hashlib.sha512(), 0
        with urllib.request.urlopen(varlik[paket], timeout=60) as c, open(dosya, "wb") as f:
            boy = int(c.headers.get("Content-Length") or 0)
            if shutil.disk_usage(kok).free < max(boy, 5 * 10**8) * 5:
                raise ValueError("diskte yeterli yer yok")
            while parca := c.read(1 << 20):
                f.write(parca)
                ozet.update(parca)
                alinan += len(parca)
                bildir(alinan * 100 // boy if boy else 0)
        if ozet.hexdigest() != beklenen:
            raise ValueError("inen dosya bozuk, yeniden dene")
        ac = os.path.join(gecici, "a")
        with tarfile.open(dosya) as t:
            t.extractall(ac, filter="tar")
        ad = next((a for a in os.listdir(ac) if a.startswith("GE-Proton") and os.path.isfile(os.path.join(ac, a, "proton"))), None)
        if not ad:
            raise ValueError("inen dosya beklenen biçimde değil")
        if not os.path.isdir(os.path.join(hedef, ad)):
            os.rename(os.path.join(ac, ad), os.path.join(hedef, ad))
        return ad
    finally:
        shutil.rmtree(gecici, ignore_errors=True)


if __name__ == "__main__":
    uygula()
