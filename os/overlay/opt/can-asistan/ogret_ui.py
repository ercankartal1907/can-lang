"""CAN'a Öğret penceresi (Tk). Mantık ogret.py'de; burada yalnız ekran."""
import threading
import tkinter as tk
from tkinter import messagebox

import ogret

ADLAR = {"Soru ve cevap": "soru_cevap", "Düzeltme (CAN yanlış bildi)": "duzeltme", "CAN kodu örneği": "kod"}


def ac(root, depo, dogrula, renk, bitti=None):
    BG, KUTU, YAZI, SOLUK, VURGU = renk
    w = tk.Toplevel(root); w.title("CAN'a Öğret"); w.configure(bg=BG); w.geometry("560x520")
    def et(t, **k): return tk.Label(w, text=t, bg=BG, fg=k.pop("fg", YAZI), anchor="w", justify="left", wraplength=520, **k)
    ortak = bool(ogret.ayar().get("sunucu"))     # ana beyin adresi yoksa paylaşım hiç gösterilmez
    et("CAN'a bir şey öğret. Öğrettiğin hemen bu bilgisayarda işe yarar" + ("; internet yoksa bekler." if ortak else " ve bu bilgisayardan çıkmaz."), fg=SOLUK).pack(fill="x", padx=12, pady=(10, 4))
    tur = tk.StringVar(value="Soru ve cevap")
    om = tk.OptionMenu(w, tur, *ADLAR); om.pack(anchor="w", padx=12)
    om.configure(bg=KUTU, fg=YAZI, activebackground=KUTU, activeforeground=VURGU, bd=0, highlightthickness=0, relief="flat")
    om["menu"].configure(bg=KUTU, fg=YAZI, activebackground=VURGU, activeforeground="#111", bd=0)
    et("Soru / ne zaman:").pack(fill="x", padx=12, pady=(8, 0))
    s = tk.Text(w, height=3, bg=KUTU, fg=YAZI, insertbackground=YAZI, bd=0, wrap="word"); s.pack(fill="x", padx=12)
    et("Doğru cevap / doğru kod:").pack(fill="x", padx=12, pady=(8, 0))
    c = tk.Text(w, height=8, bg=KUTU, fg=YAZI, insertbackground=YAZI, bd=0, wrap="word"); c.pack(fill="both", expand=True, padx=12)
    paylas = tk.IntVar(value=0)
    if ortak: tk.Checkbutton(w, text="Ana beyinle paylaş: onaydan sonra tüm CAN OS'lara gider (kapalıysa yalnız bende kalır)", variable=paylas, bg=BG, fg=YAZI,
                   selectcolor=KUTU, activebackground=BG, activeforeground=YAZI, wraplength=520, justify="left").pack(anchor="w", padx=12, pady=6)
    dur = et("", fg=SOLUK); dur.pack(fill="x", padx=12)

    def durum_yaz():
        dur.configure(text=f"Öğrettiğin: {len(depo.bilgi)}" if not ortak else f"Öğrettiğin: {len(depo.bilgi)} · gönderilmeyi bekleyen: {len(depo.kuyruk())} · ana beyinden gelen: {len(depo.ana)}")
    durum_yaz()

    def kaydet():
        if paylas.get():      # ne gideceğini görmeden ve onaylamadan hiçbir şey kuyruğa girmez
            sn, cv, bulunan = depo.onizleme({"soru": s.get("1.0", "end").strip(), "cevap": c.get("1.0", "end").strip()})
            m = "Ana beyne şu hâliyle gidecek:\n\nS: " + sn[:400] + "\nC: " + cv[:400]
            if bulunan: m += "\n\nKişisel veri gibi görünen şeyler silindi: " + ", ".join(bulunan)
            if not messagebox.askokcancel("Paylaşılsın mı?", m, parent=w): return
        try: e = depo.ekle(ADLAR[tur.get()], s.get("1.0", "end"), c.get("1.0", "end"), bool(paylas.get()), dogrula)
        except ValueError as x: messagebox.showwarning("Kaydedilmedi", str(x), parent=w); return
        if paylas.get():
            messagebox.showinfo("Kaydedildi", "İnternet varsa şimdi gönderilir, yoksa bağlanınca.", parent=w)
            threading.Thread(target=lambda: _esitle(depo, dur, w), daemon=True).start()
        else: messagebox.showinfo("Kaydedildi", "Öğrendim. Yalnız bu bilgisayarda kullanılacak.", parent=w)
        s.delete("1.0", "end"); c.delete("1.0", "end"); durum_yaz()
        if bitti: bitti()

    def simdi():
        dur.configure(text="Eşitleniyor…"); threading.Thread(target=lambda: _esitle(depo, dur, w), daemon=True).start()
    bar = tk.Frame(w, bg=BG); bar.pack(fill="x", padx=12, pady=10)
    tk.Button(bar, text="Öğret", command=kaydet, bg=VURGU, fg="#111", bd=0, padx=14, pady=4).pack(side="left")
    if ortak: tk.Button(bar, text="Şimdi eşitle", command=simdi, bg=KUTU, fg=YAZI, bd=0, padx=10, pady=4).pack(side="left", padx=8)
    tk.Button(bar, text="Kapat", command=w.destroy, bg=KUTU, fg=YAZI, bd=0, padx=10, pady=4).pack(side="right")


def _esitle(depo, dur, w):
    try: g, a = depo.esitle(); t = f"Eşitlendi: {g} gönderildi, {a} yeni bilgi alındı."
    except ConnectionError as e: t = "Şimdi bağlanılamadı, bilgiler bekliyor (" + str(e)[:80] + ")."
    try: w.after(0, lambda: dur.configure(text=t))
    except Exception: pass
