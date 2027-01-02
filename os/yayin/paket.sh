#!/bin/bash
# CAN OS 3.20.0: 3.14.2 koku (root/, yeni acilmis) + birlesik kit + canos-wine + earlyoom -> ISO + fark. Yalniz degisen dosya kopyalanir, sira korunur.
set -eE; trap 'echo "HATA satir $LINENO"' ERR; cd /home/user/w; R=root; V=3.20.0; T=kit/tools
(cd kit/overlay; find . -type f -o -type l | while read -r f; do [ -L "$f" ] || cmp -s "$f" "../../kit.asil/overlay/$f" || echo "$f"; done) | sed 's#^\./##' > degisen
(cd kit/overlay; find . -type l | while read -r f; do [ -L "../../kit.asil/overlay/$f" ] || echo "${f#./}"; done) >> degisen
chmod 755 kit/overlay/usr/local/{bin,sbin}/* kit/overlay/etc/skel/Desktop/*.desktop
(cd kit/overlay; tar cf - --owner=0 --group=0 --mode='u=rwX,go=rX' -T ../../degisen) | tar xpf - -C $R
mkdir $R/tmp/p; cp kit/paket/canos-wine_*.deb debs/earlyoom_*.deb $R/tmp/p/; for d in dev proc sys; do mount --bind /$d $R/$d; done
chroot $R env DEBIAN_FRONTEND=noninteractive LC_ALL=C sh -c "dpkg --force-confold -i /tmp/p/*.deb; dpkg --purge libz-mingw-w64 libcapi20-3t64; dpkg --audit"; rm -r $R/tmp/p; chroot $R systemctl is-enabled earlyoom
chroot $R update-desktop-database /usr/share/applications; chroot $R update-desktop-database /usr/local/share/applications; chroot $R gtk-update-icon-cache -qf /usr/share/icons/CAN-11; chroot $R gtk-update-icon-cache -qf /usr/share/icons/hicolor
umount $R/dev $R/proc $R/sys; rm -f $R/var/log/{dpkg,alternatives}.log $R/var/lib/dpkg/status-old
tar czf $R/usr/share/canos/kaynak/canos-linux-build-kit.tar.gz --exclude=./work --exclude=./out --exclude=./paket --exclude=./overlay/opt/can-ai/can-ai --exclude="*.iso" --exclude=__pycache__ -C kit .
cp $R/etc/can-os/os-release $R/etc/os-release; echo CANOS_SURUM=$V > $R/etc/can-os/surum; echo "CAN OS $V \n \l" > $R/etc/issue
bash $T/hizli_acilis.sh hazirla $R; cp $(ls -v $R/boot/initrd.img-* | tail -1) isod/casper/initrd
touch -r $R/usr $R/etc/.updated $R/var/.updated
awk '/^#/{next} /^\[/{next} {sub("^/","");printf "%s %d\n",$0,32000-n++}' $T/acilis_sirasi.txt > sira
(cd $R; python3 -I -c '
import sys,os
for l in open(sys.argv[1]):
    y,o=l.rsplit(" ",1)
    if os.path.isfile(y) and not os.path.islink(y): print(y.replace("\\","\\\\").replace(" ","\\ "),o.strip())' ../sira) > sira2
# acilista okunmayan yeni dosyalar en sona: eskilerin yeri kaymasin
{ while read -r f; do [ -e "kit.asil/overlay/$f" ] || grep -qx "/$f" $T/acilis_sirasi.txt || [ -L "$R/$f" ] || echo "${f// /\\ } -1"; done < degisen; chroot $R dpkg -L canos-wine | while read -r f; do [ -f "$R$f" ] && [ ! -L "$R$f" ] && echo "${f#/} -1" || true; done; echo "usr/share/canos/kaynak/canos-linux-build-kit.tar.gz -2"; } >> sira2
echo "== hazir $(date +%T)"; rm -f isod/casper/filesystem.squashfs isod/casper/onoku
(cd $R; mksquashfs . ../isod/casper/filesystem.squashfs -comp zstd -Xcompression-level 19 -b 256K -noappend -no-progress -wildcards -ef ../kit/disla.txt -sort ../sira2)
echo "== squashfs $(date +%T)"; python3 $T/onoku.py isod/casper/filesystem.squashfs $R $T/acilis_sirasi.txt > isod/casper/onoku; cat isod/casper/onoku
sed "s/@SURUM@/$V/g" $T/grub.cfg > isod/boot/grub/grub.cfg; grep -c menuentry isod/boot/grub/grub.cfg; echo "CAN OS $V" > isod/.disk/info; rm -f isod/.disk/*.uuid
rm -rf isod/efi.img isod/boot.catalog isod/System isod/mach_kernel isod/boot/grub/{i386-pc,x86_64-efi,fonts,locale,roms}
EFI_DOSYA=$PWD/isod/EFI grub-mkrescue --xorriso=$PWD/$T/xorriso-imzali.sh -o canos-$V-amd64.iso isod -- -volid CANOS >mk.log 2>&1
echo "== iso $(date +%T)"; [ -f c.sig ] || rdiff -b 4096 signature iso/c.iso c.sig; rm -f fark.bin; rdiff delta c.sig canos-$V-amd64.iso fark.bin; rdiff patch iso/c.iso fark.bin - | sha256sum; ls -l canos-$V-amd64.iso fark.bin; sha256sum canos-$V-amd64.iso fark.bin; echo "== PAKET-BITTI $(date +%T)"
