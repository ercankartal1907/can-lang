#!/bin/bash
# root: canlı USB kaydını, geri dönüşü ve sürüm geçişini gerçek overlay katlarıyla dener. Açılış menüsü ve sanal makine gerekmez.
set -e; D=$(dirname "$(readlink -f "$0")")/..; L=$D/overlay/usr/lib/canos; T=$(mktemp -d); mkdir -p $T/{r/etc,r/home,r/opt/uyg,r/usr/bin,b,run}; echo taban > $T/r/etc/a; echo sil > $T/r/etc/b; echo x > $T/r/opt/uyg/eski; echo y > $T/r/opt/uyg/eski2
trap 's=$?; umount $T/b/m $T/b/kat $T/b 2>/dev/null; rm -rf $T; exit $s' EXIT
mount -t tmpfs t $T/b; mkdir -p $T/b/{k/upper,u/upper,u/work,m,kat}; : > $T/cmdline
# yollar deneme klasörüne çevrilir; sürüm geçişi aynı betikten çağrılır
cevir() { sed "s#\"/rofs\"#\"$T/r\"#; s#\"plymouth\"#\"true\"#; s#/run/canos/ust/upper#$T/b/u/upper#; s#\"/run/canos/kayit\"#\"$T/b/k\"#; s#\"/run/canos/katman\"#\"$T/b/kat\"#; s#\"/usr/lib/canos/surum\"#\"$T/surum\"#; s#/run/canos/oturum#$T/run#; s#/run/canos/#$T/run/#; s#/proc/cmdline#$T/cmdline#; s#.\"mount\", \"-o\", \"remount,ro\", KOK.#[\"true\"]#; s#\"fsfreeze\"#\"true\"#" "$1"; }
cevir $L/kayit > $T/kayit; cevir $L/surum > $T/surum; chmod +x $T/surum
# açılışta katları kuran kod 10canos-kayit'ın kendisidir: K, cmdline ve mount dışında aynen çalışır
{ echo "K=$T/b/k"; sed -n '/^if grep -qw canos.sifirla/,/^# casper kendi/p' $D/overlay/etc/initramfs-tools/scripts/casper-premount/10canos-kayit | sed "s#/proc/cmdline#$T/cmdline#; s#/run/canos/katman#$T/b/kat#g; s#modprobe -q squashfs#true#; s#umount \$K; sync; sleep 2; reboot -f#echo YENIDEN; exit 9#"; echo 'echo "$kat" > '$T/kat; } > $T/ac.sh
ac() { echo "$*" > $T/cmdline; rm -rf $T/b/u $T/run/*; mkdir -p $T/b/u/{upper,work}; sh $T/ac.sh || return $?; mount -t overlay o -o lowerdir=$(cat $T/kat):$T/r,upperdir=$T/b/u/upper,workdir=$T/b/u/work $T/b/m; }
kapat() { case "$1" in ani) ;; kotu) python3 -I $T/kayit kapanis;; *) : > $T/run/masaustu; python3 -I $T/kayit kapanis;; esac; umount $T/b/m; umount $T/b/kat 2>/dev/null || true; }
bak() { [ "$2" = "$3" ] && echo "tamam: $1" || { echo "HATA: $1: '$2' != '$3'"; exit 1; }; }
sat() { tr '\n' ' '; }
eski() { touch -d '1 minute ago' "$@"; }
M=$T/b/m; H=$M/home/can
echo "== kayıt"
ac; mkdir -p $H/.cache/mozilla $H/.cache/nvidia; echo bir > $H/a.txt; echo c > $H/.cache/mozilla/c; echo g > $H/.cache/nvidia/g; echo yeni > $M/etc/a; rm $M/etc/b; rm -r $M/opt/uyg; mkdir $M/opt/uyg; echo z > $M/opt/uyg/yeni; chown 1000:1000 $H/a.txt; eski $H/a.txt
echo gecici > $H/g; eski $H/g; python3 -I $T/kayit ara; rm $H/g; kapat
ac; bak "dosya kaldı" "$(cat $H/a.txt)" bir; bak sahip "$(stat -c %u $H/a.txt)" 1000; bak "sistem dosyası değişti" "$(cat $M/etc/a)" yeni; bak "silinen geri gelmedi" "$(ls $M/etc)" a; bak "baştan kurulan klasör" "$(ls $M/opt/uyg)" yeni
bak "ara kopyadan sonra silinen gelmedi" "$(ls $H)" a.txt; bak "önbellek yazılmadı, gölgeleyici kaldı" "$(ls $H/.cache)" nvidia
echo iki > $H/a.txt; echo b > $H/b; rm $M/etc/a; eski $H/a.txt $H/b; python3 -I $T/kayit ara; kapat ani
ac; bak "ani kapanma" "$(cat $H/a.txt) $(cat $H/b) $(ls $M/etc)" "iki b "; echo c > $H/c; eski $H/c; python3 -I $T/kayit ara; rm $H/b; kapat ani
ac; bak "ikinci ani kapanma" "$(ls $H | sat)" "a.txt b c "; rm $H/b; kapat; bak "katlar toplandı" "$(ls $T/b/k | sat)" "iz kalan-01 upper "
ac; bak son "$(ls $H | sat)$(ls $M/etc)" "a.txt c "; rm -r $M/opt/uyg; mkdir $M/opt/uyg; echo 2 > $M/opt/uyg/iki; kapat; ac; kapat; ac; bak "yeniden kurulan klasör işlendi" "$(ls $M/opt/uyg)" iki; rm -r $M/opt; kapat; ac; kapat; ac; bak "silinen klasör" "$(ls $M | sat)" "etc home usr "; kapat
echo "== taşıma yarıda kesilirse görünüm değişmez"
ac; mkdir -p $M/opt/y/alt; echo 1 > $M/opt/y/alt/1; echo 2 > $M/opt/y/2; echo k > $M/usr/bin/k; kapat
for n in 1 2 3; do rm -rf $T/y; cp -a $T/b/k $T/y; sed "s#self.n += 1#self.n += 1; self.n > $n and os._exit(1)#" $T/kayit > $T/kesik
  ac; (cd $M; find . | sort) > $T/once; : > $T/run/masaustu; python3 -I $T/kesik kapanis || true; umount $M; ac; (cd $M; find . | sort) > $T/sonra; kapat ani; diff $T/once $T/sonra; echo "tamam: kesinti $n"; rm -rf $T/b/k; cp -a $T/y $T/b/k; done
echo "== geri dönüş"
ac; mkdir -p $H/.config/xfce4 $H/.config/uyg $H/.mozilla $M/etc/NetworkManager/system-connections; echo iyi > $H/.config/xfce4/p; echo iyi > $M/etc/a; kapat; ac; kapat        # upper: çalışan hâl
ac; echo bozuk > $H/.config/xfce4/p; echo bozuk > $M/etc/a; echo bozuk > $M/usr/bin/x; echo odev > $H/odev.txt; echo t > $H/.mozilla/t; echo u > $H/.config/uyg/u; echo w > $M/etc/NetworkManager/system-connections/ev; kapat
ac; echo d1 > $H/d1; kapat kotu; ac; echo d2 > $H/d2; eski $H/d2; python3 -I $T/kayit ara; kapat ani
ac canos.asama=1; bak "sistem eski hâline döndü" "$(cat $H/.config/xfce4/p) $(cat $M/etc/a) $(ls $M/usr/bin)" "iyi iyi k"; bak "belgeler, tarayıcı, Wi-Fi kaldı" "$(cat $H/odev.txt $H/d1 $H/d2 $H/.mozilla/t $H/.config/uyg/u $M/etc/NetworkManager/system-connections/ev | sat)" "odev d1 d2 t u w "
bak "kenara alınan duruyor" "$(cat $T/b/k/geri-alinan/kalan-01/usr/bin/x)" bozuk; kapat kotu
ac canos.asama=2; bak "ilk hâl, belgeler yerinde" "$(ls $M/etc | sat)$(cat $M/etc/a) $(ls $M/usr/bin)$(cat $H/odev.txt)$(ls $H/.config)" "NetworkManager a b taban odevuyg"; kapat kotu
ac canos.asama=2; bak "ikinci kez aynı" "$(cat $M/etc/a) $(cat $H/odev.txt)" "taban odev"; kapat
ac canos.sifirla; bak "sıfırdan başla" "$(ls $M/home)" ""; bak "eski kayıtlar kenarda" "$(ls -d $T/b/k/upper-eski* | wc -l)" 2; kapat
echo "== sürüm geçişi"
K=$T/b/k; d() { mkdir -p "$(dirname "$1")"; printf "$2" > "$1"; }
pk() { printf 'Package: %s\nStatus: install ok installed\nArchitecture: amd64\nVersion: %s\n\n' "$@"; }
pk p1 1 p2 1 p3 1 > $T/st; d $T/r/var/lib/dpkg/status ''; cp $T/st $T/r/var/lib/dpkg/status
for p in p1 p2 p3; do d $T/r/usr/bin/$p taban-$p; d $T/r/usr/share/$p taban-$p; d $T/r/var/lib/dpkg/info/$p.list "/.\n/usr\n/usr/bin/$p\n/usr/share/$p\n"; done; d $T/r/usr/bin/can 1; d $T/r/etc/can-os/surum CANOS_SURUM=1.0; d $T/r/etc/ayar fabrika; d $T/r/usr/bin/eskiprog e
ac; pk p1 1 p2 5 p3 2 p9 1 > $M/var/lib/dpkg/status; echo ben-p2 > $M/usr/bin/p2; echo ben-p3 > $M/usr/bin/p3; echo ben-p3 > $M/usr/share/p3; echo ben-can > $M/usr/bin/can; echo benim > $M/etc/ayar; echo p9 > $M/usr/bin/p9; mkdir -p $H; echo bel > $H/bel; kapat
# yeni sürüm 1.1: p2 2'ye, p3 3'e çıkıyor (usr/share/p3 değişmiyor), p4 yeni, can değişiyor, bir program siliniyor
cp -a $T/r $T/yr; pk p1 1 p2 2 p3 3 p4 1 > $T/yr/var/lib/dpkg/status; d $T/yr/usr/bin/p2 yeni-p2; d $T/yr/usr/bin/p3 yeni-p3; d $T/yr/usr/bin/p4 yeni-p4; d $T/yr/usr/bin/can yeni-can; d $T/yr/etc/can-os/surum CANOS_SURUM=1.1; d $T/yr/etc/ayar yeni-ayar; rm $T/yr/usr/bin/eskiprog; : > $T/bos; mkdir $T/fk
python3 -I $D/tools/usb_guncelle.py fark $T/r $T/yr $T/fk $T/bos; mkdir -p $K/surum/1.1 $K/acilis; mksquashfs $T/fk $K/surum/1.1/katman.squashfs -quiet -no-progress >/dev/null; printf 1.1 > $K/surum/bekleyen
python3 -I $T/surum saglam; ac; echo son > $H/son; kapat
bak "menü dosyası 1024 bayt, yeni sürüm sırada" "$(stat -c %s $K/acilis/cevre) $(grep -cE '^(surum=1.1|onceki=temel|yeni=1|deneme=0)$' $K/acilis/cevre)" "1024 4"
rm -rf $T/y; cp -a $K $T/y
ac canos.surum=1.1; bak "yeni sürüm açıldı" "$(cat $M/etc/can-os/surum) $(cat $M/usr/bin/can) $(cat $M/usr/bin/p4) $(ls $M/usr/bin/eskiprog 2>/dev/null)" "CANOS_SURUM=1.1 yeni-can yeni-p4 "
bak "kullanıcıda daha yeni olan paket kaldı" "$(cat $M/usr/bin/p2)" ben-p2; bak "eskiyen paket bütünüyle yenilendi" "$(cat $M/usr/bin/p3) $(cat $M/usr/share/p3)" "yeni-p3 taban-p3"
bak "paket kaydı birleşti" "$(awk '/^Package/{p=$2}/^Version/{printf "%s=%s ",p,$2}' $M/var/lib/dpkg/status)" "p1=1 p2=5 p3=3 p9=1 p4=1 "; bak "kendi ayarı ve belgeleri kaldı" "$(cat $M/etc/ayar $H/bel $H/son | sat)" "benim bel son "
python3 -I $T/surum saglam; echo sonra > $H/sonra; kapat; bak "uyum katı işlendi" "$(ls $K | sat)" "acilis geri-alinan iz kalan-01 surum upper upper-eski upper-eski-kalan-01 "
ac canos.surum=1.1; bak "sonraki açılış aynı" "$(cat $M/usr/bin/p3) $(cat $H/sonra)" "yeni-p3 sonra"; kapat ani
rm -rf $K; cp -a $T/y $K; ac; bak "yeni sürüm açılmayınca eskisi olduğu gibi" "$(cat $M/usr/bin/can) $(cat $M/usr/bin/p3) $(cat $M/etc/can-os/surum) $(cat $H/son)" "ben-can ben-p3 CANOS_SURUM=1.0 son"; kapat ani
: > $K/surum/1.1/katman.squashfs; s=0; ac canos.surum=1.1 2>/dev/null || s=$?; bak "okunamayan sürümde menü eskiye çevrildi" "$s $(stat -c %s $K/acilis/cevre) $(head -1 $K/acilis/cevre) $(grep -cE '^(surum=temel|onceki=|bozuk=1.1)$' $K/acilis/cevre)" "9 1024 # GRUB Environment Block 3"
echo HEPSİ TAMAM
