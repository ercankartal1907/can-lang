"""CAN ile pencereli program (2.18.2, karar 0128): `can pencere program.can`.

Program iki işlev tanımlar:
  fn arayuz(durum: metin): metin            pencerenin içeriğini satır satır anlatır
  fn olay(ad: metin, degerler: metin, durum: metin): metin    bir düğmeye/listeye basılınca yeni durumu verir
`durum` metin olarak programa aittir (başlangıçta ""). `degerler` "ad=değer&ad2=değer2" biçiminde, pencerenin girdi/alan/liste
kutularındaki o anki içeriktir (std/pencere.can içindeki girdi_al ile okunur). Her olayda program yeniden çalıştırılır, durumu
yalnızca `durum` taşır (can web ile aynı model: basit, her olay sınırlı sürede biter).
Tek işlevli biçim (2.18.17, karar 0142): arayuz yoksa olay hem görünümü hem de "DURUM:" ile başlayan son satırda yeni durumu verir;
ilk görünümü programın kendi yazdır çıktısıdır (examples/ornek_*.can).

Satır biçimi (alanlar | ile ayrılır; metinlerde | ve satır sonu olmamalı, std/pencere.can bunları temizler):
  baslik|Metin   yazi|Metin   girdi|ad|Etiket|ilk   alan|ad|Etiket|ilk   dugme|ad|Etiket   liste|ad|Etiket|a;b;c|seçili   ayirici|

Güvenlik: program yalnızca verilen izinlerle çalışır (varsayılan console.write); --allow ile artar.
`can pencere p.can --yaz` ilk görünümü yazar; `--tikla ad --deger k=v` bir olayı çalıştırıp yeni görünümü yazar (Tk gerektirmez)."""
from __future__ import annotations

import re
from pathlib import Path

from .bytecode import VM, compile_module
from .engine import run_program, try_lower
from .lower import TOPLEVEL
from .errors import CANError
from .sunucu import MARKER, MAX_STEPS, can_literal

TURLER = {"baslik": 1, "yazi": 1, "girdi": 3, "alan": 3, "dugme": 2, "liste": 4, "ayirici": 0, "tuval": 4, "zaman": 1, "klavye": 0}
MAX_WIDGETS = 200
DURUM_SATIRI = "\nDURUM:"
ADI = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,31}\Z")
RENK = re.compile(r"([A-Za-z]{3,20}|#[0-9a-fA-F]{6})\Z")
MAX_KOMUT = 2000
MIN_ZAMAN, MAX_ZAMAN = 50, 10000
# komut -> sayı sayısı (renk sayıdan sonra gelir; yazı komutunda renkten sonra metin)
KOMUTLAR = {"dikdortgen": 4, "daire": 3, "cizgi": 4, "yazi": 2}


def parse_canvas(text: str) -> list:
    """Tuval komutları ';' ile ayrılır: `dikdortgen x y gen yuk renk`, `daire x y r renk`, `cizgi x1 y1 x2 y2 renk`,
    `yazi x y renk metin...`. Sayılar tam sayı (-10000..10000), renk Tk renk adı ya da #rrggbb. Bozuk komut CANError verir."""
    out = []
    for raw in text.split(";"):
        raw = raw.strip()
        if not raw:
            continue
        parca = raw.split(None, KOMUTLAR.get(raw.split()[0], 0) + 2 if raw.split()[0] == "yazi" else 99)
        tur = parca[0]
        if tur not in KOMUTLAR:
            raise CANError(f"tuval: bilinmeyen komut '{tur}' (dikdortgen, daire, cizgi, yazi).")
        n = KOMUTLAR[tur]
        if len(parca) < 1 + n + 1:
            raise CANError(f"tuval: '{raw}' eksik.")
        try:
            sayilar = [int(x) for x in parca[1:1 + n]]
        except ValueError:
            raise CANError(f"tuval: sayı bekleniyor: '{raw}'") from None
        if any(abs(v) > 10000 for v in sayilar):
            raise CANError("tuval: sayılar -10000..10000 arasında olmalı.")
        renk = parca[1 + n]
        if tur != "yazi" and len(parca) != n + 2:
            raise CANError(f"tuval: '{raw}' fazla alan içeriyor.")
        if not RENK.match(renk):
            raise CANError(f"tuval: geçersiz renk '{renk}' (ad ya da #rrggbb).")
        item = {"komut": tur, "sayilar": sayilar, "renk": renk}
        if tur == "yazi":
            item["metin"] = parca[2 + n] if len(parca) > 2 + n else ""
        out.append(item)
        if len(out) > MAX_KOMUT:
            raise CANError("tuval: en çok 2000 komut olabilir.")
    return out


def parse_ui(text: str) -> list:
    """arayuz() çıktısını [{'tur':..., ...}] listesine çevirir; bozuk satır CANError verir."""
    out, adlar = [], set()
    for raw in text.splitlines():
        if not raw.strip():
            continue
        parca = raw.split("|")
        tur = parca[0].strip()
        if tur not in TURLER:
            raise CANError(f"arayuz: bilinmeyen öğe '{tur}' (baslik, yazi, girdi, alan, dugme, liste, ayirici).")
        alan = parca[1:]
        if len(alan) < TURLER[tur]:
            raise CANError(f"arayuz: '{tur}' satırı eksik: {raw}")
        w = {"tur": tur}
        if tur in ("baslik", "yazi"):
            w["metin"] = "|".join(alan)
        elif tur == "dugme":
            w["ad"], w["etiket"] = alan[0], alan[1]
        elif tur in ("girdi", "alan"):
            w["ad"], w["etiket"], w["ilk"] = alan[0], alan[1], "|".join(alan[2:])
        elif tur == "tuval":
            w["ad"] = alan[0]
            try:
                w["gen"], w["yuk"] = int(alan[1]), int(alan[2])
            except ValueError:
                raise CANError("tuval: genişlik ve yükseklik tam sayı olmalı.") from None
            if not (10 <= w["gen"] <= 1000 and 10 <= w["yuk"] <= 1000):
                raise CANError("tuval: boyut 10..1000 arasında olmalı.")
            w["komutlar"] = parse_canvas(";".join(alan[3:]))
        elif tur == "zaman":
            try:
                w["ms"] = int(alan[0])
            except ValueError:
                raise CANError("zaman: milisaniye tam sayı olmalı.") from None
            if not (MIN_ZAMAN <= w["ms"] <= MAX_ZAMAN):
                raise CANError(f"zaman: {MIN_ZAMAN}..{MAX_ZAMAN} ms arasında olmalı.")
        elif tur == "liste":
            w["ad"], w["etiket"] = alan[0], alan[1]
            w["ogeler"] = [o for o in alan[2].split(";") if o != ""]
            w["secili"] = alan[3] if len(alan) > 3 else ""
        if "ad" in w:
            if not ADI.match(w["ad"]):
                raise CANError(f"arayuz: geçersiz ad '{w['ad']}' (harf, rakam, _; en çok 32).")
            if w["tur"] != "dugme" and w["ad"] in adlar:
                raise CANError(f"arayuz: '{w['ad']}' adı iki kez kullanılmış.")
            adlar.add(w["ad"])
        out.append(w)
        if len(out) > MAX_WIDGETS:
            raise CANError("arayuz: en çok 200 öğe olabilir.")
    return out


_KACIS = {"%": "%25", "&": "%26", "=": "%3D", "+": "%2B", "\n": "%0A", "\r": "%0D"}


def _kac(s) -> str:
    """Yalnızca ayraç karakterlerini %XX yapar; Türkçe harfler olduğu gibi kalır (std/web.can url_coz bayt çözmez)."""
    return "".join(_KACIS.get(c, c) for c in str(s))


def islev_var(kaynak: str, ad: str) -> bool:
    return bool(re.search(rf"^\s*(fn|fonksiyon)\s+{ad}\s*\(", kaynak, re.M))


def tek_islevli_mi(kaynak: str) -> bool:
    """arayuz yok; olay görünümü ve DURUM: satırını birlikte veriyor."""
    return islev_var(kaynak, "olay") and not islev_var(kaynak, "arayuz") and DURUM_SATIRI.strip() in kaynak


def degerler_metni(degerler: dict) -> str:
    return "&".join(f"{_kac(k)}={_kac(v)}" for k, v in degerler.items())


class PencereProgram:
    def __init__(self, source: str, root, grants=frozenset({"console.write"}), sandbox=None):
        self.source, self.root, self.grants = source, Path(root), frozenset(grants)
        self.sandbox = sandbox or (self.root / ".can_sandbox")
        self.tek_islev = tek_islevli_mi(source)
        self._son = (None, "")                       # tek işlevli biçimde son olayın durumu ve görünümü

    # Her olayda programı baştan ayrıştırıp derlemek (std kütüphaneleriyle ~50 ms) zamanlayıcılı oyunlarda ağır olurdu (2.18.4):
    # iki program (arayuz çağıran / olay çağıran) bir kez derlenir, her olayda yalnızca bu derlenmiş kod yeniden çalışır.
    # Olay bilgileri `satır_oku()` ile gelir (kaynağa metin olarak gömülmez; tırnak/kaçış sorunu olmaz). Bu yüzden program console.read alır;
    # okuyucu gerçek klavyeye değil yalnızca bu bilgilere bağlıdır.
    _KUYRUK = {
        "ilk": "",
        "arayuz": 'let _a0 = satır_oku()\nyazdır(arayuz(_a0))\n',
        "olay": 'let _a0 = satır_oku()\nlet _a1 = satır_oku()\nlet _a2 = satır_oku()\nyazdır(olay(_a0, _a1, _a2))\n',
    }

    def _derle(self, tur: str):
        onbellek = self.__dict__.setdefault("_onbellek", {})
        if tur not in onbellek:
            program = self.source + (f"\nyazdır({can_literal(MARKER)})\n" + self._KUYRUK[tur] if self._KUYRUK[tur] else "")
            try:
                modul = try_lower(program, self.root)
            except CANError:
                raise
            except Exception as exc:
                raise CANError(str(exc)) from exc
            onbellek[tur] = (program, compile_module(modul) if modul is not None else None)
        return onbellek[tur]

    def _calistir(self, tur: str, args: list) -> str:
        satirlar = []
        program, derlenmis = self._derle(tur)
        okuyucu = iter(args).__next__
        izinler = self.grants | {"console.read"}
        try:
            if derlenmis is not None:
                VM(derlenmis, granted=izinler, output=satirlar.append, sandbox=str(self.sandbox), reader=okuyucu,
                   max_steps=MAX_STEPS).call(TOPLEVEL, [])
            else:  # VM alt kümesinin dışındaysa yorumlayıcı (her seferinde yeniden ayrıştırır)
                run_program(program, grants=izinler, sandbox=str(self.sandbox), root=self.root, output=satirlar.append,
                            reader=okuyucu, max_steps=MAX_STEPS, engine="interp")
        except CANError:
            raise
        except Exception as exc:  # çalışma zamanı hataları (ör. sayıya çevrilemeyen girdi) pencereyi çökertmesin
            raise CANError(str(exc)) from exc
        metin = "\n".join(str(l) for l in satirlar)
        if not self._KUYRUK[tur]:
            return metin
        if MARKER not in metin:
            raise CANError("Program yanıt üretmedi (fn arayuz ve fn olay tanımlı mı?).")
        return metin.split(MARKER, 1)[1].lstrip("\n")

    def _tek_olay(self, ad: str, degerler: str, durum: str) -> tuple:
        gorunum, isaret, yeni = ("\n" + self._calistir("olay", [ad, degerler, durum])).rpartition(DURUM_SATIRI)
        if not isaret:
            raise CANError("olay yanıtında DURUM: satırı yok.")
        return yeni, gorunum

    def arayuz(self, durum: str = "") -> list:
        if not self.tek_islev:
            return parse_ui(self._calistir("arayuz", [durum]))
        if durum == self._son[0]:
            return parse_ui(self._son[1])
        if durum == "":
            ilk = "\n" + self._calistir("ilk", [])
            return parse_ui(ilk.rpartition(DURUM_SATIRI)[0] if DURUM_SATIRI in ilk else ilk)
        return parse_ui(self._tek_olay("ciz", "", durum)[1])

    def olay(self, ad: str, degerler: dict, durum: str = "") -> str:
        if not ADI.match(ad):
            raise CANError("olay adı geçersiz.")
        if self.tek_islev:
            self._son = self._tek_olay(ad, degerler_metni(degerler), durum)
            return self._son[0]
        return self._calistir("olay", [ad, degerler_metni(degerler), durum])


def yazdir_ui(widgets: list) -> str:
    satir = []
    for w in widgets:
        t = w["tur"]
        if t in ("baslik", "yazi"):
            satir.append(f"[{t}] {w['metin']}")
        elif t == "dugme":
            satir.append(f"[düğme {w['ad']}] {w['etiket']}")
        elif t in ("girdi", "alan"):
            satir.append(f"[{t} {w['ad']}] {w['etiket']}: {w['ilk']}")
        elif t == "liste":
            satir.append(f"[liste {w['ad']}] {w['etiket']}: {', '.join(w['ogeler'])} (seçili: {w['secili']})")
        elif t == "tuval":
            satir.append(f"[tuval {w['ad']} {w['gen']}x{w['yuk']}] {len(w['komutlar'])} komut: " + "; ".join(
                " ".join([c["komut"], *map(str, c["sayilar"]), c["renk"]] + ([c["metin"]] if "metin" in c else [])) for c in w["komutlar"][:6]))
        elif t == "zaman":
            satir.append(f"[zaman] her {w['ms']} ms olay('tik')")
        elif t == "klavye":
            satir.append("[klavye] tuşlar olay('tus', tus=...)")
        else:
            satir.append("-" * 20)
    return "\n".join(satir)


def imza(widgets: list) -> list:
    return [(w["tur"], w.get("ad", ""), w.get("gen"), w.get("yuk"), w.get("ms")) for w in widgets]


def tuval_ciz(canvas, komutlar: list) -> None:  # pragma: no cover - Tk gerektirir
    canvas.delete("all")
    for c in komutlar:
        n, renk = c["sayilar"], c["renk"]
        if c["komut"] == "dikdortgen":
            canvas.create_rectangle(n[0], n[1], n[0] + n[2], n[1] + n[3], fill=renk, outline=renk)
        elif c["komut"] == "daire":
            canvas.create_oval(n[0] - n[2], n[1] - n[2], n[0] + n[2], n[1] + n[2], fill=renk, outline=renk)
        elif c["komut"] == "cizgi":
            canvas.create_line(n[0], n[1], n[2], n[3], fill=renk, width=2)
        else:
            canvas.create_text(n[0], n[1], text=c.get("metin", ""), fill=renk, anchor="nw")


def run_tk(program: PencereProgram, baslik: str, parent=None) -> int:  # pragma: no cover - Tk gerektirir
    """Pencereyi açar. parent verilirse (CAN Studio) ayrı bir üst pencere olarak açılır ve ana döngüye dokunmaz.
    Öğeler aynı kaldıkça (yalnızca yazı/tuval değişiyorsa) pencere yeniden kurulmaz: titreme ve bellek harcaması olmasın."""
    import tkinter as tk
    from tkinter import ttk
    kok = tk.Toplevel(parent) if parent is not None else tk.Tk()
    kok.title(baslik)
    from .studio_core import TEMA
    kok.configure(bg=TEMA["zemin"])
    stil = ttk.Style(kok)
    try:
        stil.theme_use("clam")
    except tk.TclError:
        pass
    stil.configure(".", background=TEMA["zemin"], foreground=TEMA["yazi"], fieldbackground=TEMA["panel"])
    stil.configure("TButton", background=TEMA["vurgu"], foreground=TEMA["vurgu_yazi"], padding=6, borderwidth=0)
    stil.map("TButton", background=[("active", "#ffa650")])
    stil.configure("TEntry", insertcolor=TEMA["yazi"])
    durum = {"v": "", "imza": None, "etiketler": [], "tuvaller": [], "zaman": None, "kapali": False}
    cerceve = ttk.Frame(kok, padding=12)
    cerceve.pack(fill="both", expand=True)
    kutular = {}

    def topla():
        v = {}
        for ad, (tur, nesne) in kutular.items():
            v[ad] = nesne.get("1.0", "end-1c") if tur == "alan" else nesne.get()
        return v

    def olay(ad, ekstra=None):
        if durum["kapali"]:
            return
        v = topla()
        v.update(ekstra or {})
        try:
            durum["v"] = program.olay(ad, v, durum["v"])
        except CANError as exc:
            hata(str(exc))
            return
        ciz()

    def hata(mesaj):
        durum["zaman"] = None
        for c in cerceve.winfo_children():
            c.destroy()
        durum["imza"] = None
        ttk.Label(cerceve, text=f"CAN hatası: {mesaj}", foreground="red", wraplength=420).pack()

    def kur(widgets, eski):
        for c in cerceve.winfo_children():
            c.destroy()
        kutular.clear()
        durum["etiketler"], durum["tuvaller"], durum["zaman"] = [], [], None
        for w in widgets:
            t = w["tur"]
            if t == "baslik":
                durum["etiketler"].append(ttk.Label(cerceve, text=w["metin"], font=("TkDefaultFont", 14, "bold")))
                durum["etiketler"][-1].pack(anchor="w", pady=(0, 6))
            elif t == "yazi":
                durum["etiketler"].append(ttk.Label(cerceve, text=w["metin"], wraplength=480, justify="left"))
                durum["etiketler"][-1].pack(anchor="w")
            elif t == "ayirici":
                ttk.Separator(cerceve).pack(fill="x", pady=6)
            elif t == "dugme":
                ttk.Button(cerceve, text=w["etiket"], command=lambda a=w["ad"]: olay(a)).pack(anchor="w", pady=2)
            elif t == "girdi":
                ttk.Label(cerceve, text=w["etiket"]).pack(anchor="w")
                e = ttk.Entry(cerceve, width=48)
                e.insert(0, eski.get(w["ad"], w["ilk"]))
                e.pack(anchor="w", pady=(0, 4))
                kutular[w["ad"]] = ("girdi", e)
            elif t == "alan":
                ttk.Label(cerceve, text=w["etiket"]).pack(anchor="w")
                a = tk.Text(cerceve, width=48, height=6, bg=TEMA["panel"], fg=TEMA["yazi"], insertbackground=TEMA["yazi"])
                a.insert("1.0", eski.get(w["ad"], w["ilk"]))
                a.pack(anchor="w", pady=(0, 4))
                kutular[w["ad"]] = ("alan", a)
            elif t == "liste":
                ttk.Label(cerceve, text=w["etiket"]).pack(anchor="w")
                c = ttk.Combobox(cerceve, values=w["ogeler"], state="readonly", width=45)
                c.set(eski.get(w["ad"], w["secili"]))
                c.pack(anchor="w", pady=(0, 4))
                kutular[w["ad"]] = ("liste", c)
            elif t == "tuval":
                cv = tk.Canvas(cerceve, width=w["gen"], height=w["yuk"], bg="white", highlightthickness=1, highlightbackground=TEMA["vurgu"])
                cv.pack(anchor="w", pady=4)
                cv.bind("<Button-1>", lambda ev, a=w["ad"]: olay(a, {"x": str(ev.x), "y": str(ev.y)}))
                durum["tuvaller"].append(cv)
            elif t == "klavye":
                kok.bind("<Key>", lambda ev: olay("tus", {"tus": ev.keysym}))
                kok.focus_set()
        zaman = [w for w in widgets if w["tur"] == "zaman"]
        if zaman:
            durum["zaman"] = zaman[0]["ms"]

    def doldur(widgets):
        """Öğeler aynıyken yalnızca yazı ve tuval içeriğini günceller."""
        e = t = 0
        for w in widgets:
            if w["tur"] in ("baslik", "yazi"):
                durum["etiketler"][e].config(text=w["metin"])
                e += 1
            elif w["tur"] == "tuval":
                tuval_ciz(durum["tuvaller"][t], w["komutlar"])
                t += 1

    def ciz():
        eski = topla()
        try:
            widgets = program.arayuz(durum["v"])
        except CANError as exc:
            hata(str(exc))
            return
        sig = imza(widgets)
        if sig != durum["imza"]:
            kur(widgets, eski)
            durum["imza"] = sig
        doldur(widgets)
        if durum["zaman"] and not durum.get("dongu"):
            durum["dongu"] = True  # tek bir zamanlayıcı döngüsü: öğeler yeniden kurulsa da çoğalmaz
            kok.after(durum["zaman"], tik)

    def tik():
        if durum["kapali"] or durum["zaman"] is None:
            durum["dongu"] = False
            return
        olay("tik")
        if durum["zaman"] is not None and not durum["kapali"]:
            kok.after(durum["zaman"], tik)
        else:
            durum["dongu"] = False

    def kapat():
        durum["kapali"] = True
        kok.destroy()

    kok.protocol("WM_DELETE_WINDOW", kapat)
    ciz()
    if parent is None:
        kok.mainloop()
    return 0


def main(argv: list) -> int:
    import argparse
    p = argparse.ArgumentParser(prog="can pencere")
    p.add_argument("program", help="fn arayuz ve fn olay (ya da tek başına fn olay) içeren .can dosyası")
    p.add_argument("--allow", default="", help="programa verilecek izinler (virgülle)")
    p.add_argument("--yaz", action="store_true", help="pencereyi açmadan ilk görünümü yazar")
    p.add_argument("--tikla", default="", help="pencereyi açmadan bu adlı olayı çalıştırır ve yeni görünümü yazar")
    p.add_argument("--deger", action="append", default=[], help="--tikla için girdi değeri: ad=değer (birden çok kez verilebilir)")
    p.add_argument("--durum", default="", help="--tikla için başlangıç durumu")
    a = p.parse_args(argv)
    yol = Path(a.program)
    try:
        prog = PencereProgram(yol.read_text(encoding="utf-8"), yol.resolve().parent,
                              frozenset({"console.write"}) | frozenset(x.strip() for x in a.allow.split(",") if x.strip()))
        if a.yaz or a.tikla:
            durum = a.durum
            if a.tikla:
                v = dict(d.split("=", 1) for d in a.deger if "=" in d)
                durum = prog.olay(a.tikla, v, durum)
                print(f"durum: {durum!r}")
            print(yazdir_ui(prog.arayuz(durum)))
            return 0
        try:
            import tkinter  # noqa: F401
        except ImportError:
            print("Bu bilgisayarda tkinter yok; pencere açılamıyor. Görünümü görmek için --yaz kullan.")
            return 1
        return run_tk(prog, yol.stem)
    except (OSError, CANError) as exc:
        print(f"Pencere programı çalışmadı: {exc}")
        return 1
