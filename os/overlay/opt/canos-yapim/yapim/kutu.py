"""Is Kutusu: telefondan (ALO) ya da ortak klasorden birakilan islerin listesi. HICBIR IS KENDILIGINDEN CALISMAZ:
her is listelenir, hangi modulde acilacagi onerilir, kullanici onaylarsa o modul istekle acilir. Telefondan gelen yazi konusmadan
cevrildigi icin yanlis anlasilmis olabilir; silme/gonderme/para/paylasim iceren isler "once sana soracagim" diye isaretlenir.
Arka planda calisan bir sey YOK: liste yalniz pencere acikken ve kullanici 'Yenile' dediginde alinir.
Kaynaklar: (1) klasor: ~/Is Kutusu/*.txt (ilk satir baslik); (2) ALO: yalniz kullanici 'alo' baglantisini acip kendi sectigi okuma anahtarini girdiyse (Supabase 'kutu-oku' kapisi, yalniz alo.kutu'yu okur)."""
import json, os, re

from . import _ortak, baglanti, yonlendir

TEHLIKELI = re.compile(r"\b(sil|silme|kaldır|kaldir|gönder|gonder|mesaj|öde|ode|ödeme|odeme|satın|satin|para|paylaş|paylas|yayınla|yayinla|format)", re.I)


def klasor_yolu():
    return os.path.join(os.path.expanduser("~"), "İş Kutusu")


def _durum_yolu():
    kok = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(kok, "canos-yapim", "is-kutusu.json")


def _bitenler():
    try:
        with open(_durum_yolu(), encoding="utf-8") as f:
            v = json.load(f)
        return set(v) if isinstance(v, list) else set()
    except (FileNotFoundError, ValueError):
        return set()


def bitti_isaretle(kimlik):
    b = _bitenler(); b.add(kimlik)
    os.makedirs(os.path.dirname(_durum_yolu()), exist_ok=True)
    gecici = _ortak.gecici_yol(_durum_yolu())
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(sorted(b), f)
    _ortak.yerine_koy(gecici, _durum_yolu())


def _is(kimlik, kaynak, baslik, metin):
    metin = (metin or "").strip()[:2000]
    modul = yonlendir.yonlendir(metin)
    return {"kimlik": kimlik, "kaynak": kaynak, "baslik": (baslik or metin.split("\n")[0])[:120], "metin": metin,
            "modul": modul if modul not in (None, "sohbet") else None, "sor_once": bool(TEHLIKELI.search(metin))}


def yerel_isler(klasor=None):
    klasor = klasor or klasor_yolu()
    if not os.path.isdir(klasor):
        return []
    sonuc = []
    for ad in sorted(os.listdir(klasor)):
        y = os.path.join(klasor, ad)
        if ad.lower().endswith(".txt") and os.path.isfile(y) and os.path.getsize(y) <= 20000:
            with open(y, encoding="utf-8", errors="replace") as f:
                metin = f.read()
            sonuc.append(_is("dosya:" + ad, "klasör", metin.strip().split("\n")[0] if metin.strip() else ad, metin))
    return sonuc


def alo_isler(getir=None):
    """ALO kutusundan yapilmamis isleri okur (yalniz okuma). Baglanti kapaliysa BaglantiHatasi."""
    sonuc = baglanti.istek("alo", "oku", "GET", "/kutu-oku", lambda m: True, getir=getir)
    kod, govde = sonuc
    if kod >= 400:
        raise baglanti.BaglantiHatasi(f"ALO kutusu okunamadı (kod {kod}).")
    return [_is(f"alo:{r['id']}", "ALO", r.get("baslik"), f"{r.get('baslik') or ''}\n{r.get('detay') or ''}") for r in json.loads(govde.decode("utf-8"))]


def isler(getir=None):
    """Bitmemis isler (klasor + acik ise ALO). ALO hatasi klasoru engellemez: (isler, uyari)."""
    liste, uyari = yerel_isler(), None
    if baglanti.izinli_mi("alo", "oku"):
        try:
            liste += alo_isler(getir)
        except Exception as e:
            uyari = "ALO kutusu okunamadı: " + (str(e) or e.__class__.__name__)
    biten = _bitenler()
    return [i for i in liste if i["kimlik"] not in biten], uyari
