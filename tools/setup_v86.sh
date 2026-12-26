#!/bin/sh
# Installs the v86 x86 emulator (npm) and the two BIOS files it needs into ~/.cache/can-v86 (or $CAN_V86_DIR).
# CAN OS images are booted with it when QEMU is not available. Needs node, npm and internet access.
set -e
DIR="${CAN_V86_DIR:-$HOME/.cache/can-v86}"
mkdir -p "$DIR/bios"
cd "$DIR"
[ -f package.json ] || npm init -y >/dev/null
npm install v86 >/dev/null
for f in seabios.bin vgabios.bin; do
  [ -s "bios/$f" ] || curl -sL -o "bios/$f" "https://raw.githubusercontent.com/copy/v86/master/bios/$f"
done
echo "v86 installed in $DIR"
