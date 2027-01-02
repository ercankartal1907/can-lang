# kelime_oyunu

```can
içe_aktar "std/kelime_oyunu.can"
yazdır(kelime_taslar("çay"))
yazdır(kelime_puan("çay"))
yazdır(kelime_karistir("çay",42))
yazdır(kelime_maske("çay","ay"))
yazdır(kelime_kurulur("çay","ay"))
```
```text
çay
8
yaç
_ay
True
```

```can
içe_aktar "std/kelime_oyunu.can"
yazdır(kelime_taslar(""))
yazdır(kelime_puan(""))
yazdır(kelime_karistir("",42))
yazdır(kelime_maske("",""))
yazdır(kelime_kurulur("",""))
```
```text

0


True
```

```can
içe_aktar "std/kelime_oyunu.can"
yazdır(kelime_taslar("IĞDIR"))
yazdır(kelime_puan("IĞDIR"))
yazdır(kelime_karistir("IĞDIR",42))
yazdır(kelime_maske("IĞDIR","ııı"))
yazdır(kelime_kurulur("IĞDIR","ııı"))
```
```text
ığdır
16
DRĞII
I__I_
False
```

```can
içe_aktar "std/kelime_oyunu.can"
yazdır(kelime_taslar("İzmir"))
yazdır(kelime_puan("İzmir"))
yazdır(kelime_karistir("İzmir",42))
yazdır(kelime_maske("İzmir","İm"))
yazdır(kelime_kurulur("İzmir","İm"))
```
```text
izmir
9
mrziİ
İ_mi_
True
```
