"""Fotograf Atolyesi motoru: arka plan silme (kucuk u2netp ONNX modeli, yerelde) ve buyutme. Model kullanici onaylarsa indirilir."""
import hashlib, os, urllib.request

from . import _ortak, guven, motorlar

MODEL_URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx"
MODEL_SHA256 = "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8"
MODEL_MB = 5


class ModelDosyasiYok(Exception):
    pass


def model_yolu():
    kok = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(kok, "canos-yapim", "modeller", "u2netp.onnx")


def model_indir(onay, getir=urllib.request.urlopen):
    """Onay verilmezse hicbir sey indirilmez (False). Indirilen dosyanin SHA-256'si tutmazsa silinir ve ValueError."""
    if not onay(f"Arka plan silmek için küçük bir model (yaklaşık {MODEL_MB} MB) indirilecek. İndirilsin mi?"):
        return False
    yol = model_yolu()
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    gecici = yol + ".indiriliyor"
    with getir(MODEL_URL, timeout=60) as r, open(gecici, "wb") as f:
        f.write(r.read())
    with open(gecici, "rb") as f:
        ozet = hashlib.sha256(f.read()).hexdigest()
    if ozet != MODEL_SHA256:
        os.remove(gecici)
        raise ValueError("İndirilen model dosyası beklenenle uyuşmuyor, silindi.")
    os.replace(gecici, yol)
    return True


def _ac(girdi):
    from PIL import Image
    try:
        return Image.open(girdi).convert("RGBA")
    except Exception as e:
        raise ValueError(f"Resim açılamadı: {girdi}") from e


def _kaydet(img, cikti):
    gecici = _ortak.gecici_yol(cikti)
    try:
        img.save(gecici)
        _ortak.yerine_koy(gecici, cikti)
    except BaseException:
        _ortak.temizle(gecici)
        raise
    return cikti


def _kontrol(girdi, cikti):
    if _ortak.ayni_mi(girdi, cikti):
        raise ValueError("Çıktı, girdi dosyasının üstüne yazamaz.")


def arka_plan_sil(girdi, cikti, model=None):
    """Arka plani seffaf yapar (PNG olarak yazin). Model dosyasi yoksa ModelDosyasiYok; once model_indir(onay)."""
    _kontrol(girdi, cikti)
    model = model or model_yolu()
    if not os.path.isfile(model):
        raise ModelDosyasiYok("Arka plan silme modeli yok. Önce model indirilmeli.")
    motorlar.eksikler("onnxruntime")
    try:
        import numpy as np, onnxruntime as ort
    except ImportError as e:
        raise ModelDosyasiYok("Arka plan silme motoru indirilmemiş.") from e
    from PIL import Image
    img = _ac(girdi)
    x = np.asarray(img.convert("RGB").resize((320, 320), Image.LANCZOS), dtype=np.float32) / 255.0
    x = ((x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]).transpose(2, 0, 1)[None].astype(np.float32)
    oturum = ort.InferenceSession(model, providers=["CPUExecutionProvider"])
    p = oturum.run(None, {oturum.get_inputs()[0].name: x})[0][0, 0]
    p = (p - p.min()) / ((p.max() - p.min()) or 1.0)
    maske = Image.fromarray((p * 255).astype("uint8")).resize(img.size, Image.LANCZOS)
    img.putalpha(maske)
    return _kaydet(img, cikti)


def buyut(girdi, kat, cikti):
    """Klasik (LANCZOS) buyutme, yapay zeka degil. kat 2 ya da 4."""
    _kontrol(girdi, cikti)
    if kat not in (2, 4):
        raise ValueError("Büyütme 2 ya da 4 kat olabilir.")
    from PIL import Image
    img = _ac(girdi)
    return _kaydet(img.resize((img.width * kat, img.height * kat), Image.LANCZOS), cikti)
