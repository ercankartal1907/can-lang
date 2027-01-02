#!/bin/bash
# Derlenmis work/chroot'tan yukseltme dosyasi uretir: tools/yukselt_yap.sh -> out/CAN_OS_Yukselt_SURUM.run
set -euo pipefail
cd "$(dirname "$0")/.."; C=${CANOS_KOK:-work/chroot}; Y=work/yukselt; rm -rf $Y; mkdir -p $Y/dosyalar out
. $C/etc/can-os/os-release
# Gizli anahtar hicbir ciktiya girmez
if grep -rlI --exclude-dir=work --exclude-dir=out -e "-----BEGIN [A-Z ]*PRIVATE KEY" . ; then echo "HATA: kaynak klasorunde gizli anahtar var"; exit 1; fi
# canli oturuma ve kurulum programina ait dosyalar alinmaz
( cd overlay && find . \( -type f -o -type l \) | sed 's|^\./||' | grep -vE '^etc/(calamares/|casper.conf|lightdm/lightdm\.conf$)|^etc/skel/Desktop/canos-kur|__pycache__' ) > $Y/liste
( cd $C && find opt/can usr/share/sounds/canos usr/share/backgrounds/canos usr/share/plymouth/themes/canos usr/share/canos -type f | grep -v __pycache__
  find etc/can-os/imza -type f 2>/dev/null || true
  ls usr/share/icons/hicolor/256x256/apps/canos.png etc/xdg/autostart/canos-kartal.desktop ) >> $Y/liste
sort -u -o $Y/liste $Y/liste
tar cf - -C $C -T $Y/liste | tar xf - -C $Y/dosyalar
# internetsiz kurulacak donanim paketleri; surumler derlenen sistemdekiyle ayni
mkdir -p $Y/paket; ( cd $Y/paket; for p in $(cat ../../../tools/internetsiz.txt); do v=$(dpkg-query --admindir=../../../$C/var/lib/dpkg -W -f '${Version}' $p)
  f=$(ls ../../../work/internetsiz/$p\_${v//:/%3a}_*.deb); cp "$f" .; done )
cp paket/canos-wine_*.deb $Y/paket/
cp tools/geri-al.sh tools/geri-gorunum.sh tools/bilinen.txt $Y/; cut -c67- tools/bilinen.txt | sort -u > $Y/korunan.txt
tar cJf $Y/yuk.tar.xz --owner=0 --group=0 -C $Y dosyalar paket geri-al.sh geri-gorunum.sh bilinen.txt korunan.txt
O=out/CAN_OS_Yukselt_$VERSION_ID.run
sed "s/@SURUM@/$VERSION_ID/; s/@OZET@/$(sha256sum $Y/yuk.tar.xz | cut -d' ' -f1)/" tools/yukselt.sh > $O
cat $Y/yuk.tar.xz >> $O; ls -lh $O; wc -l < $Y/liste
