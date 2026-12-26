#!/bin/sh
set -eu
cd "$(dirname "$0")/../dist"
iso=canos-2.19.0-x86.iso
sha256sum -c SHA256SUMS.txt
if [ ! -e CAN_Veri.img ]; then (set -C; dd if=/dev/zero bs=1024 count=1024 >CAN_Veri.img); fi
[ -f CAN_Veri.img ] && [ ! -L CAN_Veri.img ] && [ "$(wc -c <CAN_Veri.img)" -eq 1048576 ] || exit 1
exec qemu-system-x86_64 -m 512 -smp 1 -rtc base=localtime -nic none -vga std -cdrom "$iso" -boot order=d -drive file=CAN_Veri.img,format=raw,if=ide,index=0
