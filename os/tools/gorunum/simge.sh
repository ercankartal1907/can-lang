#!/bin/bash
# simge.sh KOK CIKIS: sarı klasörlü simge teması. Papirus'un (GPL-3, sistemde zaten var) kendi sarı klasörlerinden yalnız gerekenler.
K=$1/usr/share/icons/Papirus; C=$2/usr/share/icons/CAN-11; D=; T=
for b in 16 22 24 32 48 64; do
  H=$C/${b}x$b/places; mkdir -p $H; D=$D,${b}x$b/places
  for a in folder folder-open folder-documents folder-download folder-drag-accept folder-games folder-music folder-pictures folder-publicshare-open folder-public folder-remote folder-templates folder-videos folder-visiting user-desktop user-home; do
    f=$K/${b}x$b/places/${a%%-*}-yellow$(case $a in *-*) echo "-${a#*-}";; esac).svg
    [ -e $f ] && cp -L $f $H/$a.svg
  done
  cp $H/folder.svg $H/inode-directory.svg; cp $H/folder.svg $H/can-dosya-gezgini.svg; cp $H/folder-public.svg $H/folder-publicshare.svg 2>/dev/null
  t=Type=Fixed; [ $b = 64 ] && t=$'Type=Scalable\nMinSize=64\nMaxSize=512'
  T+=$'\n'"[${b}x$b/places]"$'\n'"Size=$b"$'\n'"Context=Places"$'\n'"$t"$'\n'
done
printf '[Icon Theme]\nName=CAN-11\nComment=Papirus-Dark, sarı klasörlerle\nInherits=Papirus-Dark,breeze-dark,hicolor\nExample=folder\nDirectories=%s\n%s' "${D#,}" "$T" > $C/index.theme
