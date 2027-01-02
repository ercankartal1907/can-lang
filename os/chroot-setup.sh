#!/bin/bash
# chroot icinde calisir (build.sh cagirir)
set -e
export DEBIAN_FRONTEND=noninteractive LC_ALL=C
cat > /etc/apt/sources.list <<'L'
deb http://archive.ubuntu.com/ubuntu noble main restricted universe multiverse
deb http://archive.ubuntu.com/ubuntu noble-updates main restricted universe multiverse
deb http://security.ubuntu.com/ubuntu noble-security main restricted universe multiverse
L
cat > /etc/apt/apt.conf.d/90canos <<'A'
Dpkg::Options { "--force-confold"; "--force-confdef"; };
A
dpkg --configure -a || true
dpkg --add-architecture i386 || true
apt-get update -qq
echo "canos" > /etc/hostname
# Kullanılmayan ikinci masaüstü (GNOME Shell) parola bekçisi bağımlılığıyla geliyordu (281 MB): lxpolkit o bağımlılığı 60 KB ile karşılar,
# pencereyi canos-parola açar. Kurulmayacak dosyalar: eş imleç/simge takımları (160 MB), hazır derlenmişi zaten gelen NVIDIA kaynağı (119 MB;
# nvidia-dkms kurmak isteyen bu dosyayı silip nvidia-kernel-source-580 paketini yeniden kurar).
printf 'path-exclude=%s\n' '/usr/share/icons/Bibata-Original-*' '/usr/share/icons/Bibata-Modern-Amber*' '/usr/share/icons/ePapirus*' '/usr/src/nvidia-580*' > /etc/dpkg/dpkg.cfg.d/canos-tekrar
# imlec paketinin kurulum betigi bu dosyalari arar, yoksa temiz derleme burada durur (takimlar sonda silinir)
echo 'path-include=/usr/share/icons/Bibata-*/cursor.theme' >> /etc/dpkg/dpkg.cfg.d/canos-tekrar
apt-get install -y -qq --no-install-recommends lxpolkit
apt-get install -y -qq --no-install-recommends \
  linux-image-generic-hwe-24.04 linux-headers-generic-hwe-24.04 linux-firmware initramfs-tools casper \
  systemd-sysv dbus network-manager network-manager-gnome \
  xorg xserver-xorg-video-all xserver-xorg-input-all \
  lightdm lightdm-gtk-greeter xfce4-session xfce4-panel xfce4-settings xfdesktop4 xfwm4 xfce4-terminal xfce4-screenshooter \
  thunar xfce4-notifyd xfce4-pulseaudio-plugin xfce4-whiskermenu-plugin mousepad ristretto \
  adwaita-icon-theme gnome-themes-extra zenity policykit-1 \
  arc-theme papirus-icon-theme fonts-inter bibata-cursor-theme python3-gi gir1.2-gtk-3.0 python3-pyqt5.qtwebengine fonts-noto-color-emoji \
  xfce4-power-manager light-locker gamemode ufw systemd-zram-generator powermgmt-base earlyoom \
  pipewire pipewire-pulse wireplumber pulseaudio-utils alsa-utils \
  plymouth plymouth-theme-spinner \
  pciutils git usbutils python3 python3-tk ca-certificates sudo locales fonts-dejavu fonts-noto-core \
  falkon \
  mesa-vulkan-drivers libgl1-mesa-dri libvulkan1 vulkan-tools
# Isteğe bagli: Steam (multiverse, i386 gerektirir). Basarisiz olursa sistem yine de kurulur.
apt-get install -y -qq steam-installer 2>/dev/null || echo "UYARI: steam-installer kurulamadi"
# Tarayıcı: Firefox (Mozilla'nın kendi deposu, snap değil). Gelirse eski motorlu Falkon'a gerek kalmaz.
bash /usr/share/canos/kur/tarayici.sh && apt-get purge -y -qq falkon >/dev/null || echo "UYARI: Firefox kurulamadı, Falkon kullanılacak"
# --- Gunluk kullanim: Bluetooth, medya, arsiv, Turkce, yazici, guncelleme ---
apt-get install -y -qq --no-install-recommends bluez blueman vlc mpv file-roller gnome-disk-utility gnome-calculator \
  language-pack-tr language-pack-gnome-tr hunspell-tr cups system-config-printer printer-driver-all \
  xdg-user-dirs xdg-utils unzip zip p7zip-full curl wget htop network-manager-openvpn-gnome usb-modeswitch \
  libreoffice-writer libreoffice-calc libreoffice-l10n-tr unattended-upgrades || echo "UYARI: bazi gunluk paketler kurulamadi"
printf 'XKBMODEL="pc105"\nXKBLAYOUT="tr"\nXKBVARIANT=""\nXKBOPTIONS=""\nBACKSPACE="guess"\n' > /etc/default/keyboard
ln -sf /usr/share/zoneinfo/Europe/Istanbul /etc/localtime; echo "Europe/Istanbul" > /etc/timezone
systemctl enable bluetooth cups 2>/dev/null || true
systemctl disable blueman-mechanism 2>/dev/null || true  # gerektiğinde D-Bus başlatıyor; açılışta beklemesin
# --- NVIDIA surucusu (kapali kaynak, hazir derlenmis cekirdek modulleri) ---
apt-get install -y -qq --no-install-recommends nvidia-driver-580 linux-modules-nvidia-580-generic-hwe-24.04 nvidia-utils-580 libnvidia-gl-580 libnvidia-gl-580:i386 nvidia-settings || echo "UYARI: NVIDIA surucusu kurulamadi"
# surucu yenilenince eskisinin aygit yazilimi kaliyor (106 MB)
NV=$(dpkg-query -W -f='${Version}' nvidia-driver-580 2>/dev/null | cut -d- -f1)
for p in $(dpkg-query -W -f='${Package}\n' 'nvidia-firmware-580-*' 2>/dev/null); do [ -z "$NV" ] || [ "$p" = "nvidia-firmware-580-$NV" ] || apt-get purge -y -qq "$p"; done
# --- Diske kurulum (Calamares) ve onyukleyici paketleri ---
apt-get install -y -qq --no-install-recommends calamares qml-module-qtquick2 qml-module-qtquick-controls2 qml-module-qtquick-layouts gvfs gvfs-backends udisks2 thunar-volman \
  qml-module-qtquick-window2 qml-module-qtquick-templates2 qml-module-qt-labs-folderlistmodel \
  grub-common grub2-common grub-pc-bin grub-efi-amd64-bin grub-efi-amd64-signed shim-signed os-prober efibootmgr \
  console-setup xkb-data parted gparted ntfs-3g exfatprogs dosfstools e2fsprogs btrfs-progs rsync squashfs-tools
# Bazi disk boylarinda "Diski sil" yarida kaliyordu: duzeltilmis kurulum programi (tools/calamares_derle.sh)
if [ -d /root/paket ]; then dpkg -i /root/paket/calamares_*.deb >/dev/null; apt-get install -y -qq --no-install-recommends /root/paket/canos-wine_*.deb >/dev/null; rm -rf /root/paket; fi
# --- CAN Asistan: llama.cpp (tasinabilir CPU, calisma zamaninda en iyi sürümü secer) ---
if [ ! -x /opt/llama/llama-server ]; then
apt-get install -y -qq --no-install-recommends build-essential cmake git libgomp1 libvulkan-dev glslc spirv-headers
[ -d /tmp/llama.cpp ] || git clone --depth 1 https://github.com/ggml-org/llama.cpp /tmp/llama.cpp
cmake -S /tmp/llama.cpp -B /tmp/llama.cpp/b -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF -DGGML_BACKEND_DL=ON -DGGML_CPU_ALL_VARIANTS=ON \
  -DGGML_VULKAN=ON -DBUILD_SHARED_LIBS=ON -DLLAMA_CURL=OFF -DLLAMA_OPENSSL=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=ON
cmake --build /tmp/llama.cpp/b -j"$(nproc)" --target llama-server
mkdir -p /opt/llama && cp -a /tmp/llama.cpp/b/bin/. /opt/llama/ && rm -rf /tmp/llama.cpp
apt-get purge -y -qq build-essential cmake git >/dev/null 2>&1 || true
apt-get autoremove -y -qq >/dev/null 2>&1 || true
fi
# yalniz en yeni cekirdek kalsin (her fazla cekirdek kurulu sistemde ~800 MB)
YENI=$(ls -v /lib/modules | tail -1)
for s in $(ls /lib/modules); do [ "$s" = "$YENI" ] || dpkg-query -W -f '${Package}\n' "linux-*-$s" | xargs apt-get purge -y -qq >/dev/null; done
# --- 3.11: Yapım Stüdyosu, ekrandan yazı alma, bildirim (yükseltmeyle ortak liste) ---
apt-get install -y -qq --no-install-recommends $(grep -v '^#' /usr/share/canos/kur/paketler.txt)
# yukseltme dosyasina internetsiz kurulum icin konacak paketler (tools/internetsiz.txt; build.sh disari alir)
rm -rf /root/deb; mkdir -p /root/deb; ( cd /root/deb; apt-get download -qq $(for p in $(cat /root/internetsiz.txt); do dpkg-query -W -f '${Package}=${Version} ' "$p:amd64" 2>/dev/null || dpkg-query -W -f '${Package}=${Version} ' "$p"; done) )
# --- Aynı işi yapan fazlalıklar ---
apt-mark manual pipewire-audio pipewire-alsa >/dev/null
apt-get purge -y -qq gnome-shell ubuntu-wallpapers ubuntu-wallpapers-noble libvulkan-dev xterm >/dev/null 2>&1 || true
apt-get autoremove --purge -y -qq >/dev/null
rm -rf /usr/share/icons/Bibata-Original-* /usr/share/icons/Bibata-Modern-Amber* /usr/share/icons/ePapirus* /usr/src/nvidia-580*
# --- Guvenlik, hafiflik, marka: yukseltme ile ortak ---
ILK=1 bash /usr/share/canos/kur/ayar.sh
locale-gen tr_TR.UTF-8 en_US.UTF-8 >/dev/null; update-locale LANG=tr_TR.UTF-8
echo "%sudo ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/canos
systemctl enable lightdm NetworkManager 2>/dev/null || true
update-initramfs -u -k all
# --- ozel katman (gelistirici) ---
if [ -s /root/ozel-paketler.txt ]; then
  grep -vE "^\s*(#|$)" /root/ozel-paketler.txt | sed "s/#.*//" | xargs -r apt-get install -y -qq --no-install-recommends || echo "UYARI: ozel paketler kurulamadi"
fi
if [ -f /root/ozel-kur.sh ]; then bash /root/ozel-kur.sh; fi
rm -f /root/ozel-paketler.txt /root/ozel-kur.sh
apt-get clean; rm -rf /var/lib/apt/lists/* /tmp/*
