"""CAN Asistan kod yazma yardimcisi: modelin yazdigi CAN programini calistirmadan denetler, kaydeder, onayla calistirir."""
import os, re, subprocess, sys

CAN_KOK = os.environ.get("CAN_KOK", "/opt/can")
PROJE_DIR = os.path.expanduser("~/CAN-Projeler")
FENCE = re.compile(r"```[^\n`]*\n(.*?)```", re.S)
_DENETIM = ("import sys; sys.path.insert(0, sys.argv[1])\n"
            "from can.yardimci import kaynak_dogrula\n"
            "r = kaynak_dogrula(sys.stdin.read()); print(r or ''); sys.exit(1 if r else 0)")


PENCERE_ORNEK = """içe_aktar "std/pencere.can"
fn arayuz(durum: metin): metin
    döndür pencere_baslik("Sayaç") + pencere_yazi("Değer: " + durum) + pencere_dugme("art", "Artır")
son
fn olay(ad: metin, degerler: metin, durum: metin): metin
    let n: tam = 0
    eğer uzunluk(durum) > 0
        n = tam_sayı(durum)
    son
    eğer ad == "art"
        n = n + 1
    son
    döndür metin_yap(n)
son"""
PENCERE_NOT = ("Pencereli program: iki işlev yaz, arayuz(durum) ekranı, olay(ad, degerler, durum) yeni durumu (metin) döndürür. Öğeler: pencere_baslik, "
               "pencere_yazi, pencere_girdi(ad, etiket, ilk), pencere_alan, pencere_liste, pencere_dugme(ad, yazi), pencere_ayirici; girdi değeri girdi_al(degerler, ad). Örnek:\n")
YAPAY_NOT = ('Yapay zekâ ile konuşan program: içe_aktar "std/yapay.can"; yapay_sor(yapay_yerel(), "soru") cevabı metin verir; yapay_kod_ayikla(cevap) koddan bloğu alır.')
_KILAVUZ = ("import sys; sys.path.insert(0, sys.argv[1])\n"
            "from can import yardimci as y\n"
            "ist = sys.stdin.read()\n"
            "print('CAN: Türkçe anahtar sözcüklü dil, Python değildir. Blok açan satırlar (eğer, iken, fn) `son` ile kapanır. Değişken: let ad = değer. Yazdırma: yazdır(...). '\n"
            "      'Tam sayıda `/` yok (std/matematik.can bolum). Liste: liste_yap(n, v), liste_ekle(xs, v); `+` liste birleştirmez. Anahtar sözcük ad olamaz.')\n"
            "print('\\n'.join(o.ad + ':\\n' + o.ornek for o in y.SOZDIZIMI))\n"
            "print('\\nİsteğe uygun komutlar:'); print(y.oner_metni(ist, 4))\n")


def program_turu(kod_):
    """'pencere' (arayuz+olay), 'ag' (web/yapay zeka), yoksa 'normal'. Calistirma izni ve yolu buna gore secilir."""
    if re.search(r"fn\s+arayuz\s*\(", kod_) and re.search(r"fn\s+olay\s*\(", kod_): return "pencere"
    if re.search(r"\b(web_al|web_gonder|yapay_sor\w*)\s*\(", kod_): return "ag"
    return "normal"


def kilavuz(istek, kok=CAN_KOK):
    """Kucuk modele (baglam 4096) gore KISA CAN basvurusu: sozdizimi + isteme uyan komutlar (+ pencere/yapay zeka notu). Yaklasik 1000 jeton."""
    try:
        r = subprocess.run([sys.executable, "-I", "-c", _KILAVUZ, kok], input=istek, capture_output=True, text=True, timeout=15)
        govde = r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        govde = ""
    k = istek.lower()
    if re.search(r"pencere|arayüz|arayuz|düğme|dugme|window|gui", k): govde += "\n\n" + PENCERE_NOT + PENCERE_ORNEK
    if re.search(r"yapay zek|asistan|sohbet|chatbot|\bai\b", k): govde += "\n\n" + YAPAY_NOT
    return govde[:4500]


def kodlar(metin):
    return [k.strip("\n") for k in FENCE.findall(metin) if k.strip()]


def dogrula(kod, kok=CAN_KOK, cwd=None):
    """Programi CALISTIRMADAN denetler (soz dizimi, tur, tanimsiz ad). Sorun yoksa None, varsa kisa hata metni."""
    cwd = cwd or (PROJE_DIR if os.path.isdir(PROJE_DIR) else None)
    try:
        r = subprocess.run([sys.executable, "-I", "-c", _DENETIM, kok], input=kod, capture_output=True, text=True,
                           timeout=20, cwd=cwd)
    except subprocess.TimeoutExpired:
        return "Denetim zaman asimina ugradi."
    except Exception as e:
        return f"Denetim calistirilamadi: {e}"
    return None if r.returncode == 0 else (r.stdout.strip() or r.stderr.strip() or "bilinmeyen hata")


def kaydet(kod, ad="program", dizin=PROJE_DIR):
    """Var olan dosyanin ustune yazmaz: program.can, program-2.can ..."""
    os.makedirs(dizin, exist_ok=True)
    ad = re.sub(r"[^\w\-]", "_", ad)[:40] or "program"
    yol = os.path.join(dizin, ad + ".can"); i = 2
    while os.path.exists(yol):
        yol = os.path.join(dizin, f"{ad}-{i}.can"); i += 1
    with open(yol, "w", encoding="utf-8") as f: f.write(kod + "\n")
    return yol


def calistir_komutu(yol, tur):
    izin = ["--allow", "network.connect"] if tur == "ag" else []
    return [sys.executable, "-m", "can"] + (["pencere", yol] if tur == "pencere" else izin + [yol])


def calistir(yol, kok=CAN_KOK, sure=30, tur=None):
    """Onaydan SONRA cagrilir. Pencereli program ayri surec olarak acilir (beklenmez); digerleri girdisiz ve sure sinirli.
    'ag' programi yalniz network.connect izni alir (baska izin verilmez)."""
    tur = tur or program_turu(open(yol, encoding="utf-8").read())
    env = dict(os.environ, PYTHONPATH=kok)
    cmd = calistir_komutu(yol, tur)
    if tur == "pencere":
        subprocess.Popen(cmd, env=env, cwd=os.path.dirname(yol), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return "Pencere açıldı."
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=sure, env=env, stdin=subprocess.DEVNULL, cwd=os.path.dirname(yol))
    except subprocess.TimeoutExpired:
        return f"{sure} saniyede bitmedi, durduruldu."
    return (r.stdout + r.stderr).strip() or "(cikti yok)"


def yaz_dongusu(sor, istek, deneme=3, dogrulayici=dogrula, rehber=None):
    """Yerel model program yazar, CAN denetler, hata varsa modele geri verir (en cok `deneme` tur). Bulut gerekmez.
    sor(mesajlar) -> metin. Dondurur: {'kod', 'tamam', 'hata', 'deneme'}"""
    rehber = kilavuz(istek) if rehber is None else rehber
    mesajlar = [{"role": "system", "content": "CAN programlama dilinde program yaz. Yalnizca tek bir kod blogu ver. Yalniz asagidaki basvurudaki komutlari kullan.\n\n" + rehber},
                {"role": "user", "content": istek}]
    kod = hata = None
    for i in range(1, deneme + 1):
        metin = sor(mesajlar); bl = kodlar(metin)
        if not bl:
            hata = "Cevapta kod blogu yok."; mesajlar += [{"role": "assistant", "content": metin}, {"role": "user", "content": "Kodu ``` blogu icinde ver."}]; continue
        kod = bl[0]; hata = dogrulayici(kod)
        if hata is None: return {"kod": kod, "tamam": True, "hata": None, "deneme": i}
        mesajlar += [{"role": "assistant", "content": metin},
                     {"role": "user", "content": f"Bu kod CAN'de hata verdi: {hata}\nKodu duzelt, yalnizca tek kod blogu ver."}]
    return {"kod": kod, "tamam": False, "hata": hata, "deneme": deneme}
