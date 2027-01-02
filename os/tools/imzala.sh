#!/bin/bash
# Yukseltme dosyasini imzalar. Gizli anahtar projeye, kite ve ISO'ya girmez.
#   tools/imzala.sh metin DOSYA            imzalanacak iki satiri yazar (anahtarin durdugu bilgisayara yalniz bu gider)
#   tools/imzala.sh ekle DOSYA IMZA        base64 imzayi dosyaya koyar ve overlay/etc/can-os/imza anahtarlariyla dener
#   tools/imzala.sh imzala DOSYA ANAHTAR   anahtar bu bilgisayardaysa ikisini birden yapar
# Dosyada imza varsa yenisi yanina eklenir. Anahtar degistirme: yeni canos-YIL.pub dosyasini overlay/etc/can-os/imza
# icine koy, eskisini oradan al, sonraki surumleri hem eski hem yeni anahtarla imzala. Yukseltme kurulu sistemdeki
# eski canos-*.pub dosyasini kaldirir; kullanicinin kendi ekledigi baska adli anahtarlara dokunmaz.
# Yeni anahtar: openssl genpkey -algorithm ed25519 -out gizli.pem; openssl pkey -in gizli.pem -pubout -out overlay/etc/can-os/imza/AD.pub
set -euo pipefail; export LC_ALL=C.UTF-8; D=$(cd "$(dirname "$0")/.." && pwd)
[ "$(sed -n '2s/:.*//p;2q' "$2")" = "# CANOS-IMZA" ] || { echo "HATA: yükseltme dosyası değil: $2"; exit 1; }
metin() { printf 'CAN OS yukseltme\n%s\n' "$({ head -n 1 "$1"; tail -n +3 "$1"; } | sha512sum | cut -d' ' -f1)"; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; metin "$2" > "$T/m"
case $1 in
  metin) cat "$T/m"; exit;;
  imzala) openssl pkeyutl -sign -inkey "$3" -rawin -in "$T/m" -out "$T/i"; I=$(base64 -w0 "$T/i");;
  ekle) I=$3; echo "$I" | base64 -d > "$T/i";;
esac
tamam=; for a in "$D"/overlay/etc/can-os/imza/*.pub; do openssl pkeyutl -verify -pubin -inkey "$a" -rawin -in "$T/m" -sigfile "$T/i" >/dev/null 2>&1 && tamam=$(basename "$a"); done
[ -n "$tamam" ] || echo "UYARI: imza, overlay/etc/can-os/imza içindeki hiçbir anahtara uymuyor (eski anahtarsa beklenir)."
ONCE=$(sed -n '2s/^# CANOS-IMZA://p;2q' "$2"); [ "$ONCE" = yok ] || I=$ONCE,$I
{ head -n 1 "$2"; echo "# CANOS-IMZA:$I"; tail -n +3 "$2"; } > "$T/f"; cat "$T/f" > "$2"; echo "İmzalandı: $2 ${tamam:+($tamam)}"
