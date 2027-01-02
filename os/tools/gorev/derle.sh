#!/bin/bash
# Ubuntu 24.04: derle.sh HEDEF_KOK   (libxfce4panel-2.0-dev libwnck-3-dev libxfconf-0-dev gcc)
set -e; cd "$(dirname "$0")"; E=$1/usr/lib/x86_64-linux-gnu/xfce4/panel/plugins; T=$1/usr/share/xfce4/panel/plugins; mkdir -p $E $T
gcc -O2 -Wall -fPIC -shared -s -Wl,-z,relro,-z,now -o $E/libcanos-gorev.so canos-gorev.c $(pkg-config --cflags --libs libxfce4panel-2.0 libwnck-3.0 libxfconf-0 gio-unix-2.0)
cp canos-gorev.desktop $T/; ls -l $E/libcanos-gorev.so
