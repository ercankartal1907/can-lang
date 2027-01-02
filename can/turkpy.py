"""Türkçe Python (karar 0133): Python'u Türkçe anahtar sözcük ve yerleşik adlarla yazıp çalıştırır.

Çeviri belirteç (tokenize) düzeyinde yapılır: yalnızca ADLAR değişir, metinlere/yorumlara dokunulmaz, satır numaraları
korunur. Sonuç düz Python'dur; Python'un bütün kütüphaneleri çalışır. Türkçe harfler (ç ğ ı ö ş ü İ) adlarda serbesttir.
Uyarı: bu bir korumalı alan DEĞİLDİR, program normal Python gibi dosya/ağ erişebilir (CAN dilinin izin sistemi uygulanmaz).
"""
from __future__ import annotations

import io
import keyword
import sys
import tokenize

# CAN'ın Türkçe sözcükleriyle aynı olanlar: eğer değilse iken her içinde kır devam döndür ve veya değil doğru yanlış boş içe_aktar fonksiyon
ANAHTAR = {
    "eğer": "if", "değilse": "else", "değilse_eğer": "elif", "yoksa_eğer": "elif", "yoksa": "else",
    "iken": "while", "her": "for", "içinde": "in",
    "kır": "break", "devam": "continue", "geç": "pass",
    "döndür": "return", "fonksiyon": "def", "sınıf": "class", "isimsiz": "lambda",
    "ve": "and", "veya": "or", "değil": "not", "doğru": "True", "yanlış": "False", "boş": "None",
    "içe_aktar": "import", "şuradan": "from", "olarak": "as",
    "dene": "try", "hata_olursa": "except", "sonunda": "finally", "fırlat": "raise",
    "ile": "with", "genel": "global", "ver": "yield", "doğrula": "assert", "sil": "del",
}

YERLESIK = {
    "yazdır": "print", "yaz": "print", "girdi": "input", "uzunluk": "len", "aralık": "range",
    "tam_sayı": "int", "ondalık_sayı": "float", "metin": "str", "liste": "list", "sözlük": "dict",
    "küme": "set", "demet": "tuple", "mantık": "bool",
    "toplam": "sum", "en_küçük": "min", "en_büyük": "max", "mutlak": "abs", "yuvarla": "round",
    "sırala": "sorted", "ters": "reversed", "numaralandır": "enumerate", "eşle": "zip",
    "harita": "map", "süz": "filter", "tür": "type", "aç": "open", "hepsi": "all", "herhangi": "any",
    "hata_yok": "NotImplemented",
    # hata türleri
    "Hata": "Exception", "SıfıraBölmeHatası": "ZeroDivisionError", "DeğerHatası": "ValueError",
    "TürHatası": "TypeError", "İndeksHatası": "IndexError", "AnahtarHatası": "KeyError",
    "DosyaBulunamadıHatası": "FileNotFoundError", "AdHatası": "NameError", "NitelikHatası": "AttributeError",
    "İçeAktarmaHatası": "ImportError", "GirişÇıkışHatası": "OSError", "KlavyeKesmesi": "KeyboardInterrupt",
}

# Yalnızca '.' ten sonra çevrilir (nesne yöntemleri ve modül adları)
YONTEM = {
    "ekle": "append", "genişlet": "extend", "sırala": "sort", "ters_çevir": "reverse",
    "böl": "split", "birleştir": "join", "büyük_harf": "upper", "küçük_harf": "lower", "kırp": "strip",
    "değiştir": "replace", "başlar": "startswith", "biter": "endswith", "bul": "find",
    "anahtarlar": "keys", "değerler": "values", "öğeler": "items", "al": "get",
    "oku": "read", "satırları_oku": "readlines", "yaz": "write", "kapat": "close",
    "kök": "sqrt", "taban": "floor", "tavan": "ceil", "üs": "pow", "rastgele_tam": "randint", "seç": "choice", "karıştır": "shuffle",
    "uyu": "sleep", "şimdi": "time",
}
# Çağrı içindeki adlandırılmış argümanlar (tkinter, print, sorted…)
KWARG = {"metin": "text", "komut": "command", "genişlik": "width", "yükseklik": "height", "arka_plan": "bg", "yazı_rengi": "fg",
         "yazı_tipi": "font", "yan": "side", "doldur": "fill", "boşluk_x": "padx", "boşluk_y": "pady", "satır": "row", "sütun": "column",
         "ayırıcı": "sep", "son": "end", "anahtar": "key", "ters": "reverse", "kodlama": "encoding", "varsayılan": "default"}
MODUL = {"matematik": "math", "rastgele": "random", "zaman": "time", "sistem": "sys", "işletim": "os",
         "tarihsaat": "datetime", "yol": "pathlib", "kayıtlar": "json", "düzenli": "re", "koleksiyonlar": "collections"}


def sozluk_yukle() -> dict:
    """Kullanıcının kendi Türkçe karşılıkları: ~/.can/turkpy/sozluk.json  {"türkçe_ad": "english_name", ...}.
    Noktadan sonraki adlarda (yöntem/kütüphane işlevi) ve yerleşik yerinde geçerlidir."""
    import json
    import os
    yol = os.path.join(os.environ.get("CAN_TURKPY_SOZLUK", os.path.join(os.path.expanduser("~"), ".can", "turkpy", "sozluk.json")))
    try:
        with open(yol, encoding="utf-8") as f:
            d = json.load(f)
        return {str(k): str(v) for k, v in d.items() if str(v).isidentifier()} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _kullanici_adlari(jetonlar) -> set:
    """Kullanıcının kendi bağladığı adlar (def/sınıf adı, parametre, atama, for hedefi, takma ad) çevrilmez;
    böylece `liste = [1, 2]` gibi bir değişken yerleşik adı bozmaz."""
    kendi = set()
    kwarg = set()   # çağrı içindeki `ad=değer` adlarının (satır, sütun) konumu: kendi ad sayılmaz, KWARG tablosuyla çevrilir
    ad_j = [j for j in jetonlar if j.type in (tokenize.NAME, tokenize.OP)]
    onceki, parantez, parametre, hedef = None, 0, False, False
    for i, j in enumerate(ad_j):
        t = j.string
        if j.type == tokenize.NAME:
            if onceki in ("def", "class", "fonksiyon", "sınıf", "olarak", "as"):
                kendi.add(t)
            if parametre and parantez >= 1:
                kendi.add(t)
            if hedef and t not in ("in", "içinde"):
                kendi.add(t)
            if t in ("for", "her"):
                hedef = True
            elif t in ("in", "içinde"):
                hedef = False
            sonraki = ad_j[i + 1].string if i + 1 < len(ad_j) else ""
            if sonraki == "=" and parantez >= 1 and not parametre and onceki in ("(", ","):
                kwarg.add(j.start)
            elif sonraki in ("=", "+=", "-=", "*=", "/=", ":") and onceki != ".":
                if sonraki != ":" or parametre:
                    kendi.add(t)
        elif t == "(":
            if onceki and ad_j[i - 1].type == tokenize.NAME and i >= 2 and ad_j[i - 2].string in ("def", "fonksiyon"):
                parametre = True
                parantez = 0
            parantez += 1
        elif t == ")":
            parantez -= 1
            if parantez <= 0:
                parametre = False
        onceki = t
    return kendi, kwarg


def cevir(kaynak: str) -> str:
    """Türkçe Python kaynağını Python kaynağına çevirir (satır sayısı ve sırası aynı kalır)."""
    jetonlar = list(tokenize.generate_tokens(io.StringIO(kaynak).readline))
    kendi, kwarg = _kullanici_adlari(jetonlar)
    if "can.turkform" in kaynak or "can.turkweb" in kaynak:
        # Türkçe API kullanan dosyada tkinter-türü argüman adları (komut=, doldur=…) olduğu gibi kalır; yerleşik olanlar (ayırıcı=…) çevrilir
        yerel = {"metin", "komut", "genişlik", "yükseklik", "arka_plan", "yazı_rengi", "yazı_tipi", "yan", "doldur", "boşluk_x", "boşluk_y", "satır", "sütun"}
    else:
        yerel = set()
    sozluk = sozluk_yukle()
    satirlar = kaynak.split("\n")
    degisim = []
    onceki_nokta = False
    onceki = None
    for j in jetonlar:
        if j.type == tokenize.NAME:
            ad = j.string
            yeni = None
            if j.start in kwarg:
                yeni = None if ad in yerel else KWARG.get(ad)
            elif onceki_nokta:
                yeni = sozluk.get(ad) or YONTEM.get(ad) or MODUL.get(ad)
            elif onceki in ("import", "from", "içe_aktar", "şuradan") or ad in kendi:
                yeni = MODUL.get(ad) if ad not in kendi else None
            else:
                yeni = ANAHTAR.get(ad) or YERLESIK.get(ad) or MODUL.get(ad) or sozluk.get(ad)
            if yeni and (j.start in kwarg or ad not in kendi) and yeni != ad:
                degisim.append((j.start[0], j.start[1], j.end[1], yeni))
        if j.type not in (tokenize.NL, tokenize.NEWLINE, tokenize.COMMENT, tokenize.INDENT, tokenize.DEDENT):
            onceki_nokta = j.type == tokenize.OP and j.string == "."
            onceki = j.string
    for satir, bas, son, yeni in sorted(degisim, reverse=True):
        s = satirlar[satir - 1]
        satirlar[satir - 1] = s[:bas] + yeni + s[son:]
    return "\n".join(satirlar)


HATA_CEVIRI = {
    "ZeroDivisionError": "SıfıraBölmeHatası", "ValueError": "DeğerHatası", "TypeError": "TürHatası",
    "IndexError": "İndeksHatası", "KeyError": "AnahtarHatası", "FileNotFoundError": "DosyaBulunamadıHatası",
    "NameError": "AdHatası", "AttributeError": "NitelikHatası", "SyntaxError": "SözdizimiHatası",
    "IndentationError": "GirintiHatası", "ImportError": "İçeAktarmaHatası", "ModuleNotFoundError": "İçeAktarmaHatası",
    "Exception": "Hata",
}


def calistir(kaynak: str, dosya: str = "<türkçe python>", argv=None, cikti=None) -> int:
    """Çevirip çalıştırır. Hata olursa Türkçe tek satır yazar ve 1 döner."""
    cikti = cikti or sys.stderr
    try:
        py = cevir(kaynak)
        kod = compile(py, dosya, "exec")
    except (SyntaxError, tokenize.TokenError) as exc:
        satir = getattr(exc, "lineno", None) or (exc.args[1][0] if len(exc.args) > 1 and isinstance(exc.args[1], tuple) else "?")
        print(f"HATA: SözdizimiHatası (satır {satir}): {getattr(exc, 'msg', None) or exc.args[0]}", file=cikti)
        return 1
    alan = {"__name__": "__main__", "__file__": dosya, "__builtins__": __builtins__}
    eski_argv = sys.argv
    sys.argv = [dosya] + list(argv or [])
    try:
        exec(kod, alan)
        return 0
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 0
    except BaseException as exc:  # noqa: BLE001 - kullanıcı programının her hatasını Türkçe göster
        tb = exc.__traceback__
        satir = "?"
        while tb:
            if tb.tb_frame.f_code.co_filename == dosya:
                satir = tb.tb_lineno
            tb = tb.tb_next
        ad = HATA_CEVIRI.get(type(exc).__name__, type(exc).__name__)
        print(f"HATA: {ad} (satır {satir}): {exc}", file=cikti)
        return 1
    finally:
        sys.argv = eski_argv


def kutuphane_listesi(modul_adi: str, en_cok: int = 400) -> str:
    """Kurulu bir Python modülünün (kütüphanenin) komutlarını listeler: özgün ad, Türkçe karşılık, ne yapar.
    Liste kütüphanenin kendisinden (inspect) üretilir. Türkçe sütunu yalnızca bilinen karşılıklardan (yerleşik tablo +
    kullanıcı sözlüğü) gelir; otomatik çeviri uydurulmaz. Not: modülü içe aktarmak kütüphanenin kodunu çalıştırır."""
    import importlib
    import inspect
    mod = importlib.import_module(modul_adi)
    ters = {v: k for k, v in {**YONTEM, **MODUL, **sozluk_yukle()}.items()}
    satirlar = [f"{modul_adi}  ({getattr(mod, '__version__', 'sürüm yok')})"]
    belge = (inspect.getdoc(mod) or "").strip().splitlines()
    if belge:
        satirlar.append("  " + belge[0])
    adlar = [a for a in dir(mod) if not a.startswith("_")] if not hasattr(mod, "__all__") else list(mod.__all__)
    sayac = 0
    for ad in sorted(adlar):
        try:
            nesne = getattr(mod, ad)
        except Exception:  # noqa: BLE001 - tembel/bozuk öznitelikler listeyi bozmasın
            continue
        tur = ("modül" if inspect.ismodule(nesne) else "sınıf" if inspect.isclass(nesne)
               else "işlev" if callable(nesne) else "değer")
        try:
            imza = str(inspect.signature(nesne)) if tur in ("işlev", "sınıf") else ""
        except (TypeError, ValueError):
            imza = "(...)"
        aciklama = (inspect.getdoc(nesne) or "").strip().splitlines()
        aciklama = aciklama[0][:90] if aciklama and tur != "değer" else ""
        tr = ters.get(ad, "—")
        satirlar.append(f"  {ad}{imza}  [{tur}]  Türkçe: {tr}  {aciklama}".rstrip())
        sayac += 1
        if sayac >= en_cok:
            satirlar.append(f"  … {len(adlar) - sayac} ad daha (en çok {en_cok} gösterilir)")
            break
    satirlar.append("Özgün (İngilizce) adlar her zaman çalışır; 'Türkçe: —' = henüz karşılığı yok. "
                    "Karşılık eklemek için ~/.can/turkpy/sozluk.json")
    return "\n".join(satirlar)


def main(argv) -> int:
    if argv and argv[0] == "kur":
        import subprocess
        if len(argv) < 2:
            print("kullanım: can py kur <paket>", file=sys.stderr)
            return 1
        r = subprocess.run([sys.executable, "-m", "pip", "install", argv[1]])
        if r.returncode != 0:
            return r.returncode
        ad = argv[2] if len(argv) > 2 else argv[1].split("==")[0].replace("-", "_")
        try:
            print(kutuphane_listesi(ad))
        except ImportError as exc:
            print(f"Kuruldu ama '{ad}' adıyla içe aktarılamadı ({exc}). Modül adı farklıysa: can py kur {argv[1]} <modül_adı>", file=sys.stderr)
        return 0
    if argv and argv[0] in ("kutuphane", "kütüphane"):
        if len(argv) < 2:
            print("kullanım: can py kutuphane <modül>", file=sys.stderr)
            return 1
        try:
            print(kutuphane_listesi(argv[1]))
        except ImportError as exc:
            print(f"HATA: '{argv[1]}' bulunamadı ({exc}). Önce: can py kur <paket>", file=sys.stderr)
            return 1
        return 0
    import argparse
    ap = argparse.ArgumentParser(prog="can py", description="Türkçe Python: Python'u Türkçe sözcüklerle yaz ve çalıştır")
    ap.add_argument("dosya", help=".tpy (Türkçe Python) dosyası")
    ap.add_argument("--goster", action="store_true", help="çalıştırmak yerine çevrilmiş Python kodunu yazdır")
    ap.add_argument("args", nargs="*", help="programa verilecek argümanlar")
    a = ap.parse_args(argv)
    try:
        with open(a.dosya, encoding="utf-8") as f:
            kaynak = f.read()
    except OSError as exc:
        print(f"HATA: dosya açılamadı: {exc}", file=sys.stderr)
        return 1
    if a.goster:
        try:
            print(cevir(kaynak))
        except (SyntaxError, tokenize.TokenError) as exc:
            print(f"HATA: {exc}", file=sys.stderr)
            return 1
        return 0
    return calistir(kaynak, a.dosya, a.args)
