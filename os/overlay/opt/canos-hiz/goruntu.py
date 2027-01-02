"""Resim ve video güzelleştirme. goruntu.py video DOSYA... | resim DOSYA... | tv-arg
Video: mpv, oynatırken ArtCNN gölgelendiricisiyle büyütür; dosya değişmez. Resim: Real-ESRGAN (ilk kullanımda iner), özgün dosya kalır."""
import hashlib, os, re, shutil, subprocess, sys, tempfile, urllib.request, zipfile
sys.path.insert(0, "/opt/oyun-merkezi")
import donanim

PAY = os.environ.get("CANOS_GORUNTU", "/usr/share/canos/goruntu")
YER = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "can-os/realesrgan")
ADRES = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-ubuntu.zip"
OZET, BOY = "e5aa6eb131234b87c0c51f82b89390f5e3e642b7b70f2b9bbe95b6a285a40c96", 46931474
TV = os.path.expanduser("~/.config/can-os/tv-guzel")
PROG = os.path.join(YER, "realesrgan-ncnn-vulkan")


# ---- video ----
def kademeler(kartlar):
    """Kartın gücüne göre denenecek gölgelendiriciler; kart yoksa boş (yalnız mpv'nin kendi yumuşatması)"""
    f = [os.path.join(PAY, x) for x in ("ArtCNN_C4F32.glsl", "ArtCNN_C4F16.glsl")]
    if not kartlar or kartlar[0][2] in ("nouveau", "bochs-drm", "virtio-pci", "vmwgfx", "simple-framebuffer"): return []
    return f if kartlar[0][1] >= 3500 else f[1:]


def mpv_arg(kartlar):
    k = kademeler(kartlar)
    a = ["--vo=gpu-next,gpu", "--hwdec=auto-safe", "--script=" + PAY + "/guzel.lua", "--deband=yes"]
    if k:
        a += ["--scale=ewa_lanczossharp", "--cscale=spline36", "--dscale=mitchell", "--script-opts-append=guzel-orta=" + k[-1]]
        if len(k) > 1: a.append("--script-opts-append=guzel-ust=" + k[0])
    return a


def ortam(kartlar):
    """İki kartlı dizüstünde güçlü kart çizsin"""
    e = dict(os.environ)
    if len(kartlar) > 1 and not donanim.ekran_guclu_kartta(kartlar[0][2]):
        e.update({"__NV_PRIME_RENDER_OFFLOAD": "1", "__GLX_VENDOR_LIBRARY_NAME": "nvidia"} if kartlar[0][2] == "nvidia" else {"DRI_PRIME": "1"})
    return e


# ---- resim ----
def kurulu(): return os.access(PROG, os.X_OK)


def indir(ilerle=lambda y: None, adres=ADRES):
    """47 MB. Özeti tutmazsa hiçbir şey kurulmaz."""
    os.makedirs(os.path.dirname(YER), exist_ok=True); g = tempfile.mkdtemp(prefix=".iniyor-", dir=os.path.dirname(YER))
    try:
        z, h, n = os.path.join(g, "a.zip"), hashlib.sha256(), 0
        with urllib.request.urlopen(adres, timeout=30) as r, open(z, "wb") as f:
            while p := r.read(262144):
                f.write(p); h.update(p); n += len(p); ilerle(min(99, n * 100 // BOY))
        if h.hexdigest() != OZET: raise OSError("inen dosya eksik ya da değişmiş, silindi")
        with zipfile.ZipFile(z) as a:
            for ad in a.namelist():
                if re.fullmatch(r"models/realesrgan-x4plus(-anime)?\.(bin|param)|realesrgan-ncnn-vulkan|README_ubuntu\.md", ad): a.extract(ad, g)
        os.remove(z); os.chmod(os.path.join(g, "realesrgan-ncnn-vulkan"), 0o755)
        shutil.rmtree(YER, ignore_errors=True); os.rename(g, YER)
    finally: shutil.rmtree(g, ignore_errors=True)


def kart_var():
    """Vulkan veren gerçek bir ekran kartı var mı (işlemciyle büyütme dakikalar sürer)"""
    if os.environ.get("CANOS_HIZ_TEST"): return True
    try: m = subprocess.run(["vulkaninfo", "--summary"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired): return False
    return any("CPU" not in x for x in re.findall(r"deviceType\s*=\s*(\w+)", m))


def yeni_ad(yol):
    k, _ = os.path.splitext(yol); n = 1; y = k + "-guzel.png"
    while os.path.exists(y): n += 1; y = f"{k}-guzel-{n}.png"
    return y


def guzellestir(yol, kat=2, cizim=False, yapay=True, ilerle=lambda y: None):
    """(yeni dosya, "yapay" | "basit"). kat: 1 (aynı boy, temiz), 2 ya da 4"""
    from PIL import Image, ImageFilter, ImageOps, ImageStat
    Image.MAX_IMAGE_PIXELS = 120_000_000
    r = ImageOps.exif_transpose(Image.open(yol)); alfa = r.convert("RGBA").getchannel("A") if "A" in r.getbands() or "transparency" in r.info else None
    r = r.convert("RGB"); boy = (r.width * kat, r.height * kat)
    if boy[0] * boy[1] > 100_000_000: raise ValueError("Resim bu kadar büyütmek için fazla büyük. Daha küçük bir kat seç.")
    s = None
    if yapay and kurulu():
        with tempfile.TemporaryDirectory() as g:
            a, b = g + "/a.png", g + "/b.png"; r.save(a)
            p = subprocess.Popen([PROG, "-i", a, "-o", b, "-n", "realesrgan-x4plus-anime" if cizim else "realesrgan-x4plus", "-s", "4", "-m", YER + "/models"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            for x in p.stderr:
                m = re.match(r"(\d+)[.,]\d+%", x.strip()); m and ilerle(int(m[1]))
            if p.wait() == 0 and os.path.exists(b):
                s = Image.open(b).convert("RGB")
                f = [abs(x - y) for x, y in zip(ImageStat.Stat(r).mean, ImageStat.Stat(s.resize((64, 64))).mean)]
                s = s.resize(boy, Image.LANCZOS) if s.size != boy and max(f) < 25 else s if max(f) < 25 else None      # bazı kartlar siyah ya da bozuk resim verir
    tur = "yapay" if s else "basit"
    if not s: s = r.resize(boy, Image.LANCZOS).filter(ImageFilter.UnsharpMask(1.2 * kat, 60, 2))
    if alfa: s.putalpha(alfa.resize(boy, Image.LANCZOS))
    y = yeni_ad(yol); s.save(y); return y, tur


if __name__ == "__main__":
    k, d = (sys.argv + [""])[1], sys.argv[2:]
    if k == "video" and d:
        ka = donanim.ekran_kartlari(); os.execvpe("mpv", ["mpv", "--force-window=yes", *mpv_arg(ka), "--", *d], ortam(ka))
    elif k == "resim": os.execvp("canos-hiz", ["canos-hiz", "goruntu", *map(os.path.abspath, d)])
    elif k == "tv-arg" and os.path.exists(TV): print(*mpv_arg(donanim.ekran_kartlari()))
