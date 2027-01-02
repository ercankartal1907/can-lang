"""AI kullanici dosyasina dokunmadan once yedek alir. Yedek: ~/.local/state/canos-yapim/yedek/<kimlik>/ (atomik: once gecici dizin, sonra yeniden adlandirma)."""
import json, os, shutil, time, uuid


class YedekHatasi(Exception):
    pass


def durum_dizini():
    kok = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(kok, "canos-yapim")


def _yedek_kok():
    return os.path.join(durum_dizini(), "yedek")


def _kopyala(kaynak, hedef):
    if os.path.isdir(kaynak):
        shutil.copytree(kaynak, hedef, symlinks=True)
    else:
        shutil.copy2(kaynak, hedef)


def yedekle(yollar):
    """Yollari (dosya ya da klasor) yedekler, kimligi doner. Basarisizsa YedekHatasi; hicbir kaynak degismez, yarim yedek kalmaz."""
    kok = _yedek_kok()
    kimlik = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    gecici = os.path.join(kok, ".gecici-" + kimlik)
    try:
        os.makedirs(gecici)
        kayit = []
        for i, yol in enumerate(yollar):
            yol = os.path.abspath(yol)
            if not os.path.lexists(yol):
                raise YedekHatasi(f"Yedeklenecek yol yok: {yol}")
            _kopyala(yol, os.path.join(gecici, str(i)))
            kayit.append({"no": i, "yol": yol, "klasor": os.path.isdir(yol)})
        with open(os.path.join(gecici, "kayit.json"), "w", encoding="utf-8") as f:
            json.dump(kayit, f, ensure_ascii=False)
        os.rename(gecici, os.path.join(kok, kimlik))
    except YedekHatasi:
        shutil.rmtree(gecici, ignore_errors=True)
        raise
    except OSError as e:
        shutil.rmtree(gecici, ignore_errors=True)
        raise YedekHatasi(f"Yedek alınamadı ({e.strerror or e}). Dosyalarına dokunulmadı.") from e
    return kimlik


def _kayit(kimlik):
    if not kimlik or kimlik.startswith(".") or os.sep in kimlik:
        raise YedekHatasi("Geçersiz yedek kimliği.")
    klasor = os.path.join(_yedek_kok(), kimlik)
    try:
        with open(os.path.join(klasor, "kayit.json"), encoding="utf-8") as f:
            return klasor, json.load(f)
    except (OSError, ValueError) as e:
        raise YedekHatasi("Yedek bulunamadı ya da eksik.") from e


def geri_al(kimlik):
    """Yedekteki dosyalari yerine koyar. Her dosya once yanina yazilir, sonra tek adimda degisir (yarida kalirsa eski dosya saglam)."""
    klasor, kayit = _kayit(kimlik)
    for k in kayit:
        kaynak, hedef = os.path.join(klasor, str(k["no"])), k["yol"]
        gecici = hedef + ".geri-" + uuid.uuid4().hex[:6]
        try:
            _kopyala(kaynak, gecici)
            if k["klasor"] and os.path.isdir(hedef):
                eski = hedef + ".eski-" + uuid.uuid4().hex[:6]
                os.rename(hedef, eski); os.rename(gecici, hedef); shutil.rmtree(eski, ignore_errors=True)
            else:
                os.replace(gecici, hedef)
        except OSError as e:
            if os.path.lexists(gecici):
                shutil.rmtree(gecici, ignore_errors=True) if os.path.isdir(gecici) else os.remove(gecici)
            raise YedekHatasi(f"Geri alınamadı: {hedef} ({e.strerror or e})") from e


def yedekler():
    """Gecerli yedek kimlikleri, eskiden yeniye."""
    try:
        return sorted(a for a in os.listdir(_yedek_kok()) if not a.startswith(".") and os.path.exists(os.path.join(_yedek_kok(), a, "kayit.json")))
    except OSError:
        return []
