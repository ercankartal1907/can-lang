#!/bin/sh
# canos-baslik.c -> overlay/usr/lib/canos/canos-baslik.so (derlenmişi kitte durur; kaynak değişirse çalıştır)
cd "$(dirname "$0")" && gcc -O2 -Wall -shared -fPIC -fvisibility=hidden -s -o ../../overlay/usr/lib/canos/canos-baslik.so canos-baslik.c -ldl
