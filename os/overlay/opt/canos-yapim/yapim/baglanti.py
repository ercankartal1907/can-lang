"""Baglantilar: Canva ve OpusClip gibi dis servisler. Varsayilan KAPALI. Her servis icin kullanici hangi isleme izin verdigini secer;
her gonderimden once ne gidecegi sade Turkce gosterilip onay istenir. Anahtarlar yalniz kullanicinin yapilandirma klasorunde (0600) durur,
hicbir zaman gunluge, ISO'ya ya da cikti dosyasina yazilmaz. Servis adresi sabittir (yalniz https, yalniz kayitli adres)."""
import json, os, time, urllib.parse

from . import _ortak

# host: servisin kayitli adresi (Canva: canva.dev Connect API, OpusClip: help.opus.pro belgesi; 2026-12-25 okundu, canli denenmedi).
SERVISLER = {
    "canva": {
        "ad": "Canva", "host": "api.canva.com", "taban": "/rest/v1",
        "izinler": {
            "aktar": ("Hazırladığın sunumu Canva'ya aktar (Canva'da düzenlenebilir tasarım olur)", "sunum dosyasının (.pptx) tamamı Canva'ya yüklenir"),
        },
    },
    "alo": {
        "ad": "ALO iş kutusu", "host": "uosdczzqvefxigbvtacp.supabase.co", "taban": "/functions/v1",
        "izinler": {
            "oku": ("Telefondaki ALO iş kutusunu oku", "hiçbir şey gönderilmez; yalnız kutudaki yazılar okunur"),
        },
    },
    "opusclip": {
        "ad": "OpusClip", "host": "api.opus.pro", "taban": "/api",
        "izinler": {
            "klip": ("OpusClip ile uzun videodan klip çıkar", "yalnız verdiğin video bağlantısı OpusClip'e gider (herkese açık bağlantı olmalı); krediden düşer"),
        },
    },
}


class BaglantiHatasi(Exception):
    pass


def _dizin():
    kok = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(kok, "canos-yapim")


def _yol():
    return os.path.join(_dizin(), "baglantilar.json")


def gunluk_yolu():
    kok = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(kok, "canos-yapim", "gonderimler.log")


def _oku():
    try:
        with open(_yol(), encoding="utf-8") as f:
            v = json.load(f)
        return v if isinstance(v, dict) else {}
    except FileNotFoundError:
        return {}
    except ValueError:
        os.replace(_yol(), _yol() + ".bozuk")
        return {}


def _yaz(veri):
    os.makedirs(_dizin(), mode=0o700, exist_ok=True)
    gecici = _ortak.gecici_yol(_yol())
    try:
        fd = os.open(gecici, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        _ortak.yerine_koy(gecici, _yol())
    except BaseException:
        _ortak.temizle(gecici)
        raise


def durum():
    """{servis: {'ad','acik','izinler':[...], 'anahtar_var':bool}} — anahtarin kendisi asla donmez."""
    kayit = _oku()
    return {s: {"ad": b["ad"], "acik": bool(kayit.get(s, {}).get("acik")), "izinler": list(kayit.get(s, {}).get("izinler", [])),
                "anahtar_var": bool(kayit.get(s, {}).get("anahtar")), "ek_var": bool(kayit.get(s, {}).get("ek"))} for s, b in SERVISLER.items()}


def izin_aciklamasi(servis, izin):
    """(ne yapar, ne gider) sade Turkce."""
    try:
        return SERVISLER[servis]["izinler"][izin]
    except KeyError:
        raise BaglantiHatasi(f"Bilinmeyen servis ya da izin: {servis}/{izin}") from None


def onay_metni(servis, izin):
    ne_yapar, ne_gider = izin_aciklamasi(servis, izin)
    return f"{SERVISLER[servis]['ad']}: {ne_yapar}. Gönderilecek: {ne_gider}. Devam edilsin mi?"


def ac(servis, anahtar, izinler, ek=None):
    """ek: servise ozel gizli ayarlar (ornek Canva client_id/secret/yenileme tokeni). Anahtar bos olabilir ancak ek verildiyse (giris sonra tamamlanir)."""
    if servis not in SERVISLER:
        raise BaglantiHatasi(f"Bilinmeyen servis: {servis}")
    anahtar = (anahtar or "").strip()
    if not anahtar and not ek:
        raise ValueError("Anahtar boş olamaz.")
    for i in izinler:
        izin_aciklamasi(servis, i)
    kayit = _oku()
    kayit[servis] = {"acik": True, "izinler": sorted(set(izinler)), "anahtar": anahtar, **({"ek": dict(ek)} if ek else {})}
    _yaz(kayit)


def ek_oku(servis):
    return dict(_oku().get(servis, {}).get("ek", {}))


def ek_yaz(servis, ek, anahtar=None):
    """Acik bir baglantinin gizli ayarlarini (ve istenirse erisim anahtarini) gunceller."""
    kayit = _oku()
    if servis not in kayit:
        raise BaglantiHatasi("Bağlantı açık değil.")
    kayit[servis]["ek"] = {**kayit[servis].get("ek", {}), **ek}
    if anahtar is not None:
        kayit[servis]["anahtar"] = anahtar
    _yaz(kayit)


def kapat(servis):
    """Baglantiyi kapatir ve anahtari siler."""
    kayit = _oku()
    if servis in kayit:
        del kayit[servis]
        _yaz(kayit)


def izinli_mi(servis, izin):
    d = _oku().get(servis, {})
    return bool(d.get("acik")) and izin in d.get("izinler", [])


def _gunluge_yaz(servis, izin, boyut):
    y = gunluk_yolu()
    os.makedirs(os.path.dirname(y), exist_ok=True)
    with open(y, "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {servis} {izin} {boyut} bayt\n")


def istek(servis, izin, yontem, yol, onay, govde=None, getir=None, bayt=None, basliklar=None):
    """Yalniz acik ve izinli servise, kayitli adrese istek atar. Onay verilmezse hicbir sey gonderilmez (None).
    Donus: (durum_kodu, govde_bayt). Anahtar yalniz Authorization basliginda gider, gunluge yazilmaz."""
    if not izinli_mi(servis, izin):
        raise BaglantiHatasi(f"{SERVISLER.get(servis, {}).get('ad', servis)} bağlantısı kapalı ya da bu işe izin verilmemiş.")
    if not _oku()[servis].get("anahtar"):
        raise BaglantiHatasi(f"{SERVISLER[servis]['ad']} girişi tamamlanmamış.")
    b = SERVISLER[servis]
    if not b["host"]:  # adres kayitli degilse kullanilamaz
        raise BaglantiHatasi(f"{b['ad']} adresi henüz doğrulanmadı; bağlantı kullanılamaz.")
    if not yol.startswith("/") or "://" in yol or ".." in yol:
        raise ValueError("Yol geçersiz.")
    if not onay(onay_metni(servis, izin)):
        return None
    veri = bayt if bayt is not None else (None if govde is None else json.dumps(govde).encode("utf-8"))
    url = f"https://{b['host']}{b['taban']}{yol}"
    if getir is None:
        import urllib.request
        getir = lambda r, timeout=30: urllib.request.urlopen(r, timeout=timeout)  # noqa: E731
    import urllib.request
    r = urllib.request.Request(url, data=veri, method=yontem, headers={"Content-Type": "application/json", **(basliklar or {}), "Authorization": "Bearer " + _oku()[servis]["anahtar"],
                                                                                **({"apikey": _oku()[servis]["anahtar"]} if b.get("apikey_basligi") else {})})
    _gunluge_yaz(servis, izin, len(veri or b""))
    with getir(r, timeout=30) as yanit:
        return yanit.status, yanit.read()
