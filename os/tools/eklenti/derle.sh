#!/bin/bash
# chroot içinde: derle.sh KLASOR   (KLASOR/hizli ve KLASOR/baslat uyarlanmış kaynak)
set -e
for d in hizli baslat; do cd "$1/$d"; msgfmt -c --statistics -o /dev/null po/tr.po
s=-Dpreview=false; [ $d = hizli ] && s=-Dibus=disabled
meson setup b --prefix=/usr --buildtype=release -Dstrip=true $s >/tmp/m.log || { tail -20 /tmp/m.log; exit 1; }
meson compile -C b 2>&1 | grep -E "warning|error|FAILED" || true
DESTDIR="$1/kur-$d" meson install -C b >/dev/null; (cd "$1/kur-$d"; find . -type f | xargs ls -l | awk '{print $5,$9}'); done
