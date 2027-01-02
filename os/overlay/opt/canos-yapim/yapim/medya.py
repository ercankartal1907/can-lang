"""Medya Gezgini motoru: klasoru listeler, dosyayi mpv ile acar (kendi cozucu yok)."""
import os, subprocess

TURLER = {
    "foto": {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"},
    "video": {".mp4", ".mkv", ".webm", ".mov", ".avi"},
    "ses": {".mp3", ".flac", ".ogg", ".wav", ".m4a", ".opus"},
}


def tur_bul(yol):
    uz = os.path.splitext(yol)[1].lower()
    return next((t for t, k in TURLER.items() if uz in k), None)


def liste(klasor):
    """[{'yol','tur','boyut'}], ada gore sirali. Taninmayan turler ve okunamayan girdiler atlanir; bozuk dosya listeyi bozmaz."""
    sonuc = []
    try:
        girdiler = sorted(os.scandir(klasor), key=lambda e: e.name.casefold())
    except OSError:
        return []
    for e in girdiler:
        try:
            if not e.is_file():
                continue
            tur = tur_bul(e.name)
            if tur:
                sonuc.append({"yol": e.path, "tur": tur, "boyut": e.stat().st_size})
        except OSError:
            continue
    return sonuc


def ac(yol, baslat=subprocess.Popen):
    """Dosyayi mpv'de acar (ayri surec). Dosya yoksa ya da turu taninmiyorsa ValueError."""
    if not os.path.isfile(yol):
        raise ValueError(f"Dosya yok: {yol}")
    tur = tur_bul(yol)
    if not tur:
        raise ValueError("Bu dosya türü açılamıyor.")
    komut = ["mpv", "--force-window=yes", "--keep-open=yes"] + (["--image-display-duration=inf"] if tur == "foto" else []) + ["--", yol]
    return baslat(komut, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
