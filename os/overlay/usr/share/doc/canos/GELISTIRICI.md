# CAN OS geliştirici kılavuzu

CAN OS açık bir sistemdir: iki şekilde geliştirebilirsin.
1. **Eklenti**: kendi uygulamanı, temanı, simge setini ya da CAN programını ekle. Kurmak için yönetici yetkisi gerekmez, kaldırmak tek komuttur.
2. **Sistemin kendisi**: kaynak kitini aç, dosya/paket ekle ya da değiştir, kendi ISO'nu derle.

Aracın adı `canos-gelistir` (Başlat menüsü → Geliştirici → "CAN OS Gelistirici"). Arka planda hiçbir şey çalıştırmaz; yalnız sen komut verince çalışır.

## 1) Eklenti yazmak
```
canos-gelistir eklenti yeni merhaba     # iskelet: merhaba/ klasörü
canos-gelistir eklenti dogrula merhaba  # kurmadan denetle
canos-gelistir eklenti kur merhaba      # özeti gösterir, onay ister
canos-gelistir eklenti liste
canos-gelistir eklenti kaldir merhaba
```
Bir eklenti, içinde `eklenti.json` olan bir klasör (ya da aynı içerikli `.zip`):
```
merhaba/
  eklenti.json      {"id":"merhaba","ad":"Merhaba","surum":"1.0.0","izinler":["uygulama","tema"], ...}
  uygulamalar/*.desktop   Başlat menüsüne girer. Exec içinde %EKLENTI% = eklentinin klasörü
  tema/<Ad>/              GTK teması (~/.themes/<Ad> olarak bağlanır)
  simgeler/<Ad>/          simge teması
  can/*.can               CAN programları (can dosya.can ile çalışır)
  bin/                    betikler (menüden %EKLENTI%/bin/... ile çağır)
  autostart/*.desktop     oturumla açılır — ayrıca "otomatik-baslat" izni + senin ayrı onayın
```
İzinler: `uygulama`, `tema`, `simge`, `can-programi`, `otomatik-baslat`. Bir klasör, ilgili izin beyan edilmeden kurulmaz.

Tema denemek: `canos-gelistir tema uygula <Ad>`; sistemin kendi temasına dönmek: `canos-gelistir tema sifirla` (sistemin varsayılanını bozmaz, yalnız senin ayarını siler).

### Güvenlik (dürüst anlatım)
- Eklenti **senin kullanıcı yetkinle** çalışır; yönetici (root) yetkisi **alamaz**: `root/sudo/sistem` izni reddedilir, `.desktop` içinde `sudo`/`pkexec`/`su` geçen eklenti reddedilir, setuid dosyalar ve sembolik bağlantılar reddedilir, kurulumda tüm dosyalar `0644` (yalnız `bin/` `0755`) olur. Canlı oturumda `sudo` parolasızdır; diske kurulumda bu kural silinir (Calamares son adımı), yani eklenti ya da program parolasız yönetici olamaz.
- `izinler` listesi bir **beyandır**, kum havuzu değil: kötü niyetli bir uygulama kendi kullanıcı dosyalarına erişebilir. **Tanımadığın kişinin eklentisini kurma**; kurmadan önce `dogrula` ve klasörü oku.
- Hiçbir eklenti kendiliğinden çalışmaz: yalnız sen menüden açınca (ya da açık onay verdiysen oturumla) başlar.

## 2) Sistemi değiştirip kendi ISO'nu derlemek
Derleme Ubuntu 24.04 ya da Windows'ta WSL2 Ubuntu gerektirir (~15 GB boş yer, 30-40 dk, internet).
```
canos-gelistir iso-hazirla ~/benim-canos      # kiti açar, ozel/ klasörünü açar
cd ~/benim-canos/canos-linux/ozel
#   overlay/      ISO'nun köküne olduğu gibi kopyalanır   (ör. overlay/etc/skel/Desktop/uygulamam.desktop)
#   paketler.txt  her satıra bir apt paketi
#   kur.sh        imajda root olarak bir kez çalışır (OKU: root kodudur)
canos-gelistir iso-kontrol ~/benim-canos/canos-linux   # paket adı, setuid, dışarı bağlantı denetimi
cd ~/benim-canos/canos-linux && CANOS_SURUM=3.4-benim sudo -E ./build.sh /yol/CAN_x.y.z.zip
```
Çıktı `out/canos-<sürüm>-amd64.iso`. İstersen kitin kendisini (`canos-linux/`) ve `ozel/` klasörünü git ile sakla; ISO'nun içine de kendi kaynağı girer (`/usr/share/canos/kaynak/`), yani senin ISO'ndan da yeniden türetilebilir.

Sistemde `ozel/` dışındaki dosyaları (ör. `overlay/`, `chroot-setup.sh`) değiştirmek de serbest; yalnız Calamares ayarları (`overlay/etc/calamares`) kurulumu etkiler, değiştirirsen mutlaka bir sanal makinede kurulumu dene. Marka (logo, açılış sesi) `tools/make_branding.py` ile üretilir; kendi logonu oradan değiştirirsin.

## CAN dili
`can dosya.can`, `can-studio`, `can yeni web|hesap|oyun|not|veri <klasör>`, `can yaz "istek"` (yapay zekâ yardımı, CAN denetler). Belgeler: `/opt/can/docs`.

## English (short)
`canos-gelistir` installs user-level plugins (apps, themes, icon sets, CAN programs) from a folder or .zip with a manifest, never with admin rights, and unpacks the build kit so you can add files/packages and build your own ISO (`canos-gelistir iso-hazirla`). The permission list in a manifest is a declaration shown to the user, not a sandbox.

## Kurulu sistemi yükseltme
- `tools/yukselt_yap.sh` derlenmiş sistemden tek dosyalık `out/CAN_OS_Yukselt_SÜRÜM.run` üretir. Kullanıcı onu İndirilenler'e koyup "Sistemi Güncelle"yi açar ya da `sudo bash CAN_OS_Yukselt_SÜRÜM.run` yazar.
- ISO ve yükseltmenin ortak ayarları `/usr/share/canos/kur/ayar.sh` içindedir. Yeni ayarı oraya ekle, iki yol da aynı sonucu versin.
- Kullanıcının değiştirmiş olabileceği ayar dosyalarının bilinen özetleri `tools/bilinen.txt` içindedir. Değiştirilmiş dosya ezilmez, yenisi yanına `.canos-yeni` adıyla konur.
- Yedek her değişiklikten önce alınır, `/var/backups/canos/` altında durur, `sudo canos-geri-al` geri döndürür. Kurulan paketler geri alınmaz.
- Yükseltme hata verirse eski sürüme kendisi döner. Elektrik kesilirse bunu geçici `canos-yarim.service` bir sonraki açılışta yapar; yükseltme bitince bu dosya silinir, boşta hiçbir şey çalışmaz.
- "Sistemi Güncelle" yalnız imzası `/etc/can-os/imza/*.pub` anahtarlarından birine uyan dosyayı kurar. Kendi yükseltmen için anahtar üret (`openssl genpkey -algorithm ed25519 -out gizli.pem`), açık yarısını `/etc/can-os/imza/ADIN.pub` olarak koy, dosyayı `tools/imzala.sh imzala DOSYA gizli.pem` ile imzala. Gizli anahtarı kaynak klasörüne koyma, derleme bunu görürse durur.

## Oyuna özel ayar
Oyun Merkezi'nde seçilen ayar `~/.config/can-os/oyun-profilleri.json` dosyasına yazılır: `{"steam-APPID": {"mod": "serin", "kare": 40, "fsr": "quality"}}`. Olmayan alan genel ayara uyar. Steam oyunu açarken `canos-oyun-ayar` bu dosyayı okur; bu çağrı Steam kapalıyken oyunun başlatma seçeneklerine bir kez eklenir (Steam dosyasının ilk hali yanında `.canos-yedek` adıyla durur). FSR yalnız GE-Proton'da vardır, Steam'in kendi Proton'unda yoktur.

## Oyun başladığında çalışan betik
`/usr/local/bin/canos-oyun-an basla|bitir` (gamemode çağırır, ayarı `/etc/gamemode.ini`). Kendi betiğini eklemek için `[custom]` bölümüne yeni `start=` ve `end=` satırları yaz.
