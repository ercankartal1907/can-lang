# 0126 — İç diske kurulum: `kurulum` komutu (2.18.0)

Status: accepted (2.18.0)

Çekirdek RAM'de (0x100000, 1 MB) olduğu için yükleyici diske önyükleme verisini kendi içindeki sabit sektörlerden, çekirdeği de RAM'deki kopyasından yazar. `tools/kurulum_veri_uret.py` iki farklı dolgu çekirdekle (1 MB, sabit 2048 sektör) imaj kurar ve ikisinde aynı kalan sıfırdan farklı 30 sektörü (MBR + ikinci aşama, FAT16 EFI bölümünün üst verisi, BOOTX64.EFI'nin çekirdek öncesi/sonrası) `kernel/kurulum_veri.can`'a yazar; test dosyanın güncelliğini denetler. `build_hdd_image(fixed_sectors=)` ikinci aşamanın hep 1 MB yüklemesini sağlar, PE `/timestamp:0` ile tekrarlanabilir.

Güvenlik (değişmez): Windows görünen diske ASLA yazılmaz, geçersiz kılma yok (MBR türleri 07/0B/0C/0E/06/04/01/27/42/17/1B/1C, GPT Microsoft temel veri/ayrılmış/kurtarma GUID'leri, NTFS/BitLocker/exFAT açılış sektörü). Tamamen boş ya da zaten CAN OS olan diske `kurulum EVET`; başka her diske `kurulum EVET <MB>` (diskin gösterilen boyutu). Alışılmadık GPT başlığı "bilinmeyen" sayılır, boş sayılmaz. Her sektör yazılır, geri okunur, karşılaştırılır; sıra: EFI bölümü, çekirdek, ikinci aşama, en son MBR. En az 64 MB.

Çekirdek sonundaki .bss (imleç konumu gibi) çalışırken değişir; her sektör önce bir arabelleğe kopyalanıp o kopya yazılır ve doğrulanır, başlangıçta bu değişkenlerin hepsi yeniden kurulur. Kurulu diskte (4096. sektörde OEM adı "CAN OS  ") `kaydet`/`yukle` deposu 20480. sektörden başlar (`kalici_tb`), 0. sektör MBR kalır. Sınırlar: gerçek donanımda denenmedi; UEFI için bölümlenmiş (MBR) EFI bölümü kullanılır, GPT ister bir bellenimde açılmayabilir.
