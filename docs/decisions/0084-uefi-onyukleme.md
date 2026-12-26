# 0084 — UEFI ile açılış (hibrit USB görüntüsü)

Status: accepted (2.5.0)

Yeni PC'ler için UEFI: `can/native/uefi.py` + `can/native/uefi/loader.c` 64 bit bir BOOTX64.EFI üretir (çekirdek, yazı tipi ve geçiş kodu içinde). Yükleyici GOP'tan en küçük >=800x600 32 bit kipi seçer, 0x100000-0x1A01000 aralığını ayırır, ExitBootServices'ten sonra çekirdeği/yazı tipini/çerçeve bilgisini BIOS yolunun kullandığı yerlere (0x100000, 0x30000, 0x500) koyar ve 0x7000'deki küçük bir geçiş koduyla 64 bit uzun kipten 32 bit korumalı kipe geçip çekirdeğe atlar. Görüntü hibrittir: MBR (BIOS) + FAT16 EFI bölümü (tür 0xEF). Seri port yoksa çekirdek artık takılmaz. Sınama: sahte UEFI üzerinde Unicorn ile geçiş, FAT16 bağımsız okuyucuyla; gerçek firmware ve donanımda denenmedi. Yazı tipi standart VGA ROM 8x16 yazı tipidir (v86'daki VGA BIOS'tan alındı).

**Verified** in v86 only.
