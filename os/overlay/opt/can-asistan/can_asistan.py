#!/usr/bin/env python3
"""CAN Asistan 3.5: internetsiz, hafif yapay zeka. Donanima gore yerlesir, bostayken bellegi birakir,
kod yazar ve CAN ile denetler. Komut calistirmadan once HER ZAMAN onay sorar."""
import glob, json, os, re, shlex, subprocess, threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext

import ayar_komut, donanim, kod, modelindir, motor, ogret

HOME = os.path.expanduser("~")
CONF = os.path.join(HOME, ".config", "can-asistan.json")
SEARCH = [HOME + "/CAN-Asistan/*.gguf", "/opt/can-asistan/model/*.gguf", "/media/*/*.gguf", "/media/*/*/*.gguf",
          "/run/media/*/*/*.gguf", "/mnt/*/*.gguf", HOME + "/*.gguf", HOME + "/Downloads/*.gguf", HOME + "/Indirilenler/*.gguf"]
SERVER = os.environ.get("CAN_LLAMA_SERVER", "/opt/llama/llama-server")
CMDS = "/etc/can-asistan/komutlar.json"
SYSTEM = ("Sen CAN OS'un yardimcisisin. Turkce, kisa ve net cevap ver. "
          "Bir islem gerekiyorsa uygun [EXEC:CMD_...] etiketini kullan. "
          "Program istenirse CAN dilinde yaz ve tek bir ``` kod blogu ver.")
BG, KUTU, CERCEVE, VURGU, SOLUK, YAZI = "#0f1220", "#171b2e", "#232842", "#ff8c24", "#98a0b8", "#e8ebf5"
FONT = "DejaVu Sans"


def yazi_tipi():
    try:
        import tkinter.font as tkf
        for f in ("Inter", "Noto Sans", "DejaVu Sans"):
            if f in tkf.families(): return f
    except Exception: pass
    return "DejaVu Sans"


KOD_ISTEGI = re.compile(r"(program|kod|pencere|uygulama|script|oyun|hesap makinesi)\w*.{0,40}\b(yaz|yap|oluştur|hazırla|kodla)|\b(yaz|yap|oluştur|hazırla)\w*.{0,30}(program|pencere|uygulama)", re.I)
TAG = re.compile(r"\[EXEC:([^\]]+)\]")


def kutu_susle(root):
    """Tk'nin soru kutulari Ingilizce ve gri gelir: dugmeler Turkce, renkler temadan."""
    from tkinter import ttk
    try:
        for a, b in (("&Yes", "&Evet"), ("&No", "&Hayır"), ("&OK", "&Tamam"), ("&Cancel", "&Vazgeç")): root.tk.eval("namespace eval ::tk {::msgcat::mcset [::msgcat::mclocale] {%s} {%s}}" % (a, b))
        s = ttk.Style(root); s.configure(".", background=BG, foreground=YAZI); s.configure("TButton", background=CERCEVE, foreground=YAZI, padding=6)
        s.map("TButton", background=[("active", VURGU)], foreground=[("active", BG)]); root.option_add("*Dialog.background", BG)
    except tk.TclError: pass


def conf():
    try: return json.load(open(CONF))
    except Exception: return {}


def aday_modeller():
    c = conf().get("model")
    if os.environ.get("CAN_MODEL"): return [os.environ["CAN_MODEL"]]
    if c and os.path.exists(c): return [c]
    return [f for pat in SEARCH for f in sorted(glob.glob(pat)) if not re.search(r"-0000[2-9]-of-", f)]


def load_cmds():
    try: return json.load(open(CMDS, encoding="utf-8"))
    except Exception: return {}


class App:
    def __init__(self, root):
        self.root = root
        global FONT; FONT = yazi_tipi()
        self.m = motor.Motor(idle_s=int(conf().get("bosta_dk", 5)) * 60)
        self.m.bosta_cb = lambda: self.durum("Boşta: model kapatıldı, RAM ve ekran kartı belleği serbest.")
        self.history = [{"role": "system", "content": SYSTEM}]
        self._yukle = threading.Lock()
        root.title("CAN Asistan"); root.geometry("760x600"); root.minsize(520, 420); root.configure(bg=BG)
        try:
            ico = os.path.join(os.path.dirname(os.path.abspath(__file__)), "can.png")
            if not os.path.exists(ico): ico = "/usr/share/icons/hicolor/256x256/apps/canos.png"
            self._ico = tk.PhotoImage(file=ico); root.iconphoto(True, self._ico)
        except Exception: pass
        # alt cubuklar once yerlesir: pencere kuculse de gorunur kalirlar
        self.kodmod = tk.IntVar(value=0)
        tk.Checkbutton(root, text="Kod modu (yazar, CAN ile denetler, hata varsa kendi düzeltir)", variable=self.kodmod, bg=BG, fg=SOLUK, font=(FONT, 10),
                       selectcolor=KUTU, activebackground=BG, activeforeground=YAZI, bd=0, highlightthickness=0).pack(side="bottom", anchor="w", padx=14, pady=(0, 10))
        fr = tk.Frame(root, bg=BG); fr.pack(side="bottom", fill="x", padx=14, pady=(8, 6))
        self.ent = tk.Entry(fr, font=(FONT, 12), bg=KUTU, fg=YAZI, insertbackground=YAZI, bd=0, highlightthickness=1, highlightbackground=CERCEVE, highlightcolor=VURGU)
        self.ent.pack(side="left", fill="x", expand=True, ipady=7); self.ent.bind("<Return>", lambda e: self.send()); self.ent.bind("<KeyPress>", self.on_yukle, add="+"); self.ent.focus_set()
        tk.Button(fr, text="Gönder", command=self.send, bg=VURGU, fg="#14161f", activebackground="#ffa64d", activeforeground="#14161f", font=(FONT, 10, "bold"),
                  bd=0, relief="flat", highlightthickness=0, padx=16, pady=6, cursor="hand2").pack(side="left", padx=(8, 0))
        mb = tk.Menubutton(fr, text="Model ▾", bg=KUTU, fg=YAZI, activebackground=CERCEVE, activeforeground=YAZI, font=(FONT, 10), bd=0, relief="flat",
                           highlightthickness=0, padx=12, pady=6, cursor="hand2")
        mn = tk.Menu(mb, tearoff=0, bg=KUTU, fg=YAZI, activebackground=CERCEVE, activeforeground=YAZI, bd=0)
        mn.add_command(label="Modeli kendisi seçsin", command=self.otomatik); mn.add_command(label="Model seç…", command=self.pick); mn.add_command(label="Model indir…", command=self.indir)
        mn.add_separator(); mn.add_command(label="Yapım Stüdyosu'nu aç", command=self.yapim_ac); mn.add_command(label="Belleği boşalt", command=self.bosalt)
        tk.Button(fr, text="CAN'a Öğret", command=self.ogret_ac, bg=KUTU, fg=YAZI, activebackground=CERCEVE, activeforeground=YAZI, font=(FONT, 10), bd=0,
                  relief="flat", highlightthickness=0, padx=12, pady=6, cursor="hand2").pack(side="left", padx=(8, 0))
        mb["menu"] = mn; mb.pack(side="left", padx=(8, 0))
        self.dl = tk.Label(root, text="", bg=BG, fg=SOLUK, anchor="w", justify="left", wraplength=720, font=(FONT, 9)); self.dl.pack(side="bottom", fill="x", padx=14)
        self.log = scrolledtext.ScrolledText(root, wrap="word", bg=KUTU, fg=YAZI, font=(FONT, 11), state="disabled", bd=0, highlightthickness=1,
                                             highlightbackground=CERCEVE, highlightcolor=CERCEVE, padx=10, pady=8, spacing3=4)
        try: self.log.vbar.configure(bg=CERCEVE, activebackground=SOLUK, troughcolor=KUTU, bd=0, width=10, highlightthickness=0, elementborderwidth=0, relief="flat")
        except Exception: pass
        self.log.pack(fill="both", expand=True, padx=14, pady=(14, 4))
        self.log.tag_config("sen", foreground=VURGU); self.log.tag_config("bot", foreground="#9ad0ff"); self.log.tag_config("sis", foreground=SOLUK)
        self.say("Merhaba, ben CAN Asistan. İnternet gerekmez. Model sen yazınca yüklenir, boştayken kapanır; belleğin boş kalır.", "bot")
        self.durum("Hazır (model henüz yüklenmedi, bellek kullanmıyor).")
        self.model_path = None
        try: self.depo = ogret.Depo()
        except OSError: self.depo = None
        self.esitle_dene()
        root.protocol("WM_DELETE_WINDOW", self.close)

    def say(self, text, tag="sis"):
        def f():
            self.log.configure(state="normal"); self.log.insert("end", text + "\n\n", tag); self.log.see("end"); self.log.configure(state="disabled")
        self.root.after(0, f)

    def akis_ac(self):
        def f():
            self.log.configure(state="normal"); self.log.insert("end", "CAN: ", "bot"); self._mark = self.log.index("end-1c"); self.log.configure(state="disabled")
        self.root.after(0, f)

    def akis_ekle(self, parca):
        def f():
            self.log.configure(state="normal"); self.log.insert("end", parca, "bot"); self.log.see("end"); self.log.configure(state="disabled")
        self.root.after(0, f)

    def akis_bitir(self):
        """Akis bitince [EXEC:...] etiketlerini yazidan siler (islem ayrica onayla sorulur)."""
        def f():
            self.log.configure(state="normal"); n = tk.IntVar()
            for _ in range(20):
                i = self.log.search(r"\[EXEC:[^\]]+\]", self._mark, "end", regexp=True, count=n)
                if not i: break
                self.log.delete(i, f"{i}+{n.get()}c")
            self.log.insert("end", "\n\n", "bot"); self.log.configure(state="disabled")
        self.root.after(0, f)

    def durum(self, t): self.root.after(0, lambda: self.dl.configure(text=t))

    def pick(self):
        f = filedialog.askopenfilename(title="Model dosyasını seç (.gguf)", filetypes=[("GGUF model", "*.gguf"), ("Hepsi", "*")])
        if not f: return
        os.makedirs(os.path.dirname(CONF), exist_ok=True)
        c = conf(); c["model"] = f; json.dump(c, open(CONF, "w"))
        self.m.durdur(); self.say("Model değişti: " + os.path.basename(f), "sis")

    def otomatik(self):
        """Elle secilen modeli unutur; her yuklemede o anki bos bellege sigan en iyi model secilir."""
        c = conf()
        if c.pop("model", None): json.dump(c, open(CONF, "w"))
        self.m.durdur()
        if aday_modeller(): self.say("Modeli artık kendim seçerim: bilgisayarına sığan en iyisini yüklerim.", "sis")
        else: self.indir()

    def indir(self):
        try:
            kat = modelindir.katalog(); gpus, ram = modelindir.kapasite(donanim.detect_gpus(), donanim.ram_mb()[0])
            m = modelindir.oner(kat, gpus, ram, os.cpu_count() or 2, modelindir.disk_bos())
        except Exception as e:
            self.say(f"Model listesi okunamadı: {e}", "sis"); return
        if not m: self.say("Diskte model için yeterli boş yer yok.", "sis"); return
        if not messagebox.askyesno("Model indir", f"Bu bilgisayara uygun model: {m['ad']}\n{m['dosya']}\nBoyut: {m['boyut']/1e9:.1f} GB\nLisans: Apache-2.0 (Qwen)\nKaynak: huggingface.co\n\nİnternetten indirilsin mi? (~/CAN-Asistan içine, sha256 doğrulanır)"): return
        def is_():
            try:
                yol = modelindir.indir(m, ilerleme=lambda b, t: self.durum(f"İndiriliyor: %{b*100//t} ({b/1e9:.1f}/{t/1e9:.1f} GB)"))
                self.durum("İndirme bitti."); self.say("Model indirildi ve doğrulandı: " + yol, "sis")
            except Exception as e:
                self.say(f"İndirme olmadı: {e}", "sis")
        threading.Thread(target=is_, daemon=True).start()

    def bosalt(self):
        self.m.durdur(); self.durum("Model kapatıldı, bellek serbest."); self.say("Model kapatıldı. Sonraki mesajında yeniden yüklenir.", "sis")

    def on_yukle(self, _e=None):
        """Ilk harfte modeli yuklemeye baslar: soru yazilirken yukleme biter, ilk cevap erken gelir."""
        if self.m.calisiyor or self._yukle.locked() or not aday_modeller(): return
        threading.Thread(target=self.hazirla, daemon=True).start()

    def hazirla(self):
        with self._yukle: return self._hazirla()

    def _hazirla(self):
        """Donanima bakar, modeli yerlestirir, sunucuyu acar. Thread icinden cagrilir."""
        if self.m.calisiyor: return True
        paths = aday_modeller()
        gpus = donanim.detect_gpus(); _, ram = donanim.ram_mb(); cpus = os.cpu_count() or 2
        path = donanim.en_uygun(paths, gpus, ram, cpus)
        if not path or not os.path.exists(path):
            self.say("Cevap verebilmem için bir model gerekiyor. Bilgisayarına uygun olanı seçtim, onaylarsan iner. Kendi .gguf dosyan varsa ~/CAN-Asistan/ klasörüne koyabilirsin.", "sis"); self.root.after(0, self.indir); return False
        if not os.path.exists(SERVER): self.say("llama-server bulunamadı: " + SERVER, "sis"); return False
        meta = donanim.read_gguf(path)
        if not meta: self.say("Model dosyası okunamadı (GGUF değil ya da bozuk).", "sis"); return False
        p = donanim.plan(meta, gpus, ram, cpus)
        self.say(f"Model: {os.path.basename(path)} ({meta['size_mb']/1024:.1f} GB). " +
                 (("Ekran kartı: " + ", ".join(p["gpus"]) + ". ") if p["gpus"] else "Ekran kartı kullanılmıyor. ") + " ".join(p["notes"]), "sis")
        got = self.m.baslat(path, donanim.attempts(SERVER, path, self.m.port, p), lambda s: self.durum(s))
        if not got:
            self.say("Model başlatılamadı. Sunucunun son hata satırları:\n" + (self.m.son_hata or "(hata çıktısı yok)") + "\n\nBellek yetersizse daha küçük model dene.", "sis"); return False
        self.durum(f"Hazır: {'tüm katmanlar ekran kartında' if got['ngl'] >= 99 else str(got['ngl']) + ' katman ekran kartında'}, bağlam {got['ctx']}, "
                   f"KV {got['kvq'] if got['fa'] else 'f16'}. Tahmini bellek: ekran kartı ~{got['gpu_mb_est']} MB, RAM ~{got['ram_mb_est']} MB. "
                   f"{self.m.idle_s // 60} dk boştaysa, bellek azalırsa daha erken kapanır.")
        return True

    def ogret_ac(self):
        if not self.depo: self.say("Öğrenme klasörü açılamadı.", "sis"); return
        import ogret_ui
        ogret_ui.ac(self.root, self.depo, kod.dogrula, (BG, KUTU, YAZI, SOLUK, VURGU))

    def esitle_dene(self):
        """Açılışta ve (15 dk geçtiyse) soru sorulunca eşitler; ana beyin adresi boşsa hiçbir şey yapmaz. Arka plan süreci yok."""
        if not self.depo or not self.depo.esitle_gerekli(): return
        def is_():
            try: g, a = self.depo.esitle()
            except ConnectionError: return
            if g or a: self.say(f"Ana beyin: {g} bilgi gönderildi, {a} yeni bilgi alındı.", "sis")
        threading.Thread(target=is_, daemon=True).start()

    def yapim_ac(self, modul=None, istek=""):
        """Yapim Studyosu'nu ayri surecte acar (bellek yalniz o acikken kullanilir)."""
        try:
            subprocess.Popen(["canos-yapim"] + ([modul] if modul else []) + (["--istek", istek] if istek else []),
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError as e:
            self.say(f"Yapım Stüdyosu açılamadı: {e}", "sis"); return False

    def yapim_sor(self, t):
        """Cumle sunum/video/foto isine benziyorsa sorar; evet derse Yapim Studyosu'nda acar. Hayir derse sohbet surer. Kapatmak: ayar dosyasinda "yapim": false."""
        if not conf().get("yapim", True): return False
        try:
            import sys
            if "/opt/canos-yapim" not in sys.path: sys.path.insert(0, "/opt/canos-yapim")
            from yapim.yonlendir import yonlendir
            modul = yonlendir(t)
        except Exception:
            return False
        if modul == "sohbet": return False
        if not messagebox.askyesno("Yapım Stüdyosu", f"Bunu Yapım Stüdyosu'nda açayım mı? ({modul})\nHayır dersen sohbete devam ederim."): return False
        if self.yapim_ac(modul, t): self.say("Yapım Stüdyosu açılıyor…", "sis"); return True
        return False

    def ayar_yap(self, t):
        """Ses, ekran, Wi-Fi gibi ayar cumlelerini modele sormadan yapar; onemli olanlari once sorar. Kapatmak: ayar dosyasinda "ayar": false."""
        i = ayar_komut.coz(t) if conf().get("ayar", True) else None
        if not i: return False
        if i.soru and not messagebox.askyesno("CAN Asistan", i.soru): self.say("Yapmadım.", "sis"); return True
        def is_():
            h = i.calistir(); self.say("Yapamadım: " + h if h else i.ne, "sis" if h else "bot")
        threading.Thread(target=is_, daemon=True).start(); return True

    def send(self):
        t = self.ent.get().strip()
        if not t: return
        self.ent.delete(0, "end"); self.say("Sen: " + t, "sen")
        if self.ayar_yap(t) or self.yapim_sor(t): return
        threading.Thread(target=self.ask, args=(t,), daemon=True).start()

    def trim(self):
        """Sohbet baglama sigmayinca eski yarisini atar. Her mesajda atilsaydi model sohbeti her seferinde bastan okurdu."""
        sinir = max(1000, ((self.m.plan or {}).get("ctx", 2048) - 600) * 2)   # 500 jeton cevaba kalir; Turkcede jeton basina kabaca 2 harf
        while len(self.history) > 2 and sum(len(m["content"]) for m in self.history) > sinir:
            kalan = self.history[1:]; self.history = self.history[:1] + kalan[max(1, len(kalan) // 2):]
            while len(self.history) > 2 and self.history[1]["role"] != "user": del self.history[1]

    def ask(self, t):
        if not self.hazirla(): return
        self.esitle_dene(); ek = self.depo.baglam(t) if self.depo else ""     # öğretilen bilgi yalnız bu soruya eklenir, geçmişe yazılmaz
        try:
            if not self.kodmod.get() and KOD_ISTEGI.search(t):
                self.root.after(0, lambda: self.kodmod.set(1)); self.say("Program istediğini anladım, Kod moduna geçtim (kutudan kapatabilirsin).", "sis")
            if self.kodmod.get() or KOD_ISTEGI.search(t):
                def yaz(ms):
                    n = [0]
                    def say_(p): n[0] += len(p); self.durum(f"Program yazılıyor… ({n[0]} karakter)")
                    return self.m.sor(ms, 900, akis=say_)
                self.durum("Program yazılıyor ve CAN ile denetleniyor...")
                r = kod.yaz_dongusu(yaz, ek + "\n\nİstek: " + t if ek else t)
                if r["kod"]:
                    self.say(f"CAN: ({r['deneme']}. denemede " + ("denetimi geçti)" if r["tamam"] else "denetimi GEÇEMEDİ: " + str(r["hata"]) + ")") + "\n\n" + r["kod"], "bot")
                    self.root.after(0, lambda: self.kod_sor(r["kod"], t, r["tamam"]))
                else: self.say("Kod üretilemedi: " + str(r["hata"]), "sis")
                return
            self.history.append({"role": "user", "content": t}); self.trim()
            self.akis_ac()
            try: ans = self.m.sor(self.history[:-1] + [{"role": "user", "content": ek + "\n\nSoru: " + t}] if ek else self.history, 500, akis=self.akis_ekle)
            finally: self.akis_bitir()
        except Exception as e:
            self.say(f"Hata: {e}", "sis"); return
        self.history.append({"role": "assistant", "content": ans})
        for c in kod.kodlar(ans)[:1]:
            self.root.after(0, lambda c=c: self.kod_sor(c, t, kod.dogrula(c) is None))
        for tag in TAG.findall(ans):
            self.root.after(0, lambda t=tag: self.propose(t))

    def kod_sor(self, code, istek, gecti):
        if not messagebox.askyesno("Programı kaydet", "Bu programı ~/CAN-Projeler klasörüne kaydedeyim mi?" + ("" if gecti else "\n\n(Denetimi geçmedi, düzeltmen gerekebilir.)")): return
        yol = kod.kaydet(code, re.sub(r"\W+", "_", istek)[:30]); self.say("Kaydedildi: " + yol, "sis")
        if not gecti: return
        tur = kod.program_turu(code)
        soru = {"pencere": "Pencereli program açılsın mı?", "ag": "Program ağa/yapay zekâya bağlanacak (yalnız bu izin verilir). Çalıştırılsın mı? (en çok 30 sn)"}.get(tur, "Program şimdi çalıştırılsın mı? (en çok 30 sn, girdi yok)")
        if messagebox.askyesno("Çalıştır", f"{yol}\n\n{soru}"):
            def is_():
                if "yapay_" in code and not self.hazirla(): return
                self.say("Çıktı:\n" + kod.calistir(yol, tur=tur), "sis")
            threading.Thread(target=is_, daemon=True).start()

    def propose(self, tag):
        name, *args = tag.strip().split(None, 1)
        cmds = load_cmds(); spec = cmds.get(name)
        if not spec:
            self.say(f"Model tanımsız bir komut önerdi: {tag}\n(Çalıştırılmadı. İzin verilen komutlar: {CMDS})", "sis"); return
        cmdline = spec["komut"] + ((" " + args[0]) if args and spec.get("arguman") else "")
        if messagebox.askyesno("Komut onayı", f"CAN şu işlemi yapmak istiyor:\n\n{spec.get('aciklama', name)}\n\n{cmdline}\n\nÇalıştırılsın mı?"):
            subprocess.Popen(shlex.split(cmdline)); self.say("Çalıştırıldı: " + cmdline, "sis")
        else:
            self.say("İptal edildi.", "sis")

    def close(self):
        self.m.kapat(); self.root.destroy()


if __name__ == "__main__":
    r = tk.Tk(); kutu_susle(r); App(r); r.mainloop()
