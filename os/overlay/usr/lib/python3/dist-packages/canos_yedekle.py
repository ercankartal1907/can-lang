"""Yedekleme motoru (pencere: canos-yedek). Kopyayı rsync yapar; bilgisayardaki ve yedekteki hiçbir dosya silinmez.
Diskte: CAN-OS-Yedek/<bilgisayar-kullanıcı>/guncel/<Klasör>  ve değişen dosyaların eski hâlleri  eski/<tarih>/<Klasör>"""
import json, os, re, subprocess, time

KOK = "CAN-OS-Yedek"
XDG = {"Belgeler": "DOCUMENTS", "Resimler": "PICTURES", "Müzik": "MUSIC", "Videolar": "VIDEOS", "Masaüstü": "DESKTOP", "İndirilenler": "DOWNLOAD"}
FAT = ("vfat", "exfat", "msdos")


def ev(): return os.path.expanduser("~")


def klasorler():
    """{ad: yol}: yalnız var olan ve ev klasörünün kendisi olmayanlar"""
    s = {}
    try:
        with open(os.path.join(os.environ.get("XDG_CONFIG_HOME") or ev() + "/.config", "user-dirs.dirs"), encoding="utf-8") as f:
            x = dict(re.findall(r'^XDG_(\w+)_DIR="(.*)"', f.read(), re.M))
    except OSError: x = {}
    for ad, k in XDG.items(): s[ad] = x.get(k, "$HOME/" + ad).replace("$HOME", ev())
    s["CAN-Projeler"] = ev() + "/CAN-Projeler"; s["CAN'a öğrettiklerim"] = ev() + "/.local/share/can-asistan/ogret"; s["CAN OS ayarlarım"] = ev() + "/.config/can-os"
    return {a: y.rstrip("/") for a, y in s.items() if os.path.isdir(y) and y.rstrip("/") != ev()}


def diskler(metin=None, bagla=None):
    """Yazılabilir USB bellek ve diskler. CAN OS'un açıldığı USB sayılmaz. Takılı ama bağlanmamış olanı bagla(aygıt) ile bağlar."""
    def oku(): return subprocess.run(["lsblk", "-J", "-b", "-o", "NAME,PATH,MOUNTPOINT,LABEL,FSTYPE,SIZE,FSAVAIL,RO,RM,HOTPLUG,MODEL"], capture_output=True, text=True).stdout
    s, bos = [], []

    def acilis(d): return (d.get("mountpoint") or "") == "/cdrom" or any(acilis(c) for c in d.get("children") or [])

    def gez(liste, model=""):
        for d in liste:
            m = d.get("mountpoint") or ""; model_ = (d.get("model") or model or "").strip()
            if d.get("ro") in (False, 0, "0") and d.get("fstype") and not acilis(d):
                if m.startswith(("/media/", "/run/media/")): s.append({"yol": m, "ad": d.get("label") or model_ or d["name"], "tur": d["fstype"], "bos": int(d.get("fsavail") or 0), "boy": int(d.get("size") or 0)})
                elif not m and (d.get("rm") or d.get("hotplug")) and d["fstype"] in FAT + ("ntfs", "ext4", "ext3", "btrfs", "xfs"): bos.append(d.get("path"))
            if not (acilis(d) and d.get("rm")): gez(d.get("children") or [], model_)
    try:
        gez(json.loads(metin or oku())["blockdevices"])
        if bagla and [1 for a in bos if bagla(a)]: s.clear(); gez(json.loads(oku())["blockdevices"])
    except (ValueError, KeyError): pass
    return s


def yer(disk):
    import getpass
    return os.path.join(disk["yol"], KOK, re.sub(r"[^\w.-]", "_", f"{os.uname().nodename}-{getpass.getuser()}"))


def yedekler(disk):
    """Diskteki yedekler (başka bilgisayarınki de olabilir): [(klasör, zaman)]"""
    s = []; k = os.path.join(disk["yol"], KOK)
    for a in sorted(os.listdir(k)) if os.path.isdir(k) else []:
        g = os.path.join(k, a)
        if os.path.isdir(g + "/guncel"):
            try: z = os.stat(g + "/son-yedek.txt").st_mtime
            except OSError: z = 0
            s.append((g, z))
    return sorted(s, key=lambda x: (x[0] != yer(disk), -x[1]))


def rsync(ek, kaynak, hedef, bildir=None, calisan=None):
    """(kod, aktarılan bayt, hatalar)"""
    p = subprocess.Popen(["rsync", *ek, "--info=progress2,stats1", "--no-inc-recursive", kaynak + "/", hedef + "/"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={**os.environ, "LC_ALL": "C.UTF-8"})
    if calisan is not None: calisan.append(p)
    import threading
    hata = []; t = threading.Thread(target=lambda: hata.extend(p.stderr.read().decode(errors="replace").splitlines())); t.start()
    ara, n = b"", 0
    while True:
        b = p.stdout.read1(4096)
        if not b: break
        *satir, ara = re.split(rb"[\r\n]", ara + b)
        for s in satir:
            m = re.search(rb"(\d+)%", s)
            if m and bildir: bildir(int(m[1]))
            m = re.match(rb"Total transferred file size: ([\d,]+)", s)
            if m: n = int(m[1].replace(b",", b""))
    p.wait(); t.join()
    return p.returncode, n, [h for h in hata if h.startswith("rsync:")]


def gereken(ek, kaynak, hedef):
    r = subprocess.run(["rsync", *ek, "-n", "--stats", kaynak + "/", hedef + "/"], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C.UTF-8"}).stdout
    m = re.search(r"Total transferred file size: ([\d,]+)", r)
    return int(m[1].replace(",", "")) if m else 0


def secenek(disk):
    # FAT'ta bağlantı ve izin yoktur, saat 2 saniye yuvarlanır; FAT32 4 GB'tan büyük dosya alamaz
    return ["-rt", "--modify-window=2", *(["--max-size=4294967295"] if disk["tur"] == "vfat" else [])] if disk["tur"] in FAT else ["-rlt"]


def buyukler(yol):
    return [os.path.join(k, d) for k, _, ds in os.walk(yol) for d in ds if not os.path.islink(os.path.join(k, d)) and os.path.getsize(os.path.join(k, d)) > 4294967295]


def yedekle(disk, secili, bildir=lambda ad, o: None, calisan=None):
    """{"bayt", "sorun": [..]}; yer yetmezse OSError. Yarıda kalırsa sonraki yedek kaldığı yerden sürer."""
    k = yer(disk); ek = secenek(disk); hepsi = klasorler(); isler = [(a, hepsi[a]) for a in secili if a in hepsi]
    os.makedirs(k + "/guncel", exist_ok=True); an = time.strftime("%Y-%m-%d_%H%M%S"); bildir("Hesaplanıyor", 0)
    top = sum(gereken(ek, y, f"{k}/guncel/{a}") for a, y in isler); bos = os.statvfs(k); bos = bos.f_bavail * bos.f_frsize
    if top + 50_000_000 > bos: raise OSError(f"Diskte yer yetmiyor: {top / 1e9:.1f} GB gerekiyor, {bos / 1e9:.1f} GB boş.")
    n, sorun = 0, []
    for a, y in isler:
        if disk["tur"] == "vfat": sorun += [f"4 GB'tan büyük, bu diske sığmıyor: {d}" for d in buyukler(y)]
        kod, b, h = rsync([*ek, "--backup", f"--backup-dir={k}/eski/{an}/{a}", "--partial-dir=.canos-yarim"], y, f"{k}/guncel/{a}", lambda o, a=a: bildir(a, o), calisan); n += b
        if kod < 0 or kod == 20: raise InterruptedError
        if kod: sorun += h[:20] or [f"{a}: kopyalama tamamlanmadı (rsync {kod})"]
    bildir("Diske yazılıyor", 100); subprocess.run(["sync", "-f", k])
    with open(k + "/son-yedek.txt", "w", encoding="utf-8") as f: f.write(time.strftime("%d.%m.%Y %H:%M") + "\n" + "\n".join(sorun) + "\n")
    return {"bayt": n, "sorun": sorun}


def geri_yukle(kaynak, bildir=lambda ad, o: None, calisan=None):
    """Yalnız bilgisayarda OLMAYAN dosyaları getirir; var olan dosyaya dokunmaz."""
    x = klasorler(); n, sorun = 0, []; g = kaynak + "/guncel"
    varsayilan = {"CAN-Projeler": ev() + "/CAN-Projeler", "CAN'a öğrettiklerim": ev() + "/.local/share/can-asistan/ogret", "CAN OS ayarlarım": ev() + "/.config/can-os"}
    for a in sorted(os.listdir(g)):
        h = x.get(a) or varsayilan.get(a) or (f"{ev()}/{a}" if a in XDG else None)
        if not h or not os.path.isdir(f"{g}/{a}"): continue
        os.makedirs(h, exist_ok=True)
        kod, b, e = rsync(["-rlt", "--ignore-existing", "--exclude=.canos-yarim"], f"{g}/{a}", h, lambda o, a=a: bildir(a, o), calisan); n += b
        if kod < 0 or kod == 20: raise InterruptedError
        if kod: sorun += e[:20] or [f"{a}: tamamlanmadı (rsync {kod})"]
    return {"bayt": n, "sorun": sorun}
