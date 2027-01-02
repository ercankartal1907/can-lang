"""İnterneti ölçer, bilgisayarın elinde olanı ayarlar, modem için doğru değerleri çıkarır. Yalnız çağrılınca çalışır.
Hız ölçümü Cloudflare'in açık hız testi sunucusuna gider; adres CANOS_HIZ_SUNUCU ile değişir."""
import json, os, random, re, socket, statistics, struct, subprocess, tempfile, threading, time, urllib.request

SUNUCU = os.environ.get("CANOS_HIZ_SUNUCU", "https://speed.cloudflare.com")
YANKI = tuple(os.environ.get("CANOS_HIZ_YANKI", "1.1.1.1:443").rsplit(":", 1))
DNSLER = {"Cloudflare": "1.1.1.1,1.0.0.1", "Google": "8.8.8.8,8.8.4.4", "Quad9": "9.9.9.9,149.112.112.112"}
SITELER = ["google.com", "youtube.com", "instagram.com", "steampowered.com", "wikipedia.org", "trendyol.com"]


def calis(*k, sure=15):
    try:
        r = subprocess.run(k, capture_output=True, text=True, timeout=sure, stdin=subprocess.DEVNULL, env={**os.environ, "LC_ALL": "C.UTF-8"})
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired): return ""


def baglanti():
    """{"aygit", "uuid", "tur": wifi|ethernet, "ad", "gecit", "dns": [], "kotali"} ya da None"""
    m = re.search(r"default via (\S+) dev (\S+)", calis("ip", "-4", "route", "show", "default"))
    if not m: return None
    a = m[2]; g = calis("nmcli", "-t", "-f", "GENERAL.TYPE,GENERAL.CONNECTION,GENERAL.CON-UUID,GENERAL.METERED,IP4.DNS", "device", "show", a)
    d = lambda k: next((s.split(":", 1)[1] for s in g.splitlines() if s.startswith(k + ":")), "")
    return {"aygit": a, "gecit": m[1], "tur": d("GENERAL.TYPE") or "ethernet", "ad": d("GENERAL.CONNECTION"), "uuid": d("GENERAL.CON-UUID"),
            "kotali": d("GENERAL.METERED").startswith("yes"), "dns": re.findall(r"^IP4\.DNS\[\d+\]:(\S+)", g, re.M)}


def gidis(adres, kapi, sure=2):
    """TCP el sıkışma süresi (ms). Kapı kapalıysa gelen ret de cevaptır."""
    t = time.perf_counter()
    try: socket.create_connection((adres, int(kapi)), sure).close()
    except ConnectionRefusedError: pass
    except OSError: return None
    return (time.perf_counter() - t) * 1000


def gecikme(adres, kapi, n=15, ara=.1, dur=None):
    s = []; kayip = 0
    while (n > 0 if dur is None else not dur.is_set()):
        x = gidis(adres, kapi); n -= 1; time.sleep(ara)
        if x is None: kayip += 1
        else: s.append(x)
    s.sort()
    return {"orta": round(statistics.median(s), 1), "kotu": round(s[int(len(s) * .9)], 1), "kayip": kayip} if s else None


def _sayac(aygit, yon):
    with open(f"/sys/class/net/{aygit}/statistics/{'rx' if yon == 'inen' else 'tx'}_bytes") as f: return int(f.read())


def hat(aygit, yon, sure=7):
    """(Mbit/sn, hat doluyken gecikme). Hız ağ kartının sayacından okunur, ilk 2 saniye sayılmaz."""
    p = []; t = None
    try:
        if yon == "inen": k = ["-o", "/dev/null"] + [f"{SUNUCU}/__down?bytes=50000000"] * 30
        else:
            t = tempfile.NamedTemporaryFile(); t.truncate(25000000); k = []
            for i in range(20): k += (["--next"] if i else []) + ["-s", "-o", "/dev/null", "-X", "POST", "-H", "Expect:", "-T", t.name, SUNUCU + "/__up"]
        if yon == "inen": k = sum((["-o", "/dev/null", u] for u in k[2:]), [])
        for _ in range(6): p.append(subprocess.Popen(["curl", "-s", "-f", "--connect-timeout", "5", *k], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        time.sleep(2); dur = threading.Event(); g = []
        th = threading.Thread(target=lambda: g.append(gecikme(*YANKI, ara=.08, dur=dur))); th.start()
        a, z = _sayac(aygit, yon), time.monotonic(); time.sleep(sure - 2); b, y = _sayac(aygit, yon), time.monotonic(); dur.set(); th.join()
        return round((b - a) * 8 / 1e6 / (y - z), 1), g[0]
    finally:
        for x in p: x.kill(); x.wait()
        if t: t.close()


def dns_sure(sunucu, tur=2):
    """Adres bulma süresi (ms, ortanca) ya da None"""
    s = []
    for ad in SITELER * tur:
        if s[:3] == [1000] * 3: return None              # cevap vermiyor, boşuna bekleme
        i = random.randrange(65536); q = struct.pack(">HHHHHH", i, 256, 1, 0, 0, 0) + b"".join(bytes([len(x)]) + x.encode() for x in ad.split(".")) + b"\0\0\1\0\1"
        with socket.socket(socket.AF_INET6 if ":" in sunucu else socket.AF_INET, socket.SOCK_DGRAM) as k:
            k.settimeout(1); t = time.perf_counter()
            try:
                k.sendto(q, (sunucu, int(os.environ.get("CANOS_HIZ_DNSKAPI", 53))))
                while k.recv(1500)[:2] != q[:2]: pass
                s.append((time.perf_counter() - t) * 1000)
            except OSError: s.append(1000)
    o = statistics.median(s); return round(o, 1) if o < 1000 else None


# ---- Wi-Fi ----
def wifi_oku(metin):
    l = []
    for s in metin.splitlines():
        a = [x.replace("\\:", ":") for x in re.split(r"(?<!\\):", s)]
        if len(a) == 6 and a[2].isdigit(): l.append({"bagli": a[0] == "*", "ad": a[1], "kanal": int(a[2]), "mhz": int(a[3].split()[0]), "sinyal": int(a[4]), "hiz": a[5]})
    return l


def wifi_liste():
    return wifi_oku(calis("nmcli", "-t", "-f", "IN-USE,SSID,CHAN,FREQ,SIGNAL,RATE", "device", "wifi", "list", "--rescan", "yes", sure=30))


def kanal_oner(l, ben):
    """Aynı banttaki en boş kanal; şimdikinden belirgin iyi değilse None"""
    kom = [x for x in l if x is not ben and x["ad"] != ben["ad"]]
    if ben["mhz"] < 3000: aday = {k: lambda x, k=k: x["mhz"] < 3000 and abs(x["kanal"] - k) < 5 for k in (1, 6, 11)}
    elif ben["mhz"] < 5900: aday = {k: lambda x, k=k: 4900 < x["mhz"] < 5900 and k <= x["kanal"] <= k + 12 for k in (36, 52, 100, 116)}
    else: return None
    puan = lambda f: sum(x["sinyal"] ** 2 for x in kom if f(x))
    bl = {k: puan(f) for k, f in aday.items()}; en = min(bl, key=bl.get)
    simdi = puan(lambda x: abs(x["mhz"] - ben["mhz"]) < 25) if ben["mhz"] < 3000 else puan(lambda x: abs(x["mhz"] - ben["mhz"]) < 60)
    return en if simdi > 900 and bl[en] < simdi * .6 else None


def bes_ghz(l, ben):
    """Aynı adla 5 GHz yayın varsa ve sinyali yetiyorsa"""
    return ben["mhz"] < 3000 and any(x["ad"] == ben["ad"] and x["ad"] and x["mhz"] > 4900 and x["sinyal"] >= 50 for x in l)


# ---- modem ----
def modem(gecit):
    """{"ad", "adres", "hat": (inen, giden) Mbit ya da None}. Yalnız okur, parola istemez."""
    r = {"ad": "", "adres": f"http://{gecit}/", "hat": None}
    try:
        k = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); k.settimeout(1.5)
        k.sendto(f"M-SEARCH * HTTP/1.1\r\nHOST: {gecit}:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 1\r\nST: urn:schemas-upnp-org:device:InternetGatewayDevice:1\r\n\r\n".encode(), (gecit, 1900))
        m = re.search(r"(?im)^location:\s*(http://([\d.]+):\d+/\S*)", k.recv(2048).decode("utf-8", "replace")); k.close()
        if m and m[2] == gecit:                          # başka adrese gönderen cevap izlenmez
            with urllib.request.urlopen(m[1], timeout=3) as f: x = f.read(200000).decode("utf-8", "replace")
            al = lambda e: (re.search(rf"<{e}>([^<]*)<", x) or ["", ""])[1].strip()
            r["ad"] = " ".join(dict.fromkeys(v for v in (al("manufacturer"), al("modelName"), al("modelNumber")) if v))[:60]
            s = re.search(r"<service>(?:(?!</service>).)*?WANCommonInterfaceConfig:1.*?</service>", x, re.S)
            u = re.search(r"<controlURL>([^<]+)<", s[0]) if s else None
            if u:
                q = urllib.request.Request(re.match(r"http://[^/]+", m[1])[0] + "/" + re.sub(r"^http://[^/]+", "", u[1]).lstrip("/"), headers={"Content-Type": "text/xml", "SOAPAction": '"urn:schemas-upnp-org:service:WANCommonInterfaceConfig:1#GetCommonLinkProperties"'},
                    data=b'<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body><u:GetCommonLinkProperties xmlns:u="urn:schemas-upnp-org:service:WANCommonInterfaceConfig:1"/></s:Body></s:Envelope>')
                with urllib.request.urlopen(q, timeout=3) as f: y = f.read(20000).decode("utf-8", "replace")
                h = [int(v) for v in re.findall(r"<NewLayer1(?:Down|Up)streamMaxBitRate>(\d+)<", y)]
                if len(h) == 2 and h[0] > 100000: r["hat"] = (round(h[1] / 1e6, 1), round(h[0] / 1e6, 1)) if y.find("Upstream") < y.find("Downstream") else (round(h[0] / 1e6, 1), round(h[1] / 1e6, 1))
    except (OSError, ValueError): pass
    if not r["ad"]:
        try:
            with urllib.request.urlopen(r["adres"], timeout=3) as f: m = re.search(r"<title>([^<]{2,60})", f.read(60000).decode("utf-8", "replace"), re.I)
            r["ad"] = m[1].strip() if m else ""
        except (OSError, ValueError): pass
    return r


# ---- ölçüm ----
def olc(ilerle=lambda y: None):
    b = baglanti()
    if not b: return None
    o = {"bag": b}
    ilerle("Gecikme ölçülüyor"); o["bos"] = gecikme(*YANKI); o["ev"] = gecikme(b["gecit"], 80, 20, .05)
    if b["tur"] == "wifi":
        ilerle("Çevredeki Wi-Fi ağlarına bakılıyor"); l = wifi_liste(); ben = next((x for x in l if x["bagli"]), None)
        if ben: o["wifi"] = {**ben, "bes": bes_ghz(l, ben), "oneri": kanal_oner(l, ben), "komsu": sum(x["ad"] != ben["ad"] for x in l)}
        o["uyku"] = calis("nmcli", "-g", "802-11-wireless.powersave", "connection", "show", b["uuid"]).split(" ")[0] not in ("2", "disable")
    ilerle("DNS sunucuları deneniyor")
    simdi = next((x for x in b["dns"] if not x.startswith("127.")), None); o["dns"] = dns_sure(simdi) if simdi else None
    s = {ad: dns_sure(ip.split(",")[0]) for ad, ip in DNSLER.items()}; s = {k: v for k, v in s.items() if v}
    o["dns_en"] = min(s, key=s.get) if s else None; o["dns_hiz"] = s.get(o["dns_en"])
    ilerle("İndirme hızı ölçülüyor"); o["inen"], o["inen_g"] = hat(b["aygit"], "inen")
    ilerle("Yükleme hızı ölçülüyor"); o["giden"], o["giden_g"] = hat(b["aygit"], "giden")
    ilerle("Modeme bakılıyor"); o["modem"] = modem(b["gecit"])
    return o


def sisme(o):
    """Hat dolunca eklenen gecikme (ms), en kötü yön"""
    return max((g["orta"] - o["bos"]["orta"] for g in (o.get("inen_g"), o.get("giden_g")) if g and o.get("bos")), default=0)


def aday(o):
    """Denenecek ayarlar, sırayla"""
    l = []; w = o.get("wifi")
    if w and w["bes"]: l.append("bant")
    if w and o.get("uyku") and o.get("ev") and o["ev"]["kotu"] > 15: l.append("uyku")
    if o.get("dns_en") and (o["dns"] is None or o["dns"] - o["dns_hiz"] > 8) and o["bag"]["dns"]: l.append("dns")
    if sisme(o) > 30 and o["inen"] >= 2 and o["giden"] >= .5: l.append("kuyruk")
    return l


def duzelt(o, kapi, ilerle=lambda y: None):
    """Her ayarı dener, yeniden ölçer, işe yaramayanı geri alır. [(ad, önce, sonra, kaldı mı)]"""
    b, R = o["bag"], []; u, a = b["uuid"], b["aygit"]
    for k in aday(o):
        try:
            if k == "bant":
                ilerle("5 GHz deneniyor"); once = o["inen"]; kapi(f"wifi {u} bant"); time.sleep(3); h, g = hat(a, "inen"); kal = h > once * 1.1
                if kal: o["inen"], o["inen_g"] = h, g; o["giden"], o["giden_g"] = hat(a, "giden")
                else: kapi(f"ag-geri {u} 802-11-wireless.band")
                R.append(("Wi-Fi 5 GHz", f"{once} Mbit", f"{h} Mbit", kal))
            elif k == "uyku":
                ilerle("Wi-Fi uykusu kapatılıyor"); once = o["ev"]["kotu"]; kapi(f"wifi {u} uyku"); time.sleep(3); g = gecikme(b["gecit"], 80, 20, .05); kal = bool(g) and g["kotu"] < once * .8
                if not kal: kapi(f"ag-geri {u} 802-11-wireless.powersave")
                R.append(("Wi-Fi uykusunu kapatma", f"{once} ms", f"{g['kotu']} ms" if g else "cevap yok", kal))
            elif k == "dns":
                ilerle("Daha hızlı DNS deneniyor"); kapi(f"dns {u} {DNSLER[o['dns_en']]}"); time.sleep(3); s = dns_sure(DNSLER[o["dns_en"]].split(",")[0]); kal = bool(s) and (o["dns"] is None or s < o["dns"] - 5)
                if not kal: kapi(f"ag-geri {u} ipv4.dns ipv4.ignore-auto-dns ipv6.ignore-auto-dns")
                R.append((f"DNS: {o['dns_en']}", f"{o['dns']} ms" if o["dns"] else "cevap vermiyordu", f"{s} ms" if s else "cevap yok", kal))
            elif k == "kuyruk":
                ilerle("Hat doluyken gecikme düşürülüyor"); once = sisme(o); kapi(f"kuyruk {a} {u} {int(o['inen'] * 900)} {int(o['giden'] * 900)}"); time.sleep(1)
                y = {**o}; y["bos"] = gecikme(*YANKI) or o["bos"]; y["inen"], y["inen_g"] = hat(a, "inen"); y["giden"], y["giden_g"] = hat(a, "giden"); s = sisme(y); kal = s < once * .6 and y["inen"] > o["inen"] * .75
                if not kal: kapi("kuyruk-geri")
                R.append(("Hat doluyken eklenen gecikme", f"{once:.0f} ms", f"{max(s, 0):.0f} ms, indirme {o['inen']} yerine {y['inen']} Mbit", kal))
        except RuntimeError as h: R.append(({"bant": "Wi-Fi 5 GHz", "uyku": "Wi-Fi uykusu", "dns": "DNS", "kuyruk": "Hat gecikmesi"}[k], "", f"yapılamadı: {h}", False))
    return R


def modem_onerisi(o):
    """Modemde elle yapılacaklar: [(ayar, değer, neden)]. Yalnız ölçülenden çıkar."""
    l = []; w = o.get("wifi"); ev = o.get("ev")
    if w:
        if w["oneri"]: l.append(("Kablosuz kanal (" + ("2.4" if w["mhz"] < 3000 else "5") + " GHz)", str(w["oneri"]), f"Şimdiki kanal {w['kanal']} kalabalık, bu kanal en boş olan"))
        if w["mhz"] < 3000: l.append(("2.4 GHz kanal genişliği", "20 MHz", "Komşu ağlarla daha az çakışır"))
        if w["mhz"] < 3000 and not w["bes"]: l.append(("5 GHz yayını", "Açık", "Çevrede senin ağının 5 GHz yayınını göremedim. Modemin destekliyorsa aç, aynı odada çok daha hızlıdır"))
        if w["sinyal"] < 50: l.append(("Modemin yeri", "Yüksek ve açık bir yer", f"Sinyal %{w['sinyal']}. Bunu ayar düzeltmez, yaklaştır ya da kablo kullan"))
    if sisme(o) > 30: l.append(("QoS / SQM (varsa)", f"İndirme {o['inen'] * .9:.0f}, yükleme {o['giden'] * .9:.0f} Mbit", "Evdeki başka biri indirirken senin oyunun takılmaz. Bilgisayardaki ayar yalnız bu bilgisayarı kapsar"))
    if o.get("dns_en") and o.get("dns") and o["dns"] - o["dns_hiz"] > 8: l.append(("DNS", DNSLER[o["dns_en"]].replace(",", " ve "), "Telefon ve televizyon da aynı hızlı DNS'i kullanır"))
    h = (o.get("modem") or {}).get("hat")
    if h and o["inen"] < h[0] * .6: l.append(("Hat ile ölçülen fark", f"Modem {h[0]:.0f} Mbit alıyor, sana {o['inen']} geliyor", "Kayıp evin içinde. Kabloyla dene" if w else "Başka bir cihaz hattı kullanıyor olabilir"))
    return l
