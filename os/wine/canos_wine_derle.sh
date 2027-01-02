#!/bin/bash
# paket/canos-wine_*.deb nasıl üretildi: temiz bir Ubuntu 24.04 (noble) kökünde root olarak çalışır, 4 çekirdekte ~35 dk. Yalnız sürüm değişirse gerekir.
#   canos_wine_derle.sh WINE_YAMASI CIKTI_KLASORU
set -e; YAMA=$(realpath "$1"); O=$(realpath "$2"); S=/root/src; export DEBIAN_FRONTEND=noninteractive
apt-get install -y -qq --no-install-recommends gcc g++ make flex bison gettext pkg-config git ca-certificates python3 meson ninja-build glslang-tools gcc-mingw-w64 g++-mingw-w64 mingw-w64-tools libx11-dev libfreetype-dev libxcursor-dev libxi-dev libxext-dev libxxf86vm-dev libxrandr-dev libxinerama-dev libxcomposite-dev libxrender-dev libgl-dev libegl-dev libosmesa6-dev libpulse-dev libasound2-dev libudev-dev libsdl2-dev libgnutls28-dev libfontconfig-dev libdbus-1-dev libcups2-dev libusb-1.0-0-dev libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev libvulkan-dev libkrb5-dev libunwind-dev libgphoto2-dev libv4l-dev libwayland-dev libxkbcommon-dev libxkbregistry-dev libpcsclite-dev ocl-icd-opencl-dev libssl-dev libavcodec-dev libavformat-dev libavutil-dev file
for a in x86_64 i686; do for c in gcc g++; do update-alternatives --set $a-w64-mingw32-$c /usr/bin/$a-w64-mingw32-$c-posix; done; done
mkdir -p $S; cd $S
al() { [ -d $3 ] || git clone -q --depth 1 -b $2 https://github.com/$1 $3; (cd $3; git submodule update --init --recursive --depth 1 -q); }
al wine-mirror/wine wine-11.0 wine; al doitsujin/dxvk v3.2.1 dxvk; al HansKristian-Work/vkd3d-proton v3.2 vkd3d-proton; al unicode-org/icu release-79.1 icu
(cd wine; git apply --check "$YAMA" 2>/dev/null && git apply "$YAMA" || true)
# Wine: 32 ve 64 bit Windows tarafı tek derlemede (yeni WoW64), 32 bit Linux parçası yok
mkdir -p /root/b; cd /root/b; $S/wine/configure -C --prefix=/opt/canos-wine --enable-archs=i386,x86_64 --disable-tests --without-capi --without-oss --without-sane --without-pcap CFLAGS=-O2 CROSSCFLAGS=-O2 >conf.log 2>&1; make -j"$(nproc)" >make.log 2>&1
rm -rf "$O/cik"; make install DESTDIR="$O/cik" >inst.log 2>&1; W=$O/cik/opt/canos-wine; rm -rf $W/include $W/share/man; find $W/lib -name '*.a' -delete
(cd $W/bin; rm -f function_grep.pl winebuild winecpp winedump wineg++ winegcc winemaker wmc wrc widl)
find $W/lib/wine/x86_64-windows -type f -exec x86_64-w64-mingw32-strip --strip-unneeded {} \; 2>/dev/null; find $W/lib/wine/i386-windows -type f -exec i686-w64-mingw32-strip --strip-unneeded {} \; 2>/dev/null
find $W/lib/wine/x86_64-unix $W/bin -type f -exec strip --strip-unneeded {} \; 2>/dev/null || true
echo 11.0-canos1 > $W/surum; cp $S/wine/COPYING.LIB $W/LISANS-LGPL.txt; cp $S/wine/LICENSE $W/LISANS-Wine.txt
# Direct3D -> Vulkan
DX=$O/cik/opt/canos-windows/dx; mkdir -p $DX/x64 $DX/x32; cd $S
for p in dxvk vkd3d-proton; do for b in 64 32; do (cd $p; E=; [ $p = dxvk ] || E="-Dc_args=-DPATHCCH_NONE=0"
  meson setup --cross-file build-win$b.txt --buildtype release --strip -Db_ndebug=if-release $E --prefix /root/dx-$p --bindir x$b --libdir x$b /root/dxb-$p-$b >/dev/null; ninja -C /root/dxb-$p-$b install >/dev/null); cp /root/dx-$p/x$b/*.dll $DX/x$b/; done; done
# ICU: Windows 10'daki icu.dll / icuuc.dll / icuin.dll karşılığı (yalnız 64 bit; isteyen yeni programların hepsi 64 bit)
I=$S/icu/icu4c/source; K="--disable-tests --disable-samples --disable-extras"; export CPPFLAGS=-DU_CHARSET_IS_UTF8=1; M=x86_64-w64-mingw32
mkdir -p /root/icuh /root/icuw; (cd /root/icuh; $I/configure $K; make -j"$(nproc)") >/root/icuh.log 2>&1
cd /root/icuw; ($I/configure $K --host=$M --with-cross-build=/root/icuh --disable-renaming --enable-static --disable-shared --disable-tools --with-data-packaging=static CFLAGS=-O2 CXXFLAGS=-O2; make -j"$(nproc)") >icu.log 2>&1
ad() { $M-nm -g --defined-only "$@" | awk '$2=="T"{print $3}' | grep -E '^(u[a-z0-9]*_|ucnv|UCNV_)' | sort -u; }
(printf 'LIBRARY icu.dll\nEXPORTS\n'; ad lib/libsicuuc.a lib/libsicuin.a) > icu.def
$M-g++ -shared -s -static -o $DX/x64/icu.dll icu.def -Wl,--whole-archive lib/libsicuuc.a lib/libsicuin.a -Wl,--no-whole-archive lib/sicudt.a -ladvapi32
echo 'int __stdcall DllMainCRTStartup(void*a,unsigned b,void*c){return 1;}' > bos.c
for n in icuuc icuin; do (printf "LIBRARY $n.dll\nEXPORTS\n"; ad lib/libs$n.a | sed 's/.*/&=icu.&/') > $n.def; $M-gcc -shared -s -nostdlib -o $DX/x64/$n.dll bos.c $n.def -Wl,-e,DllMainCRTStartup; done
# Paket
D=$O/deb; rm -rf $D; mkdir -p $D/DEBIAN $D/usr/bin $D/usr/share/doc/canos-wine
cp -a "$O/cik/opt" $D/; ln -s /opt/canos-wine/bin/wine $D/usr/bin/wine; ln -s /opt/canos-wine/bin/wineserver $D/usr/bin/wineserver
cp "$YAMA" $D/usr/share/doc/canos-wine/; cp $S/dxvk/LICENSE $D/usr/share/doc/canos-wine/LISANS-dxvk.txt; cp $S/vkd3d-proton/LICENSE $D/usr/share/doc/canos-wine/LISANS-vkd3d-proton.txt; cp $S/icu/LICENSE $D/usr/share/doc/canos-wine/LISANS-icu.txt
cat > $D/usr/share/doc/canos-wine/copyright <<'L'
Bu paketteki açık kaynaklı parçalar ve kaynak kodları (derleme betiği: tools/canos_wine_derle.sh)
Wine 11.0          LGPL-2.1+   https://github.com/wine-mirror/wine  etiket wine-11.0  + wine-11.0-canos.patch (Wine 12'den iki küçük işlev)
DXVK 3.2.1         zlib        https://github.com/doitsujin/dxvk  etiket v3.2.1
vkd3d-proton 3.2   LGPL-2.1    https://github.com/HansKristian-Work/vkd3d-proton  etiket v3.2
ICU 79.1           Unicode-3.0 https://github.com/unicode-org/icu  etiket release-79.1
L
B=$(du -sk $D | cut -f1)
cat > $D/DEBIAN/control <<C
Package: canos-wine
Version: 11.0-canos1
Architecture: amd64
Maintainer: CAN OS
Installed-Size: $B
Section: otherosfs
Priority: optional
Depends: libc6 (>= 2.38), libfreetype6, libfontconfig1, libx11-6, libxext6, libxrender1, libxrandr2, libxi6, libxcursor1, libxinerama1, libxcomposite1, libxxf86vm1, libgnutls30t64, libpulse0, libasound2t64, libudev1, libusb-1.0-0, libgstreamer1.0-0, libgstreamer-plugins-base1.0-0, libavcodec60, libavformat60, libunwind8, libdbus-1-3, libkrb5-3, libgssapi-krb5-2, libvulkan1, libgl1, libegl1, libwayland-client0, libwayland-egl1, libglib2.0-0t64, libxkbcommon0, libxkbregistry0, libcups2t64, libgphoto2-6t64, libpcsclite1, libsdl2-2.0-0, ocl-icd-libopencl1, bubblewrap, vulkan-tools
Provides: wine, wine64, wine32, libwine
Conflicts: wine, wine64, wine32, libwine
Replaces: wine, wine64, wine32, libwine
Description: CAN OS için Windows programı çalıştırıcı (Wine 11, DXVK, vkd3d-proton, ICU)
 32 ve 64 bit programları tek pakette açar; 32 bit Linux kitaplığı istemez.
C
find $D -name '*.dll' -exec chmod 644 {} +; dpkg-deb --root-owner-group -Zxz -z9 -b $D "$O/canos-wine_11.0-canos1_amd64.deb"; sha256sum "$O"/*.deb
