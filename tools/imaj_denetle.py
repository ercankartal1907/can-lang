"""CAN OS USB imajını yazmadan önce denetler: python3 tools/imaj_denetle.py canos_X_usb.img  (SHA-256 verir, yapıyı kontrol eder).
Hiçbir şey yazmaz. Windows'ta: py tools\\imaj_denetle.py canos_X_usb.img"""
import hashlib
import struct
import sys

ESP_BASLA = 4096


def denetle(yol):
    veri = open(yol, "rb").read()
    sorun = []
    print("dosya:", yol, "boyut:", len(veri), "bayt")
    print("sha256:", hashlib.sha256(veri).hexdigest())
    if len(veri) % 512:
        sorun.append("boyut 512'nin kati degil")
    if veri[510:512] != b"\x55\xaa":
        sorun.append("MBR imzasi (55 AA) yok: BIOS bu diski acmaz")
    else:
        print("MBR imzasi: tamam (BIOS/CSM acilisi)")
    tip = veri[446 + 4]
    bas, say = struct.unpack("<II", veri[446 + 8:446 + 16])
    if tip == 0xEF and bas == ESP_BASLA:
        print(f"bolum 1: EFI sistem bolumu (tip EF), LBA {bas}, {say * 512 // 1024} KB (UEFI acilisi)")
        esp = veri[bas * 512:(bas + say) * 512]
        if b"BOOTX64 EFI" not in esp and b"BOOTX64" not in esp:
            sorun.append("ESP icinde BOOTX64.EFI bulunamadi")
        if esp[510:512] != b"\x55\xaa":
            sorun.append("ESP FAT onyukleme imzasi yok")
    else:
        sorun.append(f"beklenen EFI bolumu yok (tip {tip:#x}, LBA {bas})")
    if not any(veri[64 * 512:64 * 512 + 512]):
        sorun.append("LBA 64'te cekirdek yok")
    else:
        print("cekirdek: LBA 64'te (BIOS)")
    if sorun:
        print("SORUN:")
        for s in sorun:
            print("  -", s)
        return 1
    print("sonuc: yapi dogru (yine de gercek PC'de denenmedi)")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(denetle(sys.argv[1]))
