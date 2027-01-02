# CAN OS 3.20.0 (Linux tabanlı): kurulum

## CAN OS zaten kuruluysa: yeniden kurma, yükselt
Kurulu sistem 3.3 ya da daha yeniyse tek dosya yeter: `CAN_OS_Yukselt_3.20.0.run` (51 MB).

1. Dosyayı CAN OS'un içinde İndirilenler klasörüne indir.
2. Terminali aç ve şunu yaz: `sudo bash ~/İndirilenler/CAN_OS_Yukselt_3.20.0.run`
3. "TAMAM" yazınca bilgisayarı yeniden başlat.

Kişisel dosyaların, oyunların ve değiştirdiğin ayarlar yerinde kalır. 3.3.x'ten geçerken internet gerekir (yaklaşık 90 MB paket iner), 3.4 ve sonrasından geçerken yaklaşık 45 MB paket ile Firefox (yaklaşık 80 MB) iner. 3.12'den geçerken internet gerekmez; internet varsa NVIDIA'nın 32 bit parçası (45 MB) da iner. Firefox inmezse yükseltme yine tamamlanır, Falkon kalır. Diskte 2 GB boş yer olsun. Sanal makinede kullanıyorsan önce CAN OS'u kapatıp `.qcow2` dosyasının bir kopyasını al. 3.6 ve sonrası kuruluysa terminal gerekmez: dosyayı İndirilenler'e koy, menüden "Sistemi Güncelle"yi aç.

Yükseltme dosyası çekirdeği değiştirmez. Kablolu internetin ya da Wi-Fi'ın görünmüyorsa 3.8 ISO'suyla kur; internetin varsa yeni çekirdeği şöyle de alabilirsin: `sudo apt update && sudo apt install linux-image-generic-hwe-24.04 linux-headers-generic-hwe-24.04 linux-modules-nvidia-580-generic-hwe-24.04`

Yükseltme yarıda kalırsa eski sürüme kendisi döner. Elektrik giderse bunu bir sonraki açılışta yapar, bilgisayar bir kez daha yeniden başlar. Bittikten sonra eskisine dönmek istersen: `sudo canos-geri-al`.

## İlk kurulum (Windows'ta USB hazırlama)
1. Bu klasördeki 7 adet `canos-3.20.0-amd64.iso.partN` ile `CAN_OS_Birlestir.bat` dosyasını aynı klasöre indir.
2. `CAN_OS_Birlestir.bat` dosyasına çift tıkla. Parçaları birleştirir ve doğrular (SHA256 yayın sayfasında). İstersen QEMU'da dener.
3. `canos-3.20.0-amd64.iso` dosyasını **Rufus** ile USB'ye yaz (DD modu). Bilgisayarı USB'den aç (F12 ya da boot menüsü). Secure Boot açık kalabilir.
4. Sistem parolasız açılır (kullanıcı `can`). Karşılama ekranında "Bilgisayara kur" düğmesi, masaüstünde "CAN OS'u Kur" simgesi var.

## 3.20 yenilikleri
- **USB silinmeden güncelleme:** `CAN_OS_Guncelle_SÜRÜM.canos` dosyası İndirilenler'e konur, "Sistemi güncelle" bulur ve kurar. Dosyalar, Wi-Fi ve ayarlar kalır.
- **Kendini toparlar:** masaüstüne iki kez üst üste ulaşılamazsa sistem son çalışan hâline döner; yeni sürüm hiç açılmadıysa önceki sürüme döner. Belgeler kalır.
- **Donan program sistemi kilitlemez:** RAM ve takas dolunca en çok yer kaplayan program kapanır (earlyoom). Ctrl+Alt+End öndeki pencereyi zorla kapatır.
- **Her oyuna ayrı ayar:** Windows ve CAN oyunlarında da mod, kare sınırı, çözünürlük. Oyun çökse de ekran eski hâline döner. Oyun Merkezi'ne eklenen .exe çift tıklanınca da kendi ayarıyla açılır.
- **CAN Asistan:** bilgisayara uygun modeli kendisi önerir, bellek azalınca boştaki modeli indirir.
- **Boşta RAM:** yaklaşık 25 MB azaldı.
- **Düğmelerim:** kendi düğmeni yap. Uygulama, site, dosya açar, sesi ve ekranı ayarlar, pencereleri ve bilgisayarı kapatır. Birkaç iş tek tıkta sırayla olur. Düğme masaüstünde ve Başlat menüsünde durur, basılmadıkça arka planda hiçbir şey çalışmaz.
- **.exe açılır:** Windows programına çift tıkla, Wine 11 ile açılır. 32 ve 64 bit birlikte gelir, ayrıca parça gerekmez. Oyunlar ekran kartını DXVK ve vkd3d-proton ile kullanır.
- **Windows Programları:** program eksik parça isterse (.NET, Visual C++) hangisi olduğunu söyler ve yapımcının sitesinden kurar. Açılmazsa nedenini yazar. Kurulan program Başlat'a gelir.
- **Windows programları ayrı tutulur:** belgelerini açabilirler; tarayıcı parolalarını, ayarlarını ve yönetici yetkisini göremezler.
- **Ne değişti?:** yükseltmeden sonra yenilikleri bir kez gösterir. Ayarlar > Güncelleme ve yedek ya da Başlat menüsünden yeniden açılır.
- **İç diskler korunur:** USB'den açılınca bilgisayarın kendi diskleri salt okunurdur, Windows'a yanlışlıkla bir şey yazılmaz. "CAN OS'u Kur" kilidi açar.
- **Masaüstü önceliği:** arkada ağır iş varken fare ve pencereler önce gelir.
- **Windows'a daha yakın görünüm:** geniş küçült, büyüt, kapat düğmeleri ve sola yaslı başlık, sade menüler, sarı klasörler, sık masaüstü simgeleri. Dosya Gezgini, Geri Dönüşüm Kutusu, Bu bilgisayar, Not Defteri gibi tanıdık adlar. Ayarlar > Kişiselleştirme > Klasik eski görünüme döner.

## 3.14'te düzelenler
- **3.14.2'de düzelenler:** USB'den açılışta okunan dosyalar sırayla dizildi ve önden okunuyor, tarayıcı masaüstü gelince arka planda hazırlanıyor, her açılışta boşuna yapılan işler (kullanıcı kurma, klavye haritası hesaplama, C derleyicisi, NVIDIA ayar programı) kalktı, tarayıcının geçici dosyaları USB'ye yazılmıyor. Windows'tan tek tıkla geçiş: `windows/CAN-OSa-gec.ps1`.
- **3.14.1'de düzelenler:** USB'den kullanırken yavaşlık (kayıtlar artık doğrudan USB'ye yazılmıyor), NVIDIA'lı bilgisayarda siyah ekrana karşı masaüstü sürücüyü bekliyor, açılıştan gereksiz adımlar çıktı. Son 12 açılış ve kapanışın kaydı `/var/log/canos-acilis` içinde.
- **USB hatırlıyor:** USB'den açılan CAN OS'ta Wi-Fi şifresi, dosyalar ve ayarlar kapanınca silinmez. Kullanırken her şey bellekte durur, USB'ye 5 dakikada bir arka planda ve kapanırken yazılır. Bilgisayar birden kapanırsa son kayıttan sonra değişen dosyalar ve tarayıcının o oturumdaki geçmişi gider. Tarayıcı önbelleği USB'ye hiç yazılmaz. Büyük indirmeler kapanana kadar bellekte yer tutar. Açılış menüsünde "temiz aç" (kayıtlara dokunmaz) ve "sıfırdan başla" (eski kayıtları kenara alır) var. Kayıt bölümü bozulursa açılışta onarılır, onarılamazsa sistem temiz açılır. "Belleğe yükle" kaydetmez.
- **Saat:** canlı USB, Windows'lu bilgisayarın saatini 3 saat geri bırakıyordu; artık bırakmaz, geri kalmış saati internet gelince düzeltir.
- **Görev çubuğu:** sabit simge ile açık pencere tek simgede. Sağ tıkla sabitlenir ve kaldırılır.
- **Telefon Bağlantısı:** telefon 40 saniyede ulaşmazsa pencere nedenleri ve erişim noktası yolunu yazar.
- **USB'nin kendi bölümleri** masaüstünde görünmez.

## 3.14 yenilikleri
- **Neden yavaş?:** işlemciyi, belleği, diski, ısınmayı, açılışı ve oyun FPS'ini ölçer, yavaşlatanı söyler. Güvenli olanı tek düğmeyle düzeltir, yeniden ölçer, işe yaramazsa geri alır.
- **İnternet:** hızı, hat doluyken gecikmeyi, Wi-Fi'ı ve DNS'i ölçer, bilgisayardaki ayarları dener, işe yarayanı bırakır. Modem için girilecek değerleri gösterir. Modemi kendisi değiştirmez ve paketin hızını geçemez.
- **Görüntü:** resme sağ tıkla "Resmi güzelleştir" (ilk kullanımda 47 MB iner), videoya sağ tıkla "Güzelleştirerek oynat", oyunun çarkında "Keskinlik". Hepsi kapalı gelir.

## 3.13 yenilikleri
- **Yeni masaüstü:** ortalı görev çubuğu, CAN Başlat menüsü (Win), sağ altta tek panelde Wi-Fi, ses, parlaklık, Bluetooth, pil, oyun modu ve gece ışığı (Win+A).
- **Ayarlar (Win+I):** bütün ayarlar tek pencerede, arama var. Bilgisayarda olmayan donanım gösterilmez.
- **Pencere düzeni (Win+Z):** 6 hazır yerleşim. Shift ile seçilirse öbür pencereler boş yerlere oturur.
- **Sade açılış ve giriş ekranı.**
- **Eski görünüm duruyor:** Ayarlar > Kişiselleştirme > Klasik. Yükseltmede kendi görev çubuğun saklanır.
- **Kit:** sıfırdan derlemeyi durduran imleç paketi hatası düzeldi.

## 3.12.1'de düzelenler (yeni özellik yok)
- **Wi-Fi:** 3.12.0 ve öncesinde şifreli Wi-Fi'a bağlanan parça (wpasupplicant) eksikti, hiçbir bilgisayarda Wi-Fi çalışmazdı. Eklendi; yükseltme dosyası onu içinde taşır, internet gerekmez.
- **Öteki donanım parçaları:** yeni Intel dizüstülerin ses yazılımı, dokunmatik yüzeyde dokunarak tıklama, Steam ve 32 bit oyunlar için NVIDIA parçası, Intel ısınma denetimi, takılmayan ses.
- **Saat:** Windows'lu bilgisayarda 3 saat ileri görünmez; internet gelince saat ayrıca kendini düzeltir.
- **Secure Boot:** ISO, Ubuntu'nun imzalı açılış dosyalarıyla başlar; BIOS'ta kapatmak gerekmez.
- **Windows'taki kısayollar:** Win (menü), Win+E dosyalar, Win+D masaüstü, Win+L kilit (kurulu sistemde), Win+I ayarlar, Win+R çalıştır, Win+sol/sağ yarım ekran, Win+yukarı büyüt, Win+aşağı küçült, Ctrl+Shift+Esc görev yöneticisi, Win+Shift+S ekrandan alan seçme, terminalde Ctrl+V yapıştırma (Ctrl+C yine durdurur).

## Eski bir ISO sende varsa
**3.12 ve sonrası için fark dosyası yok:** ISO'nun tamamı indirilir. Kurulu sistemde yükseltme dosyası yeter.

`fark/` klasörü yalnız 3.11'e kadar olan sürümler içindir: elindeki ISO'ya uyan parçaları, `xdelta3` zip'ini ve `CAN_OS_Fark_Uygula.bat` dosyasını ISO'nun yanına indir, `.bat` dosyasına çift tıkla.

| Elindeki ISO | İndirilecek parçalar | Boyut |
|---|---|---|
| 3.10.0 | `fark_3.10.0_to_3.11.0` | 284 MB |
| 3.9.0 | üsttekine ek `fark_3.9.0_to_3.10.0` | 577 MB |
| 3.8.1 | üsttekilere ek `fark_3.8.1_to_3.9.0` | 642 MB |
| 3.8.0 | üsttekilere ek `fark_3.8.0_to_3.8.1` | 698 MB |
| 3.7.0 | üsttekilere ek `fark_3.7.0_to_3.8.0` | 1149 MB |
| 3.6.0 | üsttekilere ek `fark_3.6.0_to_3.7.0` | 1197 MB |
| 3.5.0 | üsttekilere ek `fark_3.5.0_to_3.6.0` | 1247 MB |
| 3.4.0 | 3.5.0 satırına ek `fark_3.4.0_to_3.5.0` | 1302 MB |
| 3.3.4 | 3.5.0 satırına ek `fark_3.3.4_to_3.5.0` | 1458 MB |
| 3.3.3 | 3.3.4 satırına ek `fark_3.3.3_to_3.3.4` | 1531 MB |

Aradaki ISO'lar da üretilir, 3.4 ve öncesinden geçerken 18-21 GB boş yer olsun. 

## Windows'un yanına kurma
"Disk Bölümleme" sayfasında **"Yanına kur"** seçeneğini kendin seç, sonra üstteki çubukta Windows bölümüne tıkla. Program alanı yarı yarıya bölmeyi önerir, alttaki ayırıcıyı sürükleyerek değiştirebilirsin. "Diski sil" tüm diski siler. Önce Windows'ta yedek al, hızlı başlatma ve BitLocker kapalı olsun. Açılış menüsünde Windows satırı çıkmazsa F12 ile Windows Boot Manager'ı seç ya da CAN OS'ta `sudo update-grub` çalıştır.

## 3.12 yenilikleri
- **Kapanma takılmıyor:** USB'den açılmış sistem kapanırken görünmeyen bir "USB'yi çıkar, Enter'a bas" sorusunda bekliyordu. Artık beklemeden kapanır (denemede 12 saniye).
- **USB'den daha hızlı:** Sistem dosyaları daha hızlı açılan biçimde sıkıştırıldı. Denemede Dosyalar'ın ilk açılışı 2,8 saniyeden 0,15 saniyeye indi. ISO biraz büyüdü. RAM'i bol bilgisayarda açılış menüsünden "belleğe yükle" seçilirse USB hiç beklenmez. Bu değişiklik USB'den çalışırken etkilidir, diske kurulu sistemi hızlandırmaz.
- **Arka planlar:** Masaüstüne sağ tıkla, "Arka planı değiştir". 8 yeni resim, günün saatine göre değişen takım ve kendi resmin.
- **CAN Tarayıcı:** Firefox'un üstüne Türkçe başlangıç sayfası, reklam engelleyici (uBlock Origin, ilk açılışta internetten kurulur) ve CAN Asistan. Seçtiğin yazıyı ya da sayfayı kendi modelinle özetler ve çevirir, metin bilgisayardan çıkmaz. Güncellemeler yine Mozilla'dan gelir. CAN OS'un Mozilla ile bağı yoktur.
- **CAN'a Öğret:** ortak beynin adresi yazıldı. Paylaşım sen açmadıkça kapalıdır.
- **Oyun ayarı önerisi:** Steam oyununun 2. ile 6. dakikası arasında gerçek FPS ölçülür ve Oyun Merkezi'nde görünür. Oyun akmıyorsa bir kez daha küçük çözünürlük önerir, işe yaramazsa geri alır. Kapatmak: `/etc/can-os/oyun-ayarlari.json` içinde `"fps_olcumu": false`.
- **CAN Asistan ayar değiştirir:** "sesi kıs", "yazıları büyüt", "arka planı değiştir", "bilgisayarı kapat" gibi cümleler modeli yüklemeden çalışır. Kapatma ve Wi-Fi kesme gibi önemli olanları önce sorar.
- **Uygulama Mağazası:** GIMP, OBS, Blender, Lutris gibi 33 uygulamayı tek düğmeyle kurar ve kaldırır.
- **Yedekleme:** Belgelerini ve resimlerini USB'ye kopyalar, geri yükler. Hiçbir dosyayı silmez.
- **Telefon Bağlantısı:** Karekodu okut, telefonla dosya ve yazı alıp ver. Yalnız ev ağında ve yalnız pencere açıkken çalışır.

## 3.11 yenilikleri
- **Tarayıcı Firefox oldu:** Eski tarayıcının motoru eskiydi, Claude giriş sayfası bembeyaz açılıyordu. Güvenlik güncellemeleri doğrudan Mozilla'dan, kendiliğinden gelir.
- **CAN AI girişi:** Beklerken "Vazgeç" var; sayfa boş kalırsa ne yapacağın yazar.
- **Bilgisayar testi:** Menüde "Sistem Hakkında ve Test". İnternet, ses, ekran, ekran kartı ve RAM'i tek sayfada gösterir. Yalnız açınca çalışır.
- **Pano geçmişi:** Win+V son 25 yazıyı gösterir. Parola yöneticisinin gizli işaretlediği yazılar alınmaz, geçmiş diske yazılmaz.
- **Ekrandan yazı alma:** Win+Shift+T ile bir alan seç, içindeki yazı kopyalanır.
- **CAN'a Öğret:** CAN Asistan'daki düğmeyle soru ve cevap öğret. Öğrettiğin bu bilgisayarda kalır.
- **Yapım Stüdyosu:** Sunum, video, fotoğraf ve seslendirme. Arka plan silici (28 MB) ve Türkçe ses, ilk kullanımda sen onaylarsan iner. Oyun klibi kapalı gelir.
- **Ekran hızı:** Ekranın daha hızlı çalışabiliyorsa Oyun Merkezi'nde "Hızlandır" düğmesi çıkar.
- **Düzelenler:** Çözünürlük düşünce simgelerin görev çubuğunun altında kalması, başlat menüsü aramasında seçili satırın görünmemesi, yönetici izni isteyen programların parola soramaması.
- **Çıkanlar:** GNOME Shell, xterm, Falkon, fazla imleç ve simge takımları, NVIDIA kaynak kodunun kopyası, menüdeki çift kayıtlar. Yükseltmede program silinmez, yalnız çift kayıtlar gizlenir.

## 3.10 yenilikleri
- **CAN AI 1.3:** Claude, ChatGPT, Gemini, OpenCode ve API hesaplarını tek pencerede toplar, birlikte çalıştırır. Menüde "CAN AI". Kendiliğinden açılmaz, kapalıyken yer tutmaz. Gereken araçları (Node.js, Claude Code, Codex) sen isteyince kendi klasörüne kurar, parola istemez. API anahtarların bu bilgisayarda şifreli durur. Bu programlar bulut hesaplarındır: yazdığın o şirkete gider.
- **Yerel model tek:** CAN AI'da "Yerel model ekle"ye bir kez tıkla, CAN Asistan'ın modelini kullanır. İki program aynı modeli paylaşır, bellek iki kez dolmaz. Model sorunca açılır, boşta kalınca kapanır, yazdıkların bilgisayardan çıkmaz.
- **CAN Asistan daha hızlı:** model ilk harfi yazarken yüklenmeye başlar. Uzun sohbette her seferinde baştan okunan metin yarıdan aza indi (15 soruluk denemede 7747 yerine 3612 parça), eski sohbetler RAM'de birikmez (denemede 531 yerine 459 MB). Asistan çökse bile model bellekte kalmaz.
- **Oyunda düşük çözünürlük:** Oyun Merkezi'nde oyunun çarkında "Çözünürlük". Zayıf kartta FPS'i artırır, oyun kapanınca ya da çökünce masaüstü eski haline döner.
- **Yeni oyun:** Turbo Saha (araba futbolu). Bilgisayar zorlanırsa görüntü kalitesini kendisi düşürür.
- **CAN dili 2.18.21** ve CAN Studio düzeltmesi: Studio kapanınca açtığı web programı da kapanır.

## 3.9 yenilikleri
- **Yeni görünüm:** gece lacivertisi ve turuncu CAN-Dark teması, yeni panel, animasyonlu açılış ekranı, yenilenen Oyun Merkezi ve karşılama. Animasyonlar yalnız pencere açılırken çalışır. Kapatmak için `/etc/can-os/gorunum.json` içinde `"animasyon": false` yaz.
- **Günün saatine göre duvar kâğıdı:** sabah, gün, akşam, gece. Kendi resmini seçersen dokunmaz.
- **Türkçe diller (CAN 2.18.13):** CAN Studio'da Türkçe yazılmış Python (`.tpy`), JavaScript (`.tjs`), HTML (`.thtml`), C++ (`.tcpp`), Rust (`.trs`) ve C# (`.tcs`). Python, form pencereleri ve web uygulamaları hazır gelir. JavaScript için `nodejs`, C++ için `g++`, Rust için `rustc`, C# için `dotnet` ayrıca kurulur. **Dikkat:** bu programlar CAN'ın izin sisteminin dışında çalışır, normal programlar gibi dosyalarına ve internete erişebilir. Güvenmediğin dosyayı çalıştırma.
- **Yükseltme:** 3.4 ve sonrasından gelenlerde yalnız eski varsayılan görünüm yenilenir, kendi seçtiğin tema ve panel ayarları kalır. Geri alınca eskisi döner.

## 3.8.1 yenilikleri
- **Ekranı büyütme ve küçültme:** masaüstünde boş yere sağ tıkla, "Ekranı büyüt" ya da "Ekranı küçült"ü seç. Yazılar, simgeler, panel ve pencereler %80 ile %300 arasında değişir, çözünürlük aynı kaldığı için görüntü net kalır. "Normal boyut" bu ekran için önerilen boyuta döner. Boyut her ekran için ayrı hatırlanır. Açık bazı programlar (tarayıcı gibi) yeni boyuta kapatıp açınca geçer.
- **Donanım komutları:** `lspci` ve `lsusb` ISO'ya eklendi (ağ kartı gibi sorunlarda parçayı gösterir). `.run` ile yükseltmede gelmez; internet varken `sudo apt install pciutils usbutils` ile kurulur.

## 3.8 yenilikleri
- **Yeni çekirdek (7.0):** yeni anakartlardaki kablolu ağ çiplerini (Realtek RTL8125D, 8126, 8127) ve daha çok Wi-Fi kartını tanır. Eski çekirdekte bu bilgisayarlarda hiç ağ görünmüyordu.
- **Takılan ekrana göre en akıcı ayar:** CAN OS, ekranı kendi net çözünürlüğünde çıkabildiği en yüksek hıza geçirir ve "Böyle kalsın" mı diye sorar. 15 saniye cevap gelmezse eskisine döner. Ekran o çözünürlükte 50 Hz'e çıkamıyorsa (örneğin 4K'da 30 Hz) daha düşük çözünürlüğü yalnız önerir, sen "Akıcı olsun" demeden görüntüyü bulanıklaştırmaz. Ekran 4K ise yazıları ve simgeleri iki kat büyütür. Kabloyu değiştirince yeniden bakar, Ayarlar > Ekran bölümünden seçtiğine dokunmaz.
- **Oyun ayarı o anki ekrandan okunur:** kare sınırı ve FSR önerisi artık Steam açılırken değil her oyun açılırken, birincil ekrana göre belirlenir. Bunun için Windows oyunlarının Steam'deki başlatma seçeneği boşsa oraya `canos-oyun-ayar` yazılır. Kendi yazdığın seçeneğe dokunulmaz.
- **Ara kare üret:** Oyun Merkezi'nde oyunun çarkında. NVIDIA'nın Smooth Motion özelliği, iki karenin arasına bir kare daha üretir. Yalnız RTX 40 ve sonrası kartta, 100 Hz ve üstü ekranda çalışır, kapalı gelir. Hareket daha akıcı görünür ama kumanda biraz geç tepki verir. Oyun zaten 50-60 FPS veriyorsa işe yarar.
- **FSR önerisi:** ekran kart için büyükse (örneğin 8 GB kartla 4K) hangi FSR ayarının uygun olduğunu gösterir. Öneri kartın belleğine bakan kaba bir hesaptır.
- **Oyunda masaüstü efektleri durur:** oyun açılınca gölge ve saydamlık çizimi kapanır, oyun kapanınca geri gelir. FreeSync ve G-Sync ancak böyle çalışabilir. AMD kartlarda FreeSync açıldı.
- **Kurulum düzeltmesi:** disk boyu 24 GB'ın katı olunca "Diski sil" yarıda kalıyordu.
- **Küçük düzeltmeler:** Print Screen tuşu hata vermek yerine ekran görüntüsü alır, turuncu düğmelerdeki yazı kalın ve siyah.

## 3.7 yenilikleri
- **Oyuna özel ayar:** Oyun Merkezi'nde Steam oyununun köşesindeki çarktan o oyunun modunu ve kare sınırını seçersin. Seçmediğin alan genel ayara uyar.
- **FSR:** oyunu daha düşük çözünürlükte çizip ekranına büyütür, ekran kartını az yorar. Windows oyunlarında çalışır ve GE-Proton ister. GE-Proton yoksa aynı yerdeki düğme indirir (yaklaşık 500 MB). Ekran kartın Vulkan 1.3 vermiyorsa seçenek kapalı durur ve nedenini yazar.
- **Kare sınırı düzeltmesi:** "Serin ve sessiz" 30 Hz ekranda 45 FPS istiyordu. Artık hiçbir sınır ekranın hızını geçmez.
- **Güvenli yükseltme:** yedek her değişiklikten önce alınır, yükseltme yarıda kalırsa eski sürüm kendiliğinden geri gelir.
- **İmzalı yükseltme:** "Sistemi Güncelle" yalnız bizim imzaladığımız dosyayı kurar, değiştirilmiş dosyayı reddeder. Bu denetim 3.7 kurulduktan sonraki yükseltmelerde başlar.
- **CAN dili 2.18.7:** CAN Studio kaydedilmemiş yazını kapatırken sorar, çökerse bir sonraki açılışta geri getirir. Ctrl+G satıra gider, F6 programı denetler.

## 3.6 yenilikleri
- **Yeniden kurmadan yükseltme:** tek küçük dosya, yedek alır, geri alınabilir.
- **Oyun modu:** oyun açılınca CAN Asistan'ın modeli bellekten iner (RAM ve ekran kartı belleği oyuna kalır), bildirimler susar, ekran kararmaz. Oyun kapanınca eski ayarlar döner.
- **İşlemci hızı düzeltmesi:** oyun modu daha önce işlemciyi tam hıza alamıyordu, çünkü kullanıcıda gereken yetki yoktu.
- **Daha az takılma:** oyunların hazırladığı görüntü dosyaları (shader) silinmez, aynı sahne ikinci kez takılmaz. Diskte birkaç GB tutabilir.
- **Pil simgesi:** dizüstünde artık görünür. Masaüstü bilgisayarda çıkmaz.
- **CAN dili 2.18.5:** CAN Studio büyüdü: aranabilir kütüphane paneli, renklendirme, 11 hazır örnek (üçü oyun), koyu tema. `yazdır` artık izin istemiyor, `can yeni` düzeldi.

## 3.5 yenilikleri
- **Yeni logo:** açılış menüsü ve ekranı, duvar kâğıdı, simgeler ve kurulum programı. Renk vurgusu turuncu oldu.
- **CAN Asistan 3.5:** cevap harf harf görünür. Program istediğini anlayınca Kod moduna kendisi geçer. Pencereli program yazıp açabilir, her çalıştırmadan önce sorar.
- **Düzeltmeler:** açılış menüsünde bozuk çıkan Türkçe harfler, açılış ekranında kaybolan logo, asistanın eksik Türkçe harfleri.

## 3.4 ile gelenler
- **Yeni masaüstü:** yeni duvar kâğıdı, altta tek çubuk, ayrı ayrı simgeler, doğru Türkçe harfler, ilk açılışta karşılama ekranı. Windows tuşu menüyü açar.
- **Oyun Merkezi:** Steam, Windows ve CAN oyunları tek yerde. Ekran kartını, belleği ve ekranın yenileme hızını okuyup kare sınırını ve doku önerisini kendisi seçer. "Dengeli", "En akıcı", "Serin ve sessiz" seçenekleri var.
- **Hazır oyunlar:** Açık Dünya Çiftlik ve Okey. `.canoyun` paketleri "Oyun ekle" ile kurulur.
- **CAN Asistan:** model yalnız sen yazınca yüklenir, 5 dakika boşta kalınca kapanır. Katmanları ekran kartının boş belleğine göre yerleştirir. Kod modu yazdığı CAN programını denetler.
- **CAN TV:** M3U/M3U8 listesi ve bağlantısı açar.
- **CAN dili:** `can pencere` ile pencereli program, yeni kitaplıklar.
- **Güvenlik:** güvenlik duvarı açık, güvenlik güncellemeleri otomatik.
- **Geliştiriciler için:** eklenti ve tema paketleri, kendi ISO'nu derlemek için kaynak kit. Kılavuz: `/usr/share/doc/canos/GELISTIRICI.md`.

## Ne kadar hafif? (ölçüm)
Aynı sanal makine (4 GB RAM, 2 işlemci, ekran kartı yok), açılıştan sonra boşta:

| | 3.3.4 | 3.4.0 | 3.5.0 | 3.6.0 | 3.7.0 | 3.8.0 | 3.8.1 | 3.9.0 | 3.10.0 | 3.11.0 | 3.12.0 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Kullanılan RAM | 573 MB | 540 MB | 539 MB | 543 MB | 540 MB | 574 MB | 574 MB | 563 MB | 559-575 MB | 560 MB | 575 MB |
| Programların payı (PSS) | 406 MB | 338 MB | 338 MB | 337 MB | 338 MB | 339 MB | 340 MB | 343 MB | 345 MB | 345 MB | 347 MB |
| ISO boyutu | 3,11 GB | 2,75 GB | 2,75 GB | 2,75 GB | 2,75 GB | 2,81 GB | 2,81 GB | 2,81 GB | 2,88 GB | 2,90 GB | 3,14 GB |

Oyun Merkezi açıkken payı 3.6'da 101 MB, 3.7'de 102 MB, 3.8'de 100 MB (yalnız açıkken).

3.8'deki 34 MB'lık artış yeni çekirdekten geliyor (programların payı yalnız 1 MB arttı).

3.12'de mağaza, yedekleme ve telefon pencereleri yalnız açıkken çalışır, her biri kendine yaklaşık 27-33 MB alır; kapanınca hiçbiri kalmaz.

CAN AI yalnız açıkken yaklaşık 95-115 MB alır.

Tarayıcı yalnız açıkken: Google giriş sayfasında Firefox 563-589 MB, eski Falkon 366 MB. Firefox daha ağır, ama Falkon güncel giriş sayfalarını açamıyordu.

Sıkıştırılmış takas alanı (zram) da açık. Gerçek ekran kartıyla ölçülmedi.

## 3.3.x'te olup düzelen hatalar
- CAN Asistan'ın modeli açılmıyordu.
- Ağ bağlıyken internet siteleri açılmayabiliyordu (DNS).
- Otomatik güvenlik güncellemeleri çalışmıyordu.
- Uzun kurulumda ekran kararıyordu.
- Kurulu sistemde kullanılmayan ikinci bir çekirdek yaklaşık 800 MB yer tutuyordu.

3.3.x kullanmaya devam edeceksen ilk ikisi için:
`echo /opt/llama | sudo tee /etc/ld.so.conf.d/canos-llama.conf && sudo ldconfig`
`printf '[main]\ndns=default\nrc-manager=file\n' | sudo tee /etc/NetworkManager/conf.d/10-dns-resolved.conf && sudo systemctl restart NetworkManager`

## CAN Asistan modeli
`can_macro_7b_q4.gguf` dosyasını ev klasöründeki `CAN-Asistan` içine koy ya da uygulamada "Model seç" de. "Model indir" bilgisayarına uygun ücretsiz bir model önerir. Komutlar çalışmadan önce onayını ister.

## Sanal makinede (QEMU) açma
`-machine q35 -accel whpx -smp 2 -m 4096 -vga std`. Hızlandırma yoksa masaüstü 10-15 dakikada gelir. Açılış menüsünde "sanal makine / uyumluluk modu" satırı da var.

## Denenenler (sanal makine)
- 3.12.0 gerçek dizüstünde (Monster) USB'den açıldı; wpasupplicant elle kurulunca Wi-Fi çalıştı (3.12.1'de hazır gelir)
- 3.12.1 sanal makinede: Secure Boot açıkken USB'den masaüstüne kadar açılış; sahte erişim noktasıyla WPA2 Wi-Fi (doğru parolayla bağlandı, yanlışla bağlanmadı); Windows diski olan ve saati yerel tutan bilgisayarda doğru saat; Windows kısayolları ve terminalde Ctrl+V (Win+L yalnız canlı oturumda kilit ekranına geçti, geri giriş denenmedi); 3.12.0 dosyalarından internetsiz yükseltme ve geri alma
- 3.12.0: USB gibi takılı ISO'dan açılış, RAM ölçümü, "bilgisayarı kapat" yazınca 12 saniyede kapanma; FAT32 belleğe yedekleme; telefon penceresinin güvenlik duvarı kapısını açıp kapatması, telefon sayfası taklit iPhone boyutunda; mağazada Geany'nin kurulup kaldırılması; uBlock Origin'in kendiliğinden kurulması; 3.11.0 dosyalarından yükseltme ve geri alma; FPS kaydının deneme programıyla oluşması; boş 24 GB diske UEFI kurulum, diskten açılış ve oturum açma
- 3.11.0: canlı açılış, RAM ölçümü; gerçek 3.10.0 dosyalarından yükseltme ve geri alma; çözünürlük değişince masaüstü; parola penceresi (deneme ISO'sunda); Firefox'ta ChatGPT ve Google giriş sayfaları açıldı, Claude'da insan doğrulama kutusuna kadar gelindi. Boş 24 GB diske UEFI kurulum ve kurulan sistemin açılması.
- 3.10.0 gerçek bilgisayarda (RTX 4060) USB'den açıldı: internet, YouTube, ses ve Turbo Saha çalıştı
- 3.10.0: canlı açılış, boş 24 GB diske UEFI kurulum ve kurulan sistemin açılıp oturum açması, RAM ölçümü; 3.9.0 taklidinden yükseltme ve geri alma; CAN AI penceresi, dosya seçme, yerel modelle sohbet ve CAN Asistan'la modeli paylaşma (rastgele sayılarla dolu bir deneme modeliyle, cevapların anlamı yok), Node.js ve Codex kurulumu; oyun çözünürlüğü ve çökünce geri dönmesi; Turbo Saha
- 3.9.0 gerçek bilgisayarda USB'den açıldı, internet çalıştı
- 3.9.0: canlı açılış, açılış ekranı; 3.8.1 taklidinden yükseltme ve geri alma; CAN Studio'da Türkçe Python, form penceresi ve web uygulaması. Diske kurulum da denendi
- 3.8.1: canlı açılış, sağ tık menüsünden büyütme ve küçültme, 4K, 1440p ve 1080p sanal ekranda bütün boyutlar; 3.8.0 taklidinden yükseltme ve geri alma. Diske kurulum 3.8.0 ile aynı, yeniden denenmedi
- 3.8.0: canlı açılış, boş 24 GB diske UEFI kurulum ve kurulan sistemin açılması, RAM ölçümü; kurulu 3.7.0'ı "Sistemi Güncelle" ile yükseltme ve geri alma, 3.3.3 taklidinden yükseltme ve geri alma; NVIDIA modüllerinin yeni çekirdekte derlenip imzalanması; ekran geçişi, oyuna özel ayar ve ara kare ekranları sahte bir RTX 4060, 4K TV ve 240 Hz monitörle
- 3.7.0 gerçek bilgisayarda (Ryzen 5 7600, RTX 4060) USB'den açıldı: masaüstü geldi, ekran kartı tanındı, kablolu internet görünmedi
- 3.7.0: canlı açılış, boş diske UEFI kurulum ve kurulan sistemin açılması, RAM ölçümü; 3.6.0'dan yükseltme; yükseltme sırasında elektrik kesintisi (3.6.0 kendiliğinden geri geldi); bilerek bozulan yükseltmelerde otomatik dönüş, internetsiz deneme, geri alma; imzasız ve değiştirilmiş dosyanın reddi; oyuna özel ayar ve FSR ekranları sahte bir Steam klasörüyle; CAN Studio'da kapatma sorusu, çökme sonrası geri yükleme, Ctrl+G
- 3.6.0: canlı açılış (BIOS), boş diske UEFI kurulum ve kurulan sistemin açılıp oturum açması, RAM ölçümü; 3.3.4 ve 3.4.0'dan yükseltme ve geri alma; çalışan 3.3.3 benzeri sistemde internetten paket indirerek yükseltme, geri alma ve ikisinden sonra yeniden açılış; oyun modu (deneme programıyla), sahte pille pil simgesi, CAN Studio ve ok tuşları oyunu
- 3.5.0: UEFI canlı açılış, açılış menüsü ve ekranı, masaüstü, CAN Asistan penceresi, kurulum programının açılışı, RAM ölçümü. Asistanın harf harf cevabı küçük bir deneme modeliyle. Diske kurulum 3.5 ile baştan sona yeniden denenmedi, kurulum adımları 3.4 ile aynı.
- 3.4.0: canlı açılış (BIOS ve UEFI), DNS, güvenlik duvarı, menü, Oyun Merkezi, iki oyun, CAN TV'de görüntü ve ses akışı, küçük bir deneme modeliyle CAN Asistan, `can pencere`, boş diske UEFI kurulum ve kurulan sistemin diskten açılıp oturum açması
- 3.3.4: Windows'un yanına kurulum (sahte Windows bölümleri, dosyalar aynı kaldı). Kurulum adımları o zamandan beri aynı, yeniden denenmedi.

## Denenmedi
**3.12.1'de önce bunlar denenmeli:** diske kurulum (kurulumun saat ve yedek açılış adımları yeni; deneme yarıda bırakıldı), kurulan sistemin Secure Boot açıkken diskten açılması, kısayolların son ISO'da ilk oturumdan başlayarak çalışması, yükseltilmiş sistemin yeniden açılması, boştaki RAM ölçümü (3.12.0'da 575 MB idi; yeni küçük servislerle birkaç MB artması beklenir, bu bir tahmindir).

3.12.1'in gerçek bilgisayarda açılması; gerçek bilgisayarda Secure Boot, Intel dizüstü sesi, dokunmatik yüzey, parlaklık tuşları, uyku ve pil;  gerçek oyunda FPS ölçümü ve önerisi, tarayıcı asistanının gerçek modelle cevabı, gerçek telefonla bağlantı, mağazadaki öteki 32 uygulama, CAN AI'da Claude, ChatGPT ve Gemini hesabına sonuna kadar giriş, Türkçe seslendirmenin gerçek sesi, oyun klibinin gerçek oyundaki yükü, Gemini aracının kurulumu, gerçek diske kurulum, gerçek Windows ile çift açılış, AMD ekran kartı, FreeSync, ara kare üretme, 240 Hz'e geçiş, ekran kartıyla model, kendi modelin, Steam ve Windows oyunları (oyuna özel ayar, FSR ve oyun modunun gerçek oyundaki etkisi, GE-Proton indirmesi dahil), gerçek Bluetooth, 3.4 ve sonrasında BIOS modunda diskten kurulum. Valorant gibi anti-cheat'li oyunlar Linux'ta çalışmaz.

## Duet için devir
- **Durum:** 3.12.1 yayımlandı, yarım kalan kod yok. Açık iş: "Denenmedi" bölümünün ilk paragrafındaki denemeler ve en alttaki istekler.
- **Deneme:** QEMU'da OVMF ile aç (`OVMF_CODE_4M.ms.fd` ve `OVMF_VARS_4M.ms.fd` Secure Boot açık demektir). Wi-Fi için konukta `modprobe mac80211_hwsim radios=2` ve hostapd; sahte erişim noktası kartına güvenlik duvarında izin ver, yoksa adres alamaz.
- **Kaynak:** `canos-linux-build-kit.tar.gz`. `overlay/` sisteme aynen kopyalanan dosyalar, `chroot-setup.sh` paketler, `overlay/usr/share/canos/kur/` ISO ile yükseltmenin ortak ayarları ve paket listesi.
- **Derleme:** Ubuntu 24.04, root, internet, 40 GB boş yer: `sudo ./build.sh CAN_2.18.21.zip` (10-30 dakika). CAN dili `CAN_2.18.21.zip` proje dosyalarında, çıktı `out/`. Sonra `tools/yukselt_yap.sh` yükseltme dosyasını üretir. CAN AI programı kitte yok (`can-ai/OKU.txt`).
- **İmza:** `.run` dosyaları yalnız ilk CAN OS projesinde imzalanır; gizli anahtar kitte yoktur ve hiçbir yere kopyalanmaz. İmzasız `.run` "Sistemi Güncelle" ile açılmaz. ISO için imza gerekmez.
- **Sürüm numarası:** `build.sh`, `overlay/etc/can-os/os-release`, `overlay/etc/calamares/branding/canos/branding.desc`, `README.md`, `.bat`.
- **Tuzaklar:** paketler `--no-install-recommends` ile kurulur; donanım için gereken "önerilen" paketleri elle ekle (Wi-Fi 3.12'ye kadar bu yüzden çalışmadı). Hiçbir ayarı tek bilgisayara göre yazma. Korunan bir ayar dosyası değişirse eski özeti `tools/bilinen.txt`'e ekle.
- **Sıradaki istekler:** Windows'a benzeyen açılış ve masaüstü düzeni; 3.13 fikirleri: "Kendi düğmeni yap", "Neden yavaş?", "Ne değişti?", "Cebinde CAN OS".
