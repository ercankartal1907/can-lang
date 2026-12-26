# CAN OS'u gerçek bir PC'de açmak (USB bellekten)

> **Dürüst not:** CAN OS şimdiye kadar yalnızca emülatörlerde (v86) ve sahte donanımla sınandı. Gerçek bir PC'de **hiç denenmedi**. Bu adımlar USB bellekten açmayı denemek içindir; diske kalıcı kurulum henüz yok (aşağıda "Diske kurulum" bölümüne bakın). Bilgisayarınızdaki Windows'a dokunulmaz.

## Gerekenler
- En az 16 MB'lık boş bir USB bellek (içindeki her şey silinir).
- `canos_<sürüm>_usb.img` dosyası (zip ile birlikte gelen `CAN_<sürüm>_img` klasöründe).
- En az 32 MB RAM'i olan, USB'den açılabilen bir PC (BIOS/CSM ya da UEFI; ikisi de aynı imajla denenir).

## 1. İmajı denetle (isteğe bağlı)
```
py tools\imaj_denetle.py canos_<sürüm>_usb.img
```
SHA-256 ve yapı denetimi yazar; hiçbir şey değiştirmez.

## 2. USB belleğe yaz (Windows)
**Rufus** (https://rufus.ie):
1. USB belleği tak, Rufus'u aç, **Aygıt** olarak doğru belleği seçtiğinizden emin olun.
2. **SEÇ** ile `canos_<sürüm>_usb.img` dosyasını seçin.
3. Sorarsa **DD Görüntü modunda yaz** seçin (ISO değil, ham imaj).
4. **BAŞLAT**. Bellekteki her şey silinir.

Alternatif: **balenaEtcher** ya da **Win32 Disk Imager** (ham imaj yazar). Yanlış diski seçmek verinizi siler: seçmeden önce boyuta bakın.

Linux/macOS: `sudo dd if=canos_<sürüm>_usb.img of=/dev/sdX bs=1M conv=fsync` (`/dev/sdX` USB belleğiniz; `lsblk` ile kontrol edin).

## 3. PC'yi USB'den aç
1. PC'yi kapatın, belleği takın (mümkünse arkadaki USB 2.0/3.0 portu), açarken açılış menüsü tuşuna basın: genellikle **F12**, **F9**, **F8**, **Esc** ya da **F2/Del** (BIOS ayarı).
2. Listede belleği iki biçimde görebilirsiniz: **"UEFI: ..."** ve düz adı. İkisini de deneyin (önce UEFI olanı).
3. **Secure Boot** açıksa belleği açmaz: BIOS ayarlarında kapatın.
4. Birkaç saniye sonra 800x600 masaüstü açılmalı. Klavye Türkçe Q'dur (`klavyeus` ile US).

## 4. Çalışıp çalışmadığına bakın (kopyala-yapıştır)
Masaüstünde "Metin kabuğu"nu açın ya da kabuk satırına şunları yazın:
```
surum
donanim
pci
usb
ag
```
Bir şey yazılmıyorsa `tus` yazın, tuşlara basın, ESC ile bitirin. **Bu komutların çıktısını (ya da ekran fotoğrafını) bana gönderin**: hangi sürücünün neyi bulduğunu bu çıktıdan göreceğim.

## 5. Ağ (isteğe bağlı)
`ag` ağ kartını bulur (NE2000, Intel e1000, Realtek RTL8139/8169). Sonra `dhcp`, `ping 10.0.2.2` yerine kendi yönlendiricinizi `ping 192.168.1.1` gibi deneyin. Kablosuz (Wi-Fi) kartlar desteklenmez; yalnızca kablolu ağ.

## Diske kurulum (`kurulum`, 2.18.0)
USB'den açtığınız CAN OS, ilk disk olarak gördüğü iç diske kendini kurabilir (BIOS ve UEFI açılışı, ~10 MB; dosya kaydı da orada tutulur).
1. USB ile açın, `donanim` ve `kurulum` yazın. `kurulum` hiçbir şey yazmaz: disk boyutunu, bölümleri ve durumu gösterir.
2. **Windows görünen diske CAN OS asla yazmaz** ("REDDEDILDI"), `EVET` yazsanız da. Windows'u silmeden denemek için ayrı, boş bir disk kullanın.
3. Boş disk: `kurulum EVET`. Başka (Windows olmayan) dolu disk: ekranda gösterilen MB ile `kurulum EVET 238475` gibi; içindeki HER ŞEY silinir.
4. "kurulum tamam" görünce USB'yi çıkarın, yeniden başlatın, BIOS/UEFI açılış menüsünden (F12) o diski seçin.
- Gerçek donanımda denenmedi (yalnızca v86). UEFI için bölümlenmiş (MBR) EFI bölümü yazılır; bazı bellenimler yalnızca GPT'den açar, o durumda Legacy/CSM seçin.

## Dosya kaydı
- CAN OS RAM'den çalışır; kapatınca RAM'deki dosyalar gider. `kaydet` / `yukle` dosyaları bir **boş diske** yazar/okur.
- **Güvenlik:** `kaydet` artık Windows diskinizi ezmez: sektör 0'da bölüm tablosu varsa hiçbir şey yazılmaz ("bu disk bos degil"). Dosya kaydı için ayrılmış, **tamamen boş** bir disk/SSD varsa `kur` komutu uyarır; `kur EVET` o diskteki her şeyi siler ve kaydı hazırlar. Yalnızca bu amaçla ayırdığınız bir diskte kullanın.
- Diskten açılan gerçek kurulum (önyükleyiciyi diske yazan yükleyici) sonraki iş: şimdilik USB bellek "canlı sistem" gibi kullanılır.

## Olmazsa
- Hiçbir şey açılmıyorsa: farklı USB portu, diğer açılış biçimi (UEFI ↔ Legacy/CSM), Secure Boot kapalı mı, bellek 16 MB+ mı.
- Siyah ekran / donma: ekranın fotoğrafını ve PC modelini gönderin.
- Güvenli yol: önce QEMU'da deneyin (`docs/CAN_OS_KILAVUZ.md`).
