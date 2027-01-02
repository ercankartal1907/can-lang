# 0141 — Disk yazma sırası, UEFI bellek denetimi, çekirdek değişkenlerinin yeni yeri

Status: accepted

Sorun (2.19.1/2.19.2 kolunda bulunan ve düzeltilen hatalar 2.18 kolunda duruyordu):
- Disk meşgulken komut gönderiliyordu ve veri ile başlık aynı anda yazılıyordu: elektrik kesilirse yarım kayıt geçerli görünebilirdi.
- Çekirdek değişkenleri 0x880000–0x8FFFFF arasındaydı. Birçok UEFI bilgisayarında 0x800000–0x8FFFFF ACPI'ye aittir.
- UEFI yükleyicisi sabit adreslerin gerçekten boş olduğuna bakmıyordu.
- Düzenleyicinin 256 KB'lık alanı dosya listesi, fare halkası ve grafik durumuyla çakışıyordu.

Karar:
- `kernel/disk.can` her komuttan önce diskin hazır olmasını bekler; `kernel/kalici.can` veriyi, sonra başlığı yazar ve her birinden sonra diski boşaltır (0xE7); kurulum önyükleme kaydını en son yazar.
- 0x800000–0x8FFFFF hiç kullanılmaz. Sistem değişkenleri 0x980000–0x9FFFFF, düzenleyici alanı 0x900000–0x93FFFF, kabuğun serbest alanı 0x940000–0x97FFFF.
- UEFI yükleyicisi ihtiyaç duyduğu alanları bellek haritasında arar, boş değilse açık bir hatayla durur.
- `sinama` komutu `sinama.tmp` dosyası varsa üzerine yazmaz.
- Çekirdek derlemesi `nasm -O1` kullanır: 130 saniyeden 3 saniyeye indi, çekirdek 1 MB sınırının altında kalır.

Sınırlar: UEFI atlama kodunun iki testi `unicorn` ister, kurulu değilse atlanır. Paketteki `canos_2.18.0*.img` dosyaları eski çekirdektir. Gerçek donanımda denenmedi.

Test: `tests/test_disk.py` (yavaş disk, yazma sırası), `tests/test_bellek_haritasi.py`, `tests/test_uefi.py`, `tests/test_apps.py`.
