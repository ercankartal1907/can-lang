#!/bin/bash
# Sistem ayarlari: hem ISO derlenirken hem kurulu sistem yukseltilirken calisir (root).
# Ikinci kez calismasi zararsizdir. ILK=1: yalniz ilk kurulumda ya da 3.4 oncesinden gecerken
# yapilan, kullanicinin sonradan degistirmis olabilecegi secimler.
set -e
ILK=${ILK:-0}
# --- Guvenlik: gelen baglantilar kapali, guvenlik guncellemeleri otomatik ---
if [ "$ILK" = 1 ]; then sed -i 's/^ENABLED=.*/ENABLED=yes/' /etc/ufw/ufw.conf; systemctl enable ufw; fi
cat > /etc/apt/apt.conf.d/52canos-guvenlik <<'A'
// Dagitim adi "CAN OS" oldugu icin Ubuntu kaynagi acikca yazilir; yoksa hicbir guncelleme eslesmez.
#clear Unattended-Upgrade::Allowed-Origins;
Unattended-Upgrade::Allowed-Origins { "Ubuntu:noble-security"; };
Unattended-Upgrade::Origins-Pattern { "site=packages.mozilla.org"; };
Unattended-Upgrade::Automatic-Reboot "false";
A
# --- Hafiflik: sikistirilmis bellek, gereksiz servisler kapali ---
cat > /etc/systemd/zram-generator.conf <<'Z'
[zram0]
zram-size = min(ram / 2, 8192)
compression-algorithm = zstd
swap-priority = 100
Z
printf 'vm.swappiness = 100\nvm.page-cluster = 0\n' > /etc/sysctl.d/90-canos-bellek.conf
# Internetsiz kurulan kucuk paketler (pil simgesi, 29 KB)
for d in /usr/share/canos/kur/paket/*.deb; do
  ad=$(dpkg-deb -f "$d" Package); dpkg-query -W -f '${db:Status-Status}' "$ad" 2>/dev/null | grep -q '^installed$' || dpkg -i "$d" >/dev/null
done
# panel parcalari ayri surecler yerine panelin icinde calissin (~45 MB); Ctrl+Esc menuyu acsin (tek basina Win tusunu canos-kisayol buna cevirir)
sed -i 's/^X-XFCE-Internal=.*/X-XFCE-Internal=TRUE/I' /usr/share/xfce4/panel/plugins/{whiskermenu,systray,pulseaudio,notification-plugin,power-manager-plugin}.desktop
sed -i '/<property name="Super_L"/d; s/value="xfdesktop --menu"/value="xfce4-popup-whiskermenu"/' /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml
# unattended-upgrades.service yalniz kapanista bekleyen bir surec (17 MB); guncellemeyi apt-daily-upgrade.timer yapar
if [ "$ILK" = 1 ]; then systemctl disable unattended-upgrades.service 2>/dev/null || true; fi
# casper.service kapanista "USB'yi cikar, ENTER'a bas" deyip sonsuza dek bekler; bilgisayar kendiliginden kapansin
systemctl mask casper-md5check.service casper.service 2>/dev/null || true
# Wi-Fi hizmeti yalniz kablosuz aygit varsa, NetworkManager isteyince acilir
systemctl disable wpa_supplicant.service 2>/dev/null || true
if [ "$ILK" = 1 ]; then systemctl disable openvpn NetworkManager-wait-online cups.service ssl-cert e2scrub_reap motd-news.timer 2>/dev/null || true; fi
for a in geoclue-demo-agent print-applet xscreensaver; do
  f=/etc/xdg/autostart/$a.desktop
  if [ -f "$f" ] && ! grep -q ^Hidden= "$f"; then sed -i '/^\[Desktop Entry\]/a Hidden=true' "$f"; fi
done
# Menüde aynı işi yapan çift kayıtlar gizlenir (program silinmez; geri getirmek için /usr/local/share/applications içindeki kopya silinir)
mkdir -p /usr/local/share/applications
# Falkon, Firefox varken yer imlerine ulaşılsın diye görünür kalır
rm -f /usr/local/share/applications/org.kde.falkon.desktop
for a in $(command -v firefox >/dev/null || echo org.kde.falkon) firefox xfce4-web-browser steam calamares debian-xterm debian-uxterm xfce4-file-manager xfce4-terminal-emulator xfce4-mail-reader mpv; do
  f=/usr/share/applications/$a.desktop; [ -f "$f" ] || continue
  sed '/^NoDisplay=/d; s/^\[Desktop Entry\]$/&\nNoDisplay=true/' "$f" > "/usr/local/share/applications/$a.desktop"
done
# Oyun modu islemciyi tam hiza ancak "gamemode" grubundaki kullanici icin alabilir (paket grubu kullaniciya eklemez)
getent group gamemode >/dev/null || groupadd -r gamemode
for u in $(getent group sudo | cut -d: -f4 | tr , ' '); do usermod -aG gamemode "$u"; done
# Bluetooth simgesi yalniz aygit varsa acilir (Python, bos yere bellek tutar)
printf '#!/bin/sh\nls /sys/class/bluetooth/hci* >/dev/null 2>&1 || exit 0\nexec blueman-applet\n' > /usr/local/bin/canos-bluetooth
chmod +x /usr/local/bin/canos-bluetooth
sed -i 's|^Exec=blueman-applet$|Exec=canos-bluetooth|' /etc/xdg/autostart/blueman.desktop 2>/dev/null || true
# llama-server kendi kitapliklarini bulsun (overlay: /etc/ld.so.conf.d/canos-llama.conf); acilmazsa derleme dursun
ldconfig; /opt/llama/llama-server --version
# Yeni görünüm
bash /usr/share/canos/kur/gorunum.sh
# Marka
cp /etc/can-os/os-release /etc/os-release
. /etc/can-os/os-release
echo "CANOS_SURUM=$VERSION_ID" > /etc/can-os/surum
echo "CAN OS $VERSION_ID \n \l" > /etc/issue
update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth /usr/share/plymouth/themes/canos/canos.plymouth 200
update-alternatives --set default.plymouth /usr/share/plymouth/themes/canos/canos.plymouth
