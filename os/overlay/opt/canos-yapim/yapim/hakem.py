"""Kaynak Hakemi: oyun aciksa agir isler (video, AI) bekler, oyun kapaninca baslar. Yeni izleme servisi yok:
oyun modu isaretini (canos-oyun-an, ~/.cache/canos-oyun-an) okur. Bekleyen isler kuyruk.json'da durur, uygulama kapansa kaybolmaz."""
import json, os, re, shutil, subprocess, time

from . import guven


def oyun_acik():
    kok = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.exists(os.path.join(kok, "canos-oyun-an"))


def _kuyruk_yolu():
    return os.path.join(guven.durum_dizini(), "kuyruk.json")


def kuyruk_oku():
    try:
        with open(_kuyruk_yolu(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _kuyruk_yaz(liste):
    yol = _kuyruk_yolu()
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol + ".yeni", "w", encoding="utf-8") as f:
        json.dump(liste, f, ensure_ascii=False)
    os.replace(yol + ".yeni", yol)


def calistir(ad, komut, agir=True, bekle_ms=None, durum=None, aralik_sn=1.0):
    """Komutu calistirir, cikis kodunu doner. Agir is oyun acikken beklemede kalir (durum(mesaj) ile haber verir).
    bekle_ms dolarsa -2 doner ve is kuyrukta kalir."""
    durum = durum or (lambda m: None)
    if agir and oyun_acik():
        _kuyruk_yaz([k for k in kuyruk_oku() if k.get("ad") != ad] + [{"ad": ad, "komut": komut, "zaman": time.time()}])
        durum(f"{ad}: oyun açık, oyun kapanınca başlayacak.")
        t0 = time.monotonic()
        while oyun_acik():
            if bekle_ms is not None and (time.monotonic() - t0) * 1000 >= bekle_ms:
                return -2
            time.sleep(aralik_sn)
        _kuyruk_yaz([k for k in kuyruk_oku() if k.get("ad") != ad])
        durum(f"{ad}: oyun kapandı, başlıyor.")
    return subprocess.run(komut).returncode


def _cikti(komut):
    try:
        return subprocess.run(komut, capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def donanim_ozet():
    """{'gpu_adi','vram_mb','ram_mb','nvenc'}. Ekran karti yoksa vram_mb 0, nvenc False; hata vermez."""
    ozet = {"gpu_adi": "", "vram_mb": 0, "ram_mb": 0, "nvenc": False}
    try:
        with open("/proc/meminfo") as f:
            ozet["ram_mb"] = int(re.search(r"MemTotal:\s+(\d+)", f.read()).group(1)) // 1024
    except (OSError, AttributeError, ValueError):
        pass
    if shutil.which("nvidia-smi"):
        ilk = _cikti(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"]).strip().splitlines()
        if ilk:
            ad, _, vram = ilk[0].rpartition(",")
            try:
                ozet["gpu_adi"], ozet["vram_mb"] = ad.strip(), int(vram.strip())
            except ValueError:
                pass
    if ozet["gpu_adi"] and shutil.which("ffmpeg"):
        ozet["nvenc"] = "h264_nvenc" in _cikti(["ffmpeg", "-hide_banner", "-encoders"])
    return ozet
