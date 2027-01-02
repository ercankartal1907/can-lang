"""Yapim kutusu: cumleyi hangi modulun isleyecegini secer. Once anahtar kelime (model yok, bellek yok)."""
import re

_KATEGORI = [
    ("klip", r"\b(shorts?|reels?|tiktok|dikey|en iyi an|oyun film|highlight|özet film|ozet film)"),
    ("kutu", r"\b(iş kutusu|is kutusu|telefondan)"),
    ("baglanti", r"\b(canva|opus ?clip|bağlantılar|baglantilar|eclip)"),
    ("ses", r"\b(seslendir|sesli anlat|metni sese|sesli oku|dublaj|anlatıcı|anlatici)"),
    ("sunum", r"\b(sunum|slayt|slide|pptx|powerpoint)"),
    ("kurgu", r"\b(video|klip|kurgu|altyazı|altyazi|birleştir|birlestir|kırp|kirp|kes(\b|ip|me)|montaj)"),
    ("foto", r"\b(fotoğraf|fotograf|foto\b|resim|arka plan|netleştir|netlestir|büyüt|buyut|logo)"),
    ("medya", r"\b(oynat|müzik|muzik|şarkı|sarki|gezgin|galeri)"),
]
_ADIM = re.compile(r"\s*(?:[,;]|\bve\b|\bsonra\b|\bardından\b|\bardindan\b|\bsonrasında\b)\s*")


def _duz(metin):
    return metin.replace("İ", "i").replace("I", "ı").lower()


def _tur(parca):
    for ad, kalip in _KATEGORI:
        if re.search(kalip, parca):
            return ad
    return None


def yonlendir(istek):
    """'sunum' | 'kurgu' | 'foto' | 'medya' | 'tarif' | 'sohbet'. Birden cok is adimi varsa 'tarif'."""
    duz = _duz(istek)
    turler = [t for t in (_tur(p) for p in _ADIM.split(duz) if p.strip()) if t]
    if len(turler) >= 2:
        return "tarif"
    return turler[0] if turler else "sohbet"
