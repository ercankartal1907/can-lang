"""Sunum Studyosu motoru: konu -> slayt taslagi (yerel model) -> .pptx (Marka Paketi renkleriyle). Canva baglantisi sonraki faz."""
import json, os, re

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu, Inches, Pt

from . import _ortak, guven, marka as marka_mod, tarif


def iskelet(konu, slayt):
    """Model yokken el ile doldurulacak bos taslak."""
    return [{"baslik": konu, "maddeler": []}] + [{"baslik": f"Slayt {i}", "maddeler": []} for i in range(2, slayt + 1)]


def taslak_metne(taslak):
    """Taslagi duzenlenebilir metne cevirir: '# Baslik' satiri yeni slayt, '- madde' satiri madde."""
    return "\n".join("# " + s.get("baslik", "") + "".join("\n- " + m for m in s.get("maddeler", [])) for s in taslak)


def metinden_taslak(metin):
    """taslak_metne'nin tersi. Ilk '#' satirindan onceki satirlar yok sayilir."""
    taslak = []
    for satir in metin.splitlines():
        satir = satir.strip()
        if satir.startswith("#"):
            taslak.append({"baslik": satir.lstrip("#").strip(), "maddeler": []})
        elif taslak and satir:
            taslak[-1]["maddeler"].append(satir.lstrip("-•* ").strip())
    return taslak


def _json_ayikla(metin):
    a, b = metin.find("["), metin.rfind("]")
    if a < 0 or b <= a:
        raise ValueError("Cevapta slayt listesi yok.")
    veri = json.loads(metin[a:b + 1])
    return [{"baslik": str(s.get("baslik", "")), "maddeler": [str(m) for m in s.get("maddeler", [])]} for s in veri]


def taslak_yaz(konu, slayt, sor=tarif.yerel_sor, deneme=2):
    """Tam `slayt` kadar {'baslik','maddeler'} doner. Model yoksa tarif.ModelYok (arayuz iskelet() ile devam eder)."""
    if not 1 <= slayt <= 30:
        raise ValueError("Slayt sayısı 1 ile 30 arasında olmalı.")
    mesajlar = [{"role": "system", "content": "Türkçe sunum hazırlarsın. Yalnızca JSON dizisi ver: "
                 '[{"baslik": "...", "maddeler": ["...", "..."]}]. Her slaytta en çok 4 kısa madde.'},
                {"role": "user", "content": f"Konu: {konu}\nTam {slayt} slayt."}]
    hata = ""
    for _ in range(deneme):
        cevap = sor(mesajlar)
        try:
            liste = _json_ayikla(cevap)
            if len(liste) >= slayt:
                return liste[:slayt]
            hata = f"{len(liste)} slayt geldi, {slayt} isteniyordu."
        except ValueError as e:
            hata = str(e)
        mesajlar += [{"role": "assistant", "content": cevap}, {"role": "user", "content": f"Olmadı: {hata} Yalnızca JSON dizisi ver."}]
    raise ValueError("Geçerli taslak alınamadı: " + hata)


def _renk(h):
    return RGBColor.from_string(h.lstrip("#").upper())


def _acik_mi(h):
    r, g, b = (int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    return 0.299 * r + 0.587 * g + 0.114 * b > 150


def pptx_yaz(taslak, cikti, marka=None):
    """16:9 .pptx yazar. Var olan dosyanin ustune yazmadan once yedek alinir; yazim gecici dosyaya yapilip yerine koyulur."""
    m = marka or marka_mod.yukle()
    vurgu, zemin = (m.renkler + ["#0b1f3a"])[0], (m.renkler + ["#ff7a00", "#0b1f3a"])[1]
    yazi = "#111111" if _acik_mi(zemin) else "#ffffff"
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    for i, s in enumerate(taslak):
        sl = prs.slides.add_slide(prs.slide_layouts[6])
        sl.background.fill.solid(); sl.background.fill.fore_color.rgb = _renk(zemin)
        kutu = sl.shapes.add_textbox(Inches(0.8), Inches(0.5), Inches(11.7), Inches(1.4)).text_frame
        kutu.word_wrap = True
        p = kutu.paragraphs[0]; r = p.add_run(); r.text = s.get("baslik", "")
        r.font.size, r.font.bold, r.font.name, r.font.color.rgb = Pt(40), True, m.yazi_tipi, _renk(vurgu)
        govde = sl.shapes.add_textbox(Inches(0.8), Inches(2.1), Inches(11.7), Inches(4.8)).text_frame
        govde.word_wrap = True
        for j, madde in enumerate(s.get("maddeler", [])):
            p = govde.paragraphs[0] if j == 0 else govde.add_paragraph()
            r = p.add_run(); r.text = "• " + madde
            r.font.size, r.font.name, r.font.color.rgb = Pt(26), m.yazi_tipi, _renk(yazi)
        if i == 0 and m.logo and os.path.isfile(m.logo):
            try:
                sl.shapes.add_picture(m.logo, Inches(11.3), Inches(0.3), height=Inches(1.0))
            except Exception:
                pass  # bozuk logo sunumu engellemez
    if os.path.exists(cikti):
        guven.yedekle([cikti])
    gecici = _ortak.gecici_yol(cikti)
    try:
        prs.save(gecici)
        _ortak.yerine_koy(gecici, cikti)
    except BaseException:
        _ortak.temizle(gecici)
        raise
    return cikti
