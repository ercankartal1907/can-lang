# grafik

```can
içe_aktar "std/grafik.can"
yazdır(grafik_renk(1))
yazdır(harf_say(grafik_cubuk([2, 3, 5]),";"))
yazdır(harf_say(grafik_cizgi([2, 3, 5]),";"))
yazdır(harf_say(grafik_pasta([2, 3, 5]),";"))
```
```text
#fb923c
4
5
720
```

```can
içe_aktar "std/grafik.can"
yazdır(grafik_renk(0))
yazdır(harf_say(grafik_cubuk(liste_yap(0,0)),";"))
yazdır(harf_say(grafik_cizgi(liste_yap(0,0)),";"))
yazdır(harf_say(grafik_pasta(liste_yap(0,0)),";"))
```
```text
#38bdf8
0
0
0
```

```can
içe_aktar "std/grafik.can"
yazdır(grafik_renk(9999))
yazdır(harf_say(grafik_cubuk([1000000000, 0, 1000000000]),";"))
yazdır(harf_say(grafik_cizgi([1000000000, 0, 1000000000]),";"))
yazdır(harf_say(grafik_pasta([1000000000, 0, 1000000000]),";"))
```
```text
#2dd4bf
3
5
720
```
