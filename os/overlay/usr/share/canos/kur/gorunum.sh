#!/bin/bash
# Yeni görünümün sistem ayarları. ayar.sh çağırır (ISO derlerken ve yükseltirken, root). İkinci kez çalışması zararsızdır.
set -e
A=/etc/xdg/autostart
# Ağ ve Bluetooth simgesi ayrı program olarak yalnız klasik görünümde açılır
sed -i 's|^Exec=nm-applet$|Exec=canos-tepsi nm-applet|' $A/nm-applet.desktop 2>/dev/null || true
sed -i 's|^Exec=canos-bluetooth$|Exec=canos-tepsi canos-bluetooth|' $A/blueman.desktop 2>/dev/null || true
gtk-update-icon-cache -qf /usr/share/icons/hicolor 2>/dev/null || true
