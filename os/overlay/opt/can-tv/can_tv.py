#!/usr/bin/env python3
"""CAN TV: M3U/M3U8 listelerini ya da yayın bağlantılarını açan hafif IPTV oynatıcı.
Liste bellekte tutulur (diske kopyalanmaz); oynatıcı (mpv) ancak bir kanala basınca açılır, pencere kapanınca RAM'i bırakır."""
import queue, sys, threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import iptv, oynatici

BG, KUTU, CERCEVE, VURGU, SOLUK, YAZI = "#0f1220", "#171b2e", "#232842", "#ff8c24", "#98a0b8", "#e8ebf5"
TUMU, FAV = "Tümü", "★ Favoriler"


def yazi_tipi():
    try:
        import tkinter.font as tkf
        for f in ("Inter", "Noto Sans", "DejaVu Sans"):
            if f in tkf.families(): return f
    except Exception: pass
    return "DejaVu Sans"


class Uygulama:
    def __init__(self, kok, depo=None, oynatici_=None):
        self.kok, self.depo = kok, depo or iptv.Depo()
        self.q = queue.Queue()
        self.oyn = oynatici_ or oynatici.Oynatici(hata_cb=lambda m: self.q.put(("durum", m)))
        self.kanallar, self.gorunen, self.tur, self.ara_id = [], [], "", None
        kok.option_add("*highlightThickness", 0); kok.option_add("*Button.borderWidth", 0)
        try:
            self._simge = tk.PhotoImage(file="/usr/share/icons/hicolor/256x256/apps/canos.png"); kok.iconphoto(True, self._simge)
        except tk.TclError: pass
        kok.title("CAN TV"); kok.geometry("760x560"); kok.minsize(560, 400); kok.configure(bg=BG)
        f = yazi_tipi()
        st = ttk.Style(kok); st.theme_use("clam")
        st.configure("TCombobox", fieldbackground=KUTU, background=CERCEVE, foreground=YAZI, arrowcolor=VURGU, bordercolor=CERCEVE, lightcolor=KUTU, darkcolor=KUTU, relief="flat", padding=5)
        st.map("TCombobox", fieldbackground=[("readonly", KUTU)], foreground=[("readonly", YAZI)])
        kok.option_add("*TCombobox*Listbox*Background", KUTU); kok.option_add("*TCombobox*Listbox*Foreground", YAZI)
        ust = tk.Frame(kok, bg=BG); ust.pack(fill="x", padx=10, pady=(10, 4))
        self.kaynak_cb = ttk.Combobox(ust, state="readonly", width=24, font=(f, 10)); self.kaynak_cb.pack(side="left")
        self.kaynak_cb.bind("<<ComboboxSelected>>", lambda e: self.kaynak_ac(self.kaynak_cb.current()))
        for yazi, komut in (("+ Link", self.link_ekle), ("+ Dosya", self.dosya_ekle), ("Yenile", self.yenile), ("Sil", self.kaynak_sil)):
            tk.Button(ust, text=yazi, command=komut, bg=CERCEVE, fg=YAZI, activebackground=VURGU, activeforeground=BG,
                      relief="flat", bd=0, padx=10, pady=3, font=(f, 10)).pack(side="left", padx=(6, 0))
        ara = tk.Frame(kok, bg=BG); ara.pack(fill="x", padx=10, pady=4)
        self.ara_var = tk.StringVar(); self.ara_var.trace_add("write", lambda *a: self.gecikmeli_suz())
        self.ara_e = tk.Entry(ara, textvariable=self.ara_var, bg=KUTU, fg=YAZI, insertbackground=VURGU, relief="flat", font=(f, 11))
        self.ara_e.pack(side="left", fill="x", expand=True, ipady=4)
        self.grup_cb = ttk.Combobox(ara, state="readonly", width=22, font=(f, 10), values=[TUMU]); self.grup_cb.set(TUMU)
        self.grup_cb.pack(side="left", padx=(8, 0)); self.grup_cb.bind("<<ComboboxSelected>>", lambda e: self.suz())
        orta = tk.Frame(kok, bg=BG); orta.pack(fill="both", expand=True, padx=10, pady=4)
        self.lb = tk.Listbox(orta, bg=KUTU, fg=YAZI, selectbackground=VURGU, selectforeground=BG, activestyle="none",
                             relief="flat", highlightthickness=0, font=(f, 11), exportselection=False)
        kay = tk.Scrollbar(orta, command=self.lb.yview, bg=CERCEVE, troughcolor=BG, relief="flat"); self.lb.config(yscrollcommand=kay.set)
        kay.pack(side="right", fill="y"); self.lb.pack(side="left", fill="both", expand=True)
        self.lb.bind("<Double-Button-1>", lambda e: self.oynat()); self.lb.bind("<Return>", lambda e: self.oynat())
        alt = tk.Frame(kok, bg=BG); alt.pack(fill="x", padx=10, pady=(4, 10))
        self.durum = tk.Label(alt, text="", bg=BG, fg=SOLUK, anchor="w", font=(f, 10)); self.durum.pack(side="left", fill="x", expand=True)
        for yazi, komut in (("★ Favori", self.favori), ("■ Kapat", self.kapat), ("▶ Oynat", self.oynat)):
            ana = "Oynat" in yazi
            tk.Button(alt, text=yazi, command=komut, bg=VURGU if ana else CERCEVE, fg=BG if ana else YAZI,
                      activebackground=VURGU, activeforeground=BG, relief="flat", bd=0, padx=12, pady=4,
                      font=(f, 10, "bold")).pack(side="right", padx=(6, 0))
        kok.bind("<Control-f>", lambda e: (self.ara_e.focus_set(), "break")[1])
        kok.protocol("WM_DELETE_WINDOW", self.cik)
        self.kaynak_listesi_yenile()
        if self.depo.kaynaklar:
            self.kaynak_ac(min(self.depo.veri.get("son", 0), len(self.depo.kaynaklar) - 1))
        else:
            self.durum_yaz("Başlamak için '+ Link' ya da '+ Dosya' ile M3U/M3U8 listeni ekle.")
        self.kok.after(150, self.kuyruk)

    def durum_yaz(self, m): self.durum.config(text=m)

    def kuyruk(self):
        try:
            while True:
                tur, *a = self.q.get_nowait()
                if tur == "durum": self.durum_yaz(a[0])
                elif tur == "yuklendi": self.yuklendi(*a)
                elif tur == "ac": self.kaynak_ac(self.depo.ekle(*a))
        except queue.Empty:
            pass
        self.kok.after(150, self.kuyruk)

    def kaynak_listesi_yenile(self, sec=None):
        self.kaynak_cb["values"] = [k["ad"] for k in self.depo.kaynaklar]
        if sec is not None and self.depo.kaynaklar: self.kaynak_cb.current(sec)
        elif not self.depo.kaynaklar: self.kaynak_cb.set("")

    def kaynak_ac(self, i):
        if not (0 <= i < len(self.depo.kaynaklar)): return
        self.depo.veri["son"] = i
        self.kaynak_listesi_yenile(i)
        k = self.depo.kaynaklar[i]
        self.durum_yaz("Yükleniyor: %s ..." % iptv.sunucu(k["kaynak"]))
        def is_():
            try: self.q.put(("yuklendi", i, *iptv.yukle(k["kaynak"])))
            except iptv.IptvHata as e: self.q.put(("durum", str(e)))
        threading.Thread(target=is_, daemon=True).start()

    def yuklendi(self, i, tur, kanallar):
        if i != self.depo.veri.get("son"): return
        self.tur, self.kanallar = tur, kanallar
        gr = sorted({k.grup for k in kanallar if k.grup})
        self.grup_cb["values"] = [TUMU, FAV] + gr; self.grup_cb.set(TUMU); self.ara_var.set("")
        self.suz()
        self.durum_yaz("%d kanal." % len(kanallar) if tur == "liste" else "Tek yayın; ▶ Oynat'a bas.")
        if tur == "yayin": self.lb.selection_set(0)

    def link_ekle(self):
        d = tk.Toplevel(self.kok); d.title("Link ekle"); d.configure(bg=BG); d.transient(self.kok); d.resizable(False, False)
        tk.Label(d, text="M3U/M3U8 liste bağlantısı ya da yayın bağlantısı:", bg=BG, fg=YAZI).pack(anchor="w", padx=12, pady=(12, 2))
        e = tk.Entry(d, width=60, bg=KUTU, fg=YAZI, insertbackground=VURGU, relief="flat"); e.pack(padx=12, ipady=4); e.focus_set()
        tk.Label(d, text="Ad (boş bırakılabilir):", bg=BG, fg=SOLUK).pack(anchor="w", padx=12, pady=(8, 2))
        a = tk.Entry(d, width=60, bg=KUTU, fg=YAZI, insertbackground=VURGU, relief="flat"); a.pack(padx=12, ipady=4)
        def tamam(_=None):
            link, ad = e.get().strip(), a.get().strip(); d.destroy()
            if link: self.ekle_ve_ac(link, ad)
        tk.Button(d, text="Ekle", command=tamam, bg=VURGU, fg=BG, relief="flat", padx=14, pady=3).pack(pady=12)
        d.bind("<Return>", tamam); d.bind("<Escape>", lambda ev: d.destroy())

    def dosya_ekle(self):
        yol = filedialog.askopenfilename(title="M3U / M3U8 listesi seç", filetypes=[("Liste", "*.m3u *.m3u8 *.txt"), ("Hepsi", "*")])
        if yol: self.ekle_ve_ac(yol)

    def ekle_ve_ac(self, kaynak, ad=""):
        """Önce açılıp açılmadığını dener; çalışıyorsa kaydeder ve açar (bozuk bağlantı listeye girmez)."""
        def is_():
            try:
                iptv.yukle(kaynak)
                self.q.put(("ac", kaynak, ad))
            except iptv.IptvHata as e:
                self.q.put(("durum", str(e)))
        self.durum_yaz("Kontrol ediliyor ...")
        threading.Thread(target=is_, daemon=True).start()

    def yenile(self): self.kaynak_ac(self.kaynak_cb.current())

    def kaynak_sil(self):
        i = self.kaynak_cb.current()
        if i < 0 or not messagebox.askyesno("CAN TV", "'%s' kaynağı listeden kaldırılsın mı?" % self.depo.kaynaklar[i]["ad"]): return
        self.depo.sil(i); self.kanallar = []; self.lb.delete(0, "end"); self.gorunen = []
        self.kaynak_listesi_yenile()
        if self.depo.kaynaklar: self.kaynak_ac(0)

    def gecikmeli_suz(self):
        if self.ara_id: self.kok.after_cancel(self.ara_id)
        self.ara_id = self.kok.after(200, self.suz)

    def suz(self):
        t, g = self.ara_var.get().strip().lower(), self.grup_cb.get()
        self.gorunen = [k for k in self.kanallar
                        if (not t or t in k.ad.lower()) and (g == TUMU or (g == FAV and self.depo.favori_mi(k)) or k.grup == g)]
        self.lb.delete(0, "end")
        if self.gorunen:
            self.lb.insert("end", *[("★ " if self.depo.favori_mi(k) else "") + k.ad for k in self.gorunen])

    def secili(self):
        s = self.lb.curselection()
        return self.gorunen[s[0]] if s else None

    def oynat(self):
        k = self.secili()
        if not k: self.durum_yaz("Önce bir kanal seç."); return
        if not self.oyn.mpv_var_mi(): self.durum_yaz("Oynatıcı (mpv) kurulu değil."); return
        self.durum_yaz("Açılıyor: %s" % k.ad)
        def is_():
            try:
                self.oyn.oynat(k); self.q.put(("durum", "Oynuyor: %s   (tam ekran: f, ses: 9/0, kapat: q)" % k.ad))
            except iptv.IptvHata as e: self.q.put(("durum", str(e)))
        threading.Thread(target=is_, daemon=True).start()

    def favori(self):
        k = self.secili()
        if not k: return
        s = self.lb.curselection()[0]
        self.depo.favori_degistir(k); self.suz()
        if self.lb.size(): self.lb.selection_set(min(s, self.lb.size() - 1))

    def kapat(self): self.oyn.durdur(); self.durum_yaz("Oynatıcı kapatıldı.")

    def cik(self):
        self.oyn.durdur(); self.depo.kaydet(); self.kok.destroy()


def main(argv):
    kok = tk.Tk()
    u = Uygulama(kok)
    if len(argv) > 1:
        u.ekle_ve_ac(argv[1])
    kok.mainloop()


if __name__ == "__main__":
    main(sys.argv)
