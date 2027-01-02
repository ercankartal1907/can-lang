#!/usr/bin/env python3
"""CAN OS marka dosyalari: logo, acilis ekrani, duvar kagidi, kartal sesi.
Hepsi kodla uretilir (telif sorunu yok). Kullanim: make_branding.py CIKIS_DIZINI"""
import math, os, random, struct, sys, wave
from PIL import Image, ImageDraw, ImageFont, ImageFilter

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def font(n):
    try: return ImageFont.truetype(FONT, n)
    except Exception: return ImageFont.load_default()

KAYNAK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png")
BAS = (690, 95, 370)          # kucuk simgeler: logo.png icinde kartal basinin yeri (x, y, kenar)
TURUNCU = (255, 140, 36, 255)

def amblem(gen=620, kontur=True):
    """Butun marka gorsellerinin tek kaynagi: tools/logo.png (saydam zeminli PNG).
    Koyu zeminde lacivert kisimlar kaybolmasin diye ince acik mavi kontur eklenir."""
    im = Image.open(KAYNAK).convert("RGBA")
    im = im.crop(im.getchannel("A").getbbox())
    if kontur:
        r = max(3, round(2 * im.width / gen)); p = r + 4
        t = Image.new("RGBA", (im.width + 2 * p, im.height + 2 * p), (0, 0, 0, 0)); t.alpha_composite(im, (p, p))
        m = t.getchannel("A")
        for _ in range(r): m = m.filter(ImageFilter.MaxFilter(3))
        o = Image.new("RGBA", t.size, (150, 210, 238, 0)); o.putalpha(m.filter(ImageFilter.GaussianBlur(1)))
        o.alpha_composite(t); im = o
    return im.resize((gen, round(gen * im.height / im.width)), Image.LANCZOS)

def simge(n=256):
    """Uygulama ve menu simgesi: turuncu zeminde yalniz kartal basi (16 pikselde bile secilir)."""
    S = 1024; x, y, k = BAS
    z = Image.new("RGB", (1, S))
    for i in range(S):
        z.putpixel((0, i), tuple(int(a + (b - a) * i / S) for a, b in zip((255, 176, 64), (240, 104, 20))))
    z = z.resize((S, S)).convert("RGBA")
    z.alpha_composite(Image.open(KAYNAK).convert("RGBA").crop((x, y, x + k, y + k)).resize((S, S), Image.LANCZOS))
    m = Image.new("L", (S, S), 0); ImageDraw.Draw(m).rounded_rectangle([24, 24, S - 25, S - 25], 220, fill=255)
    z.putalpha(m)
    return z.resize((n, n), Image.LANCZOS)

def logo(width=720, height=500, yazi=(245, 247, 255, 255)):
    im = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    e = amblem(690)
    im.alpha_composite(e, ((width - e.width) // 2, 6))
    d = ImageDraw.Draw(im)
    f = font(100)
    t = "CAN OS"
    tw = d.textlength(t, font=f)
    d.text(((width - tw) / 2, 362), t, font=f, fill=yazi)
    return im

def bars():
    bar = Image.new("RGBA", (420, 10), (0, 0, 0, 0))
    ImageDraw.Draw(bar).rounded_rectangle([0, 0, 419, 9], 5, fill=(255, 255, 255, 40))
    fill = Image.new("RGBA", (420, 10), (0, 0, 0, 0))
    ImageDraw.Draw(fill).rounded_rectangle([0, 0, 419, 9], 5, fill=TURUNCU)
    return bar, fill

def eagle_cry(path, sr=44100):
    """Kartal cigligi sentezi: yukselip alcalan keskin cagri, titresim + nefes gurultusu."""
    random.seed(7)
    def call(dur, f0, f1, peak=0.35):
        n = int(sr * dur); out = []; ph = 0.0
        for i in range(n):
            t = i / n
            # once hizli yukselis sonra yavas dusus
            f = f0 + (f1 - f0) * (t ** 0.7) + (1 - abs(2 * t - 1)) * 700 * (1 if t < peak else 0.6)
            f += 90 * math.sin(2 * math.pi * 38 * i / sr)  # titresim
            ph += 2 * math.pi * f / sr
            s = math.sin(ph) + 0.5 * math.sin(2 * ph) + 0.3 * math.sin(3 * ph)
            s += (random.random() - 0.5) * 0.6          # nefesli, keskin doku
            env = min(1, t / 0.05) * (1 - t) ** 1.4
            out.append(s * env)
        return out
    sig = []
    for dur, a, b in [(0.55, 2300, 3300), (0.5, 2500, 3000), (0.35, 2400, 2700), (0.4, 2200, 2500)]:
        sig += call(dur, a, b)
        sig += [0.0] * int(sr * 0.16)
    # basit yanki
    dl = int(sr * 0.23)
    res = sig + [0.0] * dl * 2
    for i, s in enumerate(sig):
        res[i + dl] += 0.28 * s
        res[i + dl * 2] += 0.12 * s
    m = max(abs(x) for x in res) or 1
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x / m)) * 30000 * 0.9)) for x in res))

if __name__ == "__main__":
    logo().save(os.path.join(out, "logo.png"))
    logo(yazi=(16, 24, 48, 255)).save(os.path.join(out, "logo_acik.png"))   # acik zeminli kurulum sayfasi
    b, f = bars(); b.save(os.path.join(out, "bar.png")); f.save(os.path.join(out, "fill.png"))
    simge(256).save(os.path.join(out, "icon256.png"))
    eagle_cry(os.path.join(out, "kartal.wav"))
    print("marka dosyalari hazir:", out)

# Kapanista casper'in "diski cikar, Enter'a bas" istemi (kapanis ekraninda gorunsun)
_m = Image.new("RGBA", (760, 90), (0, 0, 0, 0))
_d = ImageDraw.Draw(_m)
for _i, (_t, _n) in enumerate([("Kurulum USB'sini veya diskini çıkar,", 30), ("sonra ENTER tuşuna bas.", 30)]):
    _f = font(_n); _w = _d.textlength(_t, font=_f)
    _d.text(((760 - _w) / 2, 4 + _i * 42), _t, font=_f, fill=(255, 214, 90, 255))
_m.save(os.path.join(out, "cikar.png"))
