"""Büyük yapay zekâ parçaları (onnxruntime, Piper) sistemle gelmez: ilk gerektiğinde, kullanıcı onayladıysa indirilir.
Sürüm ve SHA-256 sabittir; tutmazsa hiçbir şey kurulmaz. Kullanıcının klasörüne açılır, parola istemez, silmek için klasörü silmek yeter."""
import hashlib, importlib.util, os, shutil, sys, urllib.request, zipfile

_T = "https://files.pythonhosted.org/packages/"
PARCALAR = {   # ad: (adres, sha256, indirme MB)
    "onnxruntime": (_T + "a3/81/55845186c20cba59f614991f4065dea148e48eeb9749893768c85ce64327/onnxruntime-1.32.0-cp312-cp312-manylinux_2_28_x86_64.whl",
                    "99e1074c4b2197accd5073052a465361be17b89c093b8ffb6e6bd8f986c52df8", 28),
    "piper": (_T + "52/a0/4c6cbb48f649325f6085671316030e9cf359f21a8d57956735169aa00bc8/piper_tts-1.9.3-cp39-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.manylinux_2_28_x86_64.whl",
              "f84d62c0135feead44764c4c01c4c16c6808dff6494318f77002213ed72d6002", 35),
}


def dizin(ad):
    kok = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(kok, "canos-yapim", "motorlar", f"{ad}-{PARCALAR[ad][1][:8]}")


def eksikler(*adlar):
    """Henüz indirilmemiş parçalar. Var olanlar içe aktarma yoluna eklenir (sistemde kurulu olan önce gelir)."""
    yok = []
    for ad in adlar:
        d = dizin(ad)
        if importlib.util.find_spec(ad):
            continue
        if not os.path.isdir(d):
            yok.append(ad)
        else:
            sys.path.append(d); importlib.invalidate_caches()
    return yok


def boyut_mb(adlar):
    return sum(PARCALAR[a][2] for a in adlar)


def indir(*adlar, getir=None):
    """Eksik parçaları indirir. ONAYI ÇAĞIRAN ALIR."""
    getir = getir or urllib.request.urlopen
    for ad in eksikler(*adlar):
        adres, beklenen, _ = PARCALAR[ad]
        d = dizin(ad); ara = d + ".yeni"; dosya = d + ".whl"
        os.makedirs(os.path.dirname(d), exist_ok=True)
        try:
            ozet = hashlib.sha256()
            with getir(adres, timeout=60) as r, open(dosya, "wb") as f:
                while parca := r.read(1 << 20):
                    ozet.update(parca); f.write(parca)
            if ozet.hexdigest() != beklenen:
                raise ValueError("İndirilen parça beklenenle uyuşmuyor, silindi.")
            shutil.rmtree(ara, ignore_errors=True)
            with zipfile.ZipFile(dosya) as z:
                z.extractall(ara)
            os.replace(ara, d)
        finally:
            shutil.rmtree(ara, ignore_errors=True)
            if os.path.exists(dosya):
                os.remove(dosya)
    eksikler(*adlar)
