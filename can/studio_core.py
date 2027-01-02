"""CAN Studio'nun pencere dışı mantığı (2.8.3): çalıştırma ve yardımcı. Tkinter gerektirmez, bu yüzden test edilir."""
from __future__ import annotations

from pathlib import Path

from .engine import PROGRAM_STEPS, run_program
from .errors import CANError, shown
from .pencere import islev_var, tek_islevli_mi
from .security import SecurityPolicy
from . import yardimci


ORNEK_KLASORU = Path(__file__).resolve().parent / "ornekler"

BASLANGIC = """# CAN'a hoş geldin! Çalıştırmak için F5'e (ya da Çalıştır ▶) bas.
# Yukarıdaki "Örnekler" menüsünden hazır programları açabilirsin.
let ad = istem("Adın ne? ")
yazdır("Merhaba " + ad + "!")
"""


ORNEK_ADLARI = {"01_merhaba.can": "Merhaba", "02_isim_sor.can": "İsim sor", "03_toplama.can": "Toplama", "04_dongu.can": "Döngü",
                "05_yas_kontrol.can": "Yaş kontrol", "06_fonksiyon.can": "Fonksiyon", "07_liste.can": "Liste",
                "08_tahmin_oyunu.can": "Tahmin oyunu", "09_cizim.can": "Çizim", "10_yakala_oyunu.can": "Yakala oyunu",
                "11_ok_tuslari_oyunu.can": "Ok tuşları oyunu", "12_ikili_arama.can": "İkili arama"}

# CAN OS koyu teması (turuncu vurgu); Studio ve pencereli programlar aynı renkleri kullanır
TEMA = {"zemin": "#1b1d26", "panel": "#252836", "yazi": "#e6e6e6", "vurgu": "#ff8c24", "vurgu_yazi": "#1b1d26",
        "editor": "#171923", "secim": "#3a3f55",
        "renkler": {"yorum": "#8b98ad", "metin": "#7ee787", "sayi": "#ffb86c", "anahtar": "#79b8ff", "fn_adi": "#d2a8ff"}}


def ornekler() -> list:
    """Hazır başlangıç örnekleri: [(görünen ad, dosya adı)] — numara sırasıyla."""
    out = []
    for yol in sorted(ORNEK_KLASORU.glob("*.can")):
        ad = yol.stem.split("_", 1)
        numara = ad[0].lstrip("0") or "0"
        varsayilan = ad[1].replace("_", " ").capitalize() if len(ad) > 1 else ad[0]
        out.append((f"{numara}. {ORNEK_ADLARI.get(yol.name, varsayilan)}", yol.name))
    return out


def ornek_oku(dosya: str) -> str:
    yol = (ORNEK_KLASORU / dosya).resolve()
    if yol.parent != ORNEK_KLASORU.resolve() or yol.suffix != ".can":
        raise ValueError("Böyle bir örnek yok.")
    return yol.read_text(encoding="utf-8")


def run_source(source: str, grants=frozenset(), sandbox=None, root=None, output=print, reader=None, prompt_sink=None) -> None:
    """Programı çalıştırır (içe_aktar ve std/ kütüphaneleri dahil). Hata olursa metin olarak `output`a yazar,
    altına ipucu ekler. Çalışma motoru "auto" (VM, olmazsa yorumlayıcı)."""
    sandbox = sandbox if sandbox is not None else Path.cwd() / ".can_sandbox"
    grants = frozenset(grants) | {"console.write"}  # Studio kendi çıktı alanına yazar; bu izin dosya/ağ açmaz
    if reader is not None:
        grants |= {"console.read"}  # pencere girdiyi kendisi sorar (istem/satır_oku bir kutu açar); dosya/ağ izni değildir
    try:
        SecurityPolicy(granted_capabilities=grants)
        run_program(source, grants=grants, sandbox=sandbox, root=root or Path.cwd(), output=output, reader=reader, prompt_sink=prompt_sink,
                    max_steps=PROGRAM_STEPS)
    except (CANError, ValueError, OSError) as exc:
        output("HATA: " + shown(exc))
        hint = yardimci.hata_ipucu(str(exc), source)
        if hint:
            output(hint)
    except Exception as exc:  # derleme/IR hataları da kullanıcıya düz metin olarak gösterilir
        output(f"HATA: {exc}")
        hint = yardimci.hata_ipucu(str(exc), source)
        if hint:
            output(hint)


def helper_reply(request: str, source: str = "") -> str:
    """Yardım kutusuna yazılan metne cevap: boşsa programı kontrol eder; ? ile başlarsa ya da sözcük tek başınaysa tamamlar;
    "ai " ile başlarsa Claude'a sorar; yoksa niyeti anlayıp önerir."""
    request = request.strip()
    if not request:
        return yardimci.kontrol_metni(source)
    if request.lower().startswith(("ai ", "yz ")):
        return yardimci.yapay_zeka(request[3:])
    if " " not in request:
        olasi = yardimci.tamamla(request)
        if olasi:
            return "olası: " + ", ".join(olasi)
    return yardimci.plan_metni(request)


def insert_text_for(request: str) -> str:
    """"Ekle" düğmesi: isteğe en uygun önerinin örnek kodunu verir ("" = uygun öneri yok)."""
    found = yardimci.oner(request, 1)
    return found[0].oge.ornek + "\n" if found and found[0].oge.ornek else ""


# ---- 2.18.4: Studio'yu büyütenler (hepsi pencere dışı, testli) ---------------------------------------------

import re

from .compiler.lexer import KEYWORDS, TOKEN_RE

_RENK_TURLERI = {"COMMENT": "yorum", "STRING": "metin", "NUMBER": "sayi"}
MAX_RENKLENDIRME_SATIRI = 3000   # çok uzun dosyada renklendirme kapanır: işlemci ve bellek korunur


def renklendir(kaynak: str) -> list:
    """Renklendirilecek parçalar: [(tur, satır(1'den), sütun_baş, sütun_son)]. tur: yorum, metin, sayi, anahtar, fn_adi.
    Hatalı karakterler sessizce atlanır (renklendirme programı çalıştırmaz, yalnızca boyar)."""
    out = []
    for no, satir in enumerate(kaynak.split("\n"), 1):
        if no > MAX_RENKLENDIRME_SATIRI:
            break
        onceki_fn = False
        for m in TOKEN_RE.finditer(satir):
            kind = m.lastgroup
            if kind == "SPACE":
                continue
            if kind in _RENK_TURLERI:
                out.append((_RENK_TURLERI[kind], no, m.start(), m.end()))
            elif kind == "IDENT":
                if m.group() in KEYWORDS:
                    out.append(("anahtar", no, m.start(), m.end()))
                    onceki_fn = KEYWORDS[m.group()] == "FN"
                    continue
                if onceki_fn:
                    out.append(("fn_adi", no, m.start(), m.end()))
            onceki_fn = False
    return out


_SATIR = re.compile(r"(\d+)\.\s*satır")


def hata_satiri(mesaj: str):
    """"CAN Hatası: 7. satır, 3. sütun: ..." iletisinden satır numarası (yoksa None)."""
    m = _SATIR.search(mesaj or "")
    return int(m.group(1)) if m else None


def pencere_programi_mi(kaynak: str) -> bool:
    """fn arayuz ve fn olay tanımlıysa Studio programı pencere olarak açar (can pencere gibi)."""
    return islev_var(kaynak, "olay") and islev_var(kaynak, "arayuz") or tek_islevli_mi(kaynak)


def kutuphane_ogeleri(filtre: str = "") -> list:
    """Kütüphane gezgini: std modül işlevleri ve yerleşikler. Süzgeç ad, açıklama ve anahtar sözcüklerde aranır (büyük/küçük harf önemsiz)."""
    f = (filtre or "").strip().lower()
    sonuc = []
    for o in yardimci.KUTUPHANE:
        metin = " ".join([o.ad, o.aciklama, *o.anahtar]).lower()
        if not f or f in metin:
            sonuc.append(o)
    return sorted(sonuc, key=lambda o: (o.ice_aktar, o.ad))


def gorunen_ad(oge) -> str:
    modul = oge.ice_aktar.replace("std/", "").replace(".can", "") if oge.ice_aktar else "yerleşik"
    return f"{oge.ad}   [{modul}]"


def ekle(kaynak: str, oge) -> tuple:
    """Öğeyi koda eklemek için: (yeni_kaynak, eklenecek_ornek). `içe_aktar` satırı yoksa en üste (baştaki yorumlardan sonra) konur;
    örnek, imlecin olduğu yere eklenecek metindir (çağıran yapıştırır)."""
    ornek = oge.ornek.split("#")[0].rstrip()
    ornek = (f"yazdır({ornek})" if oge.tur == "kütüphane" and "\n" not in ornek and not ornek.startswith(("fn ", "let ")) else ornek) + "\n"
    if oge.ice_aktar:
        satir = f'içe_aktar "{oge.ice_aktar}"'
        if satir not in kaynak:
            satirlar = kaynak.split("\n")
            i = 0
            while i < len(satirlar) and satirlar[i].startswith("#"):
                i += 1
            satirlar.insert(i, satir)
            kaynak = "\n".join(satirlar)
    return kaynak, ornek


def tpy_mi(yol, kaynak: str = "") -> bool:
    """.tpy uzantılı dosyalar Türkçe Python olarak çalışır (can/turkpy.py)."""
    return bool(yol) and str(yol).lower().endswith(".tpy")


def tpy_calistir(kaynak: str, klasor=None, zaman_asimi: int = 30):
    """Türkçe Python'u ayrı bir süreçte çalıştırır (input() beklemez, `zaman_asimi` sn sonra durur). (çıktı, çıkış_kodu) döner."""
    import os
    import subprocess
    import sys
    import tempfile
    kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with tempfile.TemporaryDirectory() as t:
        dosya = os.path.join(t, "program.tpy")
        with open(dosya, "w", encoding="utf-8") as f:
            f.write(kaynak)
        env = dict(os.environ, PYTHONPATH=kok + os.pathsep + os.environ.get("PYTHONPATH", ""), PYTHONIOENCODING="utf-8")
        try:
            r = subprocess.run([sys.executable, "-m", "can", "py", dosya], capture_output=True, text=True, encoding="utf-8",
                               stdin=subprocess.DEVNULL, cwd=str(klasor) if klasor else None, env=env, timeout=zaman_asimi)
        except subprocess.TimeoutExpired:
            return f"HATA: program {zaman_asimi} saniyede bitmedi, durduruldu.\n", 1
        return (r.stdout or "") + (r.stderr or ""), r.returncode


def tur_dil(yol):
    """Dosya uzantısından Türkçe dil: .tpy -> "py", .tjs -> "js", .thtml -> "html"; yoksa None."""
    y = str(yol or "").lower()
    for uz, dil in ((".tpy", "py"), (".tjs", "js"), (".thtml", "html"), (".tcpp", "cpp"), (".trs", "rust"), (".tcs", "cs")):
        if y.endswith(uz):
            return dil
    return None


def tur_calistir(dil: str, kaynak: str, klasor=None, ad: str = "sayfa"):
    """Türkçe Python/JS çalıştırır ya da HTML'i çevirip dosyaya yazar. (çıktı, kod, açılacak_dosya|None) döner."""
    import os
    if dil == "py":
        if re.search(r"can\.turk(form|web)", kaynak):
            return tpy_baslat(kaynak, klasor)
        cikti, kod = tpy_calistir(kaynak, klasor)
        return cikti, kod, None
    if dil == "js":
        from .turkjs import js_calistir
        cikti, kod = js_calistir(kaynak, zaman_asimi=30)
        return cikti, kod, None
    if dil in ("cpp", "rust", "cs"):
        from .turkc import calistir
        cikti, kod = calistir(kaynak, dil)
        return cikti, kod, None
    if dil == "html":
        from .turkjs import html_cevir
        hedef = os.path.join(str(klasor or "."), ad + ".html")
        with open(hedef, "w", encoding="utf-8") as f:
            f.write(html_cevir(kaynak))
        return f"Yazıldı: {hedef}\nTarayıcıda açılıyor.\n", 0, hedef
    return "", 1, None


_SUREC = {"p": None}


def tpy_durdur():
    """Studio'dan başlatılan form/web uygulamasını (varsa) kapatır."""
    p = _SUREC.get("p")
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=3)
        except Exception:  # noqa: BLE001
            p.kill()
    _SUREC["p"] = None


def tpy_baslat(kaynak: str, klasor=None, bekleme: float = 1.5):
    """Form (can.turkform) ya da web (can.turkweb) uygulamasını arka planda başlatır; önceki açık olanı kapatır.
    İlk `bekleme` saniyedeki çıktıyı (adres/hata) döner. (çıktı, kod, None)."""
    import os
    import subprocess
    import sys
    import tempfile
    import time
    tpy_durdur()
    kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    d = tempfile.mkdtemp(prefix="can-tpy-")
    dosya = os.path.join(d, "program.tpy")
    log = os.path.join(d, "cikti.txt")
    with open(dosya, "w", encoding="utf-8") as f:
        f.write(kaynak)
    env = dict(os.environ, PYTHONPATH=kok + os.pathsep + os.environ.get("PYTHONPATH", ""), PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
    with open(log, "w", encoding="utf-8") as lg:
        p = subprocess.Popen([sys.executable, "-m", "can", "py", dosya], stdout=lg, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             cwd=str(klasor) if klasor else None, env=env)
    _SUREC["p"] = p
    t0 = time.time()
    while time.time() - t0 < bekleme and p.poll() is None:
        time.sleep(0.05)
    with open(log, encoding="utf-8", errors="replace") as f:
        cikti = f.read()
    if p.poll() is None:
        return cikti + "Uygulama çalışıyor (yeniden çalıştırınca ya da Studio kapanınca durur).\n", 0, None
    return cikti, p.returncode, None
