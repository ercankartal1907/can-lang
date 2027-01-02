#!/bin/bash
# USB'yi silmeden kurulan güncelleme dosyasını üretir (root):
#   tools/usb_guncelle_yap.sh TEMEL.squashfs TEMEL_SURUM YENI_KOK [vmlinuz] [initrd]   -> out/CAN_OS_Guncelle_X.canos (imzasız)
#   tools/usb_guncelle_yap.sh metin DOSYA | ekle DOSYA IMZA | imzala DOSYA ANAHTAR    (tools/imzala.sh ile aynı düzen)
# TEMEL: USB'deki ISO'nun casper/filesystem.squashfs dosyası; her güncelleme aradakilere değil ona göredir. YENI_KOK'un etc/can-os/surum dosyası sürümü verir.
# vmlinuz ve initrd yalnız değiştiyse verilir; initrd, hizli_acilis.sh hazirla ile YENI_KOK'tan üretilmiş olmalıdır.
set -euo pipefail; export LC_ALL=C.UTF-8; B=$(cd "$(dirname "$0")/.." && pwd)
case ${1:-} in metin|ekle|imzala) exec python3 -I "$B/tools/usb_guncelle.py" "$@";; esac
T=$1 TS=$2 Y=$(readlink -f "$3"); V=$(sed -n 's/^CANOS_SURUM=//p' "$Y/etc/can-os/surum"); W=$(mktemp -d -p "${TMPDIR:-/var/tmp}"); mkdir -p "$W"/{t,k} "$B/out"
trap 'umount "$W/t" 2>/dev/null || true; rm -rf "$W"' EXIT; mount -t squashfs -o ro,loop "$T" "$W/t"
python3 -I "$B/tools/usb_guncelle.py" fark "$W/t" "$Y" "$W/k" "$B/disla.txt"
mksquashfs "$W/k" "$W/katman.squashfs" -comp zstd -Xcompression-level 19 -b 256K -noappend -no-progress -quiet
[ -z "${4:-}" ] || cp "$4" "$W/vmlinuz"; [ -z "${5:-}" ] || cp "$5" "$W/initrd"
python3 -I "$B/tools/usb_guncelle.py" paket "$T" "$TS" "$V" "$W" "$B/out/CAN_OS_Guncelle_$V.canos"
