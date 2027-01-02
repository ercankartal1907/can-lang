"""Turkce ayar cumlelerini tanir: model yuklenmez, bellek harcanmaz. Emin degilse None doner ve cumle modele gider.
coz(cumle) -> Is(yapilan, onay sorusu ya da "", calistir)."""
import collections, glob, os, re, subprocess

Is = collections.namedtuple("Is", "ne soru calistir")
SAYI = {"on": 10, "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50, "altmış": 60, "yetmiş": 70, "seksen": 80, "doksan": 90, "yüz": 100}
AC, KAPAT = r"\b(aç|açar|açsana|açın|açabilir|etkinleştir|başlat|çalıştır)", r"\b(kapat|kapa|kapatır|kapatsana|kapatabilir|devre dışı|durdur)"
UYGULAMA = (                                           # ilk eslesen acilir
    (r"steam", "Steam", "canos-steam"), (r"oyun merkezi", "Oyun Merkezi", "oyun-merkezi"), (r"(can )?studio|stüdyo\b(?!su)", "CAN Studio", "can-studio"),
    (r"yapım stüdyosu", "Yapım Stüdyosu", "canos-yapim"), (r"mağaza", "Uygulama Mağazası", "canos-magaza"), (r"yedek", "Yedekleme", "canos-yedek"),
    (r"telefon", "Telefon Bağlantısı", "canos-telefon"), (r"tarayıcı|internet(?!i)", "CAN Tarayıcı", "canos-tarayici"), (r"terminal", "Terminal", "xfce4-terminal"),
    (r"dosya yöneticisi|dosyalar", "Dosyalar", "thunar"), (r"hesap makinesi", "Hesap makinesi", "gnome-calculator"),
    (r"ayarlar", "Ayarlar", "canos-ayarlar"), (r"can ai", "CAN AI", "can-ai"), (r"televizyon|can tv", "CAN TV", "can-tv"))


def calis(*k, sure=15):
    try: r = subprocess.run(k, capture_output=True, text=True, timeout=sure, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e: return str(e) or "olmadı"
    return "" if r.returncode == 0 else (r.stderr.strip() or "komut hata verdi")


def ac(*k):
    try: subprocess.Popen(k, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); return ""
    except OSError as e: return str(e)


DUZ = str.maketrans("ıİIşŞçÇğĞöÖüÜ", "iiisscc" + "ggoouu")      # "sesi kis" da "SESİ KIS" da ayni sayilir


def kucuk(t): return t.translate(DUZ).lower()


def ara(kalip, t): return re.search(kalip.translate(DUZ), t)


SAYI_DUZ = {kucuk(k): v for k, v in SAYI.items()}


def sayi(t):
    m = ara(r"\d{1,3}", t)
    if m: return min(100, int(m[0]))
    v = [SAYI_DUZ[k] for k in re.findall(r"\w+", re.sub(r"(?<=\w)'\w+", "", t)) if k in SAYI_DUZ]
    return min(100, sum(v)) if v else None


def yon(t):
    if ara(r"\b(artır|arttır|yükselt|çoğalt|büyüt|aç\b|fazla)|\b(büyük|yüksek|parlak) yap", t): return 1
    if ara(r"\b(azalt|kıs|düşür|alçalt|küçült|karart)|\b(küçük|alçak|düşük) yap", t): return -1
    return 0


def parlaklik(d, y):
    for k in glob.glob("/sys/class/backlight/*"):
        try: en, su = (int(open(f"{k}/{a}").read()) for a in ("max_brightness", "brightness"))
        except (OSError, ValueError): continue
        h = d if d is not None else su * 100 // en + 15 * y
        return calis("busctl", "call", "org.freedesktop.login1", "/org/freedesktop/login1/session/auto", "org.freedesktop.login1.Session", "SetBrightness", "ssu",
                     "backlight", os.path.basename(k), str(en * max(5, min(100, h)) // 100))
    return "Bu ekranın parlaklığı bilgisayardan ayarlanamıyor, monitörün kendi düğmesini kullan."


def ses(*k): return calis("wpctl", *k)


def coz(cumle):
    t = " ".join(kucuk(cumle).strip(" .!?").split())
    if not t or len(t.split()) > 9 or ara(r"\b(nasıl|neden|niye|niçin|nedir|ne demek|hangi|kim|program|kod|yaz|yazar|anlat)\b", t): return None
    if ara(r"\b(kapatma|açma|yapma|değiştirme|kısma|artırma|başlatma)\b", t): return None       # olumsuz: "kapatma"
    a, k, y, n = bool(ara(AC, t)), bool(ara(KAPAT, t)), yon(t), sayi(t)

    if ara(r"\b(bilgisayar|pc|sistem)\w*\b", t):
        if ara(r"yeniden başlat", t): return Is("Bilgisayar yeniden başlatılıyor.", "Bilgisayar yeniden başlatılsın mı? Kaydetmediğin işler kaybolur.", lambda: calis("systemctl", "reboot"))
        if k: return Is("Bilgisayar kapatılıyor.", "Bilgisayar kapatılsın mı? Kaydetmediğin işler kaybolur.", lambda: calis("systemctl", "poweroff"))
        if ara(r"uyku|uyut|askıya", t): return Is("Bilgisayar uykuya geçiyor.", "Bilgisayar uykuya geçsin mi?", lambda: calis("systemctl", "suspend"))
    if ara(r"\bekranı? kilitle", t): return Is("Ekran kilitlendi.", "", lambda: ac("xflock4"))

    if ara(r"\b(sesi?|sesini|ses seviyesi\w*|sessize?|sessiz)\b", t) and not ara(r"\b(kayıt|kaydet|dosya|video|seslendir|efekt)", t):
        if ara(r"\bsessiz", t) or (k and n is None): return Is("Ses kapatıldı.", "", lambda: ses("set-mute", "@DEFAULT_AUDIO_SINK@", "1"))
        if n is not None and ara(r"yap|ayarla|getir|olsun|çıkar|indir|düşür|yükselt|aç|kıs", t):
            return Is(f"Ses %{n} yapıldı.", "", lambda: ses("set-mute", "@DEFAULT_AUDIO_SINK@", "0") or ses("set-volume", "@DEFAULT_AUDIO_SINK@", f"{n}%"))
        if y: return Is("Ses " + ("açıldı." if y > 0 else "kısıldı."), "", lambda: ses("set-mute", "@DEFAULT_AUDIO_SINK@", "0") or ses("set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", "10%" + "+-"[y < 0]))
    if ara(r"\bmikrofon", t) and (a or k): return Is("Mikrofon " + ("kapatıldı." if k else "açıldı."), "", lambda: ses("set-mute", "@DEFAULT_AUDIO_SOURCE@", str(int(k))))
    if ara(r"\bparlaklı", t) and (y or n is not None): return Is("Parlaklık değiştirildi.", "", lambda: parlaklik(n, y))

    if ara(r"\b(yazı|simge|ekran|pencere|masaüstü)\w*\b", t) and ara(r"\b(büyüt|küçült|(büyük|küçük|normal|eski|büyüklü)\w*)", t):
        i = "normal" if ara(r"normal|eski", t) else "buyut" if y > 0 else "kucult" if y < 0 else ""
        if i: return Is({"buyut": "Yazılar ve simgeler büyütüldü.", "kucult": "Yazılar ve simgeler küçültüldü.", "normal": "Boyut normale döndü."}[i], "", lambda: calis("canos-ekran", i, sure=30))
    if ara(r"\b(ekran|yenileme|hertz|hz)\w*\b", t) and ara(r"\bhızlandır|\byüksek\b.*\b(hız|hz|hertz)|\bhızını? (yükselt|artır)", t):
        return Is("Ekranın en yüksek hızı deneniyor. Görüntü iyiyse çıkan soruda \"Kalsın\" de.", "", lambda: ac("canos-ekran", "hizlan"))
    if ara(r"\b(arka ?plan|duvar kağıdı|masaüstü resmi)", t) and ara(r"değiş|seç|" + AC, t):
        if ara(r"saat|gün", t): return Is("Arka plan günün saatine göre değişecek.", "", lambda: calis("canos-arkaplan", "saat"))
        return Is("Arka plan galerisi açılıyor.", "", lambda: ac("canos-arkaplan"))
    if ara(r"\b(rahatsız etme|bildirim)", t) and (a or k):
        sus = a if "rahatsiz" in t else k
        return Is("Bildirimler " + ("susturuldu." if sus else "yeniden açıldı."), "", lambda: calis("xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb", "-n", "-t", "bool", "-s", str(sus).lower()))

    for ad, kalip, kmt in (("Wi-Fi", r"\b(wi-?fi|kablosuz)", lambda d: calis("nmcli", "radio", "wifi", d)), ("Bluetooth", r"\bbluetooth", lambda d: calis("bluetoothctl", "power", d))):
        if ara(kalip, t) and (a or k):
            return Is(f"{ad} " + ("kapatıldı." if k else "açıldı."), f"{ad} kapatılsın mı? Buna bağlı aygıtlar ya da internet kesilir." if k else "", lambda kmt=kmt: kmt("off" if k else "on"))

    if a and not k:
        for kalip, ad, komut in UYGULAMA:
            if ara(r"\b(" + kalip + ")", t): return Is(f"{ad} açılıyor.", "", lambda komut=komut: ac(komut))
    return None
