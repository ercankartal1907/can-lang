# Windows programları eki (Wine 11), 3.15 birleşik kitine

Uygula: `python3 uygula.py KIT_KLASORU` (taban: `can-os/3.15/kit-3.15.0-kaynak.tar.gz`, sha256 00a5cd61…). Uymayan yer varsa kite dokunmaz.

- **Paket:** `paket/canos-wine_11.0-canos1_amd64.deb` (63 MB; sha256 `SHA256.txt`). Ubuntu'nun `wine`, `wine64`, `libwine` paketlerinin yerine geçer, `dpkg -i` eskileri kendisi kaldırır (3.14.2 kökünde denendi).
- **paket.sh için:** `cp wine_*.deb $R/tmp/w.deb` yerine bu .deb; `dpkg -L wine` yerine `dpkg -L canos-wine`. Artık gerekmeyenler: `dpkg --purge libz-mingw-w64 libcapi20-3t64`. Yeni `.desktop` adı aynı, `update-desktop-database` yine çalışsın.
- **Yenilik metni:** `yenilik-wine.json`, yenilikler.json'daki aynı adlı maddenin yerine geçer.
- **Açılışta okunan yeni dosya yok.** Açılışta çalışan bir şey de yok; hepsi program açılınca.
- **Yeniden derleme:** `canos_wine_derle.sh` (kaynaklar GitHub etiketleri, yama `wine-11.0-canos.patch`).

Dosyalar: `usr/local/bin/canos-exe` (açan), `opt/canos-windows/incele.py` (eksik parça bulma), `kum.py` (kapalı alan, hazırlık, kısayollar), `arayuz.py` (pencere, indirme), `etc/can-os/windows-parcalari.json` (parça listesi, adres ve özetler).

## Denenen (2 Ocak)
- **Boyut:** sıkıştırılmış hâlde eski Wine ~174 MB, yenisi ~123 MB (DXVK, vkd3d-proton, ICU ve 32 bit dahil): ISO ~50 MB küçülür (hesap, ISO paketlenmedi). Boşta RAM 573-589 MB, Wine süreci yok. Wine klasörü ilk açılışta 51 MB.
- **Açıldı, CAN OS masaüstünde (sanal makine):** Inno Setup 5.6.1 (32 bit), Qt Designer 6.12 (64 bit, büyük).
- **Açıldı, CAN OS dosyalarıyla kapalı alanda:** Not Defteri, Qt Designer 5.15 (32 bit), NSIS (32 bit), Inno ile yapılmış bir kurulum (kurdu, Başlat'a geldi, oradan açıldı), .NET 8 komut satırı ve pencere programı (.NET elle kondu), Direct3D 11 ve 12 çizimi (yazılımsal ekran kartı).
- **Açılmadı:** .NET Framework isteyenler (NUnit, KeePass): Mono inmeden açılmaz, bu makineden WineHQ'ya ulaşılamıyor. Soru ve "internete ulaşılamadı" mesajı çalışıyor.
- **DENENMEDİ:** Mono, Gecko, Visual C++, .NET kurucularının gerçekten inip kurulması; gerçek ekran kartında oyun; laptop; kalıcı USB; yükseltme dosyası (.run); MSI kurulumu; "Program kaldır".
- Sanal makinede dikkat: QEMU 8.2 `-cpu max` Wine'ı çekirdek hatasıyla öldürür, Qt 6'yı çökertir (öykünücü hatası). `-cpu Westmere` kullan.
- Qt Quick programları Direct3D 11'de ilk karede donuyor, bu yüzden OpenGL seçiliyor (kum.py, QSG_RHI_BACKEND).
- Kapalı alan: `~/.` ile başlayan klasörler (tarayıcı, ayar, anahtar), oturum veri yolu ve sudo kapalı; belgeler, masaüstü, takılı diskler açık. Aynı ekrandaki pencereleri görmesi engellenmez (X11).
