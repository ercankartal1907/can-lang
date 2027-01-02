#!/usr/bin/env python3
"""CAN-Dark GTK 3 temasi: Arc-Dark'tan turetilir (gri-mavi -> gece laciverdi, mavi vurgu -> turuncu),
uzerine CAN OS'a ozgu yuvarlak koseler, gecis animasyonlari, panel ve menu stili eklenir.
Kullanim: make_theme.py <Arc-Dark gtk.gresource> <cikis: .../usr/share/themes/CAN-Dark/gtk-3.0> <ek.css>
Cikti dosyalari depoya konur; ISO derlerken Arc'a gerek kalmaz."""
import colorsys, os, re, subprocess, sys
from PIL import Image

KOYU = (11, 15, 29)            # turuncu uzerindeki yazi
GRESOURCE, CIKIS, EK = sys.argv[1:4]


def donustur(r, g, b):
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if s > 0.45 and 0.52 < h < 0.70 and l > 0.3:           # mavi vurgu -> turuncu (aydinlik korunur)
        r2, g2, b2 = colorsys.hls_to_rgb(0.075, 0.57 if l > .45 else 0.45, 1.0)
    elif s < 0.40 and 0.52 < h < 0.72 or s < 0.08:         # gri-mavi yuzeyler -> laci
        if l < 0.62:
            l = l * 0.55
        r2, g2, b2 = colorsys.hls_to_rgb(0.635, l, max(s, 0.30) if l < 0.5 else s)
    else:
        return r, g, b
    return round(r2 * 255), round(g2 * 255), round(b2 * 255)


def hexle(m):
    v = m.group(1)
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    r, g, b = donustur(*[int(v[i:i + 2], 16) for i in (0, 2, 4)])
    return f"#{r:02x}{g:02x}{b:02x}"


def rgbale(m):
    r, g, b = donustur(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return f"{m.group(0)[:m.group(0).index('(') + 1]}{r},{g},{b}"


def css_donustur(css):
    css = re.sub(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", hexle, css)
    css = re.sub(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", rgbale, css)

    # turuncu zemin uzerindeki beyaz yazi okunmaz: o bloklarda yazi koyu olsun
    def blok(m):
        govde = m.group(2)
        if re.search(r"background[^;]*#(?:ff|f[0-9a-f])[0-9a-f]{2}[0-9a-f]{2}", govde, re.I) and \
                re.search(r"background[^;]*#[ef][0-9a-f][5-9a-c][0-9a-f]{3}", govde, re.I):
            govde = re.sub(r"(?<![-\w])color\s*:\s*(#fff(?:fff)?|white)", f"color: #{KOYU[0]:02x}{KOYU[1]:02x}{KOYU[2]:02x}", govde, flags=re.I)
        return m.group(1) + "{" + govde + "}"
    return re.sub(r"([^{}]+)\{([^{}]*)\}", blok, css)


def png_donustur(yol):
    im = Image.open(yol).convert("RGBA")
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a:
                px[x, y] = (*donustur(r, g, b), a)
    im.save(yol)


def main():
    gecici = CIKIS + ".tmp"
    os.makedirs(gecici + "/assets", exist_ok=True)
    for rr in subprocess.check_output(["gresource", "list", GRESOURCE], text=True).split():
        veri = subprocess.check_output(["gresource", "extract", GRESOURCE, rr])
        ad = os.path.basename(rr)
        yol = os.path.join(gecici, "assets" if rr.endswith(".png") else "", ad)
        open(yol, "wb").write(veri)
        if rr.endswith(".png"):
            png_donustur(yol)
    ana = css_donustur(open(os.path.join(gecici, "gtk-main-dark.css")).read())
    os.remove(os.path.join(gecici, "gtk-main-dark.css"))
    ek = open(EK, encoding="utf-8").read()
    os.makedirs(CIKIS, exist_ok=True)
    open(os.path.join(CIKIS, "gtk.css"), "w", encoding="utf-8").write(ana + "\n/* ---- CAN OS ---- */\n" + ek)
    subprocess.check_call(["rm", "-rf", CIKIS + "/assets"])
    os.rename(gecici + "/assets", CIKIS + "/assets")
    os.rmdir(gecici)


main()
