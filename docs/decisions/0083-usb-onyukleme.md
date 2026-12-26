# 0083 — USB ve sabit diskten açılış

Status: accepted (2.4.0)

CAN OS artık USB belleğe/sabit diske yazılabilir: `canos_<sürüm>_usb.img` = MBR + 8 sektörlük ikinci aşama + çekirdek (LBA 64). İkinci aşama BIOS VBE ile en az 800x600 olan 8 ya da 32 bit doğrusal çerçeve belleği kipini seçip kurar, bilgiyi 0x500'e ('CANF') ve ROM yazı tipini 0x30000'e bırakır, çekirdek ilgili RAM alanlarını sıfırlar. Çekirdek bu bilgiyi görürse Bochs'a dokunmadan çizer: satır uzunluğu, ortalama ve 32 bit palet çevirisi (g_fb_goster). Gerçek donanımda denenmedi. UEFI, USB sürücüsü ve 64 bit sonraki sürümlerde.

**Verified** in v86 only.
