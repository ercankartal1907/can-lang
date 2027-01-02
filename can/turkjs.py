"""Türkçe JavaScript ve Türkçe HTML/CSS (karar 0134). Python sürümüyle (turkpy.py) aynı yöntem: yalnızca adlar çevrilir,
metin/yorum/düzenli ifade değişmez, satır numaraları korunur; sonuç düz JavaScript/HTML'dir. Çalıştırmak için node (JS) ya da
tarayıcı (HTML) gerekir; ISO'ya eklenmez. Korumalı alan DEĞİLDİR."""
from __future__ import annotations

import re
import shutil
import subprocess
import sys

from .turkpy import sozluk_yukle

JS_ANAHTAR = {
    "eğer": "if", "değilse": "else", "iken": "while", "yap": "do", "her": "for", "içinde": "in", "içinden": "of",
    "kır": "break", "devam": "continue", "döndür": "return", "fonksiyon": "function",
    "değişken": "let", "sabit": "const", "eski_değişken": "var", "sınıf": "class", "yeni": "new", "bu": "this",
    "doğru": "true", "yanlış": "false", "boş": "null", "tanımsız": "undefined",
    "dene": "try", "yakala": "catch", "sonunda": "finally", "fırlat": "throw",
    "seç": "switch", "durum": "case", "varsayılan": "default", "bekle": "await", "eşzamansız": "async",
    "içe_aktar": "import", "dışa_aktar": "export", "şuradan": "from", "olarak": "as", "türü": "typeof",
    "genişlet": "extends", "üst": "super", "sil": "delete", "örneği": "instanceof", "ver": "yield",
    "ve": "&&", "veya": "||", "değil": "!",
}
JS_YERLESIK = {
    "yazdır": "console.log", "konsol": "console", "Matematik": "Math", "Metin": "String", "Sayı": "Number",
    "Dizi": "Array", "Nesne": "Object", "Tarih": "Date", "Söz": "Promise", "belge": "document", "pencere": "window",
    "beklet": "setTimeout", "tekrarla": "setInterval", "tam_sayı": "parseInt", "ondalık_sayı": "parseFloat",
    "Hata": "Error", "Harita": "Map", "Küme": "Set",
    "PerspektifKamera": "PerspectiveCamera", "Sahne": "Scene", "WebGLÇizici": "WebGLRenderer", "KutuGeometri": "BoxGeometry",
    "KüreGeometri": "SphereGeometry", "TemelMalzeme": "MeshBasicMaterial", "StandartMalzeme": "MeshStandardMaterial",
    "Ağ": "Mesh", "Renk": "Color", "NoktaIşık": "PointLight", "YönlüIşık": "DirectionalLight", "Saat": "Clock",
}
JS_YONTEM = {
    "ekle": "push", "çıkar": "pop", "uzunluk": "length", "harita": "map", "süz": "filter", "azalt": "reduce",
    "her_biri": "forEach", "birleştir": "join", "böl": "split", "içerir": "includes", "dilimle": "slice",
    "sırala": "sort", "ters_çevir": "reverse", "bul": "find", "büyük_harf": "toUpperCase", "küçük_harf": "toLowerCase",
    "kırp": "trim", "değiştir": "replace", "başlar": "startsWith", "biter": "endsWith", "anahtarlar": "keys",
    "değerler": "values", "günlük": "log", "hata": "error", "rastgele": "random", "taban": "floor", "tavan": "ceil",
    "yuvarla": "round", "kök": "sqrt", "üs": "pow", "mutlak": "abs", "en_büyük": "max", "en_küçük": "min",
    "sonra": "then", "yakala": "catch",
    # three.js
    "sahneye_ekle": "add", "konum": "position", "dönüş": "rotation", "ölçek": "scale", "ayarla": "set", "çiz": "render",
    "boyutu_ayarla": "setSize", "animasyon_döngüsü": "setAnimationLoop", "kimliğe_göre": "getElementById",
    "öğe_oluştur": "createElement", "olay_dinle": "addEventListener", "metin_içeriği": "textContent", "iç_html": "innerHTML",
    "gövde": "body", "kaynak_seç": "querySelector",
}
HTML_ETIKET = {
    "sayfa": "html", "baş": "head", "gövde": "body", "sayfa_başlığı": "title", "biçim": "style", "betik": "script",
    "başlık1": "h1", "başlık2": "h2", "başlık3": "h3", "başlık4": "h4", "başlık5": "h5", "başlık6": "h6",
    "paragraf": "p", "bağlantı": "a", "resim": "img", "düğme": "button", "girdi": "input", "liste": "ul",
    "sıralı_liste": "ol", "öğe": "li", "tablo": "table", "satır": "tr", "hücre": "td", "tablo_başlığı": "th",
    "kutu": "div", "aralık": "span", "kalın": "b", "italik": "i", "satır_sonu": "br", "çizgi": "hr", "form": "form",
    "etiket": "label", "tuval": "canvas", "üst_bölüm": "header", "alt_bölüm": "footer", "menü": "nav", "bölüm": "section",
    "makale": "article", "ana": "main", "metin_alanı": "textarea", "seçim": "select", "seçenek": "option", "ses": "audio", "video": "video",
}
HTML_OZNITELIK = {
    "sınıf": "class", "kimlik": "id", "kaynak": "src", "adres": "href", "tür": "type", "değer": "value", "ad": "name",
    "yer_tutucu": "placeholder", "stil": "style", "genişlik": "width", "yükseklik": "height", "açıklama": "alt",
    "tıklanınca": "onclick", "değişince": "onchange", "girilince": "oninput", "yüklenince": "onload", "dil": "lang",
    "gerekli": "required", "devre_dışı": "disabled", "işaretli": "checked", "hedef": "target",
}
CSS_OZELLIK = {
    "renk": "color", "arka_plan": "background", "arka_plan_rengi": "background-color", "yazı_boyutu": "font-size",
    "yazı_tipi": "font-family", "yazı_kalınlığı": "font-weight", "kenarlık": "border", "boşluk": "margin",
    "iç_boşluk": "padding", "genişlik": "width", "yükseklik": "height", "hizala": "text-align", "görünüm": "display",
    "konum": "position", "yuvarlak_köşe": "border-radius", "gölge": "box-shadow", "esnek_yön": "flex-direction",
    "en_küçük_genişlik": "min-width", "en_büyük_genişlik": "max-width", "saydamlık": "opacity", "kaydırma": "overflow",
}
CSS_DEGER = {
    "kırmızı": "red", "mavi": "blue", "yeşil": "green", "sarı": "yellow", "siyah": "black", "beyaz": "white",
    "gri": "gray", "turuncu": "orange", "mor": "purple", "pembe": "pink", "orta": "center", "sol": "left", "sağ": "right",
    "kalın": "bold", "esnek": "flex", "gizli": "hidden", "yok": "none", "blok": "block", "mutlak": "absolute", "göreli": "relative",
    "sabit": "fixed", "düz": "solid", "şeffaf": "transparent",
}

_ID = r"[^\W\d][\w$]*"
_JS_TOKEN = re.compile(
    r"(?P<SPACE>\s+)|(?P<COMMENT>//[^\n]*|/\*.*?\*/)|"
    r"(?P<STRING>\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*')|(?P<TEMPLATE>`)|"
    r"(?P<NUMBER>0[xX][0-9a-fA-F_]+|\d[\d_]*(?:\.\d+)?(?:[eE][+-]?\d+)?)|"
    r"(?P<ID>" + _ID + r")|(?P<PUNCT>=>|\.\.\.|[^\s])", re.S)
_REGEX_ONCESI = {"(", ",", "=", ":", "[", "!", "&", "|", "?", "{", "}", ";", "+", "-", "*", "%", "<", ">", "~", "^", "return", "&&", "||", "!", "tut"}


def _sablon_sonu(k: str, i: int) -> int:
    """Şablon dizesinin (`...`) bittiği yeri bulur (i: açılıştan sonraki konum); ${...} içini atlar."""
    n = len(k)
    while i < n:
        c = k[i]
        if c == "\\":
            i += 2
            continue
        if c == "`":
            return i + 1
        if c == "$" and k[i + 1:i + 2] == "{":
            derin, i = 1, i + 2
            while i < n and derin:
                if k[i] == "{":
                    derin += 1
                elif k[i] == "}":
                    derin -= 1
                elif k[i] in "\"'":
                    q = k[i]
                    i += 1
                    while i < n and k[i] != q:
                        i += 2 if k[i] == "\\" else 1
                elif k[i] == "`":
                    i = _sablon_sonu(k, i + 1) - 1
                i += 1
            continue
        i += 1
    return n


def _jetonla(k: str):
    """(tür, metin, başlangıç) üçlüleri; STRING/REGEX/COMMENT değişmez, TEMPLATE parçaları ayrı verilir."""
    i, n, onceki = 0, len(k), ""
    while i < n:
        m = _JS_TOKEN.match(k, i)
        if not m:
            yield ("PUNCT", k[i], i)
            i += 1
            continue
        tur, s = m.lastgroup, m.group()
        if tur == "TEMPLATE":
            son = _sablon_sonu(k, m.end())
            yield ("TEMPLATE", k[i:son], i)
            i, onceki = son, "`"
            continue
        if tur == "PUNCT" and s == "/" and onceki in _REGEX_ONCESI:
            j = i + 1
            sinif = False
            while j < n and k[j] != "\n":
                if k[j] == "\\":
                    j += 2
                    continue
                if k[j] == "[":
                    sinif = True
                elif k[j] == "]":
                    sinif = False
                elif k[j] == "/" and not sinif:
                    break
                j += 1
            else:
                j = i
            if j > i and j < n and k[j] == "/":
                j += 1
                while j < n and (k[j].isalpha()):
                    j += 1
                yield ("REGEX", k[i:j], i)
                i, onceki = j, ")"
                continue
        yield (tur, s, i)
        if tur not in ("SPACE", "COMMENT"):
            onceki = s
        i = m.end()


def _kullanici_adlari(jetonlar) -> set:
    kendi = set()
    kodlar = [(t, s) for t, s, _ in jetonlar if t in ("ID", "PUNCT")]
    onceki = ""
    for i, (t, s) in enumerate(kodlar):
        if t == "ID":
            if onceki in ("let", "const", "var", "function", "class", "değişken", "sabit", "eski_değişken", "fonksiyon", "sınıf", "as", "olarak"):
                kendi.add(s)
            sonraki = kodlar[i + 1][1] if i + 1 < len(kodlar) else ""
            if sonraki in ("=>", "=") and onceki != ".":
                kendi.add(s)
        if s == "(" and i >= 1:
            # function ad(a, b)  ya da  (a, b) =>  : parantez içindeki adlar
            j, derin, adlar = i + 1, 1, []
            while j < len(kodlar) and derin:
                if kodlar[j][1] == "(":
                    derin += 1
                elif kodlar[j][1] == ")":
                    derin -= 1
                elif kodlar[j][0] == "ID":
                    adlar.append(kodlar[j][1])
                j += 1
            geri = kodlar[i - 1][1]
            oncekinin_oncesi = kodlar[i - 2][1] if i >= 2 else ""
            ok = j < len(kodlar) and kodlar[j][1] == "=>"
            if ok or oncekinin_oncesi in ("function", "fonksiyon") or geri in ("function", "fonksiyon"):
                kendi.update(adlar)
        onceki = s
    return kendi


def js_cevir(kaynak: str) -> str:
    """Türkçe JavaScript kaynağını JavaScript'e çevirir (satır sayısı aynı)."""
    jetonlar = list(_jetonla(kaynak))
    kendi = _kullanici_adlari(jetonlar)
    sozluk = sozluk_yukle()
    cikti, nokta, onceki = [], False, ""
    for tur, s, _ in jetonlar:
        if tur == "ID":
            yeni = None
            if nokta:
                yeni = sozluk.get(s) or JS_YONTEM.get(s) or JS_YERLESIK.get(s)
            elif s not in kendi:
                yeni = JS_ANAHTAR.get(s) or JS_YERLESIK.get(s) or sozluk.get(s)
            if yeni and s in kendi and not nokta:
                yeni = None
            cikti.append(yeni or s)
        elif tur == "TEMPLATE":
            # ${ ... } içindeki kodu da çevir
            cikti.append(re.sub(r"\$\{(.*?)\}", lambda m: "${" + js_cevir(m.group(1)) + "}", s, flags=re.S))
        else:
            cikti.append(s)
        if tur not in ("SPACE", "COMMENT"):
            nokta = tur == "PUNCT" and s == "."
            onceki = s
    return "".join(cikti)


def _css_cevir(css: str) -> str:
    def ozellik(m):
        return CSS_OZELLIK.get(m.group(1), m.group(1)) + m.group(2)

    def deger(m):
        return ":" + re.sub(r"[^\W\d_]+(?:_[^\W\d_]+)*", lambda w: CSS_DEGER.get(w.group(), w.group()), m.group(1)) + m.group(2)

    def secici(m):
        return re.sub(r"(?<![\w.#-])([^\W\d][\w]*)", lambda w: HTML_ETIKET.get(w.group(1), w.group(1)), m.group(1)) + "{"

    css = re.sub(r"([^{};]+)\{", secici, css)
    css = re.sub(r"(?<![\w-])([^\W\d][\w]*)(\s*:)", ozellik, css)
    return re.sub(r":([^;{}]*)([;}]|$)", deger, css)


def html_cevir(kaynak: str) -> str:
    """Türkçe HTML'i (etiket, öznitelik, <biçim> CSS'i, <betik> JS'i) HTML'e çevirir."""
    def etiket(m):
        ad = m.group(2)
        yeni = HTML_ETIKET.get(ad, ad)
        govde = re.sub(r"([^\W\d][\w]*)(\s*=)", lambda a: HTML_OZNITELIK.get(a.group(1), a.group(1)) + a.group(2), m.group(3))
        # onclick="..." gibi olay değerlerindeki JS'i çevir
        govde = re.sub(r'(\bon\w+\s*=\s*")([^"]*)(")', lambda a: a.group(1) + js_cevir(a.group(2)) + a.group(3), govde)
        govde = re.sub(r'(\bstyle\s*=\s*")([^"]*)(")', lambda a: a.group(1) + _css_cevir(a.group(2)) + a.group(3), govde)
        return f"<{m.group(1)}{yeni}{govde}>"

    kaynak = re.sub(r"<(/?)([^\W\d][\w]*)((?:\"[^\"]*\"|'[^']*'|[^'\">])*)>", etiket, kaynak)
    kaynak = re.sub(r"(<style[^>]*>)(.*?)(</style>)", lambda m: m.group(1) + _css_cevir(m.group(2)) + m.group(3), kaynak, flags=re.S)
    return re.sub(r"(<script[^>]*>)(.*?)(</script>)", lambda m: m.group(1) + js_cevir(m.group(2)) + m.group(3), kaynak, flags=re.S)


def js_calistir(kaynak: str, argv=(), zaman_asimi=None, cikti=None):
    """Çevirip node ile çalıştırır. (çıktı, kod) döner; node yoksa açıklayıcı hata."""
    node = shutil.which("node")
    if not node:
        return "HATA: node bulunamadı. JavaScript çalıştırmak için Node.js kur (CAN OS'ta: sudo apt install nodejs).\n", 1
    try:
        js = js_cevir(kaynak)
    except Exception as exc:  # noqa: BLE001
        return f"HATA: çeviri başarısız: {exc}\n", 1
    try:
        r = subprocess.run([node, "--input-type=commonjs", "-e", js, *argv], capture_output=True, text=True, encoding="utf-8",
                           stdin=subprocess.DEVNULL, timeout=zaman_asimi)
    except subprocess.TimeoutExpired:
        return f"HATA: program {zaman_asimi} saniyede bitmedi, durduruldu.\n", 1
    hata = r.stderr
    if hata:
        # node hata mesajı İngilizce kalır; ilk anlamlı satırı Türkçe başlıkla ver
        satir = next((l for l in hata.splitlines() if re.search(r"\w+Error|Error:", l)), hata.strip().splitlines()[0] if hata.strip() else "")
        hata = f"HATA: {satir}\n"
    return (r.stdout or "") + hata, r.returncode


_LISTE_JS = r"""
const m = require(process.argv[1]);
const out = [];
const adlar = new Set(Object.keys(m));
if (typeof m === 'function') adlar.add('(modülün kendisi)');
let hepsi = [...adlar].sort();
for (const a of hepsi.slice(0, 400)) {
  let v = a === '(modülün kendisi)' ? m : m[a], t = typeof v, tur = 'değer', imza = '';
  if (t === 'function') { const src = Function.prototype.toString.call(v); tur = src.startsWith('class') ? 'sınıf' : 'işlev';
    const mm = src.match(/^[^(]*\(([^)]*)\)/); imza = mm ? '(' + mm[1].replace(/\s+/g, ' ').trim() + ')' : '(...)'; }
  else if (t === 'object' && v !== null) tur = 'nesne';
  out.push([a, tur, imza]);
}
console.log(JSON.stringify({ads: out, toplam: hepsi.length, surum: (m.version || m.VERSION || '')}));
"""


def js_kutuphane_listesi(paket: str, klasor=None) -> str:
    """Kurulu bir npm paketinin (ya da node çekirdek modülünün) dışa verdiği adları listeler: özgün ad, tür, imza, Türkçe karşılık.
    Liste paketin kendisinden çıkar; açıklama yoktur (JS'te çalışma zamanında belge metni bulunmaz). Not: paket `require` edilir, kodu çalışır."""
    import json
    node = shutil.which("node")
    if not node:
        return "HATA: node bulunamadı."
    ters = {v: k for k, v in {**JS_YONTEM, **JS_YERLESIK, **sozluk_yukle()}.items()}
    cwd = klasor or _js_klasor()
    r = subprocess.run([node, "-e", _LISTE_JS, paket], capture_output=True, text=True, encoding="utf-8", cwd=cwd,
                       stdin=subprocess.DEVNULL, timeout=60)
    if r.returncode != 0:
        return f"HATA: '{paket}' yüklenemedi: " + (r.stderr.strip().splitlines() or ["?"])[-1] + f"\nÖnce: can js kur {paket}"
    veri = json.loads(r.stdout.strip().splitlines()[-1])
    satir = [f"{paket}  ({veri['surum'] or 'sürüm yok'})  {veri['toplam']} ad"]
    for ad, tur, imza in veri["ads"]:
        satir.append(f"  {ad}{imza}  [{tur}]  Türkçe: {ters.get(ad, '—')}")
    if veri["toplam"] > len(veri["ads"]):
        satir.append(f"  … {veri['toplam'] - len(veri['ads'])} ad daha")
    satir.append("Özgün (İngilizce) adlar her zaman çalışır; 'Türkçe: —' = henüz karşılığı yok. Karşılık eklemek için ~/.can/turkpy/sozluk.json")
    return "\n".join(satir)


def _js_klasor() -> str:
    import os
    yol = os.path.join(os.path.expanduser("~"), ".can", "js")
    os.makedirs(yol, exist_ok=True)
    return yol


def main(argv, dil: str = "js") -> int:
    if dil == "js" and argv and argv[0] in ("kur", "kutuphane", "kütüphane"):
        if len(argv) < 2:
            print(f"kullanım: can js {argv[0]} <paket>", file=sys.stderr)
            return 1
        if argv[0] == "kur":
            npm = shutil.which("npm")
            if not npm:
                print("HATA: npm bulunamadı (Node.js ile gelir).", file=sys.stderr)
                return 1
            r = subprocess.run([npm, "install", "--no-audit", "--no-fund", argv[1]], cwd=_js_klasor())
            if r.returncode:
                return r.returncode
        print(js_kutuphane_listesi(argv[1].split("@")[0] if not argv[1].startswith("@") else argv[1]))
        return 0
    import argparse
    ap = argparse.ArgumentParser(prog=f"can {dil}", description="Türkçe JavaScript / HTML")
    ap.add_argument("dosya")
    ap.add_argument("--goster", action="store_true", help="çevrilmiş kodu yazdır")
    ap.add_argument("-o", "--cikti", help="(html) çevrilen sayfanın yazılacağı dosya; verilmezse yanına .html")
    ap.add_argument("--ac", action="store_true", help="(html) üretilen sayfayı tarayıcıda aç")
    ap.add_argument("args", nargs="*")
    a = ap.parse_args(argv)
    try:
        with open(a.dosya, encoding="utf-8") as f:
            kaynak = f.read()
    except OSError as exc:
        print(f"HATA: dosya açılamadı: {exc}", file=sys.stderr)
        return 1
    if dil == "html":
        h = html_cevir(kaynak)
        if a.goster:
            print(h)
            return 0
        hedef = a.cikti or re.sub(r"\.[^./\\]+$", "", a.dosya) + ".html"
        with open(hedef, "w", encoding="utf-8") as f:
            f.write(h)
        print(f"Yazıldı: {hedef}")
        if a.ac:
            import webbrowser
            import pathlib
            webbrowser.open(pathlib.Path(hedef).resolve().as_uri())
        return 0
    if a.goster:
        print(js_cevir(kaynak))
        return 0
    cikti, kod = js_calistir(kaynak, a.args)
    sys.stdout.write(cikti)
    return kod
