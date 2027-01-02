#!/usr/bin/env python3
"""CAN OS Wine 11 ekini birleşik 3.15 kaynak kitine uygular:  python3 uygula.py KIT_KLASORU
Önce her şeyi bellekte dener; biri tutmazsa kite dokunmaz. İkinci kez çalıştırmak zararsızdır."""
import glob, os, shutil, subprocess, sys
P = os.path.dirname(os.path.abspath(__file__)); K = os.path.abspath(sys.argv[1]); os.path.isfile(K + "/build.sh") or sys.exit("HATA: build.sh yok")
DEB = glob.glob(P + "/paket/canos-wine_*.deb"); len(DEB) == 1 or sys.exit("HATA: paket/ içinde tek canos-wine paketi olmalı")
ESKI = [l for l in open(K + "/overlay/etc/can-os/magaza.json", encoding="utf-8") if '"wine32:i386"' in l]
D = [
 ("chroot-setup.sh", "canos-wine_", "  falkon wine64 wine \\\n", "  falkon \\\n"),
 ("chroot-setup.sh", "canos-wine_", "if [ -d /root/paket ]; then dpkg -i /root/paket/calamares_*.deb >/dev/null;",
  "if [ -d /root/paket ]; then dpkg -i /root/paket/calamares_*.deb >/dev/null; apt-get install -y -qq --no-install-recommends /root/paket/canos-wine_*.deb >/dev/null;"),
 ("tools/internetsiz.txt", None, " wine vkbasalt ", " vkbasalt "),
 ("tools/yukselt_yap.sh", "canos-wine_", "cp tools/geri-al.sh tools/geri-gorunum.sh", "cp paket/canos-wine_*.deb $Y/paket/\ncp tools/geri-al.sh tools/geri-gorunum.sh"),
 ("overlay/etc/can-os/magaza.json", None, ESKI[0] if ESKI else "\0", ""),
 ("overlay/opt/oyun-merkezi/oyun_merkezi.py", '["canos-exe", o["yol"]]', '["wine", o["yol"]]', '["canos-exe", o["yol"]]'),
 ("README.md", "**Windows Programları:**", "- **.exe açılır:** Windows programına çift tıkla, Wine ile açılır. Önceki sürümlerde `wine` komutu eksikti, arşiv yöneticisi açılıyordu. Eski 32 bit programlar için Mağaza'dan bir parça iner (106 MB).\n",
  "- **.exe açılır:** Windows programına çift tıkla, Wine 11 ile açılır. 32 ve 64 bit birlikte gelir, ayrıca parça gerekmez. Oyunlar ekran kartını DXVK ve vkd3d-proton ile kullanır.\n"
  "- **Windows Programları:** program eksik parça isterse (.NET, Visual C++) hangisi olduğunu söyler ve yapımcının sitesinden kurar. Açılmazsa nedenini yazar. Kurulan program Başlat'a gelir.\n"
  "- **Windows programları ayrı tutulur:** belgelerini açabilirler; tarayıcı parolalarını, ayarlarını ve yönetici yetkisini göremezler.\n"),
]
yaz = {}
for f, isaret, e, y in D:
    ilk = open(f"{K}/{f}", encoding="utf-8").read(); t = yaz.get(f, ilk)
    if (isaret and isaret in ilk) or (not isaret and e not in t): print("zaten var:", f); continue
    if t.count(e) != 1: sys.exit(f"HATA: {f} içinde beklenen yer {t.count(e)} kez bulundu, kite dokunulmadı")
    yaz[f] = t.replace(e, y)
for f, t in yaz.items():
    with open(f"{K}/{f}", "w", encoding="utf-8") as d: d.write(t)
    print("değişti:", f)
for k in ("overlay", "test"): shutil.copytree(f"{P}/dosyalar/{k}", f"{K}/{k}", dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
os.makedirs(K + "/paket", exist_ok=True); shutil.copy(DEB[0], K + "/paket/"); shutil.copy(P + "/canos_wine_derle.sh", K + "/tools/"); shutil.copy(P + "/wine-11.0-canos.patch", K + "/tools/")
os.chmod(K + "/overlay/usr/local/bin/canos-exe", 0o755)
sys.exit(subprocess.run([sys.executable, "-B", K + "/test/test_windows.py"]).returncode)
