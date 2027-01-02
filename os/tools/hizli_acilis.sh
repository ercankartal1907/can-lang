#!/bin/bash
# USB'den açılışı kısaltan ISO adımları (build.sh ve yalnız yeniden paketleme ikisi de kullanır).
#   hizli_acilis.sh hazirla KOK            chroot içi hazırlık: hazır kullanıcı, konsol klavyesi, küçük açılış dosyası (initrd)
#   hizli_acilis.sh paketle KOK ISO [düzey]  squashfs (açılış dosyaları başta, sırayla) + casper/onoku
set -euo pipefail; T=$(cd "$(dirname "$0")" && pwd); IS=$1; C=$(readlink -f "$2")
kullanici() {   # casper'ın açılışta kurduğu hesabın aynısı, bir kez burada; kök dosya sistemine girmez, yalnız initrd'ye konur
  local G=$(mktemp -d) O=$C/usr/share/canos/canli; rm -rf "$O"; . "$C/etc/casper.conf"
  mount -t tmpfs t $G; mkdir $G/u $G/w $G/k; mount -t overlay o -o lowerdir="$C",upperdir=$G/u,workdir=$G/w $G/k
  for d in dev proc sys; do mount --bind /$d $G/k/$d; done
  chroot $G/k debconf-set-selections <<S
passwd passwd/root-password-crypted password *
passwd passwd/user-password-crypted password U6aMy0wojraho
passwd passwd/user-fullname string $USERFULLNAME
passwd passwd/username string $USERNAME
passwd passwd/user-uid string 1000
S
  DEBIAN_FRONTEND=noninteractive chroot $G/k /usr/lib/user-setup/user-setup-apply >/dev/null 2>$G/log || { cat $G/log; exit 1; }
  chroot $G/k passwd -d "$USERNAME" >/dev/null
  echo "$USERNAME  ALL=(ALL) NOPASSWD: ALL" > $G/k/etc/sudoers.d/casper
  for d in dev proc sys; do umount $G/k/$d; done
  mkdir -p "$O"; (cd $G/u; find home/"$USERNAME" etc -path 'etc/.pwd.lock' -prune -o -print | sort | cpio -o -H newc --quiet) > "$O/kullanici.cpio"
  echo "hazır kullanıcı: $(cd $G/u; find home etc -type f | wc -l) dosya; var altında değişen: $(cd $G/u; find var -type f 2>/dev/null | tr '\n' ' ')"
  for d in passwd group shadow gshadow; do cp -p "$C/etc/$d" "$O/taban-$d"; done
  umount $G/k; umount $G; rmdir $G
}
case $IS in
hazirla)
  kullanici
  # Konsol klavyesi kurulurken hesaplandı (setupcon --save). Saklanan dosyalar ayar dosyasından eski görününce her açılışta yeniden hesaplanıyordu
  touch "$C"/etc/console-setup/cached_*
  # Sunucu işlemcilerinin (Xeon) mikrokodu canlı açılış dosyasının yarısıydı; sistemin kendisinde durur
  M=$(mktemp -d); cp -a "$C"/usr/lib/firmware/intel-ucode/. $M/; rm -f $M/06-{2d,3e,3f,4f,55,56,6a,6c,86,8f,ad,ae,af,cf}-*
  mount --bind $M "$C"/usr/lib/firmware/intel-ucode
  for d in dev proc sys; do mount --bind /$d "$C"/$d; done
  s=0; chroot "$C" env CANOS_CANLI=1 update-initramfs -u -k "$(ls "$C"/usr/lib/modules | sort -V | tail -1)" || s=$?
  umount "$C"/dev "$C"/proc "$C"/sys "$C"/usr/lib/firmware/intel-ucode; rm -rf $M "$C"/usr/share/canos/canli; exit $s;;
paketle)
  ISO=$(readlink -f "$3"); S=$ISO/casper/filesystem.squashfs; W=$(mktemp -d); rm -f "$S" "$ISO/casper/onoku"
  # squashfs sıralaması: büyük sayı önce yazılır. Dosya adı squashfs köküne göre
  awk '/^#/{next} /^\[/{next} {sub("^/","");printf "%s %d\n",$0,32000-n++}' "$T/acilis_sirasi.txt" > $W/sira
  (cd "$C"; python3 - $W/sira <<'P' > $W/sira2
import sys,os
for l in open(sys.argv[1]):
    y,o=l.rsplit(" ",1)
    if os.path.isfile(y) and not os.path.islink(y): print(y.replace("\\","\\\\").replace(" ","\\ "),o.strip())
P
  mksquashfs . "$S" -comp zstd -Xcompression-level "${4:-19}" -b 256K -noappend -no-progress -wildcards -ef "$T/../disla.txt" -sort $W/sira2 | grep -i "^Filesystem size")
  python3 "$T/onoku.py" "$S" "$C" "$T/acilis_sirasi.txt" > "$ISO/casper/onoku"; cat "$ISO/casper/onoku"; rm -rf $W;;
esac
