#!/bin/sh
# Firefox'u Mozilla'nin apt deposundan kurar (ISO derlenirken ve yukseltmede). Olmazsa sistem Falkon'la calismayi surdurur.
dpkg-query -W -f '${db:Status-Status}' firefox-l10n-tr 2>/dev/null | grep -q '^installed$' && exit 0
P=/etc/apt/preferences.d/canos-mozilla L=/etc/apt/sources.list.d/canos-mozilla.list
install -D -m 644 /usr/share/canos/kur/mozilla.asc /etc/apt/keyrings/canos-mozilla.asc  # surum geri alininca silinmesin
echo "deb [signed-by=/etc/apt/keyrings/canos-mozilla.asc] https://packages.mozilla.org/apt mozilla main" > $L
printf 'Package: *\nPin: origin packages.mozilla.org\nPin-Priority: -1\n\nPackage: firefox firefox-l10n-tr\nPin: origin packages.mozilla.org\nPin-Priority: 1000\n' > $P
apt-get update -qq -o Dir::Etc::sourcelist=$L -o Dir::Etc::sourceparts=- -o APT::Get::List-Cleanup=0 -o APT::Update::Error-Mode=any &&
  apt-get install -y -qq --no-install-recommends firefox firefox-l10n-tr >/dev/null && exit 0
rm -f $L $P; exit 1
