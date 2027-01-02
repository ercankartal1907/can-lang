#!/bin/bash
# paket/calamares_*.deb nasil uretildi: CAN OS chroot kopyasinda root olarak calisir (yalniz yama ya da surum degisirse gerekir)
set -e; export DEBIAN_FRONTEND=noninteractive DEB_BUILD_OPTIONS="nocheck parallel=3" LC_ALL=C.UTF-8
printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d; chmod +x /usr/sbin/policy-rc.d
sed 's/^deb /deb-src /' /etc/apt/sources.list | grep noble > /etc/apt/sources.list.d/src.list
apt-get -qq update; mkdir -p /root/s; cd /root/s; apt-get source -qq calamares=3.3.5-0ubuntu4
apt-get build-dep -y -qq -P nocheck calamares=3.3.5-0ubuntu4 >/dev/null; apt-get install -y -qq devscripts quilt >/dev/null
cd calamares-3.3.5; cat > debian/patches/canos-gpt-son-kesim.patch <<'P'
Description: GPT yedek tablosuna yer birak (Calamares 3.3.8'deki duzeltmenin aynisi); yoksa bazi disk boylarinda kurulum durur
--- a/src/modules/partition/core/PartitionActions.cpp
+++ b/src/modules/partition/core/PartitionActions.cpp
@@ -163,7 +163,7 @@
         shouldCreateSwap = availableSpaceB > requiredSpaceB;
     }
 
-    qint64 lastSectorForRoot = dev->totalLogical() - 1;  //last sector of the device
+    qint64 lastSectorForRoot = dev->totalLogical() - ( partType == PartitionTable::gpt ? 67 : 1 );
     if ( shouldCreateSwap )
     {
         lastSectorForRoot -= suggestedSwapSizeB / sectorSize + 1;
P
echo canos-gpt-son-kesim.patch >> debian/patches/series
DEBEMAIL=can-os@localhost DEBFULLNAME="CAN OS" dch -b -v 3.3.5-0ubuntu4+canos1 -D noble "GPT yedek tablosuna yer birak."
DEB_BUILD_PROFILES=nocheck dpkg-buildpackage -b -uc -us -Pnocheck
