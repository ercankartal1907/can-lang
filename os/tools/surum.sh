#!/bin/bash
# Sürüm numarasını her yerde değiştirir: bash tools/surum.sh 3.20.0
set -eu; cd "$(dirname "$0")/.."; Y=$1; [[ $Y =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
E=$(sed -n 's/^VER=.*:-\([0-9.]*\)}.*/\1/p' build.sh); [ -n "$E" ]
sed -i "s/${E//./\\.}/$Y/g" build.sh README.md overlay/etc/can-os/os-release overlay/etc/calamares/branding/canos/branding.desc
echo "$E -> $Y"
