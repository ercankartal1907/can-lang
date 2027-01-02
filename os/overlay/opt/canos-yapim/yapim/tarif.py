"""Tarif motoru: AI istegi CAN programina cevirir (CAN Asistan kod.py'yi yeniden kullanir), CAN calistirmadan denetler, kullanici onaylarsa calistirir.
Dosyalara dokunacak tarif icin yedek_yollari verilir: calistirmadan once guven.yedekle."""
import json, os, sys, urllib.error, urllib.request

from . import guven

ASISTAN_DIZINI = os.environ.get("CANOS_ASISTAN_DIZINI", "/opt/can-asistan")


class ModelYok(Exception):
    pass


def _kod():
    if ASISTAN_DIZINI not in sys.path:
        sys.path.insert(0, ASISTAN_DIZINI)
    import kod
    return kod


def yerel_sor(mesajlar, port=8080):
    """Yerel model sunucusuna (llama-server) sorar. Sunucu yoksa ModelYok."""
    veri = json.dumps({"messages": mesajlar, "temperature": 0.2}).encode()
    istek = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", veri, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(istek, timeout=300) as r:
            return json.load(r)["choices"][0]["message"]["content"]
    except (urllib.error.URLError, OSError, ValueError, KeyError) as e:
        raise ModelYok("Yerel model açık değil. CAN Asistan'ı açıp bir model seç, sonra tekrar dene.") from e


def tarif_yaz(istek, sor=yerel_sor, deneme=3):
    """CAN kaynagini doner. Denetimden gecemezse (en cok `deneme` tur) ValueError. Model yoksa ModelYok."""
    s = _kod().yaz_dongusu(sor, istek, deneme=deneme)
    if not s["tamam"]:
        raise ValueError("Geçerli bir tarif yazılamadı: " + str(s["hata"]))
    return s["kod"]


def tarif_denetle(kaynak):
    """Calistirmadan denetler. Bos liste = gecerli."""
    h = _kod().dogrula(kaynak)
    return [] if h is None else [h]


def tarif_kaydet(ad, kaynak, dizin=None):
    kod = _kod()
    return kod.kaydet(kaynak, ad, dizin or os.path.expanduser("~/CAN-Tarifler"))


def tarif_calistir(kaynak, onay, yedek_yollari=(), dizin=None):
    """onay(metin) -> bool. Onay verilmezse hicbir sey calismaz ve None doner. Yedek alinamazsa YedekHatasi, tarif calismaz.
    Onayli ise programin ciktisini (metin) doner."""
    kod = _kod()
    tur = kod.program_turu(kaynak)
    soru = "Bu tarif çalışacak" + (f" ve şu dosyalara dokunabilir: {', '.join(yedek_yollari)}" if yedek_yollari else "") + \
           (". Ağa bağlanacak." if tur == "ag" else ".") + " Devam edilsin mi?"
    if not onay(soru):
        return None
    if yedek_yollari:
        guven.yedekle(list(yedek_yollari))
    return kod.calistir(tarif_kaydet("tarif", kaynak, dizin), tur=tur)
