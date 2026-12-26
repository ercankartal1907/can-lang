# CAN OS 2.19.0 • Deneysel x86 masaüstü

Bu sürüm, CAN dilinde yazılmış 2.18.0 çekirdeğinden geliştirildi. CAN dilinin sürümü 2.18.0 olarak kaldı. Linux tabanlı 3.3.1 ayrı bir projedir. Bu paket 32 bit CAN çekirdeğini çalıştırır. UEFI açılışı x64 ürün yazılımı kullanır.

## Windows’ta çalıştırma

1. ZIP kullanıyorsanız önce tümünü yazılabilir bir klasöre çıkarın.
2. `CAN_OS_Baslat.bat` dosyasına çift tıklayın. QEMU bilgisayarınızda kurulu. Betik ISO için SHA-256 kontrolü yapar ve 512 MiB RAM ile çevrimdışı bir sanal makine açar. UEFI denemek için `CAN_OS_UEFI.bat` dosyasını açabilirsiniz.
3. Fareyi Windows’a geri vermek için Ctrl + Alt + G kullanın. Terminalde kapat komutu ile çıkın.

## İlk deneme

- F1 terminali, F2 dosyaları, F3 hesap makinesini, F4 sistem bilgilerini açar. F6 Türkçe Q ve ABD klavyeleri arasında geçiş yapar. Sağ alttaki TR veya US alanına da tıklayabilirsiniz.
- Terminale edit not yazıp Enter’a basın. Yazınızı bitirince Esc ile RAM’e kaydedin. F10 değişikliklerden vazgeçer. Dosya adını boşluksuz ASCII harflerle yazın. İçerikte Türkçe harfler kullanılabilir.
- Kapatmadan önce terminalde kaydet yazın ve kayıt mesajını bekleyin. Sonraki açılışta goster not ile okuyun. Dosyalar RAM’de çalışır. Kalıcı kayıt için kaydet komutu gerekir.
- yardim komutları listeler. ornekler örnek dosyaları oluşturur. sinama bellek ve dosya sistemi denetimlerini çalıştırır.
- Dosyalar penceresinde silmek için dosyayı seçin, Sil’e basın ve Onay? düğmesine tekrar tıklayın. Başka yere tıklamak işlemi iptal eder.

## Saklama ve sınırlar

İlk çalıştırmada aynı klasöre 1 MiB CAN_Veri.img oluşturulur. Yeniden açılışta dosyalar buradan okunur. Küçük kayıtlar için iki yuva kullanılır. Verilerinizi yedeklemek için QEMU kapalıyken bu dosyayı kopyalayın. Güncelleme yaparken koruyun. Aynı dosyayı iki oturumda açmayın.

Başlatıcı fiziksel disk bağlamaz. ISO sanal CD içindir. USB ve disket imajları ayrıca paketlenmiştir. ISO’yu 3.3.1’in DD talimatlarıyla yazmayın. Deneysel sistemde kur ve kurulum komutları veri silebilir. Ana diskinizde ya da Windows’un yanında kurulum için kullanmayın. Gerçek donanım, Secure Boot ve gerçek Windows ile çift açılış doğrulanmadı. Linux uygulamaları ve 3.3.1 masaüstü bu pakette yoktur.

## Doğrulama

QEMU 11.1.0 üzerinde BIOS ve UEFI ile ISO açılışı, sanal diske kaydetme ve yeniden okuma, klavye kısayolları, 256 KiB belge, fare ve silme onayı geliştirme sırasında sınandı. Son disk sürücüsü değişikliğinin ardından 70 MiB boş sanal diske kurulum, kurulu sistemi BIOS ve UEFI ile açma ve kaydı okuma başarılı oldu. MBR türü 07 olan ayrı bir deneme diskinde kurulum reddedildi, disk özeti değişmedi. Bu denemeler gerçek Windows diskinde yapılmadı.
