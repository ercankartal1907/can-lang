#!/usr/bin/env python3
"""CAN OS duvar kagitlari: ayni manzara, gunun dort saati (sabah, gun, aksam, gece). Tamami kodla uretilir.
Kullanim: make_wallpaper.py CIKIS_DIZINI   ->  canos.png (aksam, varsayilan) + canos-sabah/gun/aksam/gece.jpg
Logo tek kaynaktan gelir: tools/logo.png (make_branding.amblem)."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 2560, 1440
KLASOR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KLASOR)
_cikis = sys.argv[1]
if _cikis.endswith(".png"):                           # build.sh eskiden dosya yolu veriyordu: yanina dort sure de yazilir
    _cikis = os.path.dirname(os.path.abspath(_cikis))
sys.argv[1] = "/tmp/_canos_marka"                     # make_branding import edilince kendi dosyalarini oraya yazar
from make_branding import amblem                      # noqa: E402

yy, xx = np.mgrid[0:H, 0:W]
y = np.linspace(0, 1, H)


def mix(a, b, t):
    return np.array(a, float) + (np.array(b, float) - np.array(a, float)) * t[..., None]


def ridge(rough, seed):
    r = np.random.default_rng(seed); x = np.arange(W) / W; v = np.zeros(W); a = 1.0; f = 2.0
    while f < 420:
        n = int(f) + 3; pts = r.uniform(-1, 1, n)
        v += a * np.interp(x * f, np.arange(n), pts); a *= rough; f *= 2
    return v / np.abs(v).max()


# her sahne: gokyuzu duraklari, isik kaynagi (x, y, renk, guc), dag renkleri (uzaktan yakina), sis rengi, yildiz
SAHNELER = {
    "sabah": dict(
        gok=[(0, (58, 74, 128)), (.35, (122, 124, 172)), (.55, (226, 150, 150)), (.72, (255, 190, 140)), (.85, (255, 222, 170)), (1, (255, 236, 196))],
        isik=(.30, .70, (255, 232, 180), .85), dag=[(142, 100, 128), (104, 82, 118), (66, 60, 96), (34, 36, 66), (14, 17, 36)], sis=(240, 176, 150), yildiz=0.0),
    "gun": dict(
        gok=[(0, (32, 84, 168)), (.4, (72, 142, 214)), (.62, (136, 190, 232)), (.78, (196, 226, 246)), (1, (226, 240, 250))],
        isik=(.70, .30, (255, 250, 225), .55), dag=[(120, 150, 186), (82, 112, 158), (50, 78, 128), (28, 48, 90), (12, 22, 46)], sis=(196, 220, 240), yildiz=0.0),
    "aksam": dict(
        gok=[(0, (9, 13, 30)), (.38, (24, 32, 66)), (.58, (74, 58, 98)), (.70, (176, 98, 88)), (.80, (240, 170, 96)), (1, (250, 200, 130))],
        isik=(.66, .70, (255, 222, 160), .90), dag=[(122, 82, 108), (76, 58, 96), (42, 39, 74), (21, 24, 50), (10, 13, 29)], sis=(214, 140, 110), yildiz=0.0),
    "gece": dict(
        gok=[(0, (3, 5, 16)), (.4, (8, 14, 40)), (.62, (14, 26, 62)), (.80, (22, 44, 92)), (1, (34, 66, 118))],
        isik=(.24, .26, (186, 214, 255), .55), dag=[(36, 56, 98), (26, 40, 76), (17, 27, 56), (10, 16, 36), (4, 7, 18)], sis=(48, 82, 140), yildiz=1.0),
}


def sahne(ad):
    s = SAHNELER[ad]; rng = np.random.default_rng(23)
    stops = s["gok"]
    sky = np.stack([np.interp(y, [d[0] for d in stops], [d[1][c] for d in stops]) for c in range(3)], -1)
    ix, iy, renk, guc = s["isik"]
    d = np.hypot((xx - W * ix) / 1.5, yy - H * iy)
    glow = np.exp(-(d / 340) ** 2) * .55 * guc + np.exp(-(d / 90) ** 2) * .35 * guc
    if ad == "gece":                                      # ay: sert disk + yumusak hale
        glow = np.exp(-(d / 300) ** 2) * .22 + np.exp(-(d / 60) ** 2) * .16
        disk = np.clip((46 - np.hypot(xx - W * ix, yy - H * iy)) / 2.0, 0, 1)
        glow = glow + disk * .95
    im = sky[:, None, :] * (1 - glow[..., None]) + np.array(renk) * glow[..., None]
    if s["yildiz"]:                                       # yildizlar: gokyuzunun ust kismi
        yildiz = np.zeros((H, W)); n = 1500
        sx = rng.integers(0, W, n); sy = (rng.random(n) ** 1.6 * H * .62).astype(int); sp = rng.random(n) ** 3
        yildiz[sy, sx] = .35 + sp * .65
        yildiz = np.maximum(yildiz, np.asarray(Image.fromarray((yildiz * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(1.3))) / 255 * 3.2)
        im = im + np.clip(yildiz, 0, 1)[..., None] * np.array([200, 215, 255]) * np.clip(1 - y[:, None, None] * 1.5, 0, 1)
    im = im + rng.normal(0, 1.1, (H, W, 1))              # bantlanmayi onler
    katmanlar = [(.72, .055, .50, 3, .30), (.785, .075, .52, 8, .22), (.85, .085, .53, 15, .12), (.925, .09, .54, 21, .05), (.915, .006, .55, 30, 0)]
    for (taban, genlik, puruz, tohum, sis), renk_d in zip(katmanlar, s["dag"]):
        ust = (taban - .03 + ridge(puruz, tohum) * genlik) * H
        cov = np.clip(yy - ust[None, :], 0, 1)
        haze = np.clip(1 - (yy - ust[None, :]) / (H * .16), 0, 1) * sis
        c = mix(renk_d, s["sis"], haze)
        if ad in ("gece", "aksam") and sis:               # dag sirtlarinda ince isik kenari
            kenar = np.clip(1 - (yy - ust[None, :]) / 3.0, 0, 1) * cov
            c = c + kenar[..., None] * np.array(renk) * (.10 if ad == "gece" else .16)
        im = im * (1 - cov[..., None]) + c * cov[..., None]
    img = Image.fromarray(np.clip(im, 0, 255).astype('uint8'))
    # logo: yolun uzerinde, altinda yumusak golge; gece ve aksam turuncu alt isik
    e = amblem(1000); x = int(W * .66 - e.width / 2); yb = int(H * .905)
    g = Image.new("L", (W // 4, H // 4), 0)
    ImageDraw.Draw(g).ellipse([(x + 60) // 4, (yb - 22) // 4, (x + e.width - 30) // 4, (yb + 34) // 4], fill=190)
    g = g.filter(ImageFilter.GaussianBlur(5)).resize((W, H))
    img.paste(Image.new('RGB', (W, H), (4, 6, 16)), (0, 0), g)
    if ad in ("gece", "aksam"):
        a = Image.new("L", (W // 4, H // 4), 0)
        ImageDraw.Draw(a).ellipse([(x + 120) // 4, (yb - 10) // 4, (x + e.width - 80) // 4, (yb + 44) // 4], fill=120 if ad == "gece" else 70)
        a = a.filter(ImageFilter.GaussianBlur(9)).resize((W, H))
        img.paste(Image.new('RGB', (W, H), (255, 140, 36)), (0, 0), a)
    img.paste(e, (x, yb - e.height + 8), e)
    return img


if __name__ == "__main__":
    os.makedirs(_cikis, exist_ok=True)
    for ad in SAHNELER:
        im = sahne(ad)
        im.save(os.path.join(_cikis, f"canos-{ad}.jpg"), quality=90, subsampling=0)
        if ad == "aksam":
            im.save(os.path.join(_cikis, "canos.png"))
    print("duvar kagitlari hazir:", _cikis)
