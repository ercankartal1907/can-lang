"""Oyun klibi: oyun suresince EKRANI RAM'de (tmpfs) kisa parcalar halinde dongusel kaydeder; kullanici bir tusa basinca SON N saniyeyi
klip yapar. VARSAYILAN KAPALI. Yalniz ayar acikken ve (oyun modu isareti varsa ya da kullanici elle baslattiysa) calisir; oyun bitince durur,
parcalar silinir. Diske ancak "kaydet" denince yazilir. Ses kaydi YOK (ilk surum). Arka plan servisi yok: kaydi ffmpeg yapar, bu modul yalniz baslatir/durdurur.
Maliyet: NVIDIA'da NVENC (ekran karti kodlayicisi, oyunu az yorar), degilse islemcide libx264 ultrafast; ffmpeg dusuk oncelikle (nice 19) calisir."""
import json, os, shutil, signal, subprocess, sys, time

from . import _ortak, hakem

PARCA_SN = 4
VARSAYILAN = {"acik": False, "sure_sn": 30, "fps": 30, "kbps": 6000}


class KlipHatasi(Exception):
    pass


def _ayar_yolu():
    kok = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(kok, "canos-yapim", "oyunklip.json")


def ayar_oku():
    try:
        with open(_ayar_yolu(), encoding="utf-8") as f:
            v = json.load(f)
    except (FileNotFoundError, ValueError):
        v = {}
    a = dict(VARSAYILAN)
    if isinstance(v, dict):
        a["acik"] = v.get("acik") is True
        for k, alt, ust in (("sure_sn", 10, 120), ("fps", 15, 60), ("kbps", 1000, 20000)):
            if isinstance(v.get(k), int) and not isinstance(v.get(k), bool):
                a[k] = min(ust, max(alt, v[k]))
    return a


def ayar_yaz(**kw):
    a = ayar_oku(); a.update(kw)
    y = _ayar_yolu(); os.makedirs(os.path.dirname(y), exist_ok=True)
    gecici = _ortak.gecici_yol(y)
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(a, f)
    _ortak.yerine_koy(gecici, y)
    return ayar_oku()


def parca_dizini():
    kok = os.environ.get("XDG_RUNTIME_DIR") or os.path.join("/tmp", f"canos-{os.getuid()}")
    return os.path.join(kok, "canos-yapim", "oyun-klip")


def _pid_yolu():
    return os.path.join(parca_dizini(), "ffmpeg.pid")


def calisiyor():
    try:
        pid = int(open(_pid_yolu()).read().strip())
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return pid if parca_dizini().encode() in f.read() else None
    except (OSError, ValueError):
        return None


def oyun_modu_acik():
    return hakem.oyun_acik()


def _girdi_x11(fps):
    ekran = os.environ.get("DISPLAY")
    if not ekran:
        raise KlipHatasi("Ekran (DISPLAY) bulunamadı; oyun klibi yalnız masaüstü oturumunda çalışır.")
    boyut = "1920x1080"
    try:
        c = subprocess.run(["xdpyinfo"], capture_output=True, text=True, timeout=5)
        for satir in c.stdout.splitlines():
            if "dimensions:" in satir:
                boyut = satir.split()[1]
    except (OSError, subprocess.SubprocessError):
        pass
    return ["-f", "x11grab", "-framerate", str(fps), "-video_size", boyut, "-i", ekran]


def komut(ayar, girdi=None):
    """ffmpeg komutu (denemek icin girdi verilebilir)."""
    nvenc = hakem.donanim_ozet().get("nvenc")
    kod = ["-c:v", "h264_nvenc", "-preset", "p1", "-tune", "ll"] if nvenc else ["-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency", "-threads", "2"]
    parca = ayar["sure_sn"] // PARCA_SN + 3
    return ["nice", "-n", "19", "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *(girdi or _girdi_x11(ayar["fps"])), *kod, "-b:v", f"{ayar['kbps']}k",
            "-maxrate", f"{ayar['kbps']}k", "-bufsize", f"{ayar['kbps'] * 2}k", "-g", str(ayar["fps"] * PARCA_SN), "-pix_fmt", "yuv420p",
            "-f", "segment", "-segment_time", str(PARCA_SN), "-segment_wrap", str(parca), "-segment_format", "mpegts", "-reset_timestamps", "1",
            os.path.join(parca_dizini(), "p%02d.ts")]


def baslat(zorla=False, girdi=None):
    """Ayar kapaliysa hicbir sey yapmaz (None). Acik ve (oyun modu ya da zorla) ise kaydi baslatir; pid dondurur."""
    ayar = ayar_oku()
    if not ayar["acik"] or not (zorla or oyun_modu_acik()):
        return None
    if calisiyor():
        return calisiyor()
    shutil.rmtree(parca_dizini(), ignore_errors=True)
    os.makedirs(parca_dizini(), mode=0o700)
    p = subprocess.Popen(komut(ayar, girdi), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    with open(_pid_yolu(), "w") as f:
        f.write(str(p.pid))
    return p.pid


def durdur():
    """Yalniz kendi baslattigimiz ffmpeg'i durdurur ve parcalari siler."""
    pid = calisiyor()
    if pid:
        try:
            os.kill(pid, signal.SIGINT)
            for _ in range(50):
                try:
                    if os.waitpid(pid, os.WNOHANG)[0]:   # bizim cocugumuzsa topla (zombi birakma)
                        break
                except ChildProcessError:
                    if not os.path.exists(f"/proc/{pid}"):
                        break
                time.sleep(0.1)
            else:
                os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    shutil.rmtree(parca_dizini(), ignore_errors=True)
    return pid is not None


def klasor():
    return os.path.join(os.path.expanduser("~"), "Videolar", "Oyun klipleri")


def _parcalar():
    d = parca_dizini()
    try:
        liste = [os.path.join(d, a) for a in os.listdir(d) if a.endswith(".ts")]
    except FileNotFoundError:
        return []
    return sorted((p for p in liste if os.path.getsize(p) > 0), key=os.path.getmtime)


def son_kaydet(sn=None, cikti=None):
    """Son sn saniyeyi MP4 olarak diske yazar (yeniden kodlamadan, hizli). Kayit calismiyorsa KlipHatasi."""
    if not calisiyor():
        raise KlipHatasi("Şu an kayıt yapılmıyor (ayar kapalı ya da oyun açık değil).")
    sn = sn or ayar_oku()["sure_sn"]
    parcalar = _parcalar()
    if not parcalar:
        raise KlipHatasi("Henüz kaydedilmiş parça yok; birkaç saniye bekle.")
    secilen = parcalar[-max(1, -(-sn // PARCA_SN)):]
    cikti = cikti or os.path.join(klasor(), time.strftime("klip-%Y%m%d-%H%M%S.mp4"))
    os.makedirs(os.path.dirname(cikti), exist_ok=True)
    liste = os.path.join(parca_dizini(), "liste.txt")
    with open(liste, "w", encoding="utf-8") as f:
        for p in secilen:
            f.write("file '" + p.replace("'", "'\\''") + "'\n")
    gecici = _ortak.gecici_yol(cikti)
    c = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", liste, "-c", "copy", "-movflags", "+faststart", "-f", "mp4", gecici],
                       capture_output=True, text=True)
    if c.returncode != 0:
        _ortak.temizle(gecici)
        raise KlipHatasi("Klip yazılamadı: " + c.stderr.strip()[-200:])
    _ortak.yerine_koy(gecici, cikti)
    return cikti


def main(argv=None):
    a = (argv or sys.argv[1:] or [""])[0]
    try:
        if a in ("basla", "start"):
            print(baslat() or "kapalı")
        elif a in ("bitir", "stop"):
            durdur()
        elif a in ("kaydet", "save"):
            print(son_kaydet())
        else:
            print("kullanım: canos-klip basla|bitir|kaydet", file=sys.stderr); return 2
    except KlipHatasi as e:
        print(str(e), file=sys.stderr); return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
