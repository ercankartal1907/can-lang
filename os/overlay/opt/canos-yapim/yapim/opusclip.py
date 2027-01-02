"""OpusClip baglantisi (help.opus.pro/api-reference): uzun video BAGLANTISINDAN klip projesi acar, klipleri sorar.
Plan: API Pro (Beta)/Max/Business planlarinda; ayda 900 kredi (15 saat) siniri, dakikada 30 istek. Yalniz herkese acik video baglantisi (YouTube, Vimeo, Drive, ...).
Yanit alanlari belgeden dogrulanamadi: kimlik 'projectId' ya da 'id' olarak aranir. CANLI DENENMEDI."""
import json

from . import baglanti


class OpusHatasi(Exception):
    pass


def _coz(sonuc):
    if sonuc is None:
        return None
    kod, govde = sonuc
    try:
        veri = json.loads(govde.decode("utf-8") or "{}")
    except ValueError as e:
        raise OpusHatasi("OpusClip beklenmeyen bir yanıt verdi.") from e
    if kod == 403 and isinstance(veri, dict) and veri.get("code") == "API_MONTHLY_CAP_REACHED":
        raise OpusHatasi(f"OpusClip aylık API sınırına ulaşıldı; {veri.get('reset_at', 'ay başında')} tarihinde yenilenir.")
    if kod == 429:
        raise OpusHatasi("OpusClip çok sık istek aldı (dakikada 30); biraz bekleyip dene.")
    if kod >= 400:
        raise OpusHatasi(f"OpusClip hata verdi (kod {kod}).")
    return veri


def proje_olustur(video_url, onay, getir=None, sure_araligi=None):
    """Onay verilmezse hicbir sey gonderilmez (None). Donus: (proje_kimligi, yanit)."""
    if not (video_url or "").startswith(("https://", "http://")):
        raise ValueError("Herkese açık bir video bağlantısı (https://...) ver.")
    govde = {"videoUrl": video_url}
    if sure_araligi:
        govde["curationPref"] = {"clipDurations": [list(sure_araligi)]}
    veri = _coz(baglanti.istek("opusclip", "klip", "POST", "/clip-projects", onay, govde=govde, getir=getir))
    if veri is None:
        return None
    pid = veri.get("projectId") or veri.get("id") if isinstance(veri, dict) else None
    if not pid:
        raise OpusHatasi("OpusClip proje kimliği vermedi.")
    return pid, veri


def klipler(proje_id, getir=None):
    """Projenin hazir kliplerini sorar (okuma; video gonderilmez)."""
    if not str(proje_id).replace("-", "").replace("_", "").isalnum():
        raise ValueError("Proje kimliği geçersiz.")
    return _coz(baglanti.istek("opusclip", "klip", "GET", f"/exportable-clips?q=findByProjectId&projectId={proje_id}", lambda s: True, getir=getir))
