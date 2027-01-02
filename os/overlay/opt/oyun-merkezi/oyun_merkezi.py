#!/usr/bin/python3
"""CAN OS Oyun Merkezi: Steam ve Windows oyunlarini tek yerden acar, ayari donanima gore secer."""
import os, shutil, subprocess, sys, threading, zipfile
import gi
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import GdkPixbuf, GLib, Gtk, Pango
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import canos_ortak, donanim, fps, oyunlar, steamayar

AYAR = os.path.expanduser("~/.config/can-os/oyun-modu")


def etiket(metin, *siniflar, **kw):
    e = Gtk.Label(label=metin, xalign=kw.get("x", 0))
    for s in siniflar:
        e.get_style_context().add_class(s)
    return e


class Pencere(Gtk.ApplicationWindow):
    def __init__(self, uyg):
        super().__init__(application=uyg, title="Oyun Merkezi", default_width=980, default_height=640,
                         window_position=Gtk.WindowPosition.CENTER, icon_name="applications-games")
        canos_ortak.tema_uygula(self)
        self.kartlar = donanim.ekran_kartlari()
        self.vulkan = None  # FSR ilk sorulduğunda bakılır
        self.iniyor = False
        self.guclu = bool(self.kartlar) and donanim.ekran_guclu_kartta(self.kartlar[0][2])
        self.mod = donanim.mod_oku()
        kutu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin=24)
        self.add(kutu)

        ust = Gtk.Box(spacing=10)
        bas = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        bas.pack_start(etiket("OYUN MERKEZİ", "altbaslik"), False, False, 0)
        bas.pack_start(etiket("Oyunların", "baslik"), False, False, 0)
        ust.pack_start(bas, False, False, 0)
        ekle = Gtk.Button(label="Oyun ekle")
        ekle.connect("clicked", self.oyun_sec)
        steam = Gtk.Button(label="Steam'i aç")
        steam.get_style_context().add_class("ana")
        steam.connect("clicked", lambda _b: self.calistir(["canos-steam"]))
        self.connect("map", lambda *_: canos_ortak.nefes(steam))
        ust.pack_end(steam, False, False, 0)
        ust.pack_end(ekle, False, False, 0)
        kutu.pack_start(ust, False, False, 0)

        serit = Gtk.Box(spacing=34)
        serit.get_style_context().add_class("serit")
        ad, vram = (self.kartlar[0][0], self.kartlar[0][1]) if self.kartlar else ("Bulunamadı", 0)
        self.sutun(serit, "Ekran kartı", ad + (f", {vram / 1024:.0f} GB" if vram else ""))
        self.sutun(serit, "Bellek", f"{donanim.bellek_mb() / 1024:.0f} GB")
        self.fps = self.sutun(serit, "Kare sınırı", "")
        self.doku = self.sutun(serit, "Önerilen doku", "")
        modlar = Gtk.Box()
        modlar.get_style_context().add_class("linked")
        modlar.get_style_context().add_class("mod")
        ilk = None
        for kod, isim in donanim.MODLAR.items():
            d = Gtk.RadioButton.new_with_label_from_widget(ilk, isim)
            d.set_mode(False)
            ilk = ilk or d
            d.set_active(kod == self.mod)
            d.connect("toggled", self.mod_degis, kod)
            modlar.pack_start(d, False, False, 0)
        modlar.set_valign(Gtk.Align.CENTER)
        serit.pack_end(modlar, False, False, 0)
        kutu.pack_start(serit, False, False, 0)
        self.hiz = Gtk.Button(no_show_all=True, halign=Gtk.Align.START)  # ekran yapabildiğinden yavaşsa görünür
        self.hiz.connect("clicked", lambda _b: self.calistir(["canos-ekran", "hizlan"]))
        kutu.pack_start(self.hiz, False, False, 0)

        kaydir = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.liste = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        kaydir.add(self.liste)
        kutu.pack_start(kaydir, True, True, 0)
        self.durum = etiket("", "soluk")
        kutu.pack_start(self.durum, False, False, 0)
        self.ayar_goster()
        self.doldur()
        self.get_screen().connect("monitors-changed", lambda _e: self.ayar_goster())
        self.connect("notify::is-active", lambda *_: self.is_active() and self.ayar_goster())

    def sutun(self, kutu, ad, deger):
        s = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        s.pack_start(etiket(ad, "soluk"), False, False, 0)
        d = etiket(deger, "deger")
        s.pack_start(d, False, False, 0)
        kutu.pack_start(s, False, False, 0)
        return d

    def ayar_goster(self):
        self.gen, self.yuk, self.hz = donanim.ekran()
        self.ortam, bilgi = donanim.ayar_sec(self.mod, self.kartlar, self.hz, self.guclu)
        self.fps.set_text(bilgi["fps"])
        self.doku.set_text(bilgi["doku"])
        en = donanim.ekran_en_hizli()
        self.hiz.set_label(f"Ekranın şu an {self.hz} Hz, {en} Hz yapabiliyor. Hızlandır")
        self.hiz.set_visible(en > self.hz + 2)

    def mod_degis(self, dugme, kod):
        if not dugme.get_active():
            return
        self.mod = kod
        os.makedirs(os.path.dirname(AYAR), exist_ok=True)
        with open(AYAR, "w") as f:
            f.write(kod)
        self.ayar_goster()
        self.durum.set_text("Ayar kaydedildi. Bundan sonra açacağın oyunda geçerli olur.")

    def doldur(self):
        for c in self.liste.get_children():
            c.destroy()
        toplam = 0
        self.olcum = fps.olcumler()
        for baslik, oyun in (("CAN oyunları", oyunlar.can_oyunlari()), ("Steam", oyunlar.steam_oyunlari()),
                             ("Windows oyunları", oyunlar.windows_oyunlari())):
            if not oyun:
                continue
            toplam += len(oyun)
            self.liste.pack_start(etiket(baslik, "deger"), False, False, 0)
            izgara = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=14, row_spacing=14,
                                 min_children_per_line=2, max_children_per_line=8, homogeneous=True,
                                 halign=Gtk.Align.START)
            for o in oyun:
                izgara.add(self.kart(o))
            self.liste.pack_start(izgara, False, False, 0)
        canos_ortak.belir([c for f in self.liste.get_children() if isinstance(f, Gtk.FlowBox) for c in f.get_children()], aralik=35, sure=260, gecikme=60)
        self.durum.set_text(f"{toplam} oyun" if toplam else
                            "Henüz oyun yok. Steam'i açıp bir oyun kur ya da \"Oyun ekle\" ile dosya seç.")
        self.show_all()

    def kart(self, o):
        d = Gtk.Button()
        d.get_style_context().add_class("kart")
        k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        kapak = Gtk.Box(width_request=150, height_request=190)
        kapak.get_style_context().add_class("kapak")
        if o["kapak"]:
            kapak.pack_start(Gtk.Image.new_from_pixbuf(
                GdkPixbuf.Pixbuf.new_from_file_at_scale(o["kapak"], 150, 225, True)), True, True, 0)
        else:
            kapak.pack_start(etiket(o["ad"][:1].upper(), "harf", x=.5), True, True, 0)
        k.pack_start(kapak, False, False, 0)
        ad = etiket(o["ad"], "deger")
        ad.set_ellipsize(Pango.EllipsizeMode.END)
        ad.set_max_width_chars(16)
        alt = {"windows": "Windows oyunu", "can": "CAN oyunu"}.get(o["tur"]) or (
            f"Steam, {o['boyut'] / 1e9:.1f} GB" if o["hazir"] else "Steam, indiriliyor")
        yazi = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin=12)
        yazi.pack_start(ad, False, False, 0)
        olcum = self.olcum.get(oyunlar.anahtar(o))
        if olcum and olcum.get("fps"):
            alt = f"Son oyun: {olcum['fps']} FPS"
        yazi.pack_start(etiket(alt, "soluk"), False, False, 0)
        k.pack_start(yazi, False, False, 0)
        d.add(k)
        d.connect("clicked", lambda _b: self.oyna(o))
        ust = Gtk.Overlay()
        ust.add(d)
        a = Gtk.Button(halign=Gtk.Align.END, valign=Gtk.Align.START, margin=8, tooltip_text="Bu oyunun ayarı")
        a.set_image(Gtk.Image.new_from_icon_name("preferences-system-symbolic", Gtk.IconSize.BUTTON))
        a.get_accessible().set_name(f"{o['ad']} ayarı")
        a.get_style_context().add_class("ayar")
        a.connect("clicked", self.oyun_ayari, o)
        ust.add_overlay(a)
        return ust

    def fsr_engeli(self, o):
        """FSR bu oyunda neden açılamaz? Açılabiliyorsa boş; yalnız GE-Proton eksikse "indir"."""
        if not o["proton"]:
            return "Kare sınırı ve FSR yalnız Proton ile çalışan Windows oyunlarında var. Oyunu bir kez açtıysan ve bu yazı duruyorsa oyun Linux sürümüyle çalışıyor."
        if self.vulkan is None:
            self.vulkan = steamayar.vulkan_uygun()
        if not self.vulkan:
            return "Ekran kartı ya da sürücüsü FSR için gereken Vulkan 1.3'ü vermiyor."
        return "" if steamayar.ge_kurulu() else "indir"

    def oyun_ayari(self, dugme, o):
        anahtar, steam = oyunlar.anahtar(o), o["tur"] == "steam"
        dx = bool(o.get("proton")) or o["tur"] == "windows"  # kare siniri ve keskinlik DXVK/Vulkan ister
        p = donanim.profiller().get(anahtar, {})
        k = Gtk.Grid(column_spacing=14, row_spacing=10, margin=16, width_request=300)
        k.attach(etiket(o["ad"], "deger"), 0, 0, 2, 1)

        def secim(satir, ad, secenekler, simdiki, var=True):
            if var:
                k.attach(etiket(ad, "soluk"), 0, satir, 1, 1)
            c = Gtk.ComboBoxText(hexpand=True)
            for kod, isim in secenekler:
                c.append(kod, isim)
            if not c.set_active_id(simdiki):
                c.set_active(0)
            if var:
                k.attach(c, 1, satir, 1, 1)
            return c

        mod = secim(1, "Mod", [("", f"Genel ayar ({donanim.MODLAR[self.mod]})"), *donanim.MODLAR.items()], p.get("mod", ""), o["tur"] != "can")
        kareler = sorted({n for n in (30, 40, 60, 90, 120, 144, 165) if n < self.hz} | {self.hz, p.get("kare") or self.hz})
        kare = secim(2, "Kare sınırı", [("", "Moda göre"), *((str(n), f"{n} FPS") for n in kareler), ("0", "Sınırsız")],
                     str(p.get("kare", "")), o["tur"] != "can")
        engel = self.fsr_engeli(o) if steam else " "
        oneri = donanim.fsr_onerisi(self.kartlar[0][1] if self.kartlar else 0, self.gen * self.yuk)
        fsr = secim(3, "FSR", [("", "Kapalı"), *((kod, ad + " (önerilen)" * (kod == oneri)) for kod, (ad, _) in donanim.FSR.items())], p.get("fsr", ""), steam)
        fsr.set_sensitive(not engel)
        kare.set_sensitive(dx)
        kipler = sorted(donanim.kucuk_kipler(*donanim.ekran_kipleri()[1:]), reverse=True)
        boy = secim(4, "Çözünürlük", [("", "Ekranla aynı"), *((f"{g}x{y}", f"{g}x{y}") for g, y in kipler)], p.get("boy", ""))
        boy.set_sensitive(bool(kipler))
        boy.set_tooltip_text("Ekran yalnız bu oyun açıkken küçülür, kapanınca eski hâline döner. Oyun hızlanır, görüntü biraz bulanıklaşır.")
        ara = Gtk.CheckButton(label="Ara kare üret", active=bool(p.get("ara")))
        if dx and donanim.ara_kare_uygun(self.kartlar):
            uygun = self.hz >= donanim.ARA_KARE_HZ
            ara.set_sensitive(uygun or ara.get_active())
            ara.set_tooltip_text(
                "Hareket daha akıcı görünür, kumanda biraz geç tepki verir. Oyun zaten 50-60 FPS veriyorsa işe yarar. "
                "Oyunun kendi kare üretimi (DLSS) açıksa kullanma." if uygun else
                f"Ekranın şu an {self.hz} Hz. Ara kare {donanim.ARA_KARE_HZ} Hz ve üstü ekranda çalışır.")
            k.attach(ara, 0, 6, 2, 1)
        keskin = secim(5, "Keskinlik", [("", "Kapalı"), *((kod, ad) for kod, (ad, _) in donanim.KESKIN.items())], p.get("keskin", ""), o["tur"] != "can")
        keskin.set_sensitive(dx and os.path.exists(donanim.VKBASALT))
        keskin.set_tooltip_text("Bulanık oyunu netleştirir, birkaç FPS götürebilir. Oyunda Home tuşu açıp kapatır, 64 bit oyunlarda çalışır. "
                                "Hile korumalı çevrimiçi oyunlarda kapalı tut.")
        goster = Gtk.CheckButton(label="FPS'i ekranda göster", active=bool(p.get("goster")))
        if o["tur"] != "can":
            goster.set_tooltip_text("Oyunun sol üstünde saniyedeki kare sayısı yazar. Hile korumalı çevrimiçi oyunlarda kapalı tut.")
            k.attach(goster, 0, 7, 2, 1)
        aciklama = etiket("", "soluk")
        aciklama.set_line_wrap(True)
        aciklama.set_max_width_chars(38)
        k.attach(aciklama, 0, 8, 2, 1)
        if engel == "indir":
            aciklama.set_text(f"Ekranın {self.gen}x{self.yuk}, bu kart için FSR önerilir. " * bool(oneri) + "FSR için GE-Proton gerekir. Yaklaşık 500 MB iner, diskte 1,5 GB kadar yer tutar.")
            b = Gtk.Button(label="İndiriliyor" if self.iniyor else "GE-Proton'u indir", sensitive=not self.iniyor)
            b.connect("clicked", lambda _b: (pencere.popdown(), self.ge_indir()))
            k.attach(b, 0, 9, 2, 1)
        elif engel.strip():
            aciklama.set_text(engel)

        def degisti(_c):
            yeni = {"mod": mod.get_active_id(), "kare": kare.get_active_id(), "fsr": fsr.get_active_id()}
            yeni = {a: d for a, d in yeni.items() if d}
            if "kare" in yeni:
                yeni["kare"] = int(yeni["kare"])
            if ara.get_active():
                yeni["ara"] = 1
            if goster.get_active():
                yeni["goster"] = 1
            if engel:
                yeni.pop("fsr", None)
            if keskin.get_active_id():
                yeni["keskin"] = keskin.get_active_id()
            if boy.get_active_id():
                yeni["boy"] = boy.get_active_id()
            if "fsr" in yeni:
                yeni["arac"] = steamayar.ge_kurulu()[0]
                oran = donanim.FSR[yeni["fsr"]][1]
                kucuk = f" {self.gen / oran:.0f}x{self.yuk / oran:.0f}" if self.gen else " daha düşük bir"
                aciklama.set_text(f"Oyunun içinde tam ekranı ve{kucuk} çözünürlüğü seç. FSR görüntüyü ekranına büyütür.")
            elif not engel:
                aciklama.set_text(f"Ekranın {self.gen}x{self.yuk}. Oyun ağır gelirse FSR'ı aç: oyun daha küçük çizilir, kart daha az yorulur." if oneri else "")
            aciklama.set_visible(bool(aciklama.get_text()))
            if _c is None:
                return
            donanim.profil_yaz(anahtar, yeni)
            tamam = not steam or steamayar.uygula() or (steamayar.bagli(o["id"]) and _c is not fsr)
            self.durum.set_text(f"{o['ad']} ayarı kaydedildi. " + (
                "Oyunun bir sonraki açılışında geçerli olur." if tamam else "Steam'i kapatıp yeniden açınca geçerli olur."))

        for c in (mod, kare, fsr, boy, keskin):
            c.connect("changed", degisti)
        ara.connect("toggled", degisti)
        goster.connect("toggled", degisti)
        pencere = Gtk.Popover(relative_to=dugme)
        pencere.get_style_context().add_class("canos")
        pencere.add(k)
        pencere.connect("closed", lambda w: GLib.idle_add(w.destroy))
        k.show_all()
        degisti(None)
        pencere.popup()

    def ge_indir(self):
        self.iniyor = True
        self.durum.set_text("GE-Proton indiriliyor")

        def is_parcasi():
            try:
                ad = steamayar.ge_indir(lambda y: GLib.idle_add(self.durum.set_text, f"GE-Proton indiriliyor: %{y}"))
                son = f"{ad} hazır. Oyunun ayarından FSR'ı seçebilirsin."
            except Exception as h:  # ağ, disk ya da dosya hatası: kullanıcıya söylenir, oyunlar etkilenmez
                son = f"GE-Proton indirilemedi: {h}"
            GLib.idle_add(bitti, son)

        def bitti(son):
            self.iniyor = False
            self.durum.set_text(son)

        threading.Thread(target=is_parcasi, daemon=True).start()

    def oyna(self, o):
        if o["tur"] == "steam":
            self.calistir(["canos-steam", f"steam://rungameid/{o['id']}"])
        else:
            self.calistir(o.get("komut") or ["canos-exe", o["yol"]], os.path.dirname(o["yol"]), oyunlar.anahtar(o))
        self.durum.set_text(f"{o['ad']} açılıyor")

    def calistir(self, komut, klasor=None, oyun=None):
        if not shutil.which(komut[0]):
            self.durum.set_text(f"{komut[0]} kurulu değil.")
            return
        # Steam ayarini ve oyun guc modunu canos-steam kendisi kurar.
        on = ["gamemoderun"] if komut[0] != "canos-steam" and shutil.which("gamemoderun") else []
        if oyun:  # ayari kurar, oyun kapaninca geri alir
            on = ["canos-oyun-ayar"] + on
        self.ayar_goster()  # ekran bu arada degismis olabilir
        subprocess.Popen(on + komut, cwd=klasor, env={**os.environ, **self.ortam, **({"CANOS_OYUN": oyun} if oyun else {})}, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def oyun_sec(self, _b):
        s = Gtk.FileChooserNative.new("Oyun dosyasını seç", self, Gtk.FileChooserAction.OPEN, "Ekle", "Vazgeç")
        f = Gtk.FileFilter()
        f.set_name("Oyun (.canoyun, .exe)")
        for d in ("*.canoyun", "*.exe", "*.EXE"):
            f.add_pattern(d)
        s.add_filter(f)
        if s.run() == Gtk.ResponseType.ACCEPT:
            yol, ad = s.get_filename(), ""
            if yol.lower().endswith(".canoyun"):
                try:
                    ad = oyunlar.can_kur(yol)
                except (OSError, ValueError, KeyError, zipfile.BadZipFile) as h:
                    s.destroy()
                    return self.durum.set_text(f"Oyun kurulamadı: {h}")
            else:
                oyunlar.windows_ekle(yol)
            self.doldur()
            if ad:
                self.durum.set_text(f"{ad} kuruldu.")
        s.destroy()


class Uygulama(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="os.can.OyunMerkezi")

    def do_activate(self):
        if self.get_active_window():
            return self.get_active_window().present()
        Pencere(self).show_all()


if __name__ == "__main__":
    Uygulama().run(None)
