#!/bin/bash
# CANOS-IMZA:yok
# CAN OS yukseltme dosyasi. Kurulu CAN OS 3.3 ve sonrasini yeniden kurmadan yeni surume gecirir.
#   sudo bash CAN_OS_Yukselt_SURUM.run             yukselt
#   sudo bash CAN_OS_Yukselt_SURUM.run --evet      soru sormadan
#   sudo canos-yukselt CAN_OS_Yukselt_SURUM.run    once imzasina bakar (3.7 ve sonrasi)
#   sudo canos-geri-al                             son yukseltmeyi geri al
# Kisisel dosyalara dokunmaz. Once degisecek sistem dosyalarini /var/backups/canos altina yedekler.
# Yarida kalirsa eski surume kendiliginden doner; elektrik kesilirse bunu bir sonraki acilista yapar.
YENI=@SURUM@; OZET=@OZET@
export LC_ALL=C.UTF-8 DEBIAN_FRONTEND=noninteractive
ASAMA=0; T=; Y=; DNS_YAZILDI=; BIRIM=/etc/systemd/system/canos-yarim.service; BAG=/etc/systemd/system/graphical.target.wants/canos-yarim.service; DNS=/etc/NetworkManager/conf.d/10-dns-resolved.conf
die() {
  echo; echo "HATA: $*"
  if [ "$ASAMA" = 2 ]; then
    echo "Eski sürüme dönülüyor, bilgisayarı kapatma."
    if bash "$Y/geri-al.sh" --evet; then echo "CAN OS $ESKI duruyor, dosyaların yerinde. Yükseltme yapılmadı."
    else echo "Geri dönüş tamamlanamadı. Şunu yaz: sudo bash $Y/geri-al.sh"; fi
  fi
  exit 1
}
# Paket asamasinda durulursa sistem dosyalari henuz degismemistir; yalniz DNS dosyasi ve bos yere duran yedek kaldirilir
bitis() {
  if [ "$ASAMA" = 1 ]; then
    if [ -n "$DNS_YAZILDI" ]; then rm -f "$DNS"; tar xzf "$Y/eski.tar.gz" -C / "${DNS#/}" 2>/dev/null; systemctl restart NetworkManager 2>/dev/null; fi
    rm -rf "$Y"
  fi
  [ -n "$T" ] && rm -rf "$T"
}
adim() { echo; echo "== $*"; }
[ "$(id -u)" = 0 ] || die "Yönetici olarak çalıştır: sudo bash \"$0\""
grep -qs '^ID=canos' /etc/os-release || die "Bu dosya yalnız CAN OS içindir."
grep -qs 'boot=casper' /proc/cmdline && die "Canlı oturum yükseltilemez. Önce CAN OS'u diske kur."
ESKI=$(sed -n 's/^CANOS_SURUM=//p' /etc/can-os/surum 2>/dev/null); [ -n "$ESKI" ] || ESKI=$(sed -n 's/^VERSION_ID="\(.*\)"/\1/p' /etc/os-release)
eski_mi() { [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -V | head -1)" = "$1" ]; }
eski_mi "$ESKI" 3.3 && die "CAN OS $ESKI çok eski. 3.3 ve sonrası yükseltilebilir."
[ "$ESKI" = "$YENI" ] && die "CAN OS zaten $YENI."
eski_mi "$YENI" "$ESKI" && die "Kurulu sürüm ($ESKI) bu dosyadan ($YENI) daha yeni."
BAS=$(awk '/^__YUK__$/{print NR+1; exit}' "$0")
[ "$(tail -n +"$BAS" "$0" | sha256sum | cut -d' ' -f1)" = "$OZET" ] || die "Dosya eksik ya da bozuk. Yeniden indir."
BOS=$(df --output=avail -m / | tail -1); [ "$BOS" -ge 2000 ] || die "Diskte en az 2 GB boş yer gerekir (şu an $BOS MB)."
echo "CAN OS $ESKI sürümünden $YENI sürümüne geçilecek."
echo "Kişisel dosyaların değişmez. Eski sistem dosyaları yedeklenir."
if [ "$1" != "--evet" ]; then read -r -p "Devam edilsin mi? (e/h) " c; case "$c" in e|E|evet) ;; *) echo "Vazgeçildi."; exit 0;; esac; fi
exec > >(trap "" INT HUP TERM; exec tee -a /var/log/canos-yukselt.log) 2>&1
trap bitis EXIT
T=$(mktemp -d /var/tmp/canos-yukselt.XXXX) || die "Geçici klasör açılamadı."
tail -n +"$BAS" "$0" | tar xJ -C "$T" || die "Dosya açılamadı."

adim "1/5 Yedek"
Y=/var/backups/canos/$ESKI-$(date +%Y%m%d-%H%M%S); mkdir -p "$Y" || die "Yedek klasörü açılamadı."; chmod 700 /var/backups/canos
( cd "$T/dosyalar" && find . \( -type f -o -type l \) | sed 's|^\./||' ) | sort > "$Y/liste"
printf '%s\n' etc/os-release etc/issue etc/lightdm/lightdm.conf etc/systemd/zram-generator.conf etc/sysctl.d/90-canos-bellek.conf etc/apt/apt.conf.d/52canos-guvenlik \
  usr/local/bin/canos-bluetooth etc/can-os/surum usr/lib/os-release etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml \
  etc/xdg/autostart/{nm-applet,blueman,geoclue-demo-agent,print-applet,xscreensaver}.desktop \
  usr/local/share/applications/{org.kde.falkon,firefox,xfce4-web-browser,steam,calamares,debian-xterm,debian-uxterm,xfce4-file-manager,xfce4-terminal-emulator,xfce4-mail-reader,mpv}.desktop >> "$Y/liste"
( cd / && find opt/can etc/skel/Desktop etc/can-os/imza -type f 2>/dev/null ) >> "$Y/liste"; sort -u -o "$Y/liste" "$Y/liste"
( cd / && while read -r f; do if [ -e "$f" ] || [ -L "$f" ]; then echo "$f"; else echo "$f" >> "$Y/yeni-dosyalar"; fi; done < "$Y/liste" > "$Y/eskiler" )
touch "$Y/yeni-dosyalar"
tar czf "$Y/eski.tar.gz" -C / -T "$Y/eskiler" && tar tzf "$Y/eski.tar.gz" >/dev/null || die "Yedek alınamadı. Sistem dosyaları değişmedi."
echo "$Y"
ASAMA=1

adim "2/5 Gerekli paketler"
kurulu() { dpkg-query -W -f '${db:Status-Status}' "$1" 2>/dev/null | grep -q '^installed$'; }
# Wi-Fi ve donanim paketleri dosyanin icinde gelir: interneti yalniz Wi-Fi olan bilgisayar da yukseltilebilsin.
# Once kitapliklar (lib*), sonra otekiler; kurulamayan olursa asagida internetten denenir.
for d in "$T"/paket/lib*.deb "$T"/paket/[!l]*.deb; do
  p=$(dpkg-deb -f "$d" Package); kurulu "$p" && continue
  dpkg -i "$d" >/dev/null 2>&1 && echo "Kuruldu (internetsiz): $p" || dpkg --purge "$p" >/dev/null 2>&1
done
eksikler() { EKSIK=""; for p in $(grep -v '^#' "$T/dosyalar/usr/share/canos/kur/paketler.txt"); do kurulu "$p" || EKSIK="$EKSIK $p"; done; }
eksikler
if [ -n "$EKSIK" ]; then
  echo "Kurulacak:$EKSIK"
  # 3.3 surumlerindeki DNS hatasi paketlerin inmesini engellemesin
  if eski_mi "$ESKI" 3.4 && ! getent hosts archive.ubuntu.com >/dev/null; then
    DNS_YAZILDI=1; cp "$T/dosyalar$DNS" "$DNS"; systemctl restart NetworkManager 2>/dev/null; sleep 8
  fi
  apt-get update -qq && apt-get install -y -qq --no-install-recommends $EKSIK >/dev/null || {
    eksikler; for p in $EKSIK; do case " systemd-timesyncd rtkit thermald alsa-ucm-conf firmware-sof-signed " in *" $p "*) ;; *)
      die "Paketler kurulamadı. İnternet bağlantını kontrol et. Sistem dosyaları henüz değişmedi.";; esac; done
    echo "Şimdilik kurulamadı:$EKSIK. İnternet gelince: sudo apt install$EKSIK"
  }
else echo "Eksik paket yok."; fi
# Steam ve eski oyunlar 32 bit: NVIDIA'nin 32 bit parcasi yoksa eklenir (45 MB; surucuyle ayni surum olmali, olmazsa atlanir)
NV=$(dpkg-query -W -f '${Version}' libnvidia-gl-580:amd64 2>/dev/null)
if [ -n "$NV" ] && ! kurulu libnvidia-gl-580:i386; then apt-get install -y -qq --no-install-recommends "libnvidia-gl-580:i386=$NV" >/dev/null 2>&1 && echo "Kuruldu: NVIDIA 32 bit parçası" || echo "NVIDIA 32 bit parçası atlandı (internet yok ya da sürüm farklı)."; fi

adim "3/5 Yeni dosyalar"
# kullanicinin degistirmis olabilecegi ayarlar: bilinen bir surumden farkliysa kendi dosyasi kalir
while read -r f; do
  [ -f "/$f" ] || continue
  h=$(sha256sum "/$f" | cut -d' ' -f1); cmp -s "/$f" "$T/dosyalar/$f" && continue
  grep -q "^$h  $f$" "$T/bilinen.txt" || { mv "$T/dosyalar/$f" "$T/dosyalar/$f.canos-yeni"; echo "$f.canos-yeni" >> "$Y/yeni-dosyalar"; echo "Kendi ayarın korundu: /$f (yenisi: .canos-yeni)"; }
done < "$T/korunan.txt"
mkdir -p "$T/eski-skel"; cp /etc/skel/Desktop/*.desktop "$T/eski-skel/" 2>/dev/null; chmod -R a+rX "$T"
readlink /usr/local/sbin/canos-geri-al > "$Y/onceki-geri-al"
install -m 755 "$T/geri-al.sh" "$T/geri-gorunum.sh" "$Y/" || die "Geri alma dosyası yazılamadı. Sistem dosyaları değişmedi."
# Buradan sonra yarida kesilmez: Ctrl+C ve pencereyi kapatmak yok sayilir, hata olursa die geri alir.
# Elektrik kesilirse asagidaki gecici birim bir sonraki acilista geri alir; is bitince kaldirilir.
trap '' INT HUP TERM PIPE
printf '%s\n' '[Unit]' 'Description=CAN OS: yarida kalan yukseltmeyi geri al' 'After=basic.target' 'Before=display-manager.service' \
  '[Service]' 'Type=oneshot' 'TimeoutStartSec=infinity' "ExecStart=/bin/bash $Y/geri-al.sh --evet --acilis" > "$BIRIM"
mkdir -p "$(dirname "$BAG")"; ln -sf "$BIRIM" "$BAG" && sync && ASAMA=2 || { rm -f "$BIRIM" "$BAG"; die "Güvenli geri dönüş hazırlanamadı. Sistem dosyaları değişmedi."; }
ln -sf "$Y/geri-al.sh" /usr/local/sbin/canos-geri-al
rm -rf /opt/can; rm -f /etc/skel/Desktop/canos-*.desktop /etc/can-os/imza/canos-*.pub
tar cf - -C "$T/dosyalar" . | tar xf - -C / --no-same-owner --keep-directory-symlink || die "Dosyalar yazılamadı."
grep -q '^xserver-command=canos-x' /etc/lightdm/lightdm.conf || { [ -s /etc/lightdm/lightdm.conf ] && sed -i '0,/^\[Seat:\*\]/s//&\nxserver-command=canos-x/' /etc/lightdm/lightdm.conf; }

adim "4/5 Ayarlar"
ILK=0; eski_mi "$ESKI" 3.4 && ILK=1
echo "Firefox kuruluyor (yaklaşık 80 MB iner; internet yoksa atlanır)"
sh /usr/share/canos/kur/tarayici.sh 2>/dev/null || echo "Firefox kurulamadı, Falkon kullanılacak. Sonradan: sudo sh /usr/share/canos/kur/tarayici.sh"
ILK=$ILK bash /usr/share/canos/kur/ayar.sh >/dev/null 2>"$T/ayar.txt" || { cat "$T/ayar.txt"; false; } || die "Ayarlar tamamlanamadı."
while IFS=: read -r ad _ uid gid _ ev _; do
  [ "$uid" -ge 1000 ] && [ "$uid" -lt 60000 ] && [ -d "$ev" ] || continue
  D=$ev/Desktop; m=$(sed -n 's/^XDG_DESKTOP_DIR="\$HOME\/\(.*\)"/\1/p' "$ev/.config/user-dirs.dirs" 2>/dev/null); [ -n "$m" ] && D=$ev/$m
  # Yeni görünüm (3.13): sonraki açılışta bir kez geçer (46canos-gorunum). Daha eski bir yükseltmenin sakladıkları kenara alınır, geri alma bu sürümden öncesine döner.
  if [ ! -e "$ev/.config/can-os/kisayol-11" ]; then
    runuser -u "$ad" -- sh -c '
      c="$1/.config/can-os"; mkdir -p "$c"; [ -e "$c/eski-gorunum" ] && mv "$c/eski-gorunum" "$c/eski-gorunum-$(date +%Y%m%d-%H%M%S)"
      mkdir -p "$c/eski-gorunum"; [ "$2" = 1 ] || : > "$c/eski-gorunum/.yalniz-tema"; : > "$c/gorunum-11"' sh "$ev" "$ILK"
  elif eski_mi "$ESKI" 3.14; then
    # Görev çubuğunda sabit simgeler ile pencereler birleşir (46canos-gorunum), kullanıcının paneli geri alma için saklanır
    runuser -u "$ad" -- sh -c 'c="$1/.config/can-os"; [ -e "$c/eski-gorunum" ] && mv "$c/eski-gorunum" "$c/eski-gorunum-$(date +%Y%m%d-%H%M%S)"; : > "$c/gorev-1"' sh "$ev"
  fi
  if eski_mi "$ESKI" 3.15; then
    # Yeni çerçeve ve simgeler (46canos-gorunum). Yukarıdakiler saklama klasörü açmadıysa önceki yükseltmenin sakladıkları kenara alınır.
    runuser -u "$ad" -- sh -c 'c="$1/.config/can-os"; mkdir -p "$c"
      if [ ! -e "$c/gorev-1" ] && [ ! -e "$c/gorunum-11" ]; then [ -e "$c/eski-gorunum" ] && mv "$c/eski-gorunum" "$c/eski-gorunum-$(date +%Y%m%d-%H%M%S)"; mkdir -p "$c/eski-gorunum"; : > "$c/eski-gorunum/.yalniz-tema"; fi
      : > "$c/gorunum-315"' sh "$ev"
  fi
  if [ "$ILK" = 1 ]; then
    # Kullanicinin kendi yetkisiyle: dokunulmamis eski simgeler yenilenir ya da kenara alinir, degistirdikleri kalir
    runuser -u "$ad" -- sh -c '
      mkdir -p "$1" "$2/.config/can-os/eski-gorunum"
      for f in "$3"/*.desktop; do b=$(basename "$f"); cmp -s "$f" "$1/$b" && mv -f "$1/$b" "$2/.config/can-os/eski-gorunum/"; done
      for f in /etc/skel/Desktop/*.desktop; do [ -e "$1/$(basename "$f")" ] || cp "$f" "$1/"; done
      : > "$2/.config/can-os/gorunum-yenile"' sh "$D" "$ev" "$T/eski-skel"
  elif eski_mi "$ESKI" 3.9; then
    runuser -u "$ad" -- sh -c 'mkdir -p "$1/.config/can-os/eski-gorunum"; : > "$1/.config/can-os/eski-gorunum/.yalniz-tema"; : > "$1/.config/can-os/gorunum-39"' sh "$ev"
  fi
done < /etc/passwd

adim "5/5 Açılış ekranı"
update-initramfs -u >/dev/null 2>&1 || die "Açılış dosyası üretilemedi."
update-grub >/dev/null 2>&1 || echo "Uyarı: açılış menüsü yenilenemedi, eskisi kullanılacak."
# Yeni sistem gercekten yerinde mi? Degilse die geri alir.
grep -qx "CANOS_SURUM=$YENI" /etc/can-os/surum && [ -x /usr/local/bin/can ] && [ -d /opt/can/can ] &&
  python3 -c 'import canos_ortak; canos_ortak.ayar("oyun-ayarlari.json")' && ls /boot/initrd.img-* >/dev/null || die "Son denetim geçmedi."
# Yeni sürüm iki açılışta da masaüstüne ulaşamazsa canos-deneme.service bu yedeğe döner
mkdir -p /var/lib/canos && echo 0 > /var/lib/canos/deneme
sync; rm -f "$BAG" "$BIRIM"; ASAMA=3
echo; echo "TAMAM: CAN OS $YENI hazır. Bilgisayarı yeniden başlat."
echo "Sorun olursa geri almak için: sudo canos-geri-al"
exit 0
__YUK__
