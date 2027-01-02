#!/bin/bash
# grub-mkrescue bunu xorriso yerine cagirir: ISO yazilmadan once EFI bolumune (efi.img) imzali acilis dosyalari konur.
set -e
if [ -n "${EFI_DOSYA:-}" ]; then
  for d in "$@"; do
    [ -f "$d/efi.img" ] || continue
    rm -rf "$d/efi.img" "$d/efi"
    truncate -s 6M "$d/efi.img"; mkfs.vfat -n CANOSEFI "$d/efi.img" >/dev/null
    mcopy -s -i "$d/efi.img" "$EFI_DOSYA" ::/
  done
fi
exec xorriso "$@"
