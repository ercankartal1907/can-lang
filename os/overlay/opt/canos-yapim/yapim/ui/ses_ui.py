import os
from gi.repository import Gtk
from .. import kurgu, motorlar, seslendir as motor
from .taban import Pencere as Taban, etiket, yeni_yol


class Pencere(Taban):
    def __init__(self, uyg, istek=""):
        super().__init__(uyg, "Türkçe Seslendirme", "Yapım Stüdyosu", yuksek=520)
        self.metin = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD, vexpand=True)
        self.metin.get_buffer().set_text(istek if istek and len(istek) > 25 else "")
        kay = Gtk.ScrolledWindow(vexpand=True); kay.add(self.metin)
        self.kutu.pack_start(etiket("Seslendirilecek metin", "soluk"), False, False, 0)
        self.kutu.pack_start(kay, True, True, 0)
        self.video = Gtk.Entry(placeholder_text="Video (isteğe bağlı; yoksa yalnız ses dosyası yapılır)", hexpand=True, editable=False)
        self.satir(self.video, self.dugme("Video seç…", self.sec))
        self.karisik = Gtk.CheckButton(label="Videonun eski sesini kısıp üstüne ekle")
        self.satir(self.karisik, self.dugme("Seslendir", self.tikla, ana=True))
        self.kutu.pack_start(etiket("Ses cihazında üretilir, internet gerekmez. " + motor.LISANS_NOTU, "soluk"), False, False, 0)
        self.bitir()

    def sec(self):
        yol = self.dosya_sec("Video seç")
        if yol:
            self.video.set_text(yol)

    def _metin(self):
        b = self.metin.get_buffer()
        return b.get_text(b.get_start_iter(), b.get_end_iter(), False).strip()

    def bitti(self, cikti, hata):
        if isinstance(hata, kurgu.Beklemede):
            return self.mesaj(str(hata))
        if isinstance(hata, motor.SesYok):
            return self.mesaj("Hata: " + str(hata))
        self.mesaj("Hata: " + self.hata_metni(hata) if hata else "Bitti: " + cikti)

    def tikla(self):
        metin = self._metin()
        if not metin:
            return self.mesaj("Önce seslendirilecek metni yaz.")
        v = self.video.get_text()
        yok = motorlar.eksikler("onnxruntime", "piper"); model = motor.ses_var_mi()
        mb = motorlar.boyut_mb(yok) + (0 if model else motor.SES_MB)
        if mb and not self.sor(f"Türkçe seslendirme için gereken parçalar bir kez indirilecek (yaklaşık {mb} MB). {motor.LISANS_NOTU} İndirilsin mi?"):
            return self.mesaj("Gereken parça indirilmedi, seslendirme yapılmadı.")
        kar = self.karisik.get_active()
        cikti = yeni_yol(v, "seslendirme", ".mp4") if v else yeni_yol(os.path.join(os.path.expanduser("~"), "seslendirme.wav"), "ses", ".wav")
        self.mesaj("Seslendiriliyor… (oyun açıksa video işi oyun kapanınca başlar)")
        def is_():
            motorlar.indir(*yok)
            if not model:
                motor.ses_indir(lambda s: True)   # onay yukarida ana parcacikta alindi
            if v:
                return motor.video_seslendir(v, metin, cikti, kar)
            return motor.seslendir(metin, cikti)
        self.arka(is_, lambda s, h: self.bitti(cikti, h))
