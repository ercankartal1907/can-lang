"""Türkçe C++, Rust ve C# (karar 0135): turkpy/turkjs ile aynı yöntem, C ailesi için ortak bir çekirdek.

Her dil yalnızca bir sözcük tablosu + küçük kurallardır; çekirdek (tarayıcı + ad çevirisi) ortaktır. Yalnızca adlar çevrilir,
metin/yorum/karakter değişmez, satır numaraları korunur (derleyici hataları doğru satırı gösterir). Çalıştırma için derleyici gerekir
(g++, rustc, dotnet), ISO'ya eklenmez; yoksa nasıl kurulacağı yazılır. Korumalı alan DEĞİLDİR."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile

from .turkpy import sozluk_yukle

ORTAK = {
    "eğer": "if", "değilse": "else", "iken": "while", "yap": "do", "her": "for", "kır": "break", "devam": "continue",
    "döndür": "return", "seç": "switch", "durum": "case", "varsayılan": "default",
    "doğru": "true", "yanlış": "false", "ve": "&&", "veya": "||", "değil": "!",
}

CPP = {
    **ORTAK, "dene": "try", "yakala": "catch", "fırlat": "throw", "boş": "nullptr", "yeni": "new", "sil": "delete", "bu": "this",
    "tam": "int", "uzun": "long", "kısa": "short", "ondalık": "double", "kesir": "float", "karakter": "char", "mantık": "bool",
    "boşluk": "void", "işaretsiz": "unsigned", "otomatik": "auto", "sabit": "const", "statik": "static", "sınıf": "class",
    "yapı": "struct", "ad_alanı": "namespace", "kullanarak": "using", "genel": "public", "özel": "private", "korumalı": "protected",
    "şablon": "template", "tür_adı": "typename", "sanal": "virtual", "ana": "main", "tür_tanımı": "typedef", "sıralama": "enum",
    "satır_içi": "inline", "dost": "friend", "değişebilir": "mutable", "ifade": "constexpr", "birlik": "union",
}
CPP_ADLAR = {  # std:: ve sık kullanılan adlar
    "standart": "std", "çıktı": "cout", "girdi": "cin", "hata_çıktı": "cerr", "satır_sonu": "endl", "metin": "string",
    "vektör": "vector", "harita": "map", "sırasız_harita": "unordered_map", "küme": "set", "çift": "pair", "dizi": "array",
    "yığın": "stack", "kuyruk": "queue", "akıllı_tekil": "unique_ptr", "akıllı_paylaşımlı": "shared_ptr", "tekil_yap": "make_unique",
    "ekle_sona": "push_back", "çıkar_sondan": "pop_back", "boyut": "size", "başı": "begin", "sonu": "end", "sırala": "sort",
    "ters": "reverse", "bul": "find", "boş_mu": "empty", "temizle": "clear", "sayıya": "stoi", "metne": "to_string",
    "en_büyük": "max", "en_küçük": "min", "mutlak": "abs", "kök": "sqrt", "üs": "pow", "satır_al": "getline", "taşı": "move",
    "birinci": "first", "ikinci": "second", "yaz": "printf", "oku": "scanf",
}
CPP_DIREKTIF = {"içer": "include", "tanımla": "define", "eğer_tanımlı": "ifdef", "eğer_tanımsız": "ifndef", "son_eğer": "endif",
                "değilse_derle": "else", "tanımı_kaldır": "undef", "bir_kez": "pragma"}

RUST = {
    **ORTAK, "döngü": "loop", "içinde": "in", "fonksiyon": "fn", "değişken": "let", "değişebilir": "mut", "sabit": "const",
    "statik": "static", "yapı": "struct", "sıralama": "enum", "uygula": "impl", "özellik": "trait", "genel": "pub",
    "modül": "mod", "kullan": "use", "eşleş": "match", "kendi": "self", "Kendi": "Self", "taşı": "move", "güvensiz": "unsafe",
    "olarak": "as", "dış": "extern", "tür": "type", "bekle": "await", "eşzamansız": "async", "başvuru": "ref", "kutu_dyn": "dyn",
}
RUST_ADLAR = {
    "ana": "main", "tam8": "i8", "tam16": "i16", "tam32": "i32", "tam64": "i64", "tam128": "i128", "tamboyut": "isize",
    "işaretsiz8": "u8", "işaretsiz16": "u16", "işaretsiz32": "u32", "işaretsiz64": "u64", "işaretsizboyut": "usize",
    "ondalık32": "f32", "ondalık64": "f64", "mantık": "bool", "karakter": "char", "Metin": "String", "metin_dilimi": "str",
    "Seçenek": "Option", "Sonuç": "Result", "Biraz": "Some", "Hiç": "None", "Tamam": "Ok", "Hata": "Err", "Vektör": "Vec",
    "Kutu": "Box", "Harita": "HashMap", "Küme": "HashSet", "Sayaç": "Rc",
    "yazdır": "println", "yaz": "print", "biçimle": "format", "panik": "panic", "vektör": "vec", "doğrula": "assert",
    "uzunluk": "len", "ekle": "push", "çıkar": "pop", "aç": "unwrap", "yinele": "iter", "topla": "collect", "harita_uygula": "map",
    "süz": "filter", "klonla": "clone", "metne": "to_string", "boş_mu": "is_empty", "yeni": "new", "ekle_küme": "insert",
    "al": "get", "içerir": "contains", "sırala": "sort", "ters": "rev", "aralık": "iter", "ayrıştır": "parse", "kırp": "trim",
    "satır_oku": "read_line", "standart_girdi": "stdin", "giriş_çıkış": "io", "standart": "std", "koleksiyonlar": "collections",
}

CS = {
    **ORTAK, "dene": "try", "yakala": "catch", "sonunda": "finally", "fırlat": "throw", "boş": "null", "yeni": "new", "bu": "this",
    "sınıf": "class", "yapı": "struct", "arayüz": "interface", "sıralama": "enum", "genel": "public", "özel": "private",
    "korumalı": "protected", "iç": "internal", "statik": "static", "sabit": "const", "salt_okunur": "readonly", "sanal": "virtual",
    "ezilen": "override", "soyut": "abstract", "değişken": "var", "ad_alanı": "namespace", "kullanarak": "using",
    "boşluk": "void", "tam": "int", "uzun": "long", "ondalık": "double", "kesir": "float", "ondalık_büyük": "decimal",
    "metin": "string", "mantık": "bool", "karakter": "char", "nesne": "object", "bekle": "await", "eşzamansız": "async",
    "içinde": "in", "olarak": "as", "mı": "is", "türü": "typeof", "ref": "ref", "çıkış": "out",
}
CS_ADLAR = {
    "Ana": "Main", "Konsol": "Console", "SatırYaz": "WriteLine", "Yaz": "Write", "SatırOku": "ReadLine", "Matematik": "Math",
    "Sistem": "System", "Liste": "List", "Sözlük": "Dictionary", "Say": "Count", "Ekle": "Add", "Uzunluk": "Length",
    "Çıkar": "Remove", "İçerir": "Contains", "Sırala": "Sort", "MetneÇevir": "ToString", "Dönüştür": "Convert", "TamSayı": "Int32",
    "Ayrıştır": "Parse", "Rastgele": "Random", "Sonraki": "Next", "Görev": "Task", "Bekle": "Delay", "Koleksiyonlar": "Collections",
    "Genel": "Generic", "Dosya": "File", "TümSatırlarıOku": "ReadAllLines", "Böl": "Split", "Birleştir": "Join", "Kırp": "Trim",
    "Doğrusal": "Linq", "Seç": "Select", "Nerede": "Where", "ListeyeÇevir": "ToList", "İlk": "First", "Topla": "Sum",
    "Kök": "Sqrt", "Üs": "Pow", "Mutlak": "Abs", "Yuvarla": "Round",
}

DILLER = {
    "cpp": dict(anahtar=CPP, adlar=CPP_ADLAR, uzanti=".tcpp", cpp_direktif=True),
    "rust": dict(anahtar=RUST, adlar=RUST_ADLAR, uzanti=".trs", rust=True),
    "cs": dict(anahtar=CS, adlar=CS_ADLAR, uzanti=".tcs", foreach=True),
}

_ID = r"[^\W\d][\w]*"


def _tarayici(k: str, rust: bool):
    """(tür, metin, başlangıç): ID, STRING, CHAR, COMMENT, SPACE, PUNCT, NUMBER, PRE (ön işlemci satırı başı)."""
    n, i = len(k), 0
    satir_basi = True
    while i < n:
        c = k[i]
        if c == "\n":
            yield ("SPACE", c, i); i += 1; satir_basi = True; continue
        if c in " \t\r":
            j = i
            while j < n and k[j] in " \t\r":
                j += 1
            yield ("SPACE", k[i:j], i); i = j; continue
        if k.startswith("//", i):
            j = k.find("\n", i); j = n if j < 0 else j
            yield ("COMMENT", k[i:j], i); i = j; continue
        if k.startswith("/*", i):
            j = k.find("*/", i + 2); j = n if j < 0 else j + 2
            yield ("COMMENT", k[i:j], i); i = j; satir_basi = False; continue
        if c == "#" and satir_basi and not rust:
            m = re.match(r"#[ \t]*(" + _ID + ")?", k[i:])
            yield ("PRE", m.group(), i); i += m.end(); satir_basi = False; continue
        satir_basi = False
        # Rust ham dize r"..." r#"..."# ; C++ ham dize R"x(...)x"
        m = re.match(r'r(#*)"', k[i:]) if rust else re.match(r'R"([^()\\ ]{0,16})\(', k[i:])
        if m and (i == 0 or not (k[i - 1].isalnum() or k[i - 1] == "_")):
            bitis = ('"' + m.group(1)) if rust else (")" + m.group(1) + '"')
            j = k.find(bitis, i + m.end())
            j = n if j < 0 else j + len(bitis)
            yield ("STRING", k[i:j], i); i = j; continue
        if c == '"' or (c in "@$" and k[i + 1:i + 2] == '"') or (c == "$" and k[i + 1:i + 3] == '@"') or (c == "@" and k[i + 1:i + 3] == '$"'):
            j = i
            while k[j] != '"':
                j += 1
            verbatim = "@" in k[i:j]
            j += 1
            while j < n:
                if k[j] == "\\" and not verbatim:
                    j += 2; continue
                if k[j] == '"':
                    if verbatim and k[j + 1:j + 2] == '"':
                        j += 2; continue
                    j += 1
                    break
                j += 1
            yield ("STRING", k[i:j], i); i = j; continue
        if c == "'":
            m = re.match(r"'(?:\\(?:u\{[0-9a-fA-F]+\}|x[0-9a-fA-F]{2}|.)|[^\\'\n])'", k[i:])
            if m:
                yield ("CHAR", m.group(), i); i += m.end(); continue
            yield ("PUNCT", c, i); i += 1; continue   # Rust ömür (lifetime) 'a
        m = re.match(r"0[xX][0-9a-fA-F_]+|\d[\d_]*(?:\.\d+)?(?:[eE][+-]?\d+)?[A-Za-z0-9_]*", k[i:]) if c.isdigit() else None
        if m:
            yield ("NUMBER", m.group(), i); i += m.end(); continue
        m = re.match(_ID, k[i:])
        if m:
            yield ("ID", m.group(), i); i += m.end(); continue
        two = k[i:i + 2]
        if two in ("::", "->", "=>", "==", "!=", "<=", ">=", "&&", "||", "<<", ">>", "++", "--", "+=", "-=", "*=", "/="):
            yield ("PUNCT", two, i); i += 2; continue
        yield ("PUNCT", c, i); i += 1


_KONTROL = {"döndür", "return", "yeni", "new", "durum", "case", "fırlat", "throw", "bekle", "await", "değilse", "else", "sil", "delete",
            "olarak", "as", "içinde", "in", "mı", "is", "yap", "do", "ve", "veya", "değil", "ad_alanı", "namespace", "kullanarak", "using", "kullan", "use"}
_BAGLAYAN = {"let", "mut", "fn", "var", "const", "struct", "class", "enum", "trait", "mod", "değişken", "değişebilir", "fonksiyon", "sabit", "yapı", "sınıf"}


def cevir(kaynak: str, dil: str) -> str:
    t = DILLER[dil]
    rust = bool(t.get("rust"))
    jet = [x for x in _tarayici(kaynak, rust)]
    kod = [(i, x) for i, x in enumerate(jet) if x[0] not in ("SPACE", "COMMENT")]
    sozluk = sozluk_yukle()
    # Kullanıcının kendi bağladığı adlar (kütüphane/ad tablosundaki adlarla çakışırsa çevrilmez)
    kendi = set()
    for k_i, (i, (tur, s, _)) in enumerate(kod):
        if tur != "ID":
            continue
        onceki = kod[k_i - 1][1][1] if k_i else ""
        sonraki = kod[k_i + 1][1][1] if k_i + 1 < len(kod) else ""
        onceki_tur = kod[k_i - 1][1][0] if k_i else ""
        if k_i >= 2 and kod[k_i - 2][1][1] == "'":   # Rust ömrü ('a): tür/ad değil
            onceki_tur = "ÖMÜR"
        if onceki in _BAGLAYAN and onceki not in ("sabit",) or (onceki in ("sabit", "const") and rust):
            kendi.add(s)
        elif sonraki in ("=", ";", ",", ")", "(", "[", "{", ":") and (onceki_tur == "ID" and onceki not in _KONTROL or onceki in (">", "*", "&")):
            if not (sonraki == "(" and onceki in ("yeni", "new")):
                kendi.add(s)
        elif rust and sonraki == ":" and onceki in ("(", ","):
            kendi.add(s)
    kendi.discard("ana"); kendi.discard("Ana")   # giriş noktası her zaman çevrilir
    # C#: her ( ... içinde ... ) -> foreach
    foreach = set()
    if t.get("foreach"):
        for k_i, (i, (tur, s, _)) in enumerate(kod):
            if s == "her" and k_i + 1 < len(kod) and kod[k_i + 1][1][1] == "(":
                derin, j = 0, k_i + 1
                while j < len(kod):
                    sj = kod[j][1][1]
                    derin += sj == "("
                    derin -= sj == ")"
                    if sj == "içinde" and derin == 1:
                        foreach.add(i)
                    if derin == 0:
                        break
                    j += 1
    cikti = []
    sonraki_nokta = False
    onceki_kod = ""
    for i, (tur, s, _) in enumerate(jet):
        yeni = None
        if tur == "ID":
            uye = onceki_kod in (".", "::", "->")
            if i in foreach:
                yeni = "foreach"
            elif s in t["anahtar"] and not uye:
                yeni = t["anahtar"][s]
            elif s not in kendi or uye:
                yeni = sozluk.get(s) or t["adlar"].get(s)
            if yeni == "in" and dil == "cs":
                yeni = "in"
        elif tur == "PRE" and t.get("cpp_direktif"):
            m = re.match(r"(#[ \t]*)(" + _ID + ")?", s)
            if m and m.group(2) in CPP_DIREKTIF:
                yeni = m.group(1) + CPP_DIREKTIF[m.group(2)]
        cikti.append(yeni or s)
        if tur not in ("SPACE", "COMMENT"):
            onceki_kod = s
    return "".join(cikti)


def _calistir(komut, zaman_asimi, cwd=None):
    try:
        r = subprocess.run(komut, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                           timeout=zaman_asimi, cwd=cwd)
    except subprocess.TimeoutExpired:
        return f"HATA: program {zaman_asimi} saniyede bitmedi, durduruldu.\n", 1
    return (r.stdout or "") + (r.stderr or ""), r.returncode


KURULUM_IPUCU = {
    "cpp": "g++ bulunamadı. Kur: sudo apt install g++ (Windows: MSYS2 ya da MinGW).",
    "rust": "rustc bulunamadı. Kur: https://rustup.rs adresindeki komut ya da sudo apt install rustc.",
    "cs": ".NET bulunamadı (dotnet). Kur: sudo apt install dotnet-sdk-8.0 (ya da https://dotnet.microsoft.com/download). Büyük bir paket, bu yüzden CAN OS'a gömülü gelmez.",
}


def calistir(kaynak: str, dil: str, zaman_asimi: int = 60, argv=()):
    """Çevirir, derler, çalıştırır. (çıktı, kod) döner. Derleyici yoksa kurulum ipucu verir."""
    arac = {"cpp": "g++", "rust": "rustc", "cs": "dotnet"}[dil]
    if not shutil.which(arac):
        return "HATA: " + KURULUM_IPUCU[dil] + "\n", 1
    kod = cevir(kaynak, dil)
    with tempfile.TemporaryDirectory() as d:
        if dil == "cpp":
            src = os.path.join(d, "p.cpp"); exe = os.path.join(d, "p")
            with open(src, "w", encoding="utf-8") as f:
                f.write(kod)
            c, rc = _calistir(["g++", "-std=c++17", "-O1", "-o", exe, src], zaman_asimi)
            if rc:
                return "HATA (derleyici):\n" + c.replace(src, "program"), 1
            return _calistir([exe, *argv], zaman_asimi)
        if dil == "rust":
            src = os.path.join(d, "p.rs"); exe = os.path.join(d, "p")
            with open(src, "w", encoding="utf-8") as f:
                f.write(kod)
            c, rc = _calistir(["rustc", "--edition", "2021", "-O", "-o", exe, src], zaman_asimi)
            if rc:
                return "HATA (derleyici):\n" + c.replace(src, "program"), 1
            return _calistir([exe, *argv], zaman_asimi)
        with open(os.path.join(d, "Program.cs"), "w", encoding="utf-8") as f:
            f.write(kod)
        with open(os.path.join(d, "p.csproj"), "w", encoding="utf-8") as f:
            f.write('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework>'
                    "<ImplicitUsings>enable</ImplicitUsings><Nullable>disable</Nullable></PropertyGroup></Project>")
        return _calistir(["dotnet", "run", "--project", d, "--", *argv], max(zaman_asimi, 120))


def main(argv, dil: str) -> int:
    if argv and argv[0] in ("kur", "kutuphane", "kütüphane"):
        from .turkkut import komut
        return komut(dil, ["kutuphane" if argv[0] != "kur" else "kur", *argv[1:]])
    import argparse
    ap = argparse.ArgumentParser(prog=f"can {dil}", description=f"Türkçe {dil}")
    ap.add_argument("dosya")
    ap.add_argument("--goster", action="store_true", help="çevrilmiş kodu yazdır")
    ap.add_argument("args", nargs="*")
    a = ap.parse_args(argv)
    try:
        with open(a.dosya, encoding="utf-8") as f:
            kaynak = f.read()
    except OSError as exc:
        print(f"HATA: dosya açılamadı: {exc}", file=sys.stderr)
        return 1
    if a.goster:
        print(cevir(kaynak, dil))
        return 0
    cikti, kod = calistir(kaynak, dil, argv=a.args)
    sys.stdout.write(cikti)
    return kod
