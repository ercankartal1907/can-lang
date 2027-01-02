"""Turkce seslendirme: metni yerelde (Piper, cevrimdisi) sese cevirir ve istenirse videoya ekler.
Ses modeli (~63 MB) kullanici onaylarsa indirilir. Girdi dosyalarina dokunulmaz; cikti once gecici dosyaya yazilir.
Ses modeli CC BY-NC-SA 4.0 (ticari olmayan kullanim): LISANS_NOTU kullaniciya gosterilmelidir."""
import hashlib, json, os, subprocess, tempfile, wave

from . import _ortak, kurgu, motorlar

_TABAN = "https://huggingface.co/rhasspy/piper-voices/resolve/main/tr/tr_TR/dfki/medium/tr_TR-dfki-medium"
SES_URL = _TABAN + ".onnx"
AYAR_URL = _TABAN + ".onnx.json"
SES_SHA256 = "2a1eeca0c95bbd0b941544c78f2e70403c12498f6f19a6b61c3f95aa2fed8e25"
SES_MB = 63
LISANS_NOTU = "Bu Türkçe ses (DFKI, CC BY-NC-SA 4.0) yalnız ticari olmayan kullanım içindir; sesi paylaşırsan kaynağı belirt."


class SesYok(Exception):
    """Piper kurulu degil ya da ses modeli indirilmemis."""


def ses_yolu():
    kok = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(kok, "canos-yapim", "modeller", "tr_TR-dfki-medium.onnx")


def ses_var_mi():
    return os.path.isfile(ses_yolu()) and os.path.isfile(ses_yolu() + ".json")


def ses_indir(onay, getir=None):
    """Onay verilmezse hicbir sey indirilmez (False). Model dosyasinin SHA-256'si tutmazsa silinir ve ValueError."""
    if not onay(f"Türkçe seslendirme için ses modeli (yaklaşık {SES_MB} MB) indirilecek. {LISANS_NOTU} İndirilsin mi?"):
        return False
    if getir is None:
        import urllib.request
        getir = urllib.request.urlopen
    yol = ses_yolu()
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    gecici, gecici_ayar = yol + ".indiriliyor", yol + ".json.indiriliyor"
    try:
        ozet = hashlib.sha256()
        with getir(SES_URL, timeout=60) as r, open(gecici, "wb") as f:
            while True:
                parca = r.read(1 << 20)
                if not parca:
                    break
                ozet.update(parca)
                f.write(parca)
        if ozet.hexdigest() != SES_SHA256:
            raise ValueError("İndirilen ses modeli beklenenle uyuşmuyor, silindi.")
        with getir(AYAR_URL, timeout=60) as r:
            veri = r.read()
        try:
            json.loads(veri.decode("utf-8"))
        except ValueError as e:
            raise ValueError("İndirilen ses ayar dosyası bozuk, silindi.") from e
        with open(gecici_ayar, "wb") as f:
            f.write(veri)
        os.replace(gecici_ayar, yol + ".json")
        os.replace(gecici, yol)
    finally:
        _ortak.temizle(gecici)
        _ortak.temizle(gecici_ayar)
    return True


def _piper(metin, wav_yolu):
    motorlar.eksikler("onnxruntime", "piper")
    try:
        from piper import PiperVoice
    except ImportError:
        try:
            from piper_tts import PiperVoice
        except ImportError as e:
            raise SesYok("Seslendirme motoru (Piper) kurulu değil.") from e
    if not ses_var_mi():
        raise SesYok("Türkçe ses modeli indirilmemiş.")
    voice = PiperVoice.load(ses_yolu())
    with wave.open(wav_yolu, "wb") as w:
        voice.synthesize_wav(metin, w)


def seslendir(metin, cikti, sentezleyici=None):
    """Metni WAV dosyasina cevirir (atomik). sentezleyici(metin, wav_yolu) verilmezse Piper kullanilir."""
    metin = (metin or "").strip()
    if not metin:
        raise ValueError("Seslendirilecek metin boş.")
    gecici = _ortak.gecici_yol(cikti)
    try:
        (sentezleyici or _piper)(metin, gecici)
        if not os.path.isfile(gecici) or os.path.getsize(gecici) < 100:
            raise kurgu.KurguHatasi("Ses üretilemedi.")
        _ortak.yerine_koy(gecici, cikti)
    except BaseException:
        _ortak.temizle(gecici)
        raise
    return cikti


def _sesi_var_mi(video):
    c = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", video],
                       capture_output=True, text=True)
    return c.returncode == 0 and c.stdout.strip() != ""


def videoya_ekle(video, ses, cikti, karistir=False, bekle_ms=None):
    """Videonun sesini verilen sesle degistirir (karistir=True ise eski sesi kisik tutup uzerine ekler).
    Goruntu yeniden kodlanmaz; ses kisaysa sessizlikle tamamlanir, uzunsa video bitince kesilir."""
    if karistir and _sesi_var_mi(video):
        ara = ["-filter_complex", "[0:a]volume=0.3[a0];[1:a]apad[a1];[a0][a1]amix=inputs=2:duration=first:normalize=0[s]", "-map", "0:v", "-map", "[s]"]
    else:
        ara = ["-filter_complex", "[1:a]apad[s]", "-map", "0:v", "-map", "[s]", "-shortest"]
    return kurgu._calis("seslendirme", lambda g: ["-i", video, "-i", ses, *ara, "-c:v", "copy", "-c:a", "aac", g], [video, ses], cikti, bekle_ms)


def video_seslendir(video, metin, cikti, karistir=False, sentezleyici=None, bekle_ms=None):
    klasor = tempfile.mkdtemp(prefix="yapim-")
    wav = os.path.join(klasor, "ses.wav")
    try:
        seslendir(metin, wav, sentezleyici)
        return videoya_ekle(video, wav, cikti, karistir, bekle_ms)
    finally:
        _ortak.temizle(wav)
        try:
            os.rmdir(klasor)
        except OSError:
            pass
