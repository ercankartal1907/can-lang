# CAN OS Kılavuzu

Gerçek bir PC'de USB bellekten açmak için: [KURULUM.md](KURULUM.md).

CAN OS, CAN dilinde yazılmış, 32 bit x86 üzerinde açılan küçük bir işletim sistemidir. Çekirdek, kabuk, dosya sistemi,
editör, grafik, ses ve kendi programlama dili hep CAN ile yazılmıştır (`kernel/` klasörü).

> Dürüst not: otomatik testler v86 emülatöründe çalışır. QEMU 11.1.0 (Windows) üzerinde kişi tarafından denendi;
> gerçek donanım denenmedi.

## 1. Açmak

Disk kalıcılığı için ikinci bir disk dosyası kullanılır (`disk_bos.img`, 1 MB, boş).

    qemu-system-i386 -fda canos_1.5.0.img -hda disk_bos.img

Ya da `tools/calistir_qemu.sh` (Linux/macOS) veya `tools\calistir_qemu.bat` (Windows). Emülatörsüz denemek için:
`sh tools/setup_v86.sh` ve `python -m can emulate canos_1.5.0.img --screen`.

Açılışta `can>` istemi gelir. `yardim` komutların tamamını listeler. Diskte `baslat` adlı bir kök dosya varsa
açılışta kendiliğinden çalışır.

## 2. Temel komutlar

| Komut | Ne yapar |
|---|---|
| `yardim`, `dil`, `surum`, `bilgi` | yardım, dil rehberi, sürüm, sistem bilgisi |
| `klavyetr`, `klavyeus` | Türkçe Q ya da US klavye düzenine geçer (ı ğ ş ç ö ü kabuk satırında yazılır ve masaüstünde çizilir; düzenleyicide henüz ASCII; AltGr desteklenir) (2.13.1) |
| `tus` | basılan tuşların tarama kodlarını gösterir (ESC bitirir); klavye sorunlarını bildirmek için (2.13.1) |
| `kur` | `kur` uyarı yazar, `kur EVET` ayrılmış BOŞ bir diski dosya kaydı için hazırlar ve içindekileri siler (2.17.0); `kaydet` dolu/bölümlü diskleri artık ezmez |
| `kurulum` | `kurulum` diski inceler (bölümler, Windows var mı); `kurulum EVET` CAN OS'u iç diske kurar (BIOS + UEFI), Windows görünen diske ASLA yazmaz; boş olmayan başka disk için `kurulum EVET <MB>` (2.18.0) |
| `pci` | PCI aygıtlarını listeler: yol:aygıt.işlev satıcı:aygıt sınıf (2.12.0) |
| `donanim` | PCI sayısı, USB ve disk sürücülerinin ne bulduğunun özeti (2.12.0) |
| `usb` | USB (xHCI) denetleyici, klavye ve fare durumu (2.6.0) |
| `sinama` | kendi kendine sınama: bellek, ayırıcı, dosya sistemi |
| `dosya AD METIN`, `ekle`, `goster`, `sil` | dosya yazma, ekleme, gösterme, silme |
| `kopyala A B`, `tasi A B` | kopyalama, taşıma |
| `dizin`, `mkdir`, `cd`, `pwd` | dizinler |
| `edit AD` | tam ekran editör (ESC kaydet, F5 çalıştır, F10 vazgeç) |
| `dosyalar` | dosya yöneticisi |
| `calistir AD` | dosyadaki programı çalıştır (ESC durdurur) |
| `hesap [İFADE]` | hesap makinesi |
| `ornekler` | 13 hazır programı `ornek/` dizinine yazar |
| `kaydet`, `yukle`, `disk` | dosyaları diske yaz / diskten yükle |
| `saat`, `bellek`, `yigin`, `ayir`, `birak`, `oku`, `yaz` | saat ve bellek araçları |
| `yanki METIN`, `topla A B`, `carp A B` | metin yazdır, iki sayıyı topla / çarp |
| `duzenle AD` | satır satır yazarak dosya düzenle (tek nokta bitirir) |
| `ara METIN DOSYA`, `say DOSYA` | dosyada metin ara (satır numarasıyla), satır/sözcük/bayt say |
| `agac [DIZIN]`, `bul AD` | dizin ağacını yazdır, ada göre dosya/dizin ara |
| `ag`, `dhcp`, `dns AD` | NE2000 ağ kartının MAC/IP/DNS bilgisi; DHCP ile adres alır; DNS ile ad çözer (UDP) |
| `http AD [YOL]` | TCP ile (port 80) web sayfasını çeker, başlıklarıyla yazdırır; AD bir ad ya da IP olabilir (`http example.com /`) |
| `ping A.B.C.D` | ARP ile adresi çözüp 4 ICMP yankı isteği gönderir; IP yerine ad da verilebilir (QEMU: `-nic user,model=ne2k_isa`) |
| `temizle`, `yeniden`, `kapat`, `dur` | ekranı temizle, yeniden başlat, kapat, çekirdeği durdur |

Yukarı/aşağı oklar komut geçmişinde gezer. Editörde Ctrl+F arar (tekrar Ctrl+F sonrakini bulur), Ctrl+G satıra gider.

## Masaüstü (2.2.0)

`canos_2.2.0.img` açılışta doğrudan 800x600 grafik masaüstüne girer (QEMU'da `-vga std`, en az 32 MB bellek). Terminal penceresinde bildiğin kabuk, düzenleyici ve oyunlar aynen çalışır. Sol alttaki Başlat menüsünden Terminal, Dosyalar, Hesap, Sistem, Saat (analog ve dijital) ve Çizim (fareyle resim, 8 renk) pencerelerini açarsın; başlıktan sürükleyip taşırsın, köşedeki düğmeyle kapatırsın. Dosyalar penceresinde bir dosyayı seçip Ac ile düzenleyicide açarsın.

Menüdeki "Metin kabugu" seçeneği ya da `masaustu` komutu iki mod arasında geçiş yapar. VBE ekran kartı yoksa sistem metin kabuğuyla açılır; o durumda `masaustu` komutu `masaustu icin VBE ekran karti gerekir` der.

**Tab tamamlama:** komut satırında `Tab` tuşu yazdığın komutu ya da dosya/dizin adını tamamlar (dizin adından sonra `/` koyar, tek aday varsa boşluk ekler); birden çok aday varsa ortak başlangıcı ekler, ortak başlangıç yoksa adayları listeler.

**Ağ (programlardan):** `indir(ad, yol)` bir web sayfasının gövdesini metin olarak verir (HTTP, port 80; ad ya da IP; en çok 64 KB); ağ yoksa ya da bağlantı kurulamazsa program hata verir. Örnek: `sayfa = indir("example.com", "/")`.

**Büyük dosyalar:** bir dosya 4 MB'a kadar olabilir, editör 256 KB'a kadar açar. Programlarda `dosya_boyut`, `dosya_parca(ad, ofset, n)`, `dosya_satirlar`, `dosya_satir`, `dosya_sozler`, `dosya_ara` dosyayı belleğe almadan işler; `kullan "lib/buyuk"` (`ornekler` yazar) bunları `satirsay`, `satiral`, `sozsay`, `bulsatir`, `kopya` işlevleriyle sarar.

## USB bellekten açmak (2.4.0, UEFI 2.5.0)

Sürümle birlikte gelen `canos_<sürüm>_usb.img` dosyası bir USB/sabit disk görüntüsüdür (disket değil). Hem eski BIOS/CSM (Legacy) hem yeni UEFI PC'lerde açılması için hazırlandı: görüntüde BIOS önyükleyicisi (MBR) ve bir EFI sistem bölümü (`\EFI\BOOT\BOOTX64.EFI`) var.

1. USB belleği tak (içindekiler silinir).
2. Rufus'u aç, "Seç" ile `canos_<sürüm>_usb.img` dosyasını seç, "DD Görüntüsü modunda yaz" (DD Image) seçeneğini işaretle ve Başlat'a bas. Alternatif: balenaEtcher ya da Linux'ta `sudo dd if=canos_<sürüm>_usb.img of=/dev/sdX bs=4M`.
3. Bilgisayarı USB'den açtır (açılışta F12/F11/Esc ile önyükleme menüsü). UEFI'li PC'de "UEFI: <USB adı>" satırını seç; Secure Boot kapalı olmalı (yükleyici imzalı değil). Eski PC'de ya da CSM açıkken "Legacy/USB-HDD" satırını seç.
4. Ekran: UEFI'de GOP, BIOS'ta VBE kullanılır; en az 800x600 ve 32 bit (BIOS'ta 8 ya da 32 bit) bir kip gerekir. Ekran daha büyükse masaüstü ortada görünür.

UEFI yükleyicisi çekirdeğin ihtiyaç duyduğu 0x100000-0x1A01000 aralığını ayırır; ayıramazsa ekranda hata yazar ve çıkar. Çekirdek 32 bit kipinde çalışır (yükleyici 64 bit UEFI'den 32 bit korumalı kipe geçer).

Gerçek donanımda henüz denenmedi: yalnızca emülatörlerde (v86 ve sahte bir UEFI üzerinde Unicorn) sınandı. USB klavye ve fare için 2.6.0'dan beri bir xHCI (USB 3) sürücüsü var (`usb` komutu durumu gösterir); hub üzerinden bağlı aygıtlar ve yalnızca EHCI (USB 2) olan eski PC'ler desteklenmez, PS/2 ve BIOS'un "USB legacy" taklidi yine çalışır. Disk için SATA (AHCI) sürücüsü de var (2.7.0): AHCI diski varsa `kaydet` ve dosya yükleme ona gider, yoksa eski IDE yoluna düşer; NVMe diskler de desteklenir; ağ için NE2000'e ek olarak Intel e1000 (2.10.0, QEMU: `-nic user,model=e1000`) ve Realtek RTL8169/8168 (2.11.0, yalnız gerçek PC) ve RTL8139 (2.13.0, QEMU: `-nic user,model=rtl8139`) kartları da kullanılır; `kapat` ve `yeniden` komutları ACPI ile gerçek PC'lerde çalışacak şekilde yazıldı. Bunların hiçbiri gerçek donanımda denenmedi.

## 3. Program yazmak

    edit selam
    ad = "dunya"
    for i in 3
      yaz "merhaba ", ad, " ", i
    end

ESC ile kaydedin, sonra `calistir selam`. Dilin tamamı için `dil` yazın. Özet:

- Değişken: `x = 5`, `s = "metin"`, `a = [1, 2, 3]`, `d = sozluk()`. Değişken ve fonksiyon adları en çok 8 harf.
- Akış: `if … degilse … end`, `while … end`, `for i in 10`, `for x in liste`, `break`, `continue`.
- Fonksiyon: `fn kare(a)` … `return a * a` … `end`. Kitaplık: `kullan "dosya"`.
- Yerleşikler: metin, liste, sözlük, sayı, dosya, zaman (`dil` komutu hepsini gösterir).
- Grafik (320x200; yüksek çözünürlük için `grafik(0, 800, 600)`, ayrıca 640x480 ve 1024x768, `genislik()`, `yukseklik()`; arka tampon için ilk sayı 1, büyük kiplerde 32 MB RAM gerekir): `grafik()`, `kutu`, `cizgi`, `daire`, `yazi`, `rgb`; titremesiz animasyon için `grafik(1)` + `goster()`.
- Fare: `fare_x()`, `fare_y()`, `fare_tus()`. Ses: `ses(frekans, ms)`, `sessiz()`.

## 4. Hazır programlar

`ornekler` yazdıktan sonra `calistir ornek/AD`:

`yilan`, `tahmin`, `notlar`, `asal`, `resim`, `top`, `boya` (fare), `piyano` (ses), `tugla` (ok tuşları), `xo`,
`hafiza`, `mayin`, `2048` (wasd), `buyuk` (büyük dosya örneği; `lib/buyuk` kitaplığını kullanır), `genis` (800x600 yüksek çözünürlük), `web` (ağdan sayfa indirir).

## 5. Masaüstü

Grafik masaüstü ayrı bir görüntüdür (fare, sürüklenebilir pencereler, görev çubuğu):

    python -m can build kernel/masaustu_ana.can --graphics -o masaustu.img
    python -m can emulate masaustu.img

## 6. Kendiniz derleyin

    python -m can build kernel/ana.can --target bare -o canos.img

Gerekenler: Python 3.10+, `nasm`. Testler: `python -m unittest discover -s tests` (v86 testleri için
`sh tools/setup_v86.sh`; emülatör yoksa o testler atlanır).

## 7. Sınırlar

- Bellek: en az 24 MB; dosya yığını 6 MB (0xA00000-0x1000000), yorumlayıcı alanı 0x1000000 sonrası 8 MB; dosya sistemi RAM'de, en çok 128 kayıt (`kaydet` ile diske yazılır).
- `kaydet` iki yuvaya sırayla yazar (disk ≥ 1025 sektörse): elektrik kesilse bile son sağlam kayıt `yukle` ile geri gelir. Yuva başına en çok yaklaşık 511 KB.
- Tek kullanıcı, korumasız bellek. Ağ yok. Disk: ilk IDE diski.
- Dildeki sayılar işaretli 32 bit.
