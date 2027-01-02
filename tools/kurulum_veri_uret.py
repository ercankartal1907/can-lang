#!/usr/bin/env python3
"""kernel/kurulum_veri.can dosyasını üretir (2.18.0, karar 0126): iç diske kurulumda yazılacak, çekirdekten bağımsız sabit sektörler.

Çekirdek diske RAM'deki kendi kopyasından (0x100000, 1 MB) yazılır; geri kalan her şey (MBR + ikinci aşama, FAT16 EFI bölümünün
üst verisi, BOOTX64.EFI'nin çekirdek öncesi/sonrası parçaları) burada üretilir. Yöntem: aynı kalıp iki farklı "dolgu çekirdek"le
kurulur (1 MB, sabit 2048 sektör); iki kurulumda aynı kalan sıfırdan farklı sektörler çekirdekten bağımsızdır.
Kullanım: python3 tools/kurulum_veri_uret.py [--denetle]   (--denetle: dosya güncel mi diye bakar, yazmaz)"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from can.native.bare import HDD_KERNEL_LBA, build_hdd_image  # noqa: E402
from can.native.uefi import ESP_LBA, ESP_SECTORS, build_efi, build_fat16  # noqa: E402

KERNEL_SECTORS = 2048                   # 1 MB: MAX_KERNEL
OUT = os.environ.get("KV_OUT", os.path.join(ROOT, "kernel", "kurulum_veri.can"))


def referans(dolgu: bytes) -> tuple[bytes, bytes]:
    kernel = (dolgu * (KERNEL_SECTORS * 512 // len(dolgu) + 1))[:KERNEL_SECTORS * 512]
    pe = build_efi(kernel)
    esp = build_fat16({"EFI/BOOT/BOOTX64.EFI": pe})
    part = bytes([0x80, 0xFE, 0xFF, 0xFF, 0xEF, 0xFE, 0xFF, 0xFF]) + ESP_LBA.to_bytes(4, "little") + ESP_SECTORS.to_bytes(4, "little") + b"\0" * 48
    image = bytearray(build_hdd_image(None, None, kernel=kernel, partitions=part, fixed_sectors=KERNEL_SECTORS))
    image = image.ljust(ESP_LBA * 512, b"\0")
    return bytes(image) + esp, kernel


def uret() -> str:
    a, kernel = referans(b"CANSLOT!")
    b, _ = referans(b"XYZWVUTS")
    assert len(a) == len(b)
    yuva = a.find(kernel[:64], (HDD_KERNEL_LBA + KERNEL_SECTORS) * 512)
    assert yuva > 0 and yuva % 512 == 0, "çekirdek yuvası sektör sınırında değil"
    yuva_lba, yuva_son = yuva // 512, yuva // 512 + KERNEL_SECTORS
    ortak = []
    for lba in range(len(a) // 512):
        sa, sb = a[lba * 512:(lba + 1) * 512], b[lba * 512:(lba + 1) * 512]
        if sa == sb and any(sa):
            ortak.append(lba)
    arka_son = max(ortak) + 1
    for lba in ortak:
        assert lba < 9 or ESP_LBA <= lba < yuva_lba or yuva_son <= lba < arka_son, f"beklenmeyen sektör {lba}"
    assert yuva_lba - ESP_LBA < 512 and arka_son - yuva_son < 64
    sat = ["# OTOMATİK ÜRETİLDİ: tools/kurulum_veri_uret.py (elle değiştirmeyin). 2.18.0, karar 0126.",
           "# Diske kurulumda yazılan sabit sektörler; çekirdek (1 MB) RAM'den, geri kalan her şey buradan gelir.",
           f"let KV_KERNEL_LBA = {HDD_KERNEL_LBA}", f"let KV_KERNEL_SEKTOR = {KERNEL_SECTORS}",
           f"let KV_ESP_LBA = {ESP_LBA}", f"let KV_YUVA_LBA = {yuva_lba}", f"let KV_ARKA_LBA = {yuva_son}", f"let KV_ARKA_SON = {arka_son}",
           f"let KV_SAYI = {len(ortak)}", ""]
    sat += ["fn kv_lba(i: tam): tam"]
    for i, lba in enumerate(ortak):
        sat += [f"  if i == {i}", f"    return {lba}", "  end"]
    sat += ["  return 0 - 1", "end", "", "fn kv_hex(i: tam): metin"]
    for i, lba in enumerate(ortak):
        sat += [f"  if i == {i}", f'    return "{a[lba * 512:(lba + 1) * 512].hex()}"', "  end"]
    sat += ['  return ""', "end", ""]
    return "\n".join(sat)


if __name__ == "__main__":
    yeni = uret()
    if "--denetle" in sys.argv:
        with open(OUT, encoding="utf-8") as fh:
            sys.exit(0 if fh.read() == yeni else 1)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(yeni)
    print("yazildi:", OUT, len(yeni), "bayt")
