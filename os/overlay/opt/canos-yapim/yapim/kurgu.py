"""Video Kurgu motoru: ffmpeg uzerine kes / birlestir / altyazi. Girdi dosyasina dokunmaz, cikti once gecici dosyaya yazilir.
Ekran karti NVENC destekliyorsa onu, yoksa islemciyi (libx264) kullanir. Oyun aciksa is beklemeye alinir (hakem)."""
import os, re, tempfile

from . import _ortak, hakem


class KurguHatasi(Exception):
    pass


class Beklemede(Exception):
    """Oyun acik, is kuyrukta; oyun kapaninca baslayacak."""


class AltyaziYok(Exception):
    pass


def kodlayici():
    return "h264_nvenc" if hakem.donanim_ozet().get("nvenc") else "libx264"


def _calis(ad, komut_ara, girdiler, cikti, bekle_ms, onhazirlik=()):
    for g in girdiler:
        if _ortak.ayni_mi(g, cikti):
            raise ValueError("Çıktı, girdi dosyasının üstüne yazamaz.")
        if not os.path.isfile(g):
            raise ValueError(f"Girdi yok: {g}")
    gecici = _ortak.gecici_yol(cikti)
    komut = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *komut_ara(gecici)]
    kod = hakem.calistir(ad, komut, agir=True, bekle_ms=bekle_ms)
    if kod == -2:
        raise Beklemede(f"{ad}: oyun açık, oyun kapanınca başlayacak.")
    if kod != 0:
        _ortak.temizle(gecici)
        raise KurguHatasi(f"ffmpeg hata verdi (kod {kod}).")
    _ortak.yerine_koy(gecici, cikti)
    return cikti


def kes(girdi, bas_sn, bit_sn, cikti, bekle_ms=None):
    if not 0 <= bas_sn < bit_sn:
        raise ValueError("Başlangıç, bitişten küçük olmalı.")
    return _calis("video kes", lambda g: ["-i", girdi, "-ss", str(bas_sn), "-to", str(bit_sn), "-c:v", kodlayici(), "-c:a", "aac", g],
                  [girdi], cikti, bekle_ms)


def birlestir(girdiler, cikti, bekle_ms=None):
    """Ayni cozunurluk ve kodekte videolar icin (concat); yeniden kodlar."""
    if len(girdiler) < 2:
        raise ValueError("En az iki video gerekli.")
    liste = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
    try:
        for g in girdiler:
            liste.write("file '" + os.path.abspath(g).replace("'", "'\\''") + "'\n")
        liste.close()
        return _calis("video birleştir", lambda g: ["-f", "concat", "-safe", "0", "-i", liste.name, "-c:v", kodlayici(), "-c:a", "aac", g],
                      girdiler, cikti, bekle_ms)
    finally:
        _ortak.temizle(liste.name)


def _srt_zaman(sn):
    ms = round(sn * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def srt_metni(satirlar):
    return "\n".join(f"{i}\n{_srt_zaman(s['bas'])} --> {_srt_zaman(s['bit'])}\n{s['metin']}\n" for i, s in enumerate(satirlar, 1))


def _whisper(girdi, dil):
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise AltyaziYok("Konuşma tanıma kütüphanesi (faster-whisper) kurulu değil.") from e
    model = WhisperModel("small", device="auto", compute_type="auto")
    parcalar, _ = model.transcribe(girdi, language=dil)
    return [{"bas": p.start, "bit": p.end, "metin": p.text.strip()} for p in parcalar]


def altyazi_cikar(girdi, dil="tr", taniyici=None):
    """[{'bas','bit','metin'}]. Varsayilan taniyici faster-whisper (kurulu degilse AltyaziYok)."""
    if not os.path.isfile(girdi):
        raise ValueError(f"Girdi yok: {girdi}")
    return (taniyici or _whisper)(girdi, dil)


def altyazi_yaz(girdi, satirlar, cikti, bekle_ms=None, yazi_tipi="DejaVu Sans"):
    """Altyaziyi goruntuye gomer (libass). Turkce harfler icin yazi tipi verilir."""
    klasor = tempfile.mkdtemp(prefix="yapim-")
    srt = os.path.join(klasor, "a.srt")
    with open(srt, "w", encoding="utf-8") as f:
        f.write(srt_metni(satirlar))
    try:
        filtre = f"subtitles={srt}:force_style='FontName={yazi_tipi},FontSize=24'"
        return _calis("altyazı", lambda g: ["-i", girdi, "-vf", filtre, "-c:v", kodlayici(), "-c:a", "copy", g], [girdi], cikti, bekle_ms)
    finally:
        _ortak.temizle(srt)
        try:
            os.rmdir(klasor)
        except OSError:
            pass
