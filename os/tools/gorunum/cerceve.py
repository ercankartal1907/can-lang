#!/usr/bin/env python3
"""CAN-11 pencere çerçevesi (xfwm4): kendi çizimimiz, üç boy. Kullanım: cerceve.py .../usr/share/themes"""
import os, sys
from PIL import Image, ImageDraw
ZEMIN, KENAR, KENAR2 = (21, 25, 39), (62, 70, 108), (42, 48, 76)      # zemin = menü çubuğunun rengi, başlık pencereyle bütün durur
YAZI, SONUK = (232, 234, 242), (122, 130, 158)
S = 4                                                                  # kenar yumuşatma
for ek, k in (("", 1), ("-hdpi", 1.5), ("-xhdpi", 2)):
    D = f"{sys.argv[1]}/CAN-11{ek}/xfwm4"; os.makedirs(D, exist_ok=True)
    n = lambda v: round(v * k)
    B, EN, KEN, KOSE = n(32), n(46), n(3), n(8)
    yaz = lambda im, ad: im.save(f"{D}/{ad}.png", optimize=True)
    def kose(w, h, r, durum, ust, sag):
        """Yuvarlak köşe: dışı saydam, çevresinde 1 px çizgi."""
        im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        kutu = lambda i: (i * S, i * S if ust else -4 * r * S, (w + 4 * r) * S, (h + 4 * r) * S if ust else (h - i) * S - 1)
        d.rounded_rectangle(kutu(0), r * S, fill=(KENAR if durum == "active" else KENAR2) + (255,))
        d.rounded_rectangle(kutu(1), (r - 1) * S, fill=ZEMIN + (255,))
        im = im.resize((w, h), Image.LANCZOS)
        im.putalpha(im.getchannel("A").point(lambda a: 255 if a > 127 else 0))
        im = im.transpose(Image.FLIP_LEFT_RIGHT) if sag else im
        return im
    for durum in ("active", "inactive"):
        kn = KENAR if durum == "active" else KENAR2
        t = Image.new("RGBA", (8, B), ZEMIN + (255,)); ImageDraw.Draw(t).line((0, 0, 8, 0), fill=kn + (255,))
        for i in range(1, 6): yaz(t, f"title-{i}-{durum}")
        yaz(kose(KOSE, B, KOSE, durum, True, False), f"top-left-{durum}"); yaz(kose(KOSE, B, KOSE, durum, True, True), f"top-right-{durum}")
        for ad, x in (("left", 0), ("right", KEN - 1)):
            t = Image.new("RGBA", (KEN, 16), ZEMIN + (255,)); ImageDraw.Draw(t).line((x, 0, x, 16), fill=kn + (255,)); yaz(t, f"{ad}-{durum}")
        t = Image.new("RGBA", (16, KEN), ZEMIN + (255,)); ImageDraw.Draw(t).line((0, KEN - 1, 16, KEN - 1), fill=kn + (255,)); yaz(t, f"bottom-{durum}")
        KA = n(16)                                                     # geniş köşe: pencereyi köşesinden yakalamak kolay olsun
        for ad, sag in (("bottom-left", False), ("bottom-right", True)): yaz(kose(KA, KEN, n(6), durum, False, sag), f"{ad}-{durum}")      # yay 3 px kenarın içinde kalır, pencerenin içinden bir şey kesilmez
    def yuvarla(im, sag):
        """Simge ve kapat düğmesi köşe resminin üstüne biner: yayın geçtiği yerler düğmede de açılır"""
        c = kose(KOSE, KOSE, KOSE, "active", True, sag)
        for y in range(KOSE):
            for x in range(KOSE - KEN):
                r = c.getpixel((x, y) if sag else (x + KEN, y))
                if r[3] == 0 or r[:3] != ZEMIN: im.putpixel((im.width - (KOSE - KEN) + x if sag else x, y), r)
        return im
    def dugme(cizim, zemin, renk):
        im = Image.new("RGBA", (EN * S, B * S), ZEMIN + (255,)); d = ImageDraw.Draw(im)      # saydam bırakılırsa xfwm4 düğmeyi yalnız çizgileri kadar tıklanır yapar
        d.rectangle((0, 0, EN * S, S - 1), fill=KENAR + (255,))
        if zemin: d.rectangle((0, S, EN * S, B * S), fill=zemin)
        c, o, q, w = EN * S / 2, B * S / 2 + S / 2, 5 * k * S, max(S, round(k * S))
        if cizim == "hide": d.rectangle((c - q, o - w / 2, c + q, o + w / 2), fill=renk)
        elif cizim == "maximize": d.rounded_rectangle((c - q, o - q, c + q, o + q), 1.5 * k * S, outline=renk, width=w)
        elif cizim == "maximize-toggled":
            u = 2.2 * k * S
            d.rounded_rectangle((c - q + u, o - q, c + q, o + q - u), 1.5 * k * S, outline=renk, width=w)
            d.rectangle((c - q, o - q + u, c + q - u, o + q), fill=zemin or ZEMIN + (255,))
            d.rounded_rectangle((c - q, o - q + u, c + q - u, o + q), 1.5 * k * S, outline=renk, width=w)
        elif cizim == "close":
            for a in (1, -1): d.line((c - q, o - q * a, c + q, o + q * a), fill=renk, width=round(w * 1.15))
        elif cizim == "shade": d.line([(c - q, o + q / 2), (c, o - q / 2), (c + q, o + q / 2)], fill=renk, width=w)
        elif cizim == "stick": d.ellipse((c - q / 2, o - q / 2, c + q / 2, o + q / 2), outline=renk, width=w)
        return im.resize((EN, B), Image.LANCZOS)
    for ad in ("hide", "maximize", "maximize-toggled", "close", "shade", "shade-toggled", "stick", "stick-toggled"):
        c = ad if ad.startswith("maximize") else ad.replace("-toggled", "")
        kapat = ad == "close"
        for durum, z, r in (("active", None, YAZI), ("inactive", None, SONUK), ("prelight", (196, 43, 43, 255) if kapat else (52, 58, 84, 255), (255, 255, 255)), ("pressed", (160, 40, 40, 255) if kapat else (42, 48, 70, 255), (220, 222, 232))):
            yaz(yuvarla(dugme(c, z, r + (255,)), True) if kapat else dugme(c, z, r + (255,)), f"{ad}-{durum}")
    for durum in ("active", "inactive", "prelight", "pressed"): t = Image.new("RGBA", (n(26), B), ZEMIN + (255,)); ImageDraw.Draw(t).line((0, 0, n(26), 0), fill=KENAR + (255,)); yaz(yuvarla(t, False), f"menu-{durum}")   # yerine uygulamanın simgesi gelir
    open(D + "/themerc", "w").write(f"""button_offset=0
button_spacing=0
show_app_icon=true
full_width_title=true
title_shadow_active=false
title_shadow_inactive=false
title_horizontal_offset={n(2)}
active_text_color=#e8eaf2
inactive_text_color=#7a829e
shadow_delta_height=4
shadow_delta_width=2
shadow_delta_x=-1
shadow_delta_y=-4
shadow_opacity=55
frame_border_top=4
""")
