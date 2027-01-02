#!/bin/bash
# Son CAN OS yukseltmesini geri alir. Yukseltmede kurulan paketler kalir, zararsizdir.
[ "$(id -u)" = 0 ] || { echo "Yönetici olarak çalıştır: sudo canos-geri-al"; exit 1; }
Y=$(dirname "$(readlink -f "$0")")
B=canos-yarim.service
# Acilista calisan bir kez dener; olmazsa bilgisayar her acilista ayni yerde donup kalmasin
[ "$2" = --acilis ] && { exec >> /var/log/canos-yukselt.log 2>&1; date; plymouth display-message --text="Yarıda kalan yükseltme geri alınıyor. Bilgisayarı kapatma." 2>/dev/null; echo "Yarıda kalan yükseltme geri alınıyor."; dpkg --configure -a; }
trap 'rm -f /etc/systemd/system/graphical.target.wants/$B /etc/systemd/system/$B' EXIT
[ -s "$Y/eski.tar.gz" ] || { echo "HATA: yedek bulunamadı: $Y"; exit 1; }
gzip -t "$Y/eski.tar.gz" || { echo "HATA: yedek bozuk, hiçbir şey değiştirilmedi."; exit 1; }
if [ "$1" != "--evet" ]; then read -r -p "$(basename "$Y") yedeğine dönülsün mü? (e/h) " c; case "$c" in e|E|evet) ;; *) exit 0;; esac; fi
# 3.4 oncesine donulurken masaustu simgeleri ve panel de eski haline gelir. Hicbiri silinmez, yenileri kenara tasinir.
while IFS=: read -r ad _ uid _ _ ev _; do
  [ "$uid" -ge 1000 ] && [ "$uid" -lt 60000 ] && [ -d "$ev/.config/can-os/eski-gorunum" ] || continue
  D=$ev/Desktop; m=$(sed -n 's/^XDG_DESKTOP_DIR="\$HOME\/\(.*\)"/\1/p' "$ev/.config/user-dirs.dirs" 2>/dev/null); [ -n "$m" ] && D=$ev/$m
  runuser -u "$ad" -- bash -s "$D" "$ev" < "$Y/geri-gorunum.sh"
done < /etc/passwd
rm -rf /opt/can
( cd / && while read -r f; do rm -f -- "$f"; done < "$Y/yeni-dosyalar" )
tar xzf "$Y/eski.tar.gz" -C / --keep-directory-symlink || { echo "HATA: yedek açılamadı."; exit 1; }
# Bu yukseltmeden once baska bir yedege donulebiliyorsa o yol geri gelsin
rm -f /usr/local/sbin/canos-geri-al
E=$(cat "$Y/onceki-geri-al" 2>/dev/null); [ -n "$E" ] && [ -f "$E" ] && ln -s "$E" /usr/local/sbin/canos-geri-al
ldconfig; update-initramfs -u >/dev/null 2>&1; update-grub >/dev/null 2>&1
echo "TAMAM: eski sürüme dönüldü. Bilgisayarı yeniden başlat."
[ "$2" = --acilis ] && { sync; systemctl --no-block reboot; }
exit 0
