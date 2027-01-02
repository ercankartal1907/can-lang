#!/bin/bash
# canos-geri-al cagirir, kullanicinin kendi yetkisiyle calisir: geri-gorunum.sh MASAUSTU EV
# Yukseltmenin koydugu simge ve panel ayarini kenara tasir, eskilerini yerine koyar. Hicbir dosyayi silmez.
C="$2/.config/can-os"; X="$2/.config/xfce4"; K="$C/yeni-gorunum-$(date +%Y%m%d-%H%M%S)"; mkdir -p "$K"
[ -e "$C/eski-gorunum/.yalniz-tema" ] || for f in /etc/skel/Desktop/*.desktop; do
  b="$1/$(basename "$f")"; cmp -s "$f" "$b" && mv "$b" "$K/"
done
for f in gorunum-315 gorev-1 gorunum-11 kisayol-11 gorunum-yenile gorunum-39 pil-simgesi; do [ -e "$C/$f" ] && mv "$C/$f" "$K/"; done
for f in "$C"/eski-gorunum/*; do
  [ -e "$f" ] || continue
  b=$(basename "$f")
  case "$b" in
    *.desktop) h="$1/$b" ;;
    *.xml) h="$X/xfconf/xfce-perchannel-xml/$b" ;;
    boyut.json) h="$C/boyut.json" ;;
    panel) h="$X/panel" ;;
    *) continue ;;
  esac
  [ -e "$h" ] && mv "$h" "$K/"
  mv "$f" "$h"
done
mv "$C/eski-gorunum" "$K/"
