"""Türkçe form (masaüstü pencere) uygulamaları (karar 0136): tkinter üzerine ince Türkçe katman.
Türkçe Python (.tpy) içinden:  şuradan can.turkform içe_aktar Pencere, Etiket, Düğme, Girdi, mesaj_göster
Tkinter gerekir (çoğu Python kurulumunda vardır; CAN OS'ta python3-tk). Türkçe adlar yöntemler/sınıflardır, çeviri gerekmez."""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# Tema: CAN Studio ile aynı koyu tema + turuncu vurgu
ZEMIN, YAZI, VURGU, VURGU_YAZI, PANEL = "#1b1b22", "#ececf1", "#ff8c24", "#1b1b22", "#2a2a35"


_INGILIZCE = {"text": "metin", "command": "komut", "width": "genişlik", "height": "yükseklik", "side": "yan", "fill": "doldur",
              "expand": "genişlet", "padx": "boşluk_x", "pady": "boşluk_y", "row": "satır", "column": "sütun"}


def _iki_dilli(f):
    """Türkçe adlı argümanların yanında tkinter'in İngilizce adlarını da kabul eder (çevirici ya da alışkanlık fark etmez)."""
    import functools

    @functools.wraps(f)
    def sar(*a, **k):
        for en, tr in _INGILIZCE.items():
            if en in k and tr not in k:
                k[tr] = k.pop(en)
        return f(*a, **k)
    return sar


def _dillendir(sinif):
    for ad, deger in list(vars(sinif).items()):
        if callable(deger) and not ad.startswith("__") or ad == "__init__":
            setattr(sinif, ad, _iki_dilli(deger))
    return sinif


@_dillendir
class _Ortak:
    """Her bileşende ortak Türkçe yöntemler."""

    def yerleştir(self, yan="üst", doldur=None, genişlet=False, boşluk_x=4, boşluk_y=4):
        yan_ = {"üst": "top", "alt": "bottom", "sol": "left", "sağ": "right", "top": "top", "bottom": "bottom", "left": "left", "right": "right"}[yan]
        dol = {None: "none", "x": "x", "y": "y", "hepsi": "both", "both": "both", "none": "none"}[doldur]
        self.pack(side=yan_, fill=dol, expand=genişlet, padx=boşluk_x, pady=boşluk_y)
        return self

    def ızgara(self, satır=0, sütun=0, genişlik_sütun=1, yükseklik_satır=1, boşluk_x=4, boşluk_y=4):
        self.grid(row=satır, column=sütun, columnspan=genişlik_sütun, rowspan=yükseklik_satır, padx=boşluk_x, pady=boşluk_y, sticky="nsew")
        return self

    def yapılandır(self, **ayar):
        self.configure(**{{"metin": "text", "genişlik": "width", "yükseklik": "height"}.get(k, k): v for k, v in ayar.items()})
        return self

    def gizle(self):
        self.pack_forget()

    def devre_dışı(self, evet=True):
        self.configure(state="disabled" if evet else "normal")


@_dillendir
class Pencere(tk.Tk):
    def __init__(self, başlık="CAN", genişlik=480, yükseklik=360):
        super().__init__()
        self.title(başlık)
        self.geometry(f"{genişlik}x{yükseklik}")
        self.configure(bg=ZEMIN)

    def başlık_koy(self, başlık):
        self.title(başlık)

    def çalıştır(self):
        self.mainloop()

    def kapat(self):
        self.destroy()

    def sonra(self, ms, işlev):
        """`ms` milisaniye sonra işlevi çağırır (zamanlayıcı)."""
        return self.after(ms, işlev)

    def tuş_bağla(self, tuş, işlev):
        self.bind(tuş, lambda olay: işlev())


@_dillendir
class Çerçeve(_Ortak, tk.Frame):
    def __init__(self, ana, **a):
        super().__init__(ana, bg=ZEMIN, **a)


@_dillendir
class Etiket(_Ortak, tk.Label):
    def __init__(self, ana, metin="", yazı_boyutu=11, **a):
        super().__init__(ana, text=metin, bg=ZEMIN, fg=YAZI, font=("sans-serif", yazı_boyutu), **a)

    def metin_koy(self, metin):
        self.configure(text=metin)


@_dillendir
class Düğme(_Ortak, tk.Button):
    def __init__(self, ana, metin="", komut=None, **a):
        super().__init__(ana, text=metin, command=komut, bg=VURGU, fg=VURGU_YAZI, activebackground="#ffa650", relief="flat", padx=10, pady=4, **a)


@_dillendir
class Girdi(_Ortak, tk.Entry):
    def __init__(self, ana, genişlik=24, **a):
        super().__init__(ana, width=genişlik, bg=PANEL, fg=YAZI, insertbackground=YAZI, relief="flat", **a)

    def oku(self):
        return self.get()

    def yaz(self, metin):
        self.delete(0, "end")
        self.insert(0, metin)

    def temizle(self):
        self.delete(0, "end")


@_dillendir
class MetinKutusu(_Ortak, tk.Text):
    def __init__(self, ana, genişlik=40, yükseklik=10, **a):
        super().__init__(ana, width=genişlik, height=yükseklik, bg=PANEL, fg=YAZI, insertbackground=YAZI, relief="flat", **a)

    def oku(self):
        return self.get("1.0", "end-1c")

    def yaz(self, metin):
        self.delete("1.0", "end")
        self.insert("1.0", metin)

    def ekle(self, metin):
        self.insert("end", metin)

    def temizle(self):
        self.delete("1.0", "end")


@_dillendir
class ListeKutusu(_Ortak, tk.Listbox):
    def __init__(self, ana, genişlik=30, yükseklik=8, **a):
        super().__init__(ana, width=genişlik, height=yükseklik, bg=PANEL, fg=YAZI, selectbackground=VURGU, selectforeground=VURGU_YAZI, relief="flat", **a)

    def ekle(self, metin):
        self.insert("end", metin)

    def seçili(self):
        i = self.curselection()
        return self.get(i[0]) if i else None

    def temizle(self):
        self.delete(0, "end")


@_dillendir
class İşaretKutusu(_Ortak, tk.Checkbutton):
    def __init__(self, ana, metin="", **a):
        self.değişken = tk.BooleanVar()
        super().__init__(ana, text=metin, variable=self.değişken, bg=ZEMIN, fg=YAZI, selectcolor=PANEL, activebackground=ZEMIN, **a)

    def işaretli_mi(self):
        return bool(self.değişken.get())


@_dillendir
class Tuval(_Ortak, tk.Canvas):
    def __init__(self, ana, genişlik=300, yükseklik=200, **a):
        super().__init__(ana, width=genişlik, height=yükseklik, bg=PANEL, highlightthickness=0, **a)

    def dikdörtgen(self, x1, y1, x2, y2, renk="turuncu"):
        return self.create_rectangle(x1, y1, x2, y2, fill=_renk(renk), outline="")

    def daire(self, x, y, yarıçap, renk="turuncu"):
        return self.create_oval(x - yarıçap, y - yarıçap, x + yarıçap, y + yarıçap, fill=_renk(renk), outline="")

    def çizgi(self, x1, y1, x2, y2, renk="beyaz", kalınlık=2):
        return self.create_line(x1, y1, x2, y2, fill=_renk(renk), width=kalınlık)

    def yazı(self, x, y, metin, renk="beyaz", boyut=12):
        return self.create_text(x, y, text=metin, fill=_renk(renk), font=("sans-serif", boyut))

    def temizle(self):
        self.delete("all")


_RENKLER = {"kırmızı": "red", "mavi": "blue", "yeşil": "green", "sarı": "yellow", "siyah": "black", "beyaz": "white",
            "gri": "gray", "turuncu": "#ff8c24", "mor": "purple", "pembe": "pink"}


def _renk(ad):
    return _RENKLER.get(ad, ad)


def mesaj_göster(başlık, mesaj):
    messagebox.showinfo(başlık, mesaj)


def hata_göster(başlık, mesaj):
    messagebox.showerror(başlık, mesaj)


def evet_hayır_sor(başlık, soru) -> bool:
    return messagebox.askyesno(başlık, soru, icon="question")


def dosya_seç(başlık="Dosya seç"):
    """Seçilen dosyanın yolunu verir; vazgeçilirse boş metin."""
    return filedialog.askopenfilename(title=başlık) or ""


def dosya_kaydet_seç(başlık="Kaydet"):
    return filedialog.asksaveasfilename(title=başlık) or ""
