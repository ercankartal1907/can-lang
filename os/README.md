# CAN OS

Ubuntu tabanlı bir Linux dağıtımı. CAN programlama dili, CAN Terminal ve CAN Studio ile gelir.
*An Ubuntu-based Linux distribution that ships with the CAN programming language.*

Sürüm: 3.20.0 · Sürüm notları ve kurulum: [NOTLAR.md](NOTLAR.md)

## Klasörler
- `overlay/`: sisteme eklenen dosyalar
- `build.sh`, `chroot-setup.sh`: ISO yapımı
- `tools/`: tema, duvar kâğıdı, güncelleme ve imzalama araçları
- `test/`: testler

## Bilinmesi gerekenler
- Depoda hazır `.deb` paketleri yoktur; `build.sh` için bunlar ayrıca hazırlanmalıdır.
- Canlı sistem parolasız açılır ve `sudo` parola sormaz (`chroot-setup.sh`). Güvenliğe duyarlı kullanım için uygun değildir.

## Lisans
GPL-3.0. Üçüncü taraf parçalar kendi lisanslarıyla gelir: [THIRD_PARTY.md](THIRD_PARTY.md)
