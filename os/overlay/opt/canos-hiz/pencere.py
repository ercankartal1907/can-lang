"""Hız ve Görüntü penceresi. Ölçüm yalnız düğmeye basınca yapılır; pencere kapanınca hiçbir şey çalışmaz."""
import os, signal, subprocess, sys, threading, time
sys.path[:0] = ["/opt/canos-hiz", "/opt/oyun-merkezi"]
import ag, goruntu, olc

RENK = {"iyi": "#5ddc8b", "dikkat": "#ffc24d", "kotu": "#ff6b6b", "bilgi": "#98a0b8"}
ISARET = {"iyi": "✓", "dikkat": "!", "kotu": "✗", "bilgi": "·"}
KAPI = os.environ.get("CANOS_HIZ_KAPI", "pkexec /usr/lib/canos/hiz-kapi").split()
DURUM = "/var/lib/canos/hiz/"


class Kapi:
    """Yönetici kısmıyla konuşur; ilk istekte açılır, pencere kapanınca biter."""
    p = None; kilit = threading.Lock()

    def __call__(self, komut):
        with self.kilit:
            if not self.p or self.p.poll() is not None:
                self.p = subprocess.Popen(KAPI, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
                if self.p.stdout.readline().strip() != "hazir": self.p = None; raise PermissionError("Yönetici izni verilmedi, hiçbir şey değişmedi.")
            self.p.stdin.write(komut + "\n"); self.p.stdin.flush(); c = self.p.stdout.readline().strip()
        if not c.startswith("tamam"): raise RuntimeError(c.removeprefix("hata ") or "yönetici kısmı kapandı")
        return c[6:]


def yazi():
    S, P, _ = olc.hepsi(lambda a: print("…", a, flush=True))
    for ad, d, y in S: print(ISARET[d], ad + ":", y)
    for s in P: print("->", s["baslik"] + ".", s["yazi"])


def ac():
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gio, GLib, Gtk, Pango
    import canos_ortak

    def etiket(m, *sinif, sar=70):
        e = Gtk.Label(label=m, xalign=0, wrap=True, max_width_chars=sar, wrap_mode=Pango.WrapMode.WORD_CHAR)
        for s in sinif: e.get_style_context().add_class(s)
        return e

    def dugme(y, f, *sinif):
        b = Gtk.Button(label=y, valign=Gtk.Align.CENTER, halign=Gtk.Align.START); b.connect("clicked", f)
        for s in sinif: b.get_style_context().add_class(s)
        return b

    def temiz(k): [c.destroy() for c in k.get_children()]

    class Sayfa(Gtk.ScrolledWindow):
        def __init__(self, p, baslik, alt, yazi, f):
            super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER); self.p = p
            self.k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin=24); self.add(self.k)
            u = Gtk.Box(spacing=16); s = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); self.bas = etiket(baslik, "baslik", sar=36); self.alt = etiket(alt, "soluk", sar=58)
            s.pack_start(self.bas, False, False, 0); s.pack_start(self.alt, False, False, 0); u.pack_start(s, True, True, 0)
            self.ana = dugme(yazi, lambda _b: f(), "ana"); u.pack_end(self.ana, False, False, 0); self.k.pack_start(u, False, False, 0)
            self.g = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); self.k.pack_start(self.g, False, False, 0)

        def satirlar(self, S):
            iz = Gtk.Grid(column_spacing=14, row_spacing=8); iz.get_style_context().add_class("serit")
            for i, (ad, d, y) in enumerate(S):
                s = Gtk.Label(yalign=0); s.set_markup(f'<span foreground="{RENK[d]}" weight="heavy">{ISARET[d]}</span>'); a = etiket(ad, "soluk", sar=24); a.set_yalign(0)
                iz.attach(s, 0, i, 1, 1); iz.attach(a, 1, i, 1, 1); iz.attach(etiket(y, "deger", sar=62), 2, i, 1, 1)
            self.g.pack_start(iz, False, False, 0)

        def kutu(self, b, y, *dug):
            k = Gtk.Box(spacing=12); k.get_style_context().add_class("serit"); s = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            s.pack_start(etiket(b, "deger"), False, False, 0); s.pack_start(etiket(y, "soluk"), False, False, 0); k.pack_start(s, True, True, 0)
            for d in reversed(dug): k.pack_end(d, False, False, 0)
            self.g.pack_start(k, False, False, 0); return k

        def is_(self, f, son):
            """f arka planda; hata pencereye yazılır"""
            self.p.mesgul(True)
            def calis():
                try: v, h = f(lambda y: GLib.idle_add(self.alt.set_text, y)), None
                except PermissionError as e: v, h = None, str(e)
                except Exception as e: v, h = None, f"Olmadı: {e}"
                GLib.idle_add(bit, v, h)
            def bit(v, h):
                self.p.mesgul(False); self.alt.set_text(h) if h else son(v); self.g.show_all()
            threading.Thread(target=calis, daemon=True).start()

    class Pencere(Gtk.ApplicationWindow):
        def __init__(self, uyg):
            super().__init__(application=uyg, title="Hız ve Görüntü", icon_name="utilities-system-monitor", default_width=860, default_height=640, window_position=Gtk.WindowPosition.CENTER)
            canos_ortak.tema_uygula(self); self.kapi = Kapi(); self.resimler = []; self.son = None; self.agson = None
            ana = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); self.add(ana)
            self.y = Gtk.Stack(); se = Gtk.StackSwitcher(stack=self.y, halign=Gtk.Align.CENTER, margin_top=14); se.get_style_context().add_class("mod"); ana.pack_start(se, False, False, 0); ana.pack_start(self.y, True, True, 0)
            self.b = Sayfa(self, "Neden yavaş?", "Yaklaşık yarım dakika ölçer. Bu sırada bilgisayarı kullanma, fan sesi artabilir.", "Ölç", self.olc)
            self.i = Sayfa(self, "İnternet", "Ölçer, bilgisayardaki ayarları dener, işe yarayanı bırakır. Yaklaşık bir dakika sürer ve hızlı hatta 1 GB'ı geçen veri kullanabilir.", "Ölç ve hızlandır", self.ag)
            self.r = Sayfa(self, "Görüntü", "Güzelleştirme olmayan ayrıntıyı tahmin eder, geri getirmez. Ekran kartını biraz yorar, kullanmadığında hiçbir şey çalışmaz.", "Resim seç", self.resim_sec)
            for s, k, ad in ((self.b, "bilgisayar", "Bilgisayar"), (self.i, "internet", "İnternet"), (self.r, "goruntu", "Görüntü")): self.y.add_titled(s, k, ad)
            self.geri_goster(); self.goruntu(); self.connect("destroy", lambda _w: self.kapi.p and self.kapi.p.stdin.close()); self.show_all()

        def mesgul(self, m):
            for s in (self.b, self.i, self.r): s.ana.set_sensitive(not m); s.g.set_sensitive(not m)

        def geri_goster(self):
            if os.path.exists(DURUM + "islemci.json"): self.b.kutu("İşlemci hızlandırma açık", "Her açılışta fişteyken uygulanır.", dugme("Eski hâline döndür", self.islemci_geri))
            if os.path.exists(DURUM + "ag.json"): self.i.kutu("İnternet ayarı yapılmış", "İstersen hepsi ilk hâline döner.", dugme("Eski hâline döndür", self.ag_geri))

        # --- bilgisayar ---
        def olc(self, once=None):
            temiz(self.b.g)
            def son(v):
                S, P, O = v; self.son = v; self.b.satirlar(S); d = [p for p in P if p.get("duzelt")]
                self.b.bas.set_text("Yavaşlatan bir şey bulamadım" if not P else f"{len(P)} şey buldum"); self.b.ana.set_label("Yeniden ölç")
                self.b.alt.set_text(time.strftime("Ölçüldü: %H:%M") + ("" if P else ". Yine de yavaş geliyorsa yavaşken ölç."))
                if d: self.b.kutu("Düzeltebileceklerim", ", ".join(p["baslik"].lower() for p in d) + ". Parolanı bir kez sorar, sonucu ölçüp gösterir.", dugme("Hepsini düzelt", self.duzelt, "ana"))
                for p in P:
                    k = []
                    if p.get("ac"): k.append(dugme(p["dugme"], lambda _b, a=p["ac"]: subprocess.Popen(a, start_new_session=True)))
                    if p.get("pid"): k.append(dugme("Kapat", lambda _b, p=p: self.oldur(p)))
                    self.b.kutu(p["baslik"], p["yazi"], *k)
                self.geri_goster()
            self.b.is_(olc.hepsi, son)

        def oldur(self, p):
            d = Gtk.MessageDialog(transient_for=self, modal=True, buttons=Gtk.ButtonsType.NONE, text=f"{p['ad']} kapatılsın mı?", secondary_text="İçinde kaydetmediğin bir şey varsa kaybolur."); d.add_buttons("Vazgeç", 0, "Kapat", 1)
            t = d.run(); d.destroy()
            if t == 1:
                for x in p["pid"]:
                    if olc.oku(f"/proc/{x}/comm") == p["ad"]: os.kill(x, signal.SIGTERM)
                self.b.alt.set_text(f"{p['ad']} kapatıldı. Yeniden ölçebilirsin.")

        def duzelt(self, _b):
            S, P, O = self.son; ne = {p["kimlik"] for p in P if p.get("duzelt")}
            def is_(il):
                R = []
                if "islemci" in ne:
                    il("İşlemci tam hıza alınıyor"); once = olc.tepki(); self.kapi("islemci-hizli"); time.sleep(1); sonra = olc.tepki(); kal = sonra < once * .95
                    if not kal: self.kapi("islemci-geri")
                    R.append(("İşlemci tepkisi", f"{once} ms", f"{sonra} ms", kal))
                if "yer" in ne: il("Gereksiz dosyalar siliniyor"); m = int(self.kapi("temizle") or 0); R.append(("Boş yer", f"{olc.bos_yer()[0] - m / 1000:.1f} GB", f"{olc.bos_yer()[0]} GB", m > 0))
                import json
                try: r = olc.ram_sorunu(json.loads(self.kapi("ram")))
                except RuntimeError: r = None
                return R, r
            def son(v): temiz(self.b.g); self.sonuc(self.b, v[0]); v[1] and self.b.kutu(v[1]["baslik"], v[1]["yazi"]); self.geri_goster()
            self.b.is_(is_, son)

        def sonuc(self, s, R):
            n = sum(r[3] for r in R); s.bas.set_text(f"{n} ayar işe yaradı" if n else "Ayarların zaten iyi durumda"); s.alt.set_text("İşe yaramayanı geri aldım, önceki ve sonraki sayılar aşağıda." if R else "Bilgisayarda değiştirecek bir şey bulamadım.")
            if R: s.satirlar([(ad, "iyi" if k else "bilgi", f"önce {o}, sonra {y}" if o else y) if k or not o else (ad, "bilgi", f"önce {o}, denemede {y}. Geri alındı") for ad, o, y, k in R])

        def islemci_geri(self, _b): self.b.is_(lambda _i: self.kapi("islemci-geri"), lambda _v: (temiz(self.b.g), self.b.alt.set_text("İşlemci ayarı eski hâline döndü.")))

        # --- internet ---
        def ag(self):
            b = ag.baglanti()
            if not b: return self.i.alt.set_text("İnternete bağlı değilsin. Önce bağlan, sonra ölçelim.")
            if b["kotali"]:
                d = Gtk.MessageDialog(transient_for=self, modal=True, buttons=Gtk.ButtonsType.NONE, text="Bu bağlantı kotalı görünüyor", secondary_text="Ölçüm yüzlerce MB kullanır. Yine de ölçeyim mi?"); d.add_buttons("Vazgeç", 0, "Ölç", 1); t = d.run(); d.destroy()
                if t != 1: return
            def is_(il):
                if os.path.exists(DURUM + "ag.json"): il("Önceki ayar geri alınıyor"); self.kapi("ag-geri"); time.sleep(3)
                o = ag.olc(il)
                if not o["inen"] or not o["giden"] or not o["bos"]: raise RuntimeError("hız ölçülemedi. İnternet kesik ya da ölçüm sunucusu cevap vermiyor, hiçbir şey değişmedi.")
                ilk = {**o}
                return ilk, (ag.duzelt(o, self.kapi, il) if ag.aday(o) else []), o
            def son(v):
                temiz(self.i.g); o, R, y = v; w = o.get("wifi"); s = ag.sisme(o); self.sonuc(self.i, R)
                S = [("İndirme", "bilgi", f"{o['inen']} Mbit"), ("Yükleme", "bilgi", f"{o['giden']} Mbit"), ("Gecikme", "iyi" if o["bos"]["orta"] < 40 else "dikkat", f"{o['bos']['orta']} ms"),
                     ("Hat doluyken", "iyi" if s < 30 else "dikkat" if s < 100 else "kotu", f"{max(s, 0):.0f} ms eklenir. Biri indirirken oyunun takılması bundandır")]
                if o["ev"]: S.append(("Modeme kadar", "iyi" if o["ev"]["kotu"] < 15 else "dikkat", f"{o['ev']['orta']} ms, kötü anlarda {o['ev']['kotu']} ms"))
                if w: S.append(("Wi-Fi", "iyi" if w["sinyal"] >= 60 else "dikkat", f"%{w['sinyal']} sinyal, kanal {w['kanal']} ({'2.4' if w['mhz'] < 3000 else '5' if w['mhz'] < 5900 else '6'} GHz), çevrede {w['komsu']} ağ"))
                if o["dns"]: S.append(("DNS", "iyi" if o["dns"] < 30 else "dikkat", f"{o['dns']} ms"))
                self.i.satirlar([("İlk ölçüm", "bilgi", "")] + S); m = o["modem"]; l = ag.modem_onerisi(o)
                self.i.kutu("Modem" + (f": {m['ad']}" if m["ad"] else ""), "Modemin ayarını ben değiştiremem: parolası sende ve her modelin sayfası farklı. " + ("Sayfayı aç, parolanı yaz, aşağıdaki değerleri gir." if l else "Ölçtüklerime göre modemde değiştirmen gereken bir şey yok."), dugme("Modem sayfasını aç", lambda _b: Gio.AppInfo.launch_default_for_uri(m["adres"], None)))
                for a, d, n in l: self.i.kutu(f"{a}: {d}", n)
                self.i.g.pack_start(etiket("Hiçbir ayar, operatörden aldığın paketin hızını geçemez. Bunlar boşa giden hızı ve takılmayı azaltır." + (" DNS değiştiyse operatörünün aile filtresi çalışmayabilir." if any(r[0].startswith("DNS") and r[3] for r in R) else ""), "soluk"), False, False, 0)
                self.geri_goster()
            temiz(self.i.g); self.i.is_(is_, son)

        def ag_geri(self, _b): self.i.is_(lambda _i: self.kapi("ag-geri"), lambda _v: (temiz(self.i.g), self.i.alt.set_text("İnternet ayarları ilk hâline döndü.")))

        # --- görüntü ---
        def goruntu(self):
            temiz(self.r.g); s = self.r
            if self.resimler:
                self.kat = Gtk.ComboBoxText(valign=Gtk.Align.CENTER); [self.kat.append(k, y) for k, y in (("2", "2 kat büyüt"), ("4", "4 kat büyüt"), ("1", "Aynı boy, temizle"))]; self.kat.set_active(0)
                self.tur = Gtk.ComboBoxText(valign=Gtk.Align.CENTER); [self.tur.append(k, y) for k, y in (("foto", "Fotoğraf"), ("cizim", "Çizim, anime"))]; self.tur.set_active(0)
                s.kutu(os.path.basename(self.resimler[0]) if len(self.resimler) == 1 else f"{len(self.resimler)} resim", "Yanına yeni bir dosya yazılır, özgün resim kalır.", self.kat, self.tur, dugme("Güzelleştir", self.guzel, "ana"))
            s.kutu("Resimler", "Dosyalar'da resme sağ tıkla, \"Resmi güzelleştir\"." + ("" if goruntu.kurulu() else " İlk kullanımda 47 MB'lık yapay zekâ modeli iner, sonra internetsiz çalışır."))
            s.kutu("Videolar", "Dosyalar'da videoya sağ tıkla, \"Güzelleştirerek oynat\". Dosya değişmez. Ctrl+G ile özgün görüntüyle karşılaştır. En çok 1080p ve altı videoda, büyük ekranda fark eder.")
            t = Gtk.Switch(active=os.path.exists(goruntu.TV), valign=Gtk.Align.CENTER); t.connect("notify::active", self.tv); s.kutu("CAN TV yayınlarını güzelleştir", "CAN TV'nin bir sonraki açılışında geçerli olur.", t)
            s.kutu("Oyunlar", "Oyun Merkezi'nde oyunun çarkından \"Keskinlik\"i seç. Bulanık oyunlar netleşir, birkaç FPS götürebilir. FSR ve ara kare de orada.", dugme("Oyun Merkezi", lambda _b: subprocess.Popen(["oyun-merkezi"], start_new_session=True))); s.g.show_all()

        def tv(self, a, _p):
            if a.get_active(): os.makedirs(os.path.dirname(goruntu.TV), exist_ok=True); open(goruntu.TV, "w").close()
            elif os.path.exists(goruntu.TV): os.remove(goruntu.TV)

        def resim_sec(self):
            d = Gtk.FileChooserNative(title="Resim seç", transient_for=self, action=Gtk.FileChooserAction.OPEN, select_multiple=True); f = Gtk.FileFilter(); f.add_pixbuf_formats(); d.set_filter(f)
            if d.run() == Gtk.ResponseType.ACCEPT: self.resimler = d.get_filenames(); self.goruntu()

        def guzel(self, _b):
            l, kat, ciz = list(self.resimler), int(self.kat.get_active_id()), self.tur.get_active_id() == "cizim"
            def is_(il):
                yapay = goruntu.kart_var()
                if yapay and not goruntu.kurulu(): goruntu.indir(lambda y: il(f"Model iniyor: %{y}"))
                c = []
                for i, y in enumerate(l): c.append(goruntu.guzellestir(y, kat, ciz, yapay, lambda p, i=i: il(f"{i + 1}/{len(l)}. resim: %{p}")))
                return c
            def son(c):
                self.resimler = []; self.goruntu(); b = any(t == "basit" for _, t in c); self.r.alt.set_text("Hazır: " + ", ".join(os.path.basename(y) for y, _ in c) + (". Ekran kartı yapay zekâyı çalıştıramadığı için basit keskinleştirme yapıldı." if b else ""))
                subprocess.Popen(["xdg-open", c[0][0]], start_new_session=True)
            self.r.is_(is_, son)

    class Uyg(Gtk.Application):
        def __init__(self): super().__init__(application_id="tr.canos.Hiz", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        def do_command_line(self, k):
            a = k.get_arguments()[1:]; p = self.get_active_window() or Pencere(self)
            if a and a[0] in ("bilgisayar", "internet", "goruntu"): p.y.set_visible_child_name(a[0])
            if a[1:]: p.resimler = [x for x in a[1:] if os.path.isfile(x)]; p.goruntu()
            p.present(); return 0
    GLib.set_prgname("canos-hiz"); return Uyg().run(sys.argv)


if __name__ == "__main__": yazi() if "--yazi" in sys.argv else sys.exit(ac())
