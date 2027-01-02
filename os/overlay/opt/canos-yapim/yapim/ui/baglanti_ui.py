import os
from gi.repository import Gtk
import webbrowser
from .. import baglanti, canva, opusclip
from .taban import Pencere as Taban, etiket

NOT = {
    "canva": "Canva için bir kez kendi geliştirici uygulamanı açman gerekir (adımlar README'de, 'Canva kurulum adımları'). Uygulamanın kimliğini (client id) ve gizli anahtarını (client secret) gir, 'Canva'ya giriş yap' de; tarayıcıda Canva açılır, izin verirsin. Sonra bir sunumu Canva'ya aktarabilirsin.",
    "alo": "ALO'daki iş kutusunu okur (yalnız okuma). Anahtarı SEN seçersin: Supabase'te 'kutu-oku' kapısına yazdığın uzun parola; aynısını buraya gir. Parolayı hiçbir yere (sohbete, dosyaya) yazma. Boşsa kapı kapalı kalır.",
    "opusclip": "OpusClip API'si Pro (Beta), Max ve Business planlarında var; ayda 900 kredi sınırı olabilir. Anahtarı OpusClip panonda (clip.opus.pro, sol alt) bulursun. Yalnız herkese açık video bağlantısı gönderilir.",
}


class Pencere(Taban):
    def __init__(self, uyg, istek=""):
        super().__init__(uyg, "Bağlantılar", "Yapım Stüdyosu", yuksek=620)
        self.kutu.pack_start(etiket("Dış servisler varsayılan olarak KAPALI. Açarsan, her gönderimden önce ne gideceği sana sorulur.", "soluk"), False, False, 0)
        self.giris, self.kutular = {}, {}
        for servis, b in baglanti.SERVISLER.items():
            self.kutu.pack_start(etiket(b["ad"], "baslik"), False, False, 0)
            self.kutu.pack_start(etiket(NOT[servis], "soluk"), False, False, 0)
            g = Gtk.Entry(placeholder_text="Anahtar (yalnız bu bilgisayarda, sadece sen okuyabilirsin)" if servis != "canva" else "Canva uygulamasının gizli anahtarı (client secret)", hexpand=True, visibility=False)
            self.giris[servis] = g
            if servis == "canva":
                self.canva_id = Gtk.Entry(placeholder_text="Canva uygulamasının kimliği (client id)", hexpand=True)
                self.satir(self.canva_id, g)
                self.satir(self.dugme("Canva'ya giriş yap", self.canva_giris_tikla, ana=True), self.dugme("Sunumu Canva'ya aktar…", self.canva_aktar_tikla), self.dugme("Kapat ve anahtarları sil", lambda s=servis: self.kapat_tikla(s)))
            else:
                self.satir(g, self.dugme("Aç", lambda s=servis: self.ac_tikla(s), ana=True), self.dugme("Kapat ve anahtarı sil", lambda s=servis: self.kapat_tikla(s)))
            self.kutular[servis] = {}
            for izin, (ne, gider) in b["izinler"].items():
                c = Gtk.CheckButton(label=f"{ne}  —  {gider}"); c.set_active(True); self.kutular[servis][izin] = c
                self.kutu.pack_start(c, False, False, 0)
        self.video = Gtk.Entry(placeholder_text="OpusClip için video bağlantısı (https://...)", hexpand=True)
        self.satir(self.video, self.dugme("OpusClip ile klip çıkar", self.klip_tikla))
        self.kutu.pack_start(etiket("Gönderim kaydı (içerik yazılmaz): " + baglanti.gunluk_yolu(), "soluk"), False, False, 0)
        self.yenile(); self.bitir()

    def yenile(self):
        d = baglanti.durum()
        self.mesaj("  ".join(f"{v['ad']}: {'AÇIK' if v['acik'] else 'kapalı'}" for v in d.values()))

    def ac_tikla(self, servis):
        izinler = [i for i, c in self.kutular[servis].items() if c.get_active()]
        try:
            baglanti.ac(servis, self.giris[servis].get_text(), izinler)
        except ValueError as e:
            return self.mesaj("Hata: " + str(e))
        self.giris[servis].set_text(""); self.yenile()

    def canva_giris_tikla(self, tarayici=webbrowser.open):
        try:
            canva.giris_ac(self.canva_id.get_text(), self.giris["canva"].get_text())
        except ValueError as e:
            return self.mesaj("Hata: " + str(e))
        self.giris["canva"].set_text(""); self.mesaj("Tarayıcıda Canva açılıyor; izin ver, sonra buraya dön (en fazla 3 dakika bekler)…")
        self.arka(lambda: canva.giris_yap(tarayici), lambda s, h: self.mesaj("Hata: " + self.hata_metni(h) if h else "Canva girişi tamamlandı.") or self.yenile_durum())

    def yenile_durum(self):
        d = baglanti.durum()["canva"]
        self.mesaj(self.durum.get_text() + ("" if not d["acik"] else "  (Canva giriş: " + ("tamam" if d["anahtar_var"] else "bekliyor") + ")"))

    def canva_aktar_tikla(self):
        if not baglanti.durum()["canva"]["anahtar_var"]:
            return self.mesaj("Önce Canva'ya giriş yap.")
        yol = self.dosya_sec("Aktarılacak sunum (.pptx)")
        if not yol:
            return
        if not self.sor(baglanti.onay_metni("canva", "aktar") + f"\n{yol}"):
            return self.mesaj("Gönderilmedi.")
        self.mesaj("Canva'ya aktarılıyor…")
        baslik = os.path.splitext(os.path.basename(yol))[0]
        self.arka(lambda: canva.pptx_aktar(yol, baslik, lambda m: True), lambda s, h: self.mesaj("Hata: " + self.hata_metni(h) if h else "Canva aktarmayı başlattı; tasarım Canva'da görünecek."))   # onay yukarida ana parcacikta alindi

    def kapat_tikla(self, servis):
        baglanti.kapat(servis); self.giris[servis].set_text(""); self.yenile()

    def klip_tikla(self):
        url = self.video.get_text().strip()
        if not baglanti.izinli_mi("opusclip", "klip"):
            return self.mesaj("Önce OpusClip bağlantısını aç.")
        if not self.sor(baglanti.onay_metni("opusclip", "klip") + f"\n{url}"):
            return self.mesaj("Gönderilmedi.")
        self.mesaj("OpusClip'e gönderiliyor…")
        def bitti(s, h):
            self.mesaj("Hata: " + self.hata_metni(h) if h else "OpusClip projeyi başlattı. Kimlik: " + str(s[0]) + " (klipler hazır olunca OpusClip panosunda görünür).")
        self.arka(lambda: opusclip.proje_olustur(url, lambda m: True), bitti)   # onay yukarida ana parcacikta alindi
