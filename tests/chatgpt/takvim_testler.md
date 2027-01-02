# takvim

```can
içe_aktar "std/takvim.can"
yazdır(takvim_fark(0,1706702400))
yazdır(takvim_gun_ekle(1706702400,1))
yazdır(takvim_ay_ekle(1706702400,1))
yazdır(takvim_gun(2024,2,1))
yazdır(takvim_anlat(1706702400,0))
yazdır(takvim_ay(2024,2))
```
```text
19753
1706788800
1709208000
Perşembe
19753 gün sonra
Şubat 2024
Pt Sa Ça Pe Cu Ct Pa
          1  2  3  4
 5  6  7  8  9 10 11
12 13 14 15 16 17 18
19 20 21 22 23 24 25
26 27 28 29
```

```can
içe_aktar "std/takvim.can"
yazdır(takvim_fark(0,0))
yazdır(takvim_gun_ekle(0,0))
yazdır(takvim_ay_ekle(0,0))
yazdır(takvim_gun(1970,1,1))
yazdır(takvim_anlat(0,0))
yazdır(takvim_ay(1970,1))
```
```text
0
0
0
Perşembe
bugün
Ocak 1970
Pt Sa Ça Pe Cu Ct Pa
          1  2  3  4
 5  6  7  8  9 10 11
12 13 14 15 16 17 18
19 20 21 22 23 24 25
26 27 28 29 30 31
```

```can
içe_aktar "std/takvim.can"
yazdır(takvim_fark(0,-1))
yazdır(takvim_gun_ekle(-1,-10))
yazdır(takvim_ay_ekle(-1,-10))
yazdır(takvim_gun(2000,10,1))
yazdır(takvim_anlat(-1,0))
yazdır(takvim_ay(2000,10))
```
```text
-1
-864001
-26438401
Pazar
1 gün önce
Ekim 2000
Pt Sa Ça Pe Cu Ct Pa
                   1
 2  3  4  5  6  7  8
 9 10 11 12 13 14 15
16 17 18 19 20 21 22
23 24 25 26 27 28 29
30 31
```

```can
içe_aktar "std/takvim.can"
yazdır(takvim_fark(0,4105123200))
yazdır(takvim_gun_ekle(4105123200,13))
yazdır(takvim_ay_ekle(4105123200,13))
yazdır(takvim_gun(2100,2,1))
yazdır(takvim_anlat(4105123200,0))
yazdır(takvim_ay(2100,2))
```
```text
47513
4106246400
4139078400
Pazartesi
47513 gün sonra
Şubat 2100
Pt Sa Ça Pe Cu Ct Pa
 1  2  3  4  5  6  7
 8  9 10 11 12 13 14
15 16 17 18 19 20 21
22 23 24 25 26 27 28
```
