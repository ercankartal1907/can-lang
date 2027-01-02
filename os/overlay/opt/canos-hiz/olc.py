"""Bilgisayarı ölçer, neyin yavaşlattığını bulur. Yalnız çağrılınca çalışır. Söylediği her şey o an ölçülen bir sayıya dayanır."""
import glob, hashlib, json, mmap, os, random, re, statistics, subprocess, sys, threading, time
sys.path.insert(0, "/opt/oyun-merkezi")
import donanim

IYI, DIKKAT, KOTU, BILGI = "iyi", "dikkat", "kotu", "bilgi"
CANLI = os.path.isdir("/run/casper")
SAAT = os.sysconf("SC_CLK_TCK")
oku = donanim._oku


def calis(*k, sure=10):
    try:
        r = subprocess.run(k, capture_output=True, text=True, timeout=sure, stdin=subprocess.DEVNULL, env={**os.environ, "LC_ALL": "C.UTF-8"})
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired): return ""


# ---- işlemci ----
def tepki(n=40):
    """Kısa bir işin süresi (ms, ortanca). Aralarda işlemci dinlenir: tıklayınca hissedilen gecikme budur, hız ayarı en çok bunu değiştirir."""
    v = b"x" * 1048576; s = []
    for _ in range(n):
        time.sleep(.04); t = time.perf_counter(); hashlib.sha256(v).digest(); hashlib.sha256(v).digest(); s.append((time.perf_counter() - t) * 1000)
    return round(statistics.median(s), 2)


def isil_sayac():
    return sum(int(oku(f) or 0) for f in glob.glob("/sys/devices/system/cpu/cpu*/thermal_throttle/package_throttle_count"))


def sicaklik():
    en = 0
    for y in glob.glob("/sys/class/hwmon/hwmon*"):
        if oku(y + "/name") in ("k10temp", "coretemp", "zenpower"):
            en = max([en] + [int(v) // 1000 for f in glob.glob(y + "/temp*_input") if (v := oku(f)).lstrip("-").isdigit()])
    return en


def yuk(sure=8):
    """Bütün çekirdekleri çalıştırır. (saniyede MB, ısınınca kaybedilen %, en yüksek °C, ısı freni sayısı)"""
    n = os.cpu_count() or 1; v = b"x" * 262144; say = [0] * n; dur = threading.Event()
    def is_(i):
        while not dur.is_set(): hashlib.sha256(v).digest(); say[i] += 1
    fren = isil_sayac(); l = [threading.Thread(target=is_, args=(i,), daemon=True) for i in range(n)]
    for t in l: t.start()
    ara, isi, once, z = [], 0, 0, time.monotonic()
    for _ in range(sure):
        time.sleep(1); s, y = sum(say), time.monotonic(); ara.append((s - once) / 4 / (y - z)); once, z = s, y; isi = max(isi, sicaklik())
    dur.set(); [t.join() for t in l]
    bas, son = max(ara[:2]), statistics.median(ara[-3:])
    return round(son), max(0, round((1 - son / bas) * 100)), isi, isil_sayac() - fren


# ---- süreçler ve bellek ----
def surecler():
    d = {}
    for p in glob.glob("/proc/[0-9]*"):
        s = oku(p + "/stat"); m = oku(p + "/statm").split()
        if not s or len(m) < 3: continue
        ad = s[s.find("(") + 1:s.rfind(")")]; a = s[s.rfind(")") + 2:].split()
        d[int(p[6:])] = (ad, int(a[11]) + int(a[12]), max(0, int(m[1]) - int(m[2])) * mmap.PAGESIZE // 1048576, os.stat(p).st_uid if os.path.exists(p) else 0)
    return d


def mesgul(sure=3):
    """[(ad, tek çekirdeğin %'si, MB, [pid], benim mi)] adı aynı olanlar toplanır"""
    a = surecler(); t = time.monotonic(); time.sleep(sure); b = surecler(); t = time.monotonic() - t; g = {}
    for pid, (ad, c, mb, u) in b.items():
        if pid == os.getpid(): continue
        x = g.setdefault(ad, [0, 0, [], True])
        if pid in a and a[pid][0] == ad: x[0] += (c - a[pid][1]) / SAAT / t * 100
        x[1] += mb; x[2].append(pid); x[3] &= u == os.getuid()
    return [(ad, round(c), m, p, b_) for ad, (c, m, p, b_) in g.items()]


def bellek():
    """(toplam MB, boş MB, takas MB, son 10 sn'de bellek beklenen %)"""
    m = {k: int(v) // 1024 for k, v in re.findall(r"(\w+):\s+(\d+)", oku("/proc/meminfo"))}
    b = re.search(r"some avg10=([\d.]+)", oku("/proc/pressure/memory"))
    return m["MemTotal"], m["MemAvailable"], m.get("SwapTotal", 0) - m.get("SwapFree", 0), float(b[1]) if b else 0


# ---- disk ----
def disk_turu(yol):
    """"hdd" | "usb" | "ssd" | "" """
    s = calis("findmnt", "-nvo", "SOURCE", "-T", yol); ad = os.path.basename(os.path.realpath(s))
    y = os.path.realpath("/sys/class/block/" + ad)
    if "/usb" in y: return "usb"
    r = oku(y + "/queue/rotational") or oku(os.path.dirname(y) + "/queue/rotational")
    return {"1": "hdd", "0": "ssd"}.get(r, "")


def disk(yol=None, mb=192):
    """(okuma MB/sn, rastgele 4K okuma ms) ya da None. Önbellek atlanır; deneme dosyası hemen silinir."""
    yol = yol or os.path.expanduser("~"); d = os.path.join(yol, ".canos-hiz-deneme"); st = os.statvfs(yol)
    if st.f_bavail * st.f_frsize < 3 * mb * 1048576: return None
    try:
        parca = os.urandom(1048576)
        with open(d, "wb") as f:
            for _ in range(mb): f.write(parca)
            f.flush(); os.fsync(f.fileno())
        fd = os.open(d, os.O_RDONLY | os.O_DIRECT)
        try:
            b = mmap.mmap(-1, 4194304); t = time.perf_counter()
            for i in range(mb // 4): os.preadv(fd, [b], i * 4194304)
            hiz = mb / (time.perf_counter() - t); k = mmap.mmap(-1, 4096); s = []
            for _ in range(150):
                yer = random.randrange(mb * 256) * 4096; t = time.perf_counter(); os.preadv(fd, [k], yer); s.append((time.perf_counter() - t) * 1000)
            return round(hiz), round(statistics.median(s), 2)
        finally: os.close(fd)
    except OSError: return None
    finally:
        if os.path.exists(d): os.remove(d)


def bos_yer():
    s = os.statvfs("/"); return round(s.f_bavail * s.f_frsize / 1e9, 1), round(100 * s.f_bavail / max(s.f_blocks, 1))


# ---- açılış, ekran kartı, oyun ----
def acilis():
    """(saniye, [(hizmet, saniye)])"""
    def sn(t): return sum(float(v) * {"min": 60, "s": 1, "ms": .001}[b] for v, b in re.findall(r"([\d.]+)(min|ms|s)\b", t))
    m = re.search(r"= (.+)", calis("systemd-analyze", "time").split("\n")[0])
    uzun = [(s.split()[-1], sn(" ".join(s.split()[:-1]))) for s in calis("systemd-analyze", "blame").splitlines()[:4]]
    return round(sn(m[1]), 1) if m else 0, [x for x in uzun if x[1] >= 5]


def nvidia():
    """{"isi", "yuk", "fren": bool, "bos"} | None"""
    c = calis("nvidia-smi", "--query-gpu=temperature.gpu,utilization.gpu,clocks_throttle_reasons.active,memory.free", "--format=csv,noheader,nounits").split("\n")[0].split(", ")
    try: return {"isi": int(c[0]), "yuk": int(c[1]), "fren": bool(int(c[2], 16) & 0xE8), "bos": int(c[3])}     # 0xE8: donanım ve yazılım ısı freni, güç freni
    except (ValueError, IndexError): return None


def yazilim_cizim():
    m = calis("vulkaninfo", "--summary"); t = re.findall(r"deviceType\s*=\s*(\w+)", m)
    return bool(t) and all("CPU" in x for x in t)


def oyunlar():
    try:
        with open(os.path.expanduser("~/.config/can-os/oyun-olcum.json"), encoding="utf-8") as f: return [o for o in json.load(f).values() if o.get("fps")]
    except (OSError, ValueError, AttributeError): return []


def pilde():
    return any(oku(p + "/online") == "0" for p in glob.glob("/sys/class/power_supply/*") if oku(p + "/type") == "Mains")


def hiz_ayari():
    """İşlemci tam hız ayarında değilse ve değiştirilebiliyorsa True"""
    g = glob.glob("/sys/devices/system/cpu/cpufreq/policy*")
    return any(oku(p + "/scaling_governor") != "performance" and ("performance" in oku(p + "/scaling_available_governors")) for p in g) or oku("/sys/devices/system/cpu/intel_pstate/no_turbo") == "1"


ADIM = 6


def hepsi(ilerle=lambda ad: None):
    """(satırlar [(ad, durum, yazı)], sorunlar [{kimlik, baslik, yazi, ek}], ölçüm)"""
    S, P, O = [], [], {}
    def satir(ad, d, y): S.append((ad, d, y))
    def sorun(k, b, y, **ek): P.append(dict(kimlik=k, baslik=b, yazi=y, **ek))
    ilerle("Arkada çalışanlara bakılıyor"); l = mesgul(); n = os.cpu_count() or 1
    agir = sorted((x for x in l if x[1] >= 25), key=lambda x: -x[1])[:3]; top = sum(x[1] for x in l) / n
    satir("Arka plan", DIKKAT if agir else IYI, f"Sen bir şey yapmazken işlemcinin %{top:.0f}'i dolu" + (": " + ", ".join(x[0] for x in agir) if agir else ""))
    for ad, c, mb, pid, benim in agir: sorun("surec", f"{ad} işlemciyi yoruyor", f"Şu an bir çekirdeğin %{c}'ini kullanıyor.", pid=pid if benim else [], ad=ad)
    ilerle("İşlemci ölçülüyor"); O["tepki"] = tepki(); hz, kayip, isi, fren = yuk(); O.update(hiz=hz, kayip=kayip)
    sicak = fren > 0 or kayip >= 15 or isi >= 95
    satir("İşlemci", KOTU if kayip >= 30 else DIKKAT if sicak else IYI, f"Tepki {O['tepki']} ms, tam yükte {hz} MB/sn" + (f", en çok {isi}°C" if isi else "") + (f", ısınınca %{kayip} yavaşlıyor" if kayip >= 5 else ""))
    if sicak: sorun("isi", "Bilgisayar ısınıp kendini yavaşlatıyor", f"Tam yükte 8 saniyede hızının %{kayip}'ini kaybetti" + (f", {isi}°C'ye çıktı" if isi else "") + ". Bunu yazılım düzeltmez: hava deliklerini temizle, altını yükselt. Sürüyorsa fan temizliği ve termal macun gerekir.")
    if pilde(): sorun("pil", "Fişte değil", "Dizüstü pildeyken işlemciyi ve ekran kartını kısar. Oyun için fişe tak.")
    if hiz_ayari(): sorun("islemci", "İşlemci tasarruf ayarında", "Tam hıza almayı denerim ve yeniden ölçerim. En az %5 hızlanmazsa geri alırım. Fan biraz daha çok döner, pil daha çabuk biter. Oyunlarda zaten kendiliğinden açılıyor.", duzelt=True)
    ilerle("Bellek ve disk ölçülüyor"); t, b, tk, bek = bellek(); dolu = b < max(700, t * .1) or bek > 5
    satir("Bellek", KOTU if bek > 20 else DIKKAT if dolu else IYI, f"{t / 1024:.0f} GB'ın {b / 1024:.1f} GB'ı kullanılabilir" + (f", programlar zamanın %{bek:.0f}'inde bellek bekliyor" if bek > 1 else ""))
    if dolu:
        b3 = sorted(l, key=lambda x: -x[2])[:3]; sorun("bellek", "Bellek doldu", "En çok tutanlar: " + ", ".join(f"{x[0]} ({x[2]} MB)" for x in b3) + ". Kullanmadığını kapat. Boşaltma programları işe yaramaz, bu yüzden koymadım.")
    if t < 7000: sorun("az", "Bellek az", f"{t / 1024:.0f} GB var. Yeni oyunlar en az 16 GB ister. Bunu ancak bellek ekleyerek düzeltirsin.")
    if CANLI: satir("Disk", BILGI, "Sistem USB'den çalışıyor. Programların ilk açılışı USB hızına bağlıdır, diske kurunca hızlanır.")
    else:
        tur = disk_turu("/"); d = disk(); gb, yuzde = bos_yer(); O["disk"] = d; yavas = d[1] > 3 if d else tur == "hdd"      # tür bilgisi yanılabilir, ölçüm öncelikli
        satir("Disk", DIKKAT if yuzde < 10 or yavas else IYI, (f"{d[0]} MB/sn okuma, {d[1]} ms bekleme, " if d else "") + f"{gb} GB boş (%{yuzde})")
        if yavas: sorun("hdd", "Disk yavaş", (f"Küçük bir dosyaya ulaşması {d[1]} ms sürüyor, SSD'de 0,1 ms civarıdır. " if d else "") + "Sistemi SSD'ye kurmak bu bilgisayarda en çok fark yaratacak iş olur.")
        if yuzde < 10: sorun("yer", "Disk dolmak üzere", f"{gb} GB boş kaldı. İndirilmiş kurulum dosyalarını ve eski günlükleri silerim, senin dosyalarına dokunmam.", duzelt=True)
    ilerle("Açılış ve ekran kartına bakılıyor"); s, uzun = acilis()
    if s:
        satir("Açılış", DIKKAT if s > 60 else IYI, f"{s:.0f} saniye" + (", en uzun: " + ", ".join(f"{a.removesuffix('.service')} {x:.0f} sn" for a, x in uzun[:2]) if uzun else ""))
        if s > 60 and not CANLI: sorun("acilis", "Açılış uzun sürüyor", "Açılışta başlayan programlardan gerekmeyenleri kapatabilirsin.", ac=["xfce4-session-settings"], dugme="Listeyi aç")
    kart = donanim.ekran_kartlari(); nv = nvidia(); yz = yazilim_cizim()
    satir("Ekran kartı", KOTU if yz else DIKKAT if nv and nv["fren"] else IYI, ("Çizimi işlemci yapıyor" if yz else ", ".join(dict.fromkeys(k[0] for k in kart)) or "Bulunamadı") + (f", {nv['isi']}°C" if nv else ""))
    if yz: sorun("surucu", "Ekran kartı kullanılmıyor", "Görüntüyü işlemci çiziyor, oyun ve video takılır. Sürücü yüklenememiş.", ac=["canos-hakkinda"], dugme="Teste bak")
    elif nv and nv["fren"]: sorun("kartisi", "Ekran kartı kendini kısıyor", f"Isı ya da güç sınırına dayandı ({nv['isi']}°C). Fişte olduğundan ve havanın çıktığından emin ol.")
    simdi, en = donanim.ekran()[2], donanim.ekran_en_hizli()
    if en > simdi + 5: sorun("ekran", f"Ekran {simdi} Hz çalışıyor, {en} Hz yapabilir", "Hareketler daha akıcı görünür. 15 saniye içinde onaylamazsan eskisine döner.", ac=["canos-ekran", "hizlan"], dugme="Hızlandır")
    oy = oyunlar()
    if oy:
        o = min(oy, key=lambda x: x["fps"]); kisan = "ekran kartı" if o.get("kart", 0) >= 90 else "işlemci ya da oyunun kendi sınırı" if o.get("kart") else ""
        satir("Oyun", IYI if o["fps"] >= 55 else DIKKAT, f"Ölçülen en düşük oyun {o['fps']} FPS, takılınca {o.get('dusuk', '?')}" + (f". Sınırlayan: {kisan}" if kisan else ""))
        if o["fps"] < 55: sorun("oyun", "Bir oyun 60 FPS'in altında", "Oyun Merkezi'nde oyunun çarkından FSR ya da küçük çözünürlük seç." if kisan == "ekran kartı" else "Ekran kartı boşta kalıyor, çözünürlük düşürmek işe yaramaz. Oyunun içinde gölge, kalabalık ve görüş mesafesini düşür.", ac=["oyun-merkezi"], dugme="Oyun Merkezi")
    else: satir("Oyun", BILGI, "Henüz ölçülen oyun yok. Steam oyununu en az 6 dakika oynayınca burada görünür.")
    return S, P, O


def ram_sorunu(m):
    """hiz-kapi ram çıktısı -> sorun ya da None"""
    if not m: return None
    yavas = [x for x in m if x[1] and x[2] and x[2] < x[1] * .95]
    if yavas: return dict(kimlik="xmp", baslik=f"Bellek {yavas[0][2]} hızında, {yavas[0][1]} yapabilir", yazi="BIOS'ta XMP ya da EXPO ayarını açınca düzelir. Bunu yazılımla yapamam.")
    if len(m) == 1: return dict(kimlik="tek", baslik="Bellek tek parça", yazi="Aynısından bir tane daha takınca ikisi birlikte çalışır. İşlemcinin içindeki ekran kartında ve bazı oyunlarda belirgin fark eder.")
