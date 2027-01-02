#!/usr/bin/python3
"""Sistem Hakkında ve Test: bilgisayarı tanıtır, tek düğmeyle dener, sonucu tek ekranda (tek fotoğrafta) gösterir.
Yalnız açıkken çalışır, arkada bir şey bırakmaz, hiçbir yere bilgi göndermez."""
import glob, os, re, shutil, subprocess, sys, threading, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import donanim

IYI, DIKKAT, KOTU, BILGI = "iyi", "dikkat", "kotu", "bilgi"
ISARET = {IYI: "✓", DIKKAT: "!", KOTU: "✗", BILGI: "•"}
INDIR = "http://archive.ubuntu.com/ubuntu/dists/noble/main/binary-amd64/Packages.gz"
SES = "/usr/share/sounds/canos/kartal.wav"


def calistir(*komut, sure=8):
    """(çıkış kodu, metin). Program yoksa ya da takılırsa kod None."""
    try:
        c = subprocess.run(komut, capture_output=True, text=True, timeout=sure, env={**os.environ, "LC_ALL": "C.UTF-8"})
        return c.returncode, c.stdout + c.stderr
    except (OSError, subprocess.TimeoutExpired):
        return None, ""


# ---- Her sınama (durum, metin) döndürür ----
def sistem():
    surum = donanim._oku("/etc/can-os/surum")
    m = re.search(r"CANOS_SURUM=\"?([\w.]+)", surum)
    canli = " (USB'den, kurulu değil)" if os.path.isdir("/run/casper") or "boot=casper" in donanim._oku("/proc/cmdline") else ""
    kod, a = calistir("systemd-analyze", "time")
    sn = re.search(r"= ([\w. ]+?)\s*$", a.splitlines()[0]) if kod == 0 and a else None
    return BILGI, f"CAN OS {m[1] if m else '?'}{canli}, Linux {os.uname().release}" + (f", açılış {sn[1]}" if sn else "")


def islemci():
    m = re.search(r"^model name.*?: (.+)$", donanim._oku("/proc/cpuinfo"), re.M)
    return BILGI, f"{m[1] if m else 'Bilinmiyor'}, {os.cpu_count()} iş parçacığı"


def bellek():
    b = donanim._oku("/proc/meminfo")
    oku = lambda ad: int(re.search(ad + r":\s+(\d+)", b)[1]) / 1048576
    top, bos = oku("MemTotal"), oku("MemAvailable")
    return (DIKKAT if bos < 1 else IYI), f"{top:.0f} GB, kullanılan {top - bos:.1f} GB"


def disk():
    d = shutil.disk_usage(os.path.expanduser("~")); bos = d.free / 1e9
    return (KOTU if bos < 2 else DIKKAT if bos < 15 else IYI), f"{bos:.0f} GB boş (toplam {d.total / 1e9:.0f} GB)"


def ekran_karti():
    kartlar = donanim.ekran_kartlari()
    if not kartlar:
        return KOTU, "Bulunamadı"
    metin = " + ".join(ad + (f" {v / 1024:.0f} GB" if v else "") + f" ({s})" for ad, v, s in kartlar)
    return (DIKKAT if all(s in ("nouveau", "simpledrm") for *_, s in kartlar) else IYI), metin


def ekran():
    ad, (g, y, hz), _ = donanim.ekran_kipleri()
    if not g:
        return KOTU, "Okunamadı"
    en = donanim.ekran_en_hizli()
    return (DIKKAT if en - hz > 2 else IYI), f"{g}x{y}, {hz:.0f} Hz" + (f" (bu ekran {en:.0f} Hz de yapabiliyor)" if en - hz > 2 else "")


def surucusuz(metin):
    """lspci -k çıktısından sürücüsü olmayan ağ, ses ve ekran aygıtları."""
    yok = []
    for b in re.split(r"\n(?=\S)", metin):
        m = re.match(r"\S+ (Network|Ethernet|Audio|VGA|3D|Display|Multimedia)[^:]*: (.+)", b)
        if m and "Kernel driver in use" not in b:
            yok.append(re.sub(r"\s*\(rev.*", "", m[2])[:60])
    return yok


def suruculer():
    kod, m = calistir("lspci", "-k")
    if kod != 0:
        return DIKKAT, "Bakılamadı"
    yok = surucusuz(m)
    return (KOTU, "Çalışmayan parça: " + ", ".join(yok)) if yok else (IYI, "Ağ, ses ve ekran parçalarının sürücüsü var")


def yol_aygiti(metin):
    m = re.search(r"^default .*?dev (\S+)", metin, re.M)
    return m[1] if m else ""


def internet(ac=urllib.request.urlopen, sinir_sn=4):
    a = yol_aygiti(calistir("ip", "route")[1])
    if not a:
        return KOTU, "Bağlı değil"
    tur = "Wi-Fi" if os.path.isdir(f"/sys/class/net/{a}/wireless") else "kablo"
    try:
        t = time.monotonic(); boyut = 0
        with ac(INDIR, timeout=8) as r:
            gecikme = (time.monotonic() - t) * 1000; t = time.monotonic()
            while time.monotonic() - t < sinir_sn and (p := r.read(65536)):
                boyut += len(p)
        hiz = boyut * 8 / 1e6 / max(time.monotonic() - t, .001)
    except OSError:
        return KOTU, f"{tur} takılı ama internete ulaşılamadı"
    return (DIKKAT if hiz < 5 else IYI), f"{tur}, en az {hiz:.0f} Mbit/sn, yanıt {gecikme:.0f} ms"


def ses():
    kod, m = calistir("pactl", "get-default-sink")
    cikis = m.strip()
    if kod != 0 or not cikis or "auto_null" in cikis:
        return KOTU, "Ses çıkışı bulunamadı"
    ad = re.search(rf"Name: {re.escape(cikis)}\n\s*Description: (.+)", calistir("pactl", "list", "sinks")[1])
    if calistir("pw-play", SES, sure=15)[0] != 0:
        return KOTU, f"{ad[1] if ad else cikis}: ses çalınamadı"
    return DIKKAT, ad[1] if ad else cikis


def vulkan_karti(metin):
    m = re.search(r"Selected GPU \d+: (.+?), type: (\w+)", metin)
    return (m[1], m[2]) if m else ("", "")


def cizim(kip, kare):
    """vkcube ile kare/saniye. İlk açılış süresi, kısa ikinci çalıştırmayla düşülür."""
    sureler = []
    for n in (20, kare):
        t = time.monotonic()
        kod, m = calistir("vkcube", "--c", str(n), "--present_mode", str(kip), "--width", "1280", "--height", "720", "--suppress_popups", sure=20)
        if kod != 0:
            return 0, m
        sureler.append(time.monotonic() - t)
    return (kare - 20) / max(sureler[1] - sureler[0], .001), m


def akicilik():
    hz = donanim.ekran()[2]
    fps, m = cizim(2, 20 + hz * 3)      # 3 saniye, ekranla eşit
    if not fps:
        return KOTU, "3B çizim açılmadı"
    return (IYI if fps > hz * .9 else DIKKAT), f"{min(fps, hz):.0f} / {hz} kare (ekranın hızına ne kadar yetişiyor)"


def uc_boyut():
    fps, m = cizim(0, 1500)
    ad, tur = vulkan_karti(m)
    if not fps:
        return KOTU, "3B çizim açılmadı"
    if tur.lower() == "cpu":
        return KOTU, f"Ekran kartı değil işlemci çiziyor ({fps:.0f} FPS), oyunlar akmaz"
    return IYI, f"{ad}: basit sahnede {fps:.0f} FPS (oyun FPS'i değildir)"


def yapay_zeka():
    kod, m = calistir("/opt/llama/llama-server", "--list-devices", sure=20)
    kart = re.findall(r"^\s+(?:Vulkan|CUDA)\d+: (.+)$", m, re.M)
    if kod is None:
        return KOTU, "Yapay zekâ motoru açılmadı"
    return (IYI, "Ekran kartında çalışır: " + ", ".join(kart)) if kart else (DIKKAT, "Yalnız işlemcide çalışır (yavaş)")


def sicaklik():
    en = 0
    for y in glob.glob("/sys/class/hwmon/hwmon*"):
        if donanim._oku(y + "/name") in ("k10temp", "coretemp", "zenpower"):
            en = max([en] + [int(v) // 1000 for f in glob.glob(y + "/temp*_input") if (v := donanim._oku(f)).isdigit()])
    kod, m = calistir("nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader")
    kart = int(m.split()[0]) if kod == 0 and m.split() and m.split()[0].isdigit() else 0
    if not en and not kart:
        return BILGI, "Ölçer bulunamadı"
    metin = ", ".join(([f"işlemci {en}°C"] if en else []) + ([f"ekran kartı {kart}°C"] if kart else []))
    return (DIKKAT if max(en, kart) >= 85 else IYI), metin


def hatalar():
    kod, m = calistir("systemctl", "--failed", "--no-legend", "--plain")
    adlar = [s.split()[0] for s in m.splitlines() if s.strip()] if kod == 0 else []
    return (DIKKAT, "Açılamayan hizmet: " + ", ".join(adlar)) if adlar else (IYI, "Açılamayan hizmet yok")


HEMEN = [("Sistem", sistem), ("İşlemci", islemci), ("Bellek", bellek), ("Disk", disk), ("Ekran kartı", ekran_karti), ("Ekran", ekran)]
DENE = [("Sürücüler", suruculer), ("İnternet", internet), ("Yapay zekâ", yapay_zeka), ("Akıcılık", akicilik), ("3B hız", uc_boyut),
        ("Sıcaklık", sicaklik), ("Hizmetler", hatalar), ("Ses", ses)]


def guvenli(sinama):
    try:
        return sinama()
    except Exception as e:      # tek sınama bozulsa da öbürleri sürsün
        return DIKKAT, f"Bakılamadı ({type(e).__name__})"


def pencere_ac():
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk, Pango
    import canos_ortak

    def etiket(metin, *sinif, x=0):
        e = Gtk.Label(label=metin, xalign=x)
        for s in sinif:
            e.get_style_context().add_class(s)
        return e

    RENK = {IYI: "#5ddc8b", DIKKAT: "#ffc24d", KOTU: "#ff6b6b", BILGI: "#98a0b8"}

    class Pencere(Gtk.ApplicationWindow):
        def __init__(self, uyg):
            super().__init__(application=uyg, title="Sistem Hakkında ve Test", default_width=860, window_position=Gtk.WindowPosition.CENTER, icon_name="canos")
            canos_ortak.tema_uygula(self)
            kutu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin=24); self.add(kutu)
            ust = Gtk.Box(spacing=10); bas = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            bas.pack_start(etiket("CAN OS", "altbaslik"), False, False, 0)
            self.baslik = etiket("Bu bilgisayar", "baslik"); bas.pack_start(self.baslik, False, False, 0)
            ust.pack_start(bas, True, True, 0)
            self.dugme = Gtk.Button(label="Bilgisayarı test et", valign=Gtk.Align.CENTER); self.dugme.get_style_context().add_class("ana")
            self.dugme.connect("clicked", self.basla); ust.pack_end(self.dugme, False, False, 0)
            kutu.pack_start(ust, False, False, 0)
            self.izgara = Gtk.Grid(column_spacing=16, row_spacing=9); self.izgara.get_style_context().add_class("serit")
            kutu.pack_start(self.izgara, False, False, 0)
            self.satirlar = {}; self.sonuc = {}
            for ad, f in HEMEN:
                self.yaz(ad, *guvenli(f))
            self.alt = etiket("Test yaklaşık yarım dakika sürer: kısa bir ses çalar, ekranda küçük bir küp döner.", "soluk")
            kutu.pack_start(self.alt, False, False, 0)
            self.duydu = Gtk.Box(spacing=10, no_show_all=True)
            s = etiket("Kartal sesini duydun mu?", "deger"); self.duydu.pack_start(s, False, False, 0); s.show()
            for ad, d, m in (("Duydum", IYI, "duyuldu"), ("Duymadım", KOTU, "duyulmadı")):
                b = Gtk.Button(label=ad); b.connect("clicked", self.ses_yaniti, d, m); self.duydu.pack_start(b, False, False, 0); b.show()
            kutu.pack_start(self.duydu, False, False, 0)
            self.show_all()

        def yaz(self, ad, durum, metin):
            if ad not in self.satirlar:
                n = len(self.satirlar); i, d = etiket(""), etiket("", "deger")
                d.set_line_wrap(True); d.set_max_width_chars(70); d.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
                self.izgara.attach(i, 0, n, 1, 1); self.izgara.attach(etiket(ad, "soluk"), 1, n, 1, 1); self.izgara.attach(d, 2, n, 1, 1)
                self.satirlar[ad] = (i, d); self.izgara.show_all()
            i, d = self.satirlar[ad]
            i.set_markup(f'<span foreground="{RENK[durum]}" weight="heavy" size="large">{ISARET[durum]}</span>'); d.set_text(metin)
            self.sonuc[ad] = (durum, metin)

        def basla(self, _d):
            self.dugme.set_sensitive(False); self.duydu.hide(); self.baslik.set_text("Test ediliyor…")
            for ad, _ in DENE:
                self.yaz(ad, BILGI, "bekliyor")
            def is_():
                for ad, f in HEMEN + DENE:
                    GLib.idle_add(self.yaz, ad, *guvenli(f))
                GLib.idle_add(self.bitti)
            threading.Thread(target=is_, daemon=True).start()

        def ozet(self):
            kotu, dikkat = (sum(d == k for d, _ in self.sonuc.values()) for k in (KOTU, DIKKAT))
            self.baslik.set_text("Her şey çalışıyor" if not kotu + dikkat else f"{kotu} sorun, {dikkat} uyarı")

        def bitti(self):
            self.dugme.set_sensitive(True); self.dugme.set_label("Yeniden test et"); self.ozet()
            self.alt.set_text(time.strftime("Test bitti: %d.%m.%Y %H:%M. Sorun varsa bu pencerenin fotoğrafını gönder."))
            if self.sonuc["Ses"][0] == DIKKAT:
                self.baslik.set_text("Son bir soru kaldı"); self.duydu.show()

        def ses_yaniti(self, _d, durum, metin):
            self.duydu.hide(); self.yaz("Ses", durum, f"{self.sonuc['Ses'][1]}: {metin}"); self.ozet()

    uyg = Gtk.Application(application_id="tr.canos.Hakkinda")
    uyg.connect("activate", lambda u: (u.get_active_window() or Pencere(u)).present())
    return uyg.run([sys.argv[0]])


if __name__ == "__main__":
    if "--yazi" in sys.argv:        # uçbirim için: aynı sınamalar, düz yazı
        for ad, f in HEMEN + DENE:
            d, m = guvenli(f); print(f"{ISARET[d]} {ad}: {m}", flush=True)
    else:
        sys.exit(pencere_ac())
