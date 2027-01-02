"""C++, Rust ve C# için kütüphane komut listeleri (karar 0137): kurulan kütüphanenin komutlarını kaynağından/belgesinden çıkarır.

- C++: başlık dosyasından (regex ile, YAKLAŞIK: şablon/makro ağırlıklı kodda eksik kalabilir) sınıf ve işlevler + önündeki yorum.
- Rust: crate kaynağından `pub` öğeler + `///` belge satırı (cargo kayıt klasöründen ya da verilen yoldan).
- C#: NuGet paketinin XML belge dosyasından (<member><summary>) genel üyeler.
Türkçe sütunu yalnızca bilinen karşılıklardan gelir; otomatik çeviri uydurulmaz. Açıklamalar kütüphanenin dilindedir."""
from __future__ import annotations

import glob
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

from .turkpy import sozluk_yukle


def _ters(dil: str) -> dict:
    from . import turkc
    t = turkc.DILLER[dil]
    d = {v: k for k, v in t["adlar"].items()}
    d.update({v: k for k, v in sozluk_yukle().items()})
    return d


_SON = ("Özgün (İngilizce) adlar her zaman çalışır; 'Türkçe: —' = henüz karşılığı yok. "
        "Karşılık eklemek için ~/.can/turkpy/sozluk.json")


def _satir(ad, imza, tur, tr, aciklama):
    return f"  {ad}{imza}  [{tur}]  Türkçe: {tr}  {aciklama}".rstrip()


# ---------------------------------------------------------------- C++
_C_ATLA = {"if", "while", "for", "switch", "return", "sizeof", "catch", "else", "do", "using", "typedef", "operator", "delete", "new", "defined"}


def cpp_baslik_bul(ad: str):
    if os.path.isfile(ad):
        return ad
    dizinler = ["/usr/include", "/usr/local/include"] + glob.glob("/usr/include/c++/*") + glob.glob("/usr/include/x86_64-linux-gnu")
    if shutil.which("g++"):
        try:
            r = subprocess.run(["g++", "-E", "-x", "c++", "-", "-Wp,-v"], input="", capture_output=True, text=True, timeout=20)
            dizinler += [l.strip() for l in r.stderr.splitlines() if l.startswith(" /")]
        except (OSError, subprocess.SubprocessError):
            pass
    for d in dizinler:
        yol = os.path.join(d, ad)
        if os.path.isfile(yol):
            return yol
    return None


_SCOPE_RE = re.compile(r'\b(?:namespace|class|struct|union|enum)\b|\bextern\s*"C(?:\+\+)?"')


def _cpp_dosya_tara(yol, ters, en_cok, sonuc, goruldu, derinlik=0):
    """Tek başlığı tarar; `#include <bits/...>` / "..." ile gelen başlıkları bir kat izler (libstdc++ gerçek içeriği orada)."""
    if yol in goruldu or len(sonuc) >= en_cok:
        return
    goruldu.add(yol)
    with open(yol, encoding="utf-8", errors="replace") as f:
        satirlar = f.read().splitlines()
    sinif_re = re.compile(r"^\s*(?:template\s*<.*>\s*)?(class|struct)\s+(\w+)\s*(?:final\s*)?(?::[^{;]*)?\{?\s*$")
    fn_re = re.compile(r"^\s*(?:template\s*<.*>\s*)?(?:(?:static|inline|virtual|constexpr|extern|explicit|friend|_GLIBCXX\w*|__\w+)\s+)*"
                       r"[\w:<>,\*&\s~]*?[\s\*&](\w+)\s*\(([^;{}]*)\)\s*(?:const|noexcept|override|=\s*0)?\s*(?:__\w+\s*)*[;{]")
    yigin, yorum, bekleyen, onceki_tip = [], "", False, False
    fn2_re = re.compile(r"^\s*(~?\w+)\s*\(([^;{}]*)\)\s*(?:const|noexcept|override|_GLIBCXX\w*|\s)*\s*(?:[;{]|$)")
    for s in satirlar:
        t = s.strip()
        if t.startswith("#"):
            m = re.match(r'#\s*include\s*[<"]([^>"]+)[>"]', t)
            if m and derinlik < 1:
                alt = os.path.join(os.path.dirname(yol), m.group(1))
                if not os.path.isfile(alt):
                    alt = cpp_baslik_bul(m.group(1)) or ""
                govde = os.path.basename(m.group(1)).split(".")[0].replace("stl_", "")
                ana = os.path.basename(yol).split(".")[0].replace("stl_", "")
                if alt and (govde.startswith(ana) or ana.startswith(govde) or '"' in t) and "alloc" not in govde:
                    _cpp_dosya_tara(alt, ters, en_cok, sonuc, goruldu, derinlik + 1)
            continue
        if t.startswith(("///", "//", "*", "/*")):
            temiz = t.lstrip("/*! ").rstrip("*/ ").strip()
            if temiz and not temiz.startswith(("@", "\\", "-*-")):
                yorum = temiz
            continue
        if not t:
            continue
        sadece_kapsam = all(k == "kapsam" for k in yigin)
        mu = re.match(r"^\s*using\s+(?:::|std::)(\w+)\s*;", s) if sadece_kapsam else None
        if mu and not mu.group(1).startswith("_") :
            sonuc.append((mu.group(1), "", "işlev", ters.get(mu.group(1), "—"), "(C kütüphanesinden gelen ad)"))
        elif sadece_kapsam:
            m = sinif_re.match(s)
            if m and not m.group(2).startswith("_"):
                ad = m.group(2)
                sonuc.append((ad, "", "sınıf", ters.get(ad, "—"), yorum[:90]))
            else:
                m = fn_re.match(s) or (fn2_re.match(s) if onceki_tip else None)
                if m and m.group(1) not in _C_ATLA and not m.group(1).lstrip("~").startswith("_") and not t.startswith(("return", "using", "typedef")):
                    ad = m.group(1)
                    imza = "(" + re.sub(r"\s+", " ", m.group(2)).strip() + ")"
                    sonuc.append((ad, imza[:80], "işlev", ters.get(ad, "—"), yorum[:90]))
        yorum = ""
        onceki_tip = bool(re.fullmatch(r"(?:(?:static|inline|virtual|constexpr|explicit|_GLIBCXX\w*)\s+)*[\w:<>,\*& ]+", t)) and t not in ("public:", "private:", "protected:") and not t.endswith(":")
        for ch in re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', "", t.split("//")[0]):
            if ch == "{":
                yigin.append("kapsam" if (_SCOPE_RE.search(t) or bekleyen) else "govde")
                bekleyen = False
            elif ch == "}" and yigin:
                yigin.pop()
        if _SCOPE_RE.search(t) and "{" not in t and ";" not in t:
            bekleyen = True      # `{` bir sonraki satırda açılıyor (libstdc++ biçimi)
        elif "{" not in t and not t.endswith((",", ":")) and not t.startswith(("template", "class", "struct")):
            bekleyen = False
        if len(sonuc) >= en_cok:
            return


def cpp_listesi(baslik: str, en_cok: int = 400) -> str:
    yol = cpp_baslik_bul(baslik)
    if not yol:
        return f"HATA: '{baslik}' başlığı bulunamadı. Kütüphaneyi kur (ör. sudo apt install lib<ad>-dev) ya da dosya yolunu ver."
    ters = _ters("cpp")
    sonuc = []
    _cpp_dosya_tara(yol, ters, en_cok * 3, sonuc, set())
    gruplar = {}
    for ad, imza, tur, tr, ac in sonuc:   # aynı ad (aşırı yükleme) tek satırda toplanır
        g = gruplar.setdefault((ad, tur), [imza, tr, ac, 0])
        g[3] += 1
        if not g[2] and ac:
            g[2] = ac
    satirlar = []
    for (ad, tur), (imza, tr, ac, n) in list(gruplar.items())[:en_cok]:
        satirlar.append(_satir(ad, imza, tur, tr, (ac + (f"  [{n} biçim]" if n > 1 else "")).strip()))
    return "\n".join([f"{baslik}  ({os.path.basename(yol)}, yaklaşık tarama)  {len(satirlar)} ad", *satirlar, _SON])


# ---------------------------------------------------------------- Rust
_RUST_PUB = re.compile(r"^\s*pub\s+(?:async\s+|const\s+|unsafe\s+)*(fn|struct|enum|trait|type|mod|const|static)\s+(\w+)([^{;=]*)")


def rust_kaynak_bul(ad: str):
    if os.path.isdir(ad):
        return ad
    kok = os.path.join(os.environ.get("CARGO_HOME", os.path.join(os.path.expanduser("~"), ".cargo")), "registry", "src")
    adaylar = sorted(glob.glob(os.path.join(kok, "*", ad.replace("-", "[-_]") + "-[0-9]*")))
    return adaylar[-1] if adaylar else None


def rust_listesi(crate: str, en_cok: int = 400) -> str:
    kok = rust_kaynak_bul(crate)
    if not kok:
        return f"HATA: '{crate}' crate kaynağı bulunamadı. Önce: can rust kur {crate}"
    ters = _ters("rust")
    sonuc = []
    dosyalar = sorted(glob.glob(os.path.join(kok, "src", "**", "*.rs"), recursive=True))
    for d in dosyalar:
        with open(d, encoding="utf-8", errors="replace") as f:
            yorum = ""
            for s in f:
                t = s.strip()
                if t.startswith("//!"):
                    continue
                if t.startswith("///"):
                    temiz = t[3:].strip()
                    if temiz and not yorum:
                        yorum = temiz
                    continue
                m = _RUST_PUB.match(s)
                if m:
                    tur = {"fn": "işlev", "struct": "yapı", "enum": "sıralama", "trait": "özellik", "type": "tür", "mod": "modül",
                           "const": "sabit", "static": "sabit"}[m.group(1)]
                    imza = re.sub(r"\s+", " ", m.group(3)).strip()[:80]
                    rel = os.path.relpath(d, os.path.join(kok, "src"))
                    sonuc.append(_satir(m.group(2), imza if imza.startswith("(") else (" " + imza if imza else ""), tur,
                                        ters.get(m.group(2), "—"), (yorum[:80] + f"  ({rel})") if yorum else f"({rel})"))
                    if len(sonuc) >= en_cok:
                        break
                if t and not t.startswith(("#[", "//")):
                    yorum = ""
        if len(sonuc) >= en_cok:
            break
    return "\n".join([f"{crate}  ({os.path.basename(kok)})  {len(sonuc)} genel öğe", *sonuc, _SON])


# ---------------------------------------------------------------- C#
def cs_xml_bul(ad: str):
    if os.path.isfile(ad):
        return ad
    kok = os.path.join(os.environ.get("NUGET_PACKAGES", os.path.join(os.path.expanduser("~"), ".nuget", "packages")), ad.lower())
    adaylar = sorted(glob.glob(os.path.join(kok, "*", "lib", "*", "*.xml")))
    return adaylar[-1] if adaylar else None


def cs_listesi(paket: str, en_cok: int = 400) -> str:
    yol = cs_xml_bul(paket)
    if not yol:
        return f"HATA: '{paket}' belge dosyası (XML) bulunamadı. Önce: can cs kur {paket} (paket XML belgesi taşımıyorsa liste çıkmaz)."
    try:
        kok = ET.parse(yol).getroot()
    except ET.ParseError as exc:
        return f"HATA: XML okunamadı: {exc}"
    ters = _ters("cs")
    sonuc = []
    for m in kok.iter("member"):
        ad = m.get("name", "")
        if len(ad) < 3 or ad[1] != ":":
            continue
        tur = {"T": "tür", "M": "işlev", "P": "özellik", "F": "alan", "E": "olay"}.get(ad[0])
        if not tur:
            continue
        tam = ad[2:]
        imza = ""
        if "(" in tam:
            tam, imza = tam.split("(", 1)
            imza = "(" + imza
        kisa = tam.rsplit(".", 1)[-1]
        ozet = re.sub(r"\s+", " ", "".join(m.find("summary").itertext())).strip() if m.find("summary") is not None else ""
        sonuc.append(_satir(tam, imza[:70], tur, ters.get(kisa, "—"), ozet[:90]))
        if len(sonuc) >= en_cok:
            break
    return "\n".join([f"{paket}  ({os.path.basename(yol)})  {len(sonuc)} üye", *sonuc, _SON])


# ---------------------------------------------------------------- CLI
def komut(dil: str, argv) -> int:
    """`can cpp|rust|cs kur|kutuphane <ad>`; 0/1 döner."""
    eylem, ad = argv[0], (argv[1] if len(argv) > 1 else "")
    if not ad:
        print(f"kullanım: can {dil} {eylem} <ad>", file=sys.stderr)
        return 1
    if eylem == "kur":
        if dil == "cpp":
            print(f"C++ kütüphaneleri sistem paketidir; kendin kur (yönetici izni gerekir):\n  sudo apt install lib{ad}-dev\nSonra: can cpp kutuphane <başlık>  (ör. {ad}.h)")
            return 0
        if dil == "rust":
            cargo = shutil.which("cargo")
            if not cargo:
                print("HATA: cargo bulunamadı (rustup ile gelir).", file=sys.stderr)
                return 1
            d = os.path.join(os.path.expanduser("~"), ".can", "rust")
            os.makedirs(d, exist_ok=True)
            if not os.path.exists(os.path.join(d, "Cargo.toml")):
                subprocess.run([cargo, "init", "--name", "canlib", "--vcs", "none"], cwd=d, check=False)
            r = subprocess.run([cargo, "add", ad], cwd=d)
            if r.returncode == 0:
                r = subprocess.run([cargo, "fetch"], cwd=d)
            if r.returncode:
                return r.returncode
        else:
            dotnet = shutil.which("dotnet")
            if not dotnet:
                print("HATA: dotnet bulunamadı. Kur: sudo apt install dotnet-sdk-8.0", file=sys.stderr)
                return 1
            d = os.path.join(os.path.expanduser("~"), ".can", "cs")
            os.makedirs(d, exist_ok=True)
            if not glob.glob(os.path.join(d, "*.csproj")):
                subprocess.run([dotnet, "new", "console", "--force"], cwd=d, check=False)
            r = subprocess.run([dotnet, "add", "package", ad], cwd=d)
            if r.returncode:
                return r.returncode
    liste = {"cpp": cpp_listesi, "rust": rust_listesi, "cs": cs_listesi}[dil]
    cikti = liste(ad)
    print(cikti, file=sys.stderr if cikti.startswith("HATA") else sys.stdout)
    return 1 if cikti.startswith("HATA") else 0
