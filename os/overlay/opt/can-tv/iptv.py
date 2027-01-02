"""CAN TV: M3U/M3U8 liste ayrıştırma, yükleme ve kaynak saklama. Yalnızca standart kütüphane.
Güvenlik: liste/yayın bağlantıları (kullanıcı adı, şifre, jeton içerebilir) hiçbir yere yazdırılmaz,
hata iletilerine konmaz, ekranda yalnızca sunucu adı gösterilir; kayıt dosyası yalnızca sahibi okuyabilir (0600)."""
import gzip, hashlib, json, os, re, socket, urllib.error, urllib.parse, urllib.request

MAX_LISTE = 64 * 1024 * 1024          # bundan büyük liste okunmaz (RAM koruması)
UA = "VLC/3.0.20 LibVLC/3.0.20"       # çoğu sağlayıcı Python/curl kimliğini reddeder
IZINLI = {"http", "https", "rtmp", "rtmps", "rtsp", "udp", "rtp"}   # file:, edl:, lavf: vb. oynatılmaz
HLS_ISARET = (b"#EXT-X-TARGETDURATION", b"#EXT-X-STREAM-INF", b"#EXT-X-MEDIA-SEQUENCE", b"#EXT-X-MEDIA:")
ATTR = re.compile(r'([\w-]+)="([^"]*)"')


class IptvHata(Exception):
    """Mesajı kullanıcıya gösterilir; bağlantı içermez."""


class Kanal:
    __slots__ = ("ad", "url", "grup", "logo", "ua", "ref")

    def __init__(self, ad, url, grup="", logo="", ua="", ref=""):
        self.ad, self.url, self.grup, self.logo, self.ua, self.ref = ad, url, grup, logo, ua, ref

    def anahtar(self):
        return hashlib.sha1(self.url.encode("utf-8", "replace")).hexdigest()[:16]


def sema(url):
    return urllib.parse.urlsplit(url).scheme.lower()


def sunucu(kaynak):
    """Ekranda gösterilecek güvenli ad: yalnızca sunucu (ya da dosya adı). Kullanıcı adı/şifre/sorgu gösterilmez."""
    if "://" in kaynak:
        try:
            h = urllib.parse.urlsplit(kaynak).hostname
        except ValueError:
            h = None
        return h or "yayın"
    return os.path.basename(kaynak.rstrip("/")) or "liste"


def hls_mi(veri):
    return any(i in veri for i in HLS_ISARET)


def ayristir(metin):
    """M3U/M3U8 kanal listesi metnini Kanal listesine çevirir (satır satır, ek bellek yok)."""
    kanallar, ek, grup, ua, ref = [], None, "", "", ""
    for ham in metin.splitlines():
        s = ham.strip()
        if not s:
            continue
        if s.startswith("#"):
            u = s.upper()
            if u.startswith("#EXTINF:"):
                rest = s[8:]
                at = dict(ATTR.findall(rest))
                kalan = ATTR.sub("", rest)
                ad = kalan.split(",", 1)[1].strip() if "," in kalan else ""
                ek = (ad or at.get("tvg-name", ""), at.get("group-title", ""), at.get("tvg-logo", ""))
            elif u.startswith("#EXTGRP:"):
                grup = s[8:].strip()
            elif u.startswith("#EXTVLCOPT:"):
                k, _, v = s[11:].partition("=")
                k = k.strip().lower()
                if k == "http-user-agent": ua = v.strip()
                elif k in ("http-referrer", "http-referer"): ref = v.strip()
            continue
        if sema(s) not in IZINLI:
            ek, ua, ref = None, "", ""
            continue
        ad, g, logo = ek if ek else ("", "", "")
        kanallar.append(Kanal(ad or sunucu(s), s, g or grup, logo, ua, ref))
        ek, ua, ref = None, "", ""
        if len(kanallar) >= 200000:
            break
    return kanallar


def _hata_mesaji(e):
    if isinstance(e, urllib.error.HTTPError):
        ipucu = " (bağlantının süresi dolmuş ya da kullanıcı adı/şifre hatalı olabilir)" if e.code in (401, 403, 404, 410) else ""
        return "Sunucu %d döndürdü%s." % (e.code, ipucu)
    if isinstance(e, (socket.timeout, TimeoutError)):
        return "Sunucu zamanında yanıt vermedi."
    if isinstance(e, urllib.error.URLError):
        if isinstance(e.reason, (socket.timeout, TimeoutError)):
            return "Sunucu zamanında yanıt vermedi."
        if isinstance(e.reason, socket.gaierror):
            return "Sunucu adı bulunamadı; internet bağlantını kontrol et."
        return "Sunucuya bağlanılamadı."
    return "Liste alınamadı."


def yukle(kaynak, zaman=15):
    """kaynak: dosya yolu ya da bağlantı. Dönüş: ("liste", [Kanal...]) ya da ("yayin", [Kanal]).
    Bağlantı kanal listesi değil de doğrudan yayınsa (TS/HLS) hiçbir şey indirmeden tek kanal döner."""
    kaynak = kaynak.strip()
    if not kaynak:
        raise IptvHata("Boş bağlantı.")
    if "://" not in kaynak:                                   # yerel dosya
        yol = os.path.expanduser(kaynak)
        try:
            with open(yol, "rb") as f:
                veri = f.read(MAX_LISTE + 1)
        except OSError:
            raise IptvHata("Dosya açılamadı.") from None
        return _siniflandir(veri, None)
    s = sema(kaynak)
    if s not in IZINLI:
        raise IptvHata("Bu bağlantı türü desteklenmiyor.")
    if s not in ("http", "https"):                            # rtmp/udp/rtsp: doğrudan yayın
        return "yayin", [Kanal(sunucu(kaynak), kaynak)]
    try:
        istek = urllib.request.Request(kaynak, headers={"User-Agent": UA, "Accept-Encoding": "gzip", "Accept": "*/*"})
        with urllib.request.urlopen(istek, timeout=zaman) as r:
            gz = (r.headers.get("Content-Encoding") or "").lower() == "gzip"
            akis = gzip.GzipFile(fileobj=r) if gz else r
            bas = akis.read(2048)
            if not _metin_gibi(bas):                          # ikili akış = canlı yayının kendisi; bağlantıyı hemen bırak
                return "yayin", [Kanal(sunucu(kaynak), kaynak)]
            veri = bas + akis.read(MAX_LISTE + 1 - len(bas))
    except IptvHata:
        raise
    except Exception as e:
        raise IptvHata(_hata_mesaji(e)) from None
    return _siniflandir(veri, kaynak)


def _metin_gibi(bas):
    t = bas.lstrip(b"\xef\xbb\xbf \t\r\n")
    return b"\x00" not in bas and t[:1] in (b"#", b"h", b"r", b"u") and (t.startswith(b"#EXTM3U") or t.startswith(b"#EXT") or b"://" in t[:300])


def _siniflandir(veri, kaynak):
    if len(veri) > MAX_LISTE:
        raise IptvHata("Liste çok büyük (en fazla 64 MB).")
    if hls_mi(veri[:65536]):
        if kaynak is None:
            raise IptvHata("Bu bir tek yayın dosyası; bağlantısını 'Link ekle' ile ver.")
        return "yayin", [Kanal(sunucu(kaynak), kaynak)]
    metin = veri.decode("utf-8-sig", "replace")
    kanallar = ayristir(metin)
    if not kanallar:
        raise IptvHata("Listede çalışan kanal bulunamadı (M3U/M3U8 dosyası mı?).")
    return "liste", kanallar


class Depo:
    """Kaynaklar (liste dosyası/bağlantı), favoriler ve son seçim. ~/.config/can-tv/ayar.json, yalnızca sahibi okur."""

    def __init__(self, yol=None):
        self.yol = yol or os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "can-tv", "ayar.json")
        self.veri = {"kaynaklar": [], "favoriler": [], "son": 0}
        try:
            with open(self.yol, encoding="utf-8") as f:
                v = json.load(f)
            if isinstance(v, dict):
                self.veri.update({k: v[k] for k in self.veri if k in v})
        except (OSError, ValueError):
            pass

    @property
    def kaynaklar(self): return self.veri["kaynaklar"]

    def kaydet(self):
        d = os.path.dirname(self.yol)
        os.makedirs(d, mode=0o700, exist_ok=True)
        gecici = self.yol + ".tmp"
        fd = os.open(gecici, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(self.veri, f, ensure_ascii=False)
        os.replace(gecici, self.yol)

    def ekle(self, kaynak, ad=""):
        kaynak = kaynak.strip()
        for i, k in enumerate(self.kaynaklar):
            if k["kaynak"] == kaynak:
                return i
        self.kaynaklar.append({"ad": (ad or sunucu(kaynak)).strip(), "kaynak": kaynak})
        self.kaydet()
        return len(self.kaynaklar) - 1

    def sil(self, i):
        if 0 <= i < len(self.kaynaklar):
            del self.kaynaklar[i]
            self.kaydet()

    def favori_mi(self, kanal): return kanal.anahtar() in self.veri["favoriler"]

    def favori_degistir(self, kanal):
        a, f = kanal.anahtar(), self.veri["favoriler"]
        f.remove(a) if a in f else f.append(a)
        self.kaydet()
