#!/bin/sh
# CAN OS'u QEMU ile açar. Kullanım: sh tools/calistir_qemu.sh [canos_X.img] [disk.img]
IMG="${1:-$(ls canos_*.img | tail -n 1)}"
DISK="${2:-disk_bos.img}"
exec qemu-system-i386 -fda "$IMG" -hda "$DISK" -serial stdio
