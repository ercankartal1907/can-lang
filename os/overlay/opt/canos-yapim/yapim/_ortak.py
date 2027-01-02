"""Ortak kucuk yardimcilar: cikti dosyasi once gecici yola yazilir, bitince tek adimda yerine gecer (kapanirsa eski dosya saglam)."""
import os


def ayni_mi(a, b):
    return os.path.realpath(a) == os.path.realpath(b)


def gecici_yol(cikti):
    govde, uzanti = os.path.splitext(cikti)
    return f"{govde}.yeni{uzanti}"


def yerine_koy(gecici, cikti):
    os.replace(gecici, cikti)


def temizle(gecici):
    try:
        os.remove(gecici)
    except OSError:
        pass


def yeni_yol(girdi, ek, uzanti=None):
    """girdinin yanina 'ad-ek.uzanti' (varsa -2, -3...) adi verir; var olan dosyanin ustune yazmaz."""
    govde, uz = os.path.splitext(girdi)
    uz = uzanti or uz
    yol, i = f"{govde}-{ek}{uz}", 2
    while os.path.exists(yol):
        yol, i = f"{govde}-{ek}-{i}{uz}", i + 1
    return yol
