# ayar

```can
içe_aktar "std/ayar.can"
yazdır(ayar_oku("[ses]\na = 3","ses","a","?"))
yazdır(ayar_yaz("[ses]\na = 3","ses","a","4"))
yazdır(ayar_oku(ayar_yaz("[ses]\na = 3","ses","a","4"),"ses","a","?"))
```
```text
3
[ses]
a = 4
4
```

```can
içe_aktar "std/ayar.can"
yazdır(ayar_oku("","","x","?"))
yazdır(ayar_yaz("","","x","0"))
yazdır(ayar_oku(ayar_yaz("","","x","0"),"","x","?"))
```
```text
?
x = 0
0
```

```can
içe_aktar "std/ayar.can"
yazdır(ayar_oku("ş = 4\n; not","Çınar","ışık","?"))
yazdır(ayar_yaz("ş = 4\n; not","Çınar","ışık","güç=5"))
yazdır(ayar_oku(ayar_yaz("ş = 4\n; not","Çınar","ışık","güç=5"),"Çınar","ışık","?"))
```
```text
?
ş = 4
; not
[Çınar]
ışık = güç=5
güç=5
```

```can
içe_aktar "std/ayar.can"
yazdır(ayar_oku("# söz\n[A]\nx=4\nx=5","A","x","?"))
yazdır(ayar_yaz("# söz\n[A]\nx=4\nx=5","A","x","6"))
yazdır(ayar_oku(ayar_yaz("# söz\n[A]\nx=4\nx=5","A","x","6"),"A","x","?"))
```
```text
5
# söz
[A]
x=4
x = 6
6
```

```can
içe_aktar "std/ayar.can"
yazdır(ayar_oku("[a]\n; yorum","a","mod","?"))
yazdır(ayar_yaz("[a]\n; yorum","a","mod","İyi"))
yazdır(ayar_oku(ayar_yaz("[a]\n; yorum","a","mod","İyi"),"a","mod","?"))
```
```text
?
[a]
mod = İyi
; yorum
İyi
```
