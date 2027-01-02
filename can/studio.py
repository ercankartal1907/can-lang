"""Minimal cross-platform CAN Studio IDE using Tkinter."""
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
from pathlib import Path

from .security import SecurityPolicy
from .belge import Belge, BelgeHatasi, DiskteDegisti, Kurtarma, satir_numarasi
from .errors import CANError
from .studio_core import (BASLANGIC, ekle, gorunen_ad, hata_satiri, helper_reply, insert_text_for, kutuphane_ogeleri, ornek_oku,
                          TEMA, ornekler, pencere_programi_mi, renklendir, run_source, tpy_durdur, tur_calistir, tur_dil)


def girdi_sor(root, baslik, istek):
    """Türkçe düğmeli (Tamam / Vazgeç) girdi kutusu; iptalde None."""
    pencere = tk.Toplevel(root)
    pencere.title(baslik)
    pencere.configure(bg=TEMA["zemin"])
    pencere.transient(root)
    tk.Label(pencere, text=istek, bg=TEMA["zemin"], fg=TEMA["yazi"], wraplength=360, justify="left").pack(padx=14, pady=(14, 6))
    kutu = tk.Entry(pencere, width=44, bg=TEMA["panel"], fg=TEMA["yazi"], insertbackground=TEMA["yazi"])
    kutu.pack(padx=14, pady=4)
    sonuc = {"v": None}

    def tamam(_e=None):
        sonuc["v"] = kutu.get()
        pencere.destroy()

    cubuk = tk.Frame(pencere, bg=TEMA["zemin"])
    cubuk.pack(pady=10)
    tk.Button(cubuk, text="Tamam", width=10, command=tamam, bg=TEMA["vurgu"], fg=TEMA["vurgu_yazi"], relief="flat").pack(side="left", padx=6)
    tk.Button(cubuk, text="Vazgeç", width=10, command=pencere.destroy, bg=TEMA["panel"], fg=TEMA["yazi"], relief="flat").pack(side="left", padx=6)
    kutu.bind("<Return>", tamam)
    pencere.bind("<Escape>", lambda e: pencere.destroy())
    kutu.focus_set()
    pencere.grab_set()
    root.wait_window(pencere)
    return sonuc["v"]


def uc_secenek(root, baslik, mesaj):
    """Türkçe düğmeli üç yollu soru: "kaydet", "atla" (kaydetme) ya da "vazgec" (pencere kapatılırsa da vazgeç)."""
    pencere = tk.Toplevel(root)
    pencere.title(baslik)
    pencere.configure(bg=TEMA["zemin"])
    pencere.transient(root)
    tk.Label(pencere, text=mesaj, bg=TEMA["zemin"], fg=TEMA["yazi"], wraplength=380, justify="left").pack(padx=16, pady=(16, 8))
    sonuc = {"v": "vazgec"}

    def sec(deger):
        sonuc["v"] = deger
        pencere.destroy()

    cubuk = tk.Frame(pencere, bg=TEMA["zemin"])
    cubuk.pack(pady=10)
    tk.Button(cubuk, text="Kaydet", width=10, command=lambda: sec("kaydet"), bg=TEMA["vurgu"], fg=TEMA["vurgu_yazi"], relief="flat").pack(side="left", padx=5)
    tk.Button(cubuk, text="Kaydetme", width=10, command=lambda: sec("atla"), bg=TEMA["panel"], fg=TEMA["yazi"], relief="flat").pack(side="left", padx=5)
    tk.Button(cubuk, text="Vazgeç", width=10, command=lambda: sec("vazgec"), bg=TEMA["panel"], fg=TEMA["yazi"], relief="flat").pack(side="left", padx=5)
    pencere.protocol("WM_DELETE_WINDOW", lambda: sec("vazgec"))
    pencere.bind("<Escape>", lambda e: sec("vazgec"))
    pencere.grab_set()
    root.wait_window(pencere)
    return sonuc["v"]


def evet_hayir(root, baslik, mesaj, evet="Evet", hayir="Hayır", varsayilan="hayir", kapat=False):
    """Türkçe düğmeli iki yollu soru. Odak ve turuncu renk `varsayilan` düğmesinde ("hayir" ya da "evet");
    pencere çarpıyla/Esc ile kapatılırsa `kapat` değeri döner (kurtarma sorusunda None: hiçbir şey silinmez)."""
    pencere = tk.Toplevel(root)
    pencere.title(baslik)
    pencere.configure(bg=TEMA["zemin"])
    pencere.transient(root)
    tk.Label(pencere, text=mesaj, bg=TEMA["zemin"], fg=TEMA["yazi"], wraplength=380, justify="left").pack(padx=16, pady=(16, 8))
    sonuc = {"v": kapat}

    def sec(deger):
        sonuc["v"] = deger
        pencere.destroy()

    vurgulu = dict(bg=TEMA["vurgu"], fg=TEMA["vurgu_yazi"], relief="flat")
    duz = dict(bg=TEMA["panel"], fg=TEMA["yazi"], relief="flat")
    cubuk = tk.Frame(pencere, bg=TEMA["zemin"])
    cubuk.pack(pady=10)
    evet_dugme = tk.Button(cubuk, text=evet, width=14, command=lambda: sec(True), **(vurgulu if varsayilan == "evet" else duz))
    evet_dugme.pack(side="left", padx=5)
    hayir_dugme = tk.Button(cubuk, text=hayir, width=14, command=lambda: sec(False), **(vurgulu if varsayilan != "evet" else duz))
    hayir_dugme.pack(side="left", padx=5)
    pencere.protocol("WM_DELETE_WINDOW", lambda: sec(kapat))
    pencere.bind("<Escape>", lambda e: sec(kapat))
    (evet_dugme if varsayilan == "evet" else hayir_dugme).focus_set()
    pencere.grab_set()
    root.wait_window(pencere)
    return sonuc["v"]


def tema_uygula(kok):
    """Studio'nun düğme/etiket/giriş renklerini CAN OS koyu temasına çevirir (turuncu vurgu)."""
    kok.configure(bg=TEMA["zemin"])
    for w in _tum_ogeler(kok):
        sinif = w.winfo_class()
        try:
            if sinif == "Button":
                w.configure(bg=TEMA["vurgu"], fg=TEMA["vurgu_yazi"], activebackground="#ffa650", relief="flat", padx=8)
            elif sinif == "Menubutton":
                w.configure(bg=TEMA["vurgu"], fg=TEMA["vurgu_yazi"], activebackground="#ffa650", relief="flat", padx=8)
            elif sinif in ("Frame", "Panedwindow"):
                w.configure(bg=TEMA["zemin"])
            elif sinif == "Label":
                w.configure(bg=TEMA["zemin"], fg=TEMA["yazi"])
            elif sinif == "Entry":
                w.configure(bg=TEMA["panel"], fg=TEMA["yazi"], insertbackground=TEMA["yazi"])
            elif sinif == "Listbox":
                w.configure(bg=TEMA["panel"], fg=TEMA["yazi"], selectbackground=TEMA["vurgu"], selectforeground=TEMA["vurgu_yazi"], relief="flat")
        except Exception:
            pass


def _tum_ogeler(kok):
    for c in kok.winfo_children():
        yield c
        yield from _tum_ogeler(c)


class Studio:
    def __init__(self, root):
        self.root = root
        root.title("CAN Studio 2.18.21")
        root.geometry("1000x700")
        self.belge = Belge("")
        self.kurtarma = Kurtarma()
        self.granted_capabilities = frozenset()
        bar = tk.Frame(root)
        bar.pack(fill="x")
        for label, command in [
            ("Yeni", self.new), ("Aç", self.open), ("Kaydet", self.save),
            ("İzinler", self.configure_permissions), ("Çalıştır ▶", self.run),
        ]:
            tk.Button(bar, text=label, command=command).pack(side="left", padx=4, pady=4)
        menu_dugme = tk.Menubutton(bar, text="Örnekler ▾", relief="raised")
        menu = tk.Menu(menu_dugme, tearoff=0)
        for gorunen, dosya in ornekler():
            menu.add_command(label=gorunen, command=lambda d=dosya: self.load_example(d))
        menu_dugme.config(menu=menu)
        menu_dugme.pack(side="left", padx=4, pady=4)
        self.permission_label = tk.Label(bar, text="İzinler: yalnızca ekrana yazma ve klavye girdisi (dosya/ağ kapalı)")
        self.permission_label.pack(side="left", padx=10)
        govde = tk.PanedWindow(root, orient="horizontal", sashwidth=4)
        govde.pack(fill="both", expand=True)
        self._build_library(govde)
        self.editor = tk.Text(govde, wrap="none", undo=True, font=("Consolas", 12))
        govde.add(self.editor, stretch="always")
        self.editor.configure(bg=TEMA["editor"], fg=TEMA["yazi"], insertbackground=TEMA["vurgu"], selectbackground=TEMA["secim"])
        for tur, renk in TEMA["renkler"].items():
            self.editor.tag_configure(tur, foreground=renk)
        self.editor.tag_configure("anahtar", font=("Consolas", 12, "bold"))
        self.editor.tag_configure("hata_satiri", background="#5a2330")
        self._renk_zamani = None
        self.editor.bind("<KeyRelease>", lambda e: self._schedule_highlight())
        helper = tk.Frame(root)
        helper.pack(fill="x")
        tk.Label(helper, text="Yardımcı:").pack(side="left", padx=4)
        self.helper_entry = tk.Entry(helper)
        self.helper_entry.pack(side="left", fill="x", expand=True, padx=4, pady=3)
        self.helper_entry.bind("<Return>", lambda e: self.ask_helper())
        tk.Button(helper, text="Öner", command=self.ask_helper).pack(side="left", padx=2)
        tk.Button(helper, text="Koda ekle", command=self.insert_suggestion).pack(side="left", padx=2)
        tk.Button(helper, text="Kontrol", command=self.check_program).pack(side="left", padx=2)
        self.output = tk.Text(root, height=10, bg=TEMA["editor"], fg=TEMA["yazi"], font=("Consolas", 11))
        self.output.pack(fill="x")
        self.editor.insert("1.0", BASLANGIC)
        self._prompt = ""
        self._highlight()
        tema_uygula(root)
        self.belge.yeni(self.text())  # açılış örneği "değişmemiş" sayılır
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Control-s>", lambda e: self.save())
        root.bind("<Control-g>", self.goto)
        root.bind("<F6>", lambda e: self.check_program())
        self._kurtarma_dongusu()
        root.after(400, self._kurtarma_sor)
        root.bind("<F5>", lambda e: self.run())

    def _build_library(self, govde):
        """Sol panel: kütüphane gezgini. Çift tıkla (ya da Ekle) içe_aktar satırını ve örneği koda koyar."""
        panel = tk.Frame(govde, width=230)
        tk.Label(panel, text="Kütüphane (ara):").pack(anchor="w", padx=4)
        self.lib_filter = tk.Entry(panel)
        self.lib_filter.pack(fill="x", padx=4)
        self.lib_filter.bind("<KeyRelease>", lambda e: self._fill_library())
        kutu = tk.Frame(panel)
        kutu.pack(fill="both", expand=True, padx=4, pady=3)
        kaydir = tk.Scrollbar(kutu)
        self.lib_list = tk.Listbox(kutu, yscrollcommand=kaydir.set, exportselection=False, width=32)
        kaydir.config(command=self.lib_list.yview)
        kaydir.pack(side="right", fill="y")
        self.lib_list.pack(side="left", fill="both", expand=True)
        self.lib_list.bind("<<ListboxSelect>>", lambda e: self._show_library_info())
        self.lib_list.bind("<Double-Button-1>", lambda e: self.add_from_library())
        self.lib_info = tk.Label(panel, text="", wraplength=215, justify="left", anchor="w")
        self.lib_info.pack(fill="x", padx=4)
        tk.Button(panel, text="Koda ekle", command=self.add_from_library).pack(fill="x", padx=4, pady=3)
        govde.add(panel, stretch="never")
        self._lib_items = []
        self._fill_library()

    def _fill_library(self):
        self._lib_items = kutuphane_ogeleri(self.lib_filter.get())
        self.lib_list.delete(0, "end")
        for o in self._lib_items:
            self.lib_list.insert("end", gorunen_ad(o))

    def _selected_item(self):
        secim = self.lib_list.curselection()
        return self._lib_items[secim[0]] if secim else None

    def _show_library_info(self):
        o = self._selected_item()
        if o:
            self.lib_info.config(text=f"{o.aciklama}\n\nÖrnek: {o.ornek.splitlines()[0] if o.ornek else ''}")

    def add_from_library(self):
        o = self._selected_item()
        if not o:
            return
        yeni, ornek = ekle(self.editor.get("1.0", "end-1c"), o)
        if yeni != self.editor.get("1.0", "end-1c"):
            yer = self.editor.index("insert")
            self.editor.delete("1.0", "end")
            self.editor.insert("1.0", yeni)
            satir, sutun = yer.split(".")
            self.editor.mark_set("insert", f"{int(satir) + 1}.{sutun}")  # içe_aktar satırı eklendi: imleç bir satır aşağı kaydı
        self.editor.insert("insert", ornek)
        self._highlight()

    def _schedule_highlight(self):
        if self._renk_zamani is not None:
            self.root.after_cancel(self._renk_zamani)
        self._renk_zamani = self.root.after(300, self._highlight)  # her tuşta değil, yazmayı bırakınca (CPU/RAM hafif)

    def _highlight(self):
        self._renk_zamani = None
        for tur in ("yorum", "metin", "sayi", "anahtar", "fn_adi", "hata_satiri"):
            self.editor.tag_remove(tur, "1.0", "end")
        for tur, satir, bas, son in renklendir(self.editor.get("1.0", "end-1c")):
            self.editor.tag_add(tur, f"{satir}.{bas}", f"{satir}.{son}")

    def _show_error_line(self, mesajlar):
        for m in mesajlar:
            satir = hata_satiri(str(m))
            if satir:
                self.editor.tag_add("hata_satiri", f"{satir}.0", f"{satir}.end+1c")
                self.editor.see(f"{satir}.0")
                return

    @property
    def path(self):
        return self.belge.yol

    def text(self):
        return self.editor.get("1.0", "end-1c")

    def _set_text(self, metin):
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", metin)
        self.output.delete("1.0", "end")
        self._highlight()

    def discard(self):
        """Kaydedilmemiş değişiklik varsa sorar. True = devam et (kaydedildi ya da vazgeçilmesi istenmedi), False = dur."""
        if not self.belge.degisti_mi(self.text()):
            return True
        cevap = uc_secenek(self.root, "CAN Studio", "Kaydedilmemiş değişiklikler var. Kaydedilsin mi?")
        if cevap == "kaydet":
            return self.save()
        return cevap == "atla"

    def new(self):
        if not self.discard():
            return
        self.belge.yeni("")
        self._set_text("")

    def load_example(self, dosya):
        """Hazır örneği editöre koyar (kayıtlı dosyanın üstüne yazmamak için dosya yolu boşaltılır)."""
        if not self.discard():
            return
        metin = ornek_oku(dosya)
        self.belge.ornek_olarak(metin)
        self._set_text(metin)

    def _read_answer(self):
        """istem()/satır_oku() için kutu açar; iptal edilirse program hata ile durur."""
        cevap = girdi_sor(self.root, "CAN girdi", self._prompt or "Bir değer yaz:")
        if cevap is None:
            raise CANError("Girdi iptal edildi.")
        self.output.insert("end", cevap + "\n")
        self._prompt = ""
        return cevap

    def open(self):
        path = filedialog.askopenfilename(filetypes=[("CAN ve Türkçe diller", "*.can *.tpy *.tjs *.thtml *.tcpp *.trs *.tcs"), ("Tüm dosyalar", "*.*")])
        if not path or not self.discard():
            return
        try:
            metin = self.belge.ac(path)  # okunamazsa belge ve editör olduğu gibi kalır
        except BelgeHatasi as exc:
            messagebox.showerror("Açılamadı", str(exc))
            return
        self._set_text(metin)

    def save(self):
        """True = kaydedildi. Hatada/vazgeçilirse False (metin editörde durur, değişmiş sayılmaya devam eder)."""
        yol = self.belge.yol
        if yol is None:
            secilen = filedialog.asksaveasfilename(defaultextension=".can", filetypes=[("CAN", "*.can"), ("Türkçe Python", "*.tpy"), ("Türkçe JavaScript", "*.tjs"), ("Türkçe HTML", "*.thtml"), ("Türkçe C++", "*.tcpp"), ("Türkçe Rust", "*.trs"), ("Türkçe C#", "*.tcs")])
            if not secilen:
                return False
            yol = Path(secilen)
        metin = self.text()
        try:
            try:
                self.belge.kaydet(metin, None if yol is self.belge.yol else yol)
            except DiskteDegisti as exc:
                if not evet_hayir(self.root, "Dosya değişmiş", f"{exc}\n\nYine de bu metinle değiştirilsin mi?", "Değiştir", "Vazgeç"):
                    return False
                self.belge.kaydet(metin, None if yol is self.belge.yol else yol, zorla=True)
        except BelgeHatasi as exc:
            messagebox.showerror("Kaydedilemedi", str(exc))
            return False
        self.kurtarma.temizle()
        return True

    def close(self):
        if self.discard():
            self.kurtarma.temizle()
            tpy_durdur()
            self.root.destroy()

    def goto(self, event=None):
        """Ctrl+G: satıra git."""
        satirlar = int(self.editor.index("end-1c").split(".")[0])
        girdi = girdi_sor(self.root, "Satıra git", f"Satır numarası (1-{satirlar}):")
        n = satir_numarasi(girdi, satirlar) if girdi is not None else None
        if n:
            self.editor.mark_set("insert", f"{n}.0")
            self.editor.see(f"{n}.0")
            self.editor.focus_set()
        return "break"

    def _kurtarma_dongusu(self):
        """30 saniyede bir, yalnızca değişmişse kaydedilmemiş metni kurtarma dosyasına yazar (hafif)."""
        try:
            metin = self.text()
            if self.belge.degisti_mi(metin):
                self.kurtarma.yaz(self.belge.yol, metin)
            else:
                self.kurtarma.temizle()
        except Exception:
            pass
        self.root.after(30000, self._kurtarma_dongusu)

    def _kurtarma_sor(self):
        """Önceki oturum çökmüş/zorla kapatılmışsa kaydedilmemiş metni geri vermeyi önerir."""
        try:
            kayitlar = self.kurtarma.yetimler()
        except Exception:
            return
        if not kayitlar:
            return
        k = kayitlar[0]
        ad = Path(k["yol"]).name if k["yol"] else "adsız program"
        cevap = evet_hayir(self.root, "Kurtarma", f"Önceki oturumdan kaydedilmemiş bir metin bulundu ({ad}). Geri yüklensin mi?",
                           "Geri yükle", "Sil", varsayilan="evet", kapat=None)
        if cevap is None:
            return  # pencere çarpıyla/Esc ile kapandı: kurtarma dosyaları durur, bir dahaki açılışta yine sorulur
        if cevap:
            if not self.discard():
                return
            self.belge.yeni("")
            self._set_text(k["metin"])  # değişmiş sayılır: kaydedilene kadar uyarı çıkar
        for d in kayitlar:
            try:
                d["dosya"].unlink()
            except OSError:
                pass

    def configure_permissions(self):
        current = ",".join(sorted(self.granted_capabilities))
        value = simpledialog.askstring(
            "CAN izinleri",
            "Bu çalıştırma oturumu için izin verilecek yetenekleri virgülle ayırın.\n"
            "Örnek: filesystem.read,filesystem.write,filesystem.list\n"
            "Boş bırakmak tüm izinleri kapalı tutar.",
            initialvalue=current,
            parent=self.root,
        )
        if value is None:
            return
        grants = frozenset(item.strip() for item in value.split(",") if item.strip())
        try:
            SecurityPolicy(granted_capabilities=grants)
        except ValueError as exc:
            messagebox.showerror("Geçersiz izin", str(exc))
            return
        self.granted_capabilities = grants
        shown = ", ".join(sorted(grants)) if grants else "yok (dosya/ağ kapalı)"
        self.permission_label.config(text="İzinler: " + shown)

    def run(self):
        self.output.delete("1.0", "end")
        self._highlight()  # eski hata işaretini temizler
        kaynak = self.editor.get("1.0", "end-1c")
        if tur_dil(self.path):
            cikti, _kod, ac = tur_calistir(tur_dil(self.path), kaynak, self.path.parent, self.path.stem)
            self.output.insert("end", cikti or "(çıktı yok)\n")
            if ac:
                import webbrowser
                webbrowser.open(Path(ac).resolve().as_uri())
            return
        if pencere_programi_mi(kaynak):
            return self._run_window(kaynak)
        mesajlar = []

        def yaz(value):
            mesajlar.append(str(value))
            self.output.insert("end", str(value) + "\n")

        run_source(kaynak, self.granted_capabilities, root=self.path.parent if self.path else None, output=yaz,
                   reader=self._read_answer, prompt_sink=lambda t: (setattr(self, "_prompt", t), self.output.insert("end", t)))
        if any(m.startswith("HATA") for m in mesajlar):
            self._show_error_line(mesajlar)

    def _run_window(self, kaynak):
        """fn arayuz + fn olay olan program (can pencere ile aynı) ayrı bir pencerede açılır."""
        from .errors import CANError
        from .pencere import PencereProgram, run_tk
        kok = self.path.parent if self.path else Path.cwd()
        program = PencereProgram(kaynak, kok, self.granted_capabilities | {"console.write"})
        try:
            program.arayuz("")  # hata varsa pencere açmadan çıktı alanında (ve satırda) göster
        except CANError as exc:
            self.output.insert("end", f"HATA: {exc}\n")
            self._show_error_line([str(exc)])
            return
        self.output.insert("end", "Pencere açıldı. Kapatınca program biter.\n")
        run_tk(program, self.path.stem if self.path else "CAN programı", parent=self.root)

    def ask_helper(self):
        """Yardım kutusuna yazılanı anlar ve çıktı alanında öneri gösterir ("ai ..." Claude'a sorar)."""
        self.output.delete("1.0", "end")
        self.output.insert("end", helper_reply(self.helper_entry.get(), self.editor.get("1.0", "end-1c")) + "\n")

    def insert_suggestion(self):
        text = insert_text_for(self.helper_entry.get())
        if text:
            self.editor.insert("insert", text)

    def check_program(self):
        self.output.delete("1.0", "end")
        self.output.insert("end", helper_reply("", self.editor.get("1.0", "end-1c")) + "\n")


def main():
    root = tk.Tk()
    Studio(root)
    root.mainloop()


if __name__ == "__main__":
    main()
