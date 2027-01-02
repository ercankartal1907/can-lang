#!/usr/bin/env python3
"""CAN OS arka plan galerisi: sekiz resim, tamami kodla uretilir (disaridan resim yok).
Kullanim: make_galeri.py CIKIS_DIZINI [ad ...]"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 2560, 1440
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
u, v = xx / W, yy / H
rng = np.random.default_rng(7)


def gecis(t, *durak):
    """t: 0-1 dizi, durak: (yer, renk)"""
    p = [d[0] for d in durak]
    return np.stack([np.interp(t, p, [d[1][c] for d in durak]) for c in range(3)], -1)


def kat(im, renk, a):
    return im * (1 - a[..., None]) + np.asarray(renk, np.float32) * a[..., None]


def gurultu(sx, sy, tohum, oktav=5):
    """yumusak bulut gurultusu, 0-1"""
    r = np.random.default_rng(tohum); s = np.zeros((H, W), np.float32); a = 1.0
    for _ in range(oktav):
        k = Image.fromarray(r.random((sy + 3, sx + 3)).astype(np.float32))
        s += a * np.asarray(k.resize((W, H), Image.BICUBIC)); a *= .5; sx *= 2; sy *= 2
    return (s - s.min()) / (s.max() - s.min())


def sirt(tohum, puruz=.5, f=2.0):
    r = np.random.default_rng(tohum); x = np.arange(W) / W; s = np.zeros(W); a = 1.0
    while f < 420:
        n = int(f) + 3; s += a * np.interp(x * f, np.arange(n), r.uniform(-1, 1, n)); a *= puruz; f *= 2
    return s / np.abs(s).max()


def yildizlar(n, tohum):
    r = np.random.default_rng(tohum); s = np.zeros((H, W), np.float32)
    s[r.integers(0, H, n), r.integers(0, W, n)] = .3 + r.random(n) ** 4 * .7
    b = np.asarray(Image.fromarray((s * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(1.2))) / 255
    return np.clip(np.maximum(s, b * 3.5), 0, 1)


def kuzey():
    im = gecis(v, (0, (4, 8, 26)), (.6, (9, 30, 54)), (1, (18, 62, 78)))
    im = kat(im, (215, 228, 255), yildizlar(1500, 3) * np.clip(1 - v * 1.3, 0, 1))
    for taban, renk, guc, t in ((.52, (52, 232, 158), .85, 1), (.42, (64, 190, 220), .55, 2), (.34, (150, 96, 230), .5, 3)):
        eg = taban + .09 * np.sin(u * 5.1 + t * 1.7) + .05 * np.sin(u * 11 + t)
        cizgi = np.interp(np.arange(W), np.linspace(0, W, 240), np.random.default_rng(t).random(240)) * .55 + .45
        d = eg - v
        a = np.where(d > 0, np.exp(-d / .17), np.exp(d / .018)) * cizgi * (.55 + .45 * np.sin(u * 3.3 + t * 2) ** 2)
        im = kat(im, renk, np.clip(a * guc, 0, 1))
    for taban, g, renk, t in ((.80, .07, (12, 40, 56), 5), (.87, .07, (7, 24, 38), 9), (.95, .05, (3, 11, 21), 14)):
        im = kat(im, renk, np.clip(yy - (taban + sirt(t) * g) * H, 0, 1))
    return im


def uzay():
    n1, n2 = gurultu(4, 3, 11), gurultu(5, 3, 12)
    im = gecis(v, (0, (5, 5, 18)), (1, (10, 8, 30)))
    bant = np.exp(-((v - .75 + u * .5) / .24) ** 2)
    im = kat(im, (112, 48, 156), np.clip((n1 - .35) * 1.6, 0, 1) * bant * .8)
    im = kat(im, (232, 104, 62), np.clip((n2 - .5) * 1.8, 0, 1) * bant * .65)
    im = kat(im, (225, 232, 255), yildizlar(3200, 13))
    cx, cy, R = W * .74, H * .40, 270
    dx, dy = (xx - cx) / R, (yy - cy) / R; r2 = dx * dx + dy * dy
    z = np.sqrt(np.clip(1 - r2, 0, 1)); isik = np.clip(-.62 * dx - .5 * dy + .6 * z, 0, 1)
    serit = gecis(np.clip(.5 + .5 * np.sin((dy + dx * .25) * 9 + n1 * 5), 0, 1), (0, (28, 96, 130)), (1, (92, 190, 205)))
    disk = np.clip((1 - np.sqrt(r2)) * R / 1.5, 0, 1)
    im = kat(im, (90, 190, 220), np.exp(-np.clip(np.sqrt(r2) - 1, 0, 9) / .10) * .35 * np.clip(.55 - .6 * dx - .5 * dy, 0, 1) * (1 - disk))
    im = im * (1 - disk[..., None]) + serit * (isik ** .8)[..., None] * disk[..., None]
    a, b = dx * .94 + dy * -.34, (dx * .34 + dy * .94) / .22                 # halka
    q = np.sqrt(a * a + b * b); h = np.clip((q - 1.35) * 40, 0, 1) * np.clip((2.05 - q) * 40, 0, 1) * (.55 + .3 * np.sin(q * 46))
    return kat(im, (240, 190, 140), h * .75 * np.where((b < 0) & (r2 < 1), 0, 1))


def sehir():
    im = gecis(v, (0, (9, 8, 30)), (.45, (44, 22, 78)), (.72, (170, 62, 110)), (.85, (250, 138, 84)), (1, (250, 160, 90)))
    d = np.hypot(xx - W * .62, yy - H * .60)
    im = kat(im, (255, 190, 120), np.clip((210 - d) / 2, 0, 1) * np.where(((yy // 1) % 46 < (yy - H * .52) / 9), 0, .95))
    im = np.clip(kat(im, (255, 150, 110), np.exp(-(d / 420) ** 2) * .35), 0, 255)
    img = Image.fromarray(im.astype('uint8')); c = ImageDraw.Draw(img)
    for kat_no, (renk, pen, alt, ust, g0, g1) in enumerate((((58, 28, 82), None, .62, .74, 60, 130), ((30, 17, 56), (232, 150, 96), .60, .82, 80, 170), ((11, 9, 27), (255, 196, 110), .72, .90, 110, 230))):
        r = np.random.default_rng(40 + kat_no); x = -20
        while x < W:
            g = int(r.integers(g0, g1)); t = int(H * r.uniform(alt, ust)); c.rectangle((x, t, x + g, H), fill=renk)
            if r.random() < .3: c.rectangle((x + g // 2 - 2, t - 60, x + g // 2 + 1, t), fill=renk)
            if pen:
                for py in range(t + 18, H, 26):
                    for px in range(x + 12, x + g - 16, 22):
                        if r.random() < .22: c.rectangle((px, py, px + 9, py + 13), fill=tuple(int(k * r.uniform(.55, 1)) for k in pen))
            x += g + int(r.integers(0, 14))
    return np.asarray(img, np.float32)


def deniz():
    ufuk = .58
    im = gecis(v / ufuk, (0, (24, 58, 104)), (.5, (96, 128, 164)), (.8, (244, 178, 130)), (1, (255, 214, 156)))
    d = np.hypot(xx - W * .36, yy - H * .50)
    im = kat(im, (255, 244, 214), np.clip(np.clip((74 - d) / 2, 0, 1) + np.exp(-(d / 260) ** 2) * .5, 0, 1))
    b = gurultu(5, 14, 21); im = kat(im, (255, 206, 176), np.clip((b - .56) * 2.4, 0, .55) * np.clip(1 - v / ufuk, 0, 1) ** .4)
    der = np.clip((v - ufuk) / (1 - ufuk), 1e-3, 1)
    su = gecis(der, (0, (214, 158, 130)), (.12, (92, 116, 142)), (.5, (24, 66, 100)), (1, (8, 28, 54)))
    pers = 1 / (der + .05); dalga = np.sin(pers * 34 + np.sin(u * 40 * (der + .2) * 2) * 1.6 + b * 7) * .5 + .5
    su = kat(su, (150, 184, 204), dalga ** 6 * .28)
    yol = np.exp(-((u - .36) / (.022 + der * .10)) ** 2)
    su = kat(su, (255, 224, 170), np.clip(yol * dalga ** 2 * 1.1, 0, .92))
    m = np.clip(yy - ufuk * H, 0, 1)
    im = im * (1 - m[..., None]) + su * m[..., None]
    return im


def orman():
    im = gecis(v, (0, (150, 178, 176)), (.5, (206, 216, 202)), (1, (170, 192, 184)))
    d = np.hypot(xx - W * .7, yy - H * .26); im = kat(im, (255, 248, 222), np.exp(-(d / 420) ** 2) * .7)
    renkler = ((142, 172, 168), (104, 142, 140), (66, 108, 108), (34, 70, 74), (12, 34, 40))
    for i, renk in enumerate(renkler):
        r = np.random.default_rng(60 + i); taban = (.50 + i * .105 + sirt(70 + i, .45) * .06) * H; ust = taban.copy()
        boy = 70 + i * 62
        for x in r.integers(0, W, 230 - i * 38):
            h = boy * r.uniform(.6, 1.25); g = h * .24; x0, x1 = int(max(0, x - g)), int(min(W, x + g))
            k = np.abs(np.arange(x0, x1) - x) / g; dis = (k * 9) % 1 * .055
            ust[x0:x1] = np.minimum(ust[x0:x1], taban[x] - h * (1 - k - dis) + 6)
        m = np.clip(yy - ust[None, :], 0, 1)
        sis = np.clip((yy - taban[None, :]) / (H * .17), 0, 1) * (.75 if i < 4 else 0)
        im = im * (1 - m[..., None]) + kat(np.broadcast_to(np.float32(renk), im.shape), (196, 212, 202), sis) * m[..., None]
    return im


def kumul():
    im = gecis(v, (0, (38, 92, 132)), (.4, (132, 172, 182)), (.62, (246, 214, 170)), (1, (250, 214, 160)))
    d = np.hypot(xx - W * .22, yy - H * .30); im = kat(im, (255, 250, 232), np.clip(np.clip((58 - d) / 2, 0, 1) + np.exp(-(d / 240) ** 2) * .4, 0, 1))
    ince = np.random.default_rng(5).normal(0, 1, (H, W))
    for i, (t, g, a, b, f, faz) in enumerate((((.56), .035, (222, 164, 122), (190, 124, 96), 5, .4), (.64, .06, (228, 150, 92), (162, 88, 66), 3.6, 2.2), (.76, .08, (232, 138, 66), (118, 56, 48), 2.7, 4.4), (.93, .09, (206, 104, 46), (62, 28, 36), 2.1, .7))):
        s = np.sin(u[0] * f * 2 + faz) + .35 * np.sin(u[0] * f * 4.7 + faz * 2)
        ust = (t + s * g) * H; der = np.clip((yy - ust[None, :]) / (H * .22), 0, 1)
        egim = np.gradient(ust); yan = np.clip(.5 + egim[None, :] * 1.6 - der * .25, 0, 1)
        renk = gecis(yan, (0, b), (1, a)) * (1 - .25 * der[..., None])
        renk += (np.sin((yy - ust[None, :]) / (5 + i * 3) + np.sin(u * 50) * 1.2) * 3 * np.exp(-der * 3) + ince * 1.6)[..., None]
        m = np.clip(yy - ust[None, :], 0, 1); im = im * (1 - m[..., None]) + renk * m[..., None]
    return im


def dalga():
    im = gecis(np.clip(v * .7 + u * .3, 0, 1), (0, (8, 12, 30)), (1, (14, 24, 52)))
    renk = ((16, 58, 92), (18, 96, 126), (30, 142, 160), (240, 142, 52), (222, 92, 36), (26, 38, 78), (11, 16, 38))
    for i, c in enumerate(renk):
        ust = .34 + i * .095 + .11 * np.sin(u * (3.1 + i * .22) + i * .55) + .04 * np.sin(u * 7 + i)
        d = (v - ust) * H; golge = np.exp(-np.clip(-d, 0, 999) / 46) * .5 * (d < 0)
        im = im * (1 - golge[..., None])
        ton = np.float32(c) * (1.14 - np.clip(d / 330, 0, 1) * .5)[..., None]
        m = np.clip(d, 0, 1); im = im * (1 - m[..., None]) + ton * m[..., None]
    return im


def sade():
    d = np.hypot((xx - W * .5) / 1.4, yy - H * .46)
    im = gecis(np.clip(d / 1000, 0, 1), (0, (30, 38, 68)), (.5, (17, 22, 44)), (1, (9, 12, 26)))
    img = Image.fromarray(np.clip(im + rng.normal(0, .8, (H, W, 1)), 0, 255).astype('uint8'))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); a = sys.argv; sys.argv = [a[0], "/tmp/_canos_marka"]
    from make_branding import amblem
    sys.argv = a; e = amblem(560); img.paste(e, ((W - e.width) // 2, int(H * .46) - e.height // 2), e)
    return np.asarray(img, np.float32)


RESIM = {"kuzey-isiklari": kuzey, "uzay": uzay, "sehir": sehir, "deniz": deniz, "orman": orman, "kumul": kumul, "dalga": dalga, "sade": sade}
if __name__ == "__main__":
    cikis = sys.argv[1]; os.makedirs(cikis, exist_ok=True)
    for ad in sys.argv[2:] or RESIM:
        im = RESIM[ad]()
        if ad != "sade": im = im + np.random.default_rng(1).normal(0, 1.0, (H, W, 1))      # bantlanmayi onler
        Image.fromarray(np.clip(im, 0, 255).astype('uint8')).save(os.path.join(cikis, ad + ".jpg"), quality=86, subsampling=0, optimize=True)
