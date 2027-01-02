"""Steam, Windows ve CAN oyunlarini listeler; CAN oyun paketi (.canoyun) kurar.

CAN oyun paketi: icinde oyun.json olan bir zip.
  {"kimlik": "ciftlik", "ad": "Çiftlik", "surum": "1.0", "calistir": "Ciftlik.x86_64", "kapak": "kapak.png"}
Web oyununda "tur": "web" yazilir ve calistir bir .html dosyasidir; tam ekran pencerede acilir.
Hazir gelen oyunlar /opt/can-oyunlari/KIMLIK, sonradan kurulanlar ~/.local/share/can-oyunlari/KIMLIK icinde durur."""
import glob, hashlib, json, os, re, shutil, stat, tempfile, zipfile

EV = os.path.expanduser("~")
KAYIT = os.path.join(EV, ".config/can-os/oyunlar.json")
STEAM = [os.path.join(EV, y) for y in (".steam/debian-installation", ".steam/steam", ".local/share/Steam")]
ATLA = re.compile(r"^(Proton|Steam Linux Runtime|Steamworks)")


def anahtar(o):
    """Oyunun ayar ve FPS kaydindaki adi: steam-APPID, windows-OZET, can-KIMLIK. canos-exe ayni ozeti hesaplar."""
    return {"steam": lambda: f"steam-{o['id']}", "can": lambda: f"can-{o['kimlik']}",
            "windows": lambda: "windows-" + hashlib.sha1(os.path.realpath(o["yol"]).encode()).hexdigest()[:12]}[o["tur"]]()


def steam_kok():
    return next((y for y in STEAM if os.path.isdir(os.path.join(y, "steamapps"))), None)


def steam_oyunlari():
    kok = steam_kok()
    if not kok:
        return []
    klasorler = {os.path.realpath(kok)}
    try:
        with open(os.path.join(kok, "steamapps/libraryfolders.vdf"), encoding="utf-8", errors="replace") as f:
            klasorler |= {os.path.realpath(y) for y in re.findall(r'"path"\s+"([^"]+)"', f.read())}
    except OSError:
        pass
    oyunlar = []
    for k in klasorler:
        for m in glob.glob(os.path.join(glob.escape(k), "steamapps/appmanifest_*.acf")):
            with open(m, encoding="utf-8", errors="replace") as f:
                d = dict(re.findall(r'"(appid|name|StateFlags|SizeOnDisk)"\s+"([^"]*)"', f.read()))
            if "appid" not in d or ATLA.match(d.get("name", "")):
                continue
            kapak = (glob.glob(os.path.join(kok, f"appcache/librarycache/{d['appid']}/**/library_600x900.jpg"), recursive=True)
                     or glob.glob(os.path.join(kok, f"appcache/librarycache/{d['appid']}_library_600x900.jpg")))
            oyunlar.append({"tur": "steam", "id": d["appid"], "ad": d.get("name") or d["appid"],
                            "hazir": int(d.get("StateFlags", "0") or 0) & 4 == 4,
                            "boyut": int(d.get("SizeOnDisk", "0") or 0),
                            "proton": os.path.isdir(os.path.join(k, "steamapps/compatdata", d["appid"])), "kapak": kapak[0] if kapak else None})
    return sorted(oyunlar, key=lambda o: o["ad"].lower())


def windows_oyunlari():
    try:
        with open(KAYIT, encoding="utf-8") as f:
            return [o for o in json.load(f) if os.path.exists(o["yol"])]
    except (OSError, ValueError, KeyError):
        return []


def windows_ekle(yol):
    liste = [o for o in windows_oyunlari() if o["yol"] != yol]
    ad = os.path.splitext(os.path.basename(yol))[0]
    liste.append({"tur": "windows", "yol": yol, "ad": ad, "hazir": True, "boyut": 0, "kapak": None})
    os.makedirs(os.path.dirname(KAYIT), exist_ok=True)
    with open(KAYIT, "w", encoding="utf-8") as f:
        json.dump(liste, f, ensure_ascii=False, indent=1)


CAN_DIZIN = ["/opt/can-oyunlari", os.path.join(EV, ".local/share/can-oyunlari")]


def _tanim(klasor):
    """oyun.json'u okur ve dogrular. Dosya yollari paketin disina cikamaz."""
    with open(os.path.join(klasor, "oyun.json"), encoding="utf-8") as f:
        t = json.load(f)
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,40}", str(t.get("kimlik", ""))) or not t.get("ad"):
        raise ValueError("oyun.json içinde kimlik ya da ad yok")
    kok = os.path.realpath(klasor)
    for alan in ("calistir", "kapak"):
        if alan == "kapak" and not t.get("kapak"):
            continue
        yol = os.path.realpath(os.path.join(kok, str(t.get(alan, ""))))
        if not yol.startswith(kok + os.sep) or not os.path.isfile(yol):
            raise ValueError(f"oyun.json: {alan} dosyası pakette yok")
        t[alan] = yol
    return t


def _komut(t, klasor):
    if t.get("tur") != "web":
        return [t["calistir"]]
    kok = os.path.realpath(klasor)
    return ["canos-web-oyun", t["kimlik"], kok, os.path.relpath(t["calistir"], kok)]


def can_oyunlari():
    bulunan = {}
    for dizin in CAN_DIZIN:                 # kullanicinin kurdugu surum hazir gelenin onune gecer
        for k in glob.glob(os.path.join(dizin, "*/")):
            try:
                t = _tanim(k)
            except (OSError, ValueError):
                continue
            bulunan[t["kimlik"]] = {"tur": "can", "kimlik": t["kimlik"], "yol": t["calistir"], "komut": _komut(t, k), "ad": t["ad"], "hazir": True,
                                    "boyut": 0, "kapak": t.get("kapak")}
    return sorted(bulunan.values(), key=lambda o: o["ad"].lower())


def can_kur(paket):
    """Paketi once gecici klasore acar, dogrular, sonra tek hamlede yerine koyar. Oyunun adini dondurur."""
    hedef_kok = CAN_DIZIN[1]
    os.makedirs(hedef_kok, exist_ok=True)
    gecici = tempfile.mkdtemp(prefix=".kur-", dir=hedef_kok)
    try:
        with zipfile.ZipFile(paket) as z:
            for i in z.infolist():
                if i.filename.startswith("/") or ".." in i.filename.split("/") or stat.S_ISLNK(i.external_attr >> 16):
                    raise ValueError("pakette izin verilmeyen bir dosya yolu var")
            if sum(i.file_size for i in z.infolist()) > shutil.disk_usage(hedef_kok).free * 0.95:
                raise ValueError("diskte yeterli yer yok")
            z.extractall(gecici)
        t = _tanim(gecici)
        if t.get("tur") != "web":
            os.chmod(t["calistir"], 0o755)
        hedef = os.path.join(hedef_kok, t["kimlik"])
        eski = None
        if os.path.isdir(hedef):
            eski = tempfile.mkdtemp(prefix=".eski-", dir=hedef_kok)
            os.rename(hedef, os.path.join(eski, "o"))
        os.rename(gecici, hedef)
        if eski:
            shutil.rmtree(eski, ignore_errors=True)
        return t["ad"]
    finally:
        shutil.rmtree(gecici, ignore_errors=True)
