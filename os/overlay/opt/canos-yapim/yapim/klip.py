"""Shorts ve oyun filmi motoru: videodaki en iyi anlari bulur (ses yuksekligi + hareket), dikey keser, birlestirir.
Konusma tanima ya da yuz izleme yok: secim sesin ve goruntunun hareketliligine dayanir. Akis halinde okunur, bellek sabit kalir."""
import math, os, shutil, subprocess, tempfile

import numpy as np

from . import _ortak, kurgu

EN, BOY, FPS = 64, 36, 4


def sure_bul(girdi):
    c = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", girdi], capture_output=True, text=True)
    try:
        return float(c.stdout.strip())
    except ValueError:
        raise ValueError(f"Video okunamadı: {girdi}")


def _akis(komut, parca_bayt):
    p = subprocess.Popen(komut, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    try:
        while True:
            b = p.stdout.read(parca_bayt)
            if len(b) < parca_bayt:
                return
            yield b
    finally:
        p.stdout.close(); p.kill(); p.wait()


def ses_puani(girdi, p):
    """Her p saniyelik pencere icin ses siddeti (dB, RMS). Ses yoksa []."""
    kom = ["ffmpeg", "-v", "error", "-i", girdi, "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"]
    out = []
    for b in _akis(kom, int(8000 * 2 * p)):
        x = np.frombuffer(b, dtype="<i2").astype(np.float32)
        out.append(20 * math.log10(float(np.sqrt(np.mean(x * x))) + 1.0))
    return out


def hareket_puani(girdi, p):
    """Her p saniyelik pencere icin ardisik kareler arasi ortalama fark (kucuk gri goruntuyle). Goruntu yoksa []."""
    kom = ["ffmpeg", "-v", "error", "-i", girdi, "-an", "-vf", f"fps={FPS},scale={EN}:{BOY},format=gray", "-f", "rawvideo", "-"]
    onceki, farklar = None, []
    for b in _akis(kom, EN * BOY):
        k = np.frombuffer(b, dtype=np.uint8).astype(np.int16)
        if onceki is not None:
            farklar.append(float(np.mean(np.abs(k - onceki))))
        onceki = k
    w = max(1, int(FPS * p))
    return [sum(farklar[i:i + w]) / len(farklar[i:i + w]) for i in range(0, len(farklar) - w + 1, w)]


def _z(x):
    a = np.asarray(x, dtype=np.float64)
    return (a - a.mean()) / (a.std() or 1.0) if a.size else a


def en_iyi_anlar(girdi, sayi=3, sure=20.0, hareket_agirlik=0.5, p=1.0):
    """[{'bas','bit','skor'}], zamana gore sirali, birbiriyle cakismayan `sayi` ani. hareket_agirlik=0 goruntuyu hic cozmez (hizli)."""
    if sayi < 1 or sure <= 0:
        raise ValueError("Sayı ve süre pozitif olmalı.")
    toplam = sure_bul(girdi)
    ses = ses_puani(girdi, p)
    har = hareket_puani(girdi, p) if hareket_agirlik > 0 else []
    n = min(x for x in (len(ses), len(har)) if x) if (ses and har) else len(ses or har)
    if n == 0:
        return [{"bas": 0.0, "bit": min(sure, toplam), "skor": 0.0}]
    skor = (_z(ses[:n]) if ses else 0) + hareket_agirlik * (_z(har[:n]) if har else 0)
    skor = np.broadcast_to(skor, (n,)).astype(np.float64)
    w = max(1, int(round(sure / p)))
    if n <= w:
        return [{"bas": 0.0, "bit": min(sure, toplam), "skor": float(skor.sum())}]
    pencere = np.convolve(skor, np.ones(w), mode="valid")
    secilen = []
    for _ in range(sayi):
        i = int(np.argmax(pencere))
        if not np.isfinite(pencere[i]):
            break
        secilen.append({"bas": i * p, "bit": min(toplam, (i + w) * p), "skor": float(pencere[i])})
        pencere[max(0, i - w + 1):i + w] = -np.inf
    return sorted(secilen, key=lambda m: m["bas"])


def dikey_kirp(girdi, bas_sn, bit_sn, cikti, yukseklik=1280, bekle_ms=None):
    """Ortadan 9:16 keser ve olcekler (varsayilan 720x1280, hafif). Girdi degismez."""
    if not 0 <= bas_sn < bit_sn:
        raise ValueError("Başlangıç, bitişten küçük olmalı.")
    y = yukseklik - yukseklik % 2
    filtre = f"crop='trunc(min(iw,ih*9/16)/2)*2':'trunc(min(ih,iw*16/9)/2)*2',scale={y * 9 // 16 // 2 * 2}:{y}"
    return kurgu._calis("dikey kırp", lambda g: ["-i", girdi, "-ss", str(bas_sn), "-to", str(bit_sn), "-vf", filtre, "-c:v", kurgu.kodlayici(), "-c:a", "aac", g],
                        [girdi], cikti, bekle_ms)


def shorts_yap(girdi, sayi=3, sure=25.0, altyazi=False, klasor=None, bekle_ms=None):
    """En iyi `sayi` ani dikey klip yapar; girdinin yanina (ya da klasore) 'ad-shorts-1.mp4'... yazar. Yollari doner."""
    sonuc = []
    for i, m in enumerate(en_iyi_anlar(girdi, sayi, sure), 1):
        c = _ortak.yeni_yol(os.path.join(klasor, os.path.basename(girdi)) if klasor else girdi, f"shorts-{i}", ".mp4")
        if altyazi:
            gecici = _ortak.gecici_yol(c)
            dikey_kirp(girdi, m["bas"], m["bit"], gecici, bekle_ms=bekle_ms)
            try:
                kurgu.altyazi_yaz(gecici, kurgu.altyazi_cikar(gecici), c, bekle_ms)
            finally:
                _ortak.temizle(gecici)
        else:
            dikey_kirp(girdi, m["bas"], m["bit"], c, bekle_ms=bekle_ms)
        sonuc.append(c)
    return sonuc


def film_yap(girdi, cikti, hedef_sn=60.0, parca_sn=8.0, bekle_ms=None):
    """Oyun kaydindan 'en iyi anlar' filmi: en iyi parcalari secer, sirayla birlestirir. Girdi degismez."""
    if hedef_sn < parca_sn:
        raise ValueError("Hedef süre, parça süresinden kısa olamaz.")
    anlar = en_iyi_anlar(girdi, max(1, int(hedef_sn // parca_sn)), parca_sn)
    if len(anlar) == 1:
        return kurgu.kes(girdi, anlar[0]["bas"], anlar[0]["bit"], cikti, bekle_ms)
    klasor = tempfile.mkdtemp(prefix="yapim-film-")
    try:
        parcalar = []
        for i, m in enumerate(anlar):
            y = os.path.join(klasor, f"{i:03}.mp4"); kurgu.kes(girdi, m["bas"], m["bit"], y, bekle_ms); parcalar.append(y)
        return kurgu.birlestir(parcalar, cikti, bekle_ms)
    finally:
        shutil.rmtree(klasor, ignore_errors=True)
