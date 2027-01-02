# sayi_yazi

```can
içe_aktar "std/sayi_yazi.can"
yazdır(sayi_yazi(1234))
yazdır(sayi_yazi_sira(1234))
yazdır(sayi_yazi_para(1234))
yazdır(sayi_yazi_roma(49))
yazdır(sayi_yazi_coz("XLIX"))
```
```text
bin iki yüz otuz dört
bin iki yüz otuz dördüncü
on iki lira otuz dört kuruş
XLIX
49
```

```can
içe_aktar "std/sayi_yazi.can"
yazdır(sayi_yazi(0))
yazdır(sayi_yazi_sira(0))
yazdır(sayi_yazi_para(0))
yazdır(sayi_yazi_roma(0))
yazdır(sayi_yazi_coz(""))
```
```text
sıfır
sıfırıncı
sıfır lira sıfır kuruş

0
```

```can
içe_aktar "std/sayi_yazi.can"
yazdır(sayi_yazi(-56))
yazdır(sayi_yazi_sira(-56))
yazdır(sayi_yazi_para(-56))
yazdır(sayi_yazi_roma(3999))
yazdır(sayi_yazi_coz("MMMCMXCIX"))
```
```text
eksi elli altı
eksi elli altıncı
eksi sıfır lira elli altı kuruş
MMMCMXCIX
3999
```

```can
içe_aktar "std/sayi_yazi.can"
yazdır(sayi_yazi(1000000))
yazdır(sayi_yazi_sira(1000000))
yazdır(sayi_yazi_para(1000000))
yazdır(sayi_yazi_roma(4000))
yazdır(sayi_yazi_coz(""))
```
```text
bir milyon
bir milyonuncu
on bin lira sıfır kuruş

0
```

```can
içe_aktar "std/sayi_yazi.can"
yazdır(sayi_yazi(1001))
yazdır(sayi_yazi_sira(1001))
yazdır(sayi_yazi_para(1001))
yazdır(sayi_yazi_roma(1))
yazdır(sayi_yazi_coz("I"))
```
```text
bin bir
bin birinci
on lira bir kuruş
I
1
```

```can
içe_aktar "std/sayi_yazi.can"
yazdır(sayi_yazi(9223372036854775807))
yazdır(sayi_yazi_sira(9223372036854775807))
yazdır(sayi_yazi_para(9223372036854775807))
yazdır(sayi_yazi_roma(1984))
yazdır(sayi_yazi_coz("MCMLXXXIV"))
```
```text
dokuz kentilyon iki yüz yirmi üç katrilyon üç yüz yetmiş iki trilyon otuz altı milyar sekiz yüz elli dört milyon yedi yüz yetmiş beş bin sekiz yüz yedi
dokuz kentilyon iki yüz yirmi üç katrilyon üç yüz yetmiş iki trilyon otuz altı milyar sekiz yüz elli dört milyon yedi yüz yetmiş beş bin sekiz yüz yedinci
doksan iki katrilyon iki yüz otuz üç trilyon yedi yüz yirmi milyar üç yüz altmış sekiz milyon beş yüz kırk yedi bin yedi yüz elli sekiz lira yedi kuruş
MCMLXXXIV
1984
```

```can
içe_aktar "std/sayi_yazi.can"
yazdır(sayi_yazi(2000000000000000000))
yazdır(sayi_yazi_sira(2000000000000000000))
yazdır(sayi_yazi_para(2000000000000000000))
yazdır(sayi_yazi_roma(944))
yazdır(sayi_yazi_coz("CMXLIV"))
```
```text
iki kentilyon
iki kentilyonuncu
yirmi katrilyon lira sıfır kuruş
CMXLIV
944
```

```can
içe_aktar "std/sayi_yazi.can"
yazdır(sayi_yazi(40))
yazdır(sayi_yazi_sira(40))
yazdır(sayi_yazi_para(40))
yazdır(sayi_yazi_roma(3888))
yazdır(sayi_yazi_coz("MMMDCCCLXXXVIII"))
```
```text
kırk
kırkıncı
sıfır lira kırk kuruş
MMMDCCCLXXXVIII
3888
```

```can
içe_aktar "std/sayi_yazi.can"
yazdır(sayi_yazi_coz("IIII"))
yazdır(sayi_yazi_coz("IC"))
yazdır(sayi_yazi_coz("Ç"))
yazdır(sayi_yazi_coz("CM"))
```
```text
0
0
0
900
```
