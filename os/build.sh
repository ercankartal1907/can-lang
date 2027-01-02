#!/bin/bash
# CAN OS (Linux tabanli) ISO derleyici.
# Calistir (Ubuntu 22.04/24.04 veya Debian, root):  sudo ./build.sh  [CAN_zip_yolu]
# Windows'ta: WSL2 Ubuntu icinde calistir. Cikti: out/canos-3.0-amd64.iso
set -euo pipefail
cd "$(dirname "$0")"
VER=${CANOS_SURUM:-3.20.0}
CANZIP="${1:-}"
[ "$(id -u)" = 0 ] || { echo "root gerekli: sudo ./build.sh"; exit 1; }
apt-get install -y -qq debootstrap squashfs-tools xorriso grub-pc-bin grub-efi-amd64-bin grub-common mtools dosfstools zstd cpio python3-pil >/dev/null
W=work; C=$W/chroot; ISO=$W/iso
mkdir -p $W out
# Gizli anahtar hicbir ciktiya girmez
if grep -rlI --exclude-dir=work --exclude-dir=out -e "-----BEGIN [A-Z ]*PRIVATE KEY" . ; then echo "HATA: kaynak klasorunde gizli anahtar var"; exit 1; fi
if [ ! -f $C/bin/bash ]; then
  debootstrap --variant=minbase --arch=amd64 --components=main,universe,multiverse,restricted noble $C http://archive.ubuntu.com/ubuntu
fi
# marka dosyalari
python3 tools/make_branding.py $W/brand
python3 tools/make_wallpaper.py $W/brand/canos.png
mkdir -p $C/usr/share/backgrounds/canos $C/usr/share/sounds/canos
chmod 755 overlay/usr/local/bin/* overlay/usr/local/sbin/* overlay/etc/skel/Desktop/*.desktop   # paylasimdan gelen yamalar bu izni yitirebiliyor
# kitte CAN AI programi yok (48 MB, sistemde zaten var): kurulu sistemden alinir, o da yoksa menuye konmaz (can-ai/OKU.txt)
[ -x overlay/opt/can-ai/can-ai ] || cp /opt/can-ai/can-ai overlay/opt/can-ai/ 2>/dev/null || CANAI_YOK=1
cp -a overlay/. $C/
[ -z "${CANAI_YOK:-}" ] || rm -rf $C/opt/can-ai $C/usr/local/bin/can-ai $C/usr/share/applications/canos-can-ai.desktop
# --- gelistirici katmani: kit ISO icine girer; ozel/ katmani uygulanir ---
mkdir -p $C/usr/share/canos/kaynak
tar czf $C/usr/share/canos/kaynak/canos-linux-build-kit.tar.gz --exclude=./work --exclude=./out --exclude=./paket --exclude=./overlay/opt/can-ai/can-ai --exclude="*.iso" -C . .
[ -d ozel/overlay ] && cp -a ozel/overlay/. $C/ || true
rm -f $C/root/ozel-paketler.txt $C/root/ozel-kur.sh
[ -f ozel/paketler.txt ] && cp ozel/paketler.txt $C/root/ozel-paketler.txt || true
[ -f ozel/kur.sh ] && cp ozel/kur.sh $C/root/ozel-kur.sh || true
cp $W/brand/cikar.png $W/brand/logo.png $W/brand/bar.png $W/brand/fill.png $C/usr/share/plymouth/themes/canos/
cp $W/brand/canos.png $C/usr/share/backgrounds/canos/
cp $W/brand/kartal.wav $C/usr/share/sounds/canos/
install -d $C/usr/share/icons/hicolor/256x256/apps; cp $W/brand/icon256.png $C/usr/share/icons/hicolor/256x256/apps/canos.png
# Calamares marka gorselleri
CB=$C/etc/calamares/branding/canos; mkdir -p $CB
python3 - $W/brand $CB <<'PY'
import sys
from PIL import Image
b,o=sys.argv[1],sys.argv[2]
l=Image.open(b+"/logo.png"); l.thumbnail((256,256)); l.save(o+"/logo.png")
Image.open(b+"/icon256.png").save(o+"/icon.png")
w=Image.open(b+"/logo_acik.png"); w.thumbnail((400,300)); w.save(o+"/welcome.png")
PY
# llama.cpp kaynagi (ana makinede indirilir, chroot'a kopyalanir)
if [ ! -d $W/llama.cpp ]; then apt-get install -y -qq git >/dev/null; git clone --depth 1 https://github.com/ggml-org/llama.cpp $W/llama.cpp; fi
rm -rf $C/tmp/llama.cpp; cp -a $W/llama.cpp $C/tmp/llama.cpp; rm -rf $C/tmp/llama.cpp/b
# CAN dili
if [ -z "$CANZIP" ]; then CANZIP=$(ls -v ../CAN_*.zip /mnt/project-files/CAN_[0-9]*.zip 2>/dev/null | grep -v selfhost | tail -1 || true); fi
if [ -n "$CANZIP" ]; then
  echo "CAN dili: $CANZIP"
  rm -rf $W/can_tmp; mkdir -p $W/can_tmp; python3 -c "import zipfile,sys;zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$CANZIP" $W/can_tmp
  rm -rf $C/opt/can; mkdir -p $C/opt/can
  cp -a $W/can_tmp/*/can $C/opt/can/can; cp -a $W/can_tmp/*/examples $W/can_tmp/*/docs $C/opt/can/ 2>/dev/null || true
  # Studio cokse ya da oturum kapansa da baslattigi web/form programi kapansin (CAN kendi surumunde alinca bu satir bosa duser)
  sed -i 's/subprocess\.Popen(\[sys\.executable, "-m", "can", "py", dosya\], stdout=lg/subprocess.Popen(["setpriv", "--pdeathsig", "TERM", "--", sys.executable, "-m", "can", "py", dosya], stdout=lg/' $C/opt/can/can/studio_core.py
  # CAN OS (sifirdan yazilan surum) imajlari: QEMU icinde acilabilsin
  mkdir -p $C/opt/can/canos-bare; cp $W/can_tmp/*/canos_*.img $W/can_tmp/*/disk_bos.img $C/opt/can/canos-bare/ 2>/dev/null || true
fi
# acilis sesi: oturum acilinca kartal cigligi
mkdir -p $C/etc/xdg/autostart
cat > $C/etc/xdg/autostart/canos-kartal.desktop <<'D'
[Desktop Entry]
Type=Application
Name=CAN OS acilis sesi
Exec=sh -c "sleep 2; paplay /usr/share/sounds/canos/kartal.wav || aplay -q /usr/share/sounds/canos/kartal.wav"
NoDisplay=true
D
# kullanici ve kurulum
[ -d paket ] && cp -r paket $C/root/ || echo "UYARI: paket/ yok (tools/calamares_derle.sh): kurulum programi yamasiz"; cp chroot-setup.sh tools/internetsiz.txt $C/root/; mount --bind /dev $C/dev; mount -t proc proc $C/proc; mount -t sysfs sys $C/sys; mount -t devpts devpts $C/dev/pts
cp /etc/resolv.conf $C/etc/resolv.conf
trap 'umount -lf $C/dev/pts $C/dev $C/proc $C/sys 2>/dev/null || true' EXIT
CANOS_CANLI=1 chroot $C bash /root/chroot-setup.sh
rm $C/root/chroot-setup.sh $C/root/internetsiz.txt; rm -rf $W/internetsiz; mv $C/root/deb $W/internetsiz
umount -lf $C/dev/pts $C/dev $C/proc $C/sys; trap - EXIT
# derleme makinesinin DNS adresi ISO'ya girmesin; bu dosyayi acilista NetworkManager yazar
echo '# NetworkManager yazar' > $C/etc/resolv.conf
# ISO
rm -rf $ISO; mkdir -p $ISO/casper $ISO/boot/grub
bash tools/hizli_acilis.sh hazirla $C
cp $(ls -v $C/boot/vmlinuz-* | tail -1) $ISO/casper/vmlinuz
cp $(ls -v $C/boot/initrd.img-* | tail -1) $ISO/casper/initrd
# zstd 256K: ISO ~%13 buyur, ama USB'den kucuk okuma xz 1M'e gore ~30 kat hizli (23 -> 0,8 ms)
# ilk açılışta ldconfig gibi 'sistem güncellendi' işleri yeniden çalışmasın
chroot $C ldconfig; touch -r $C/usr $C/etc/.updated $C/var/.updated
bash tools/hizli_acilis.sh paketle $C $ISO
python3 -c "import sys; from PIL import Image; Image.open(sys.argv[1]).convert('RGB').resize((1920,1080)).save(sys.argv[2])" $W/brand/canos.png $ISO/boot/grub/canos.png
sed "s/@SURUM@/$VER/g" tools/grub.cfg > $ISO/boot/grub/grub.cfg
# Secure Boot: Ubuntu'nun imzali shim + GRUB'u. grub-mkrescue'nun hazirladigi EFI bolumu tools/xorriso-imzali.sh icinde bunlarla degistirilir.
mkdir -p $ISO/.disk $ISO/EFI/BOOT; echo "CAN OS $VER" > $ISO/.disk/info
cp $C/usr/lib/shim/shimx64.efi.signed.latest $ISO/EFI/BOOT/BOOTX64.EFI
cp $C/usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed $ISO/EFI/BOOT/grubx64.efi
cp $C/usr/lib/shim/mmx64.efi $ISO/EFI/BOOT/mmx64.efi
EFI_DOSYA=$PWD/$ISO/EFI grub-mkrescue --xorriso=$PWD/tools/xorriso-imzali.sh -o out/canos-$VER-amd64.iso $ISO -- -volid CANOS >/dev/null 2>&1
ls -lh out/canos-$VER-amd64.iso
echo "TAMAM. QEMU: qemu-system-x86_64 -m 4096 -smp 2 -enable-kvm -vga virtio -cdrom out/canos-$VER-amd64.iso -boot d"
