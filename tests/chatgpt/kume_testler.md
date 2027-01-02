# kume

```can
içe_aktar "std/kume.can"
yazdır(birlestir(kume_birlesim(["a", "b", "a"],["b", "c"]),","))
yazdır(birlestir(kume_kesisim(["a", "b", "a"],["b", "c"]),","))
yazdır(birlestir(kume_fark(["a", "b", "a"],["b", "c"]),","))
yazdır(kume_alt(["a", "b", "a"],["b", "c"]))
yazdır(kume_esit(["a", "b", "a"],["b", "c"]))
yazdır(kume_tam_fark([1, 1, 2],[2]))
yazdır(kume_tam_alt([1, 1, 2],[2]))
```
```text
a,b,c
b
a
False
False
[1]
False
```

```can
içe_aktar "std/kume.can"
yazdır(birlestir(kume_birlesim(liste_yap(0,""),liste_yap(0,"")),","))
yazdır(birlestir(kume_kesisim(liste_yap(0,""),liste_yap(0,"")),","))
yazdır(birlestir(kume_fark(liste_yap(0,""),liste_yap(0,"")),","))
yazdır(kume_alt(liste_yap(0,""),liste_yap(0,"")))
yazdır(kume_esit(liste_yap(0,""),liste_yap(0,"")))
yazdır(kume_tam_fark(liste_yap(0,0),liste_yap(0,0)))
yazdır(kume_tam_alt(liste_yap(0,0),liste_yap(0,0)))
```
```text



True
True
[]
True
```

```can
içe_aktar "std/kume.can"
yazdır(birlestir(kume_birlesim(["İ", "ş", "ç", "ğ", "ü", "ö", "ı"],["ü", "İ", "ç"]),","))
yazdır(birlestir(kume_kesisim(["İ", "ş", "ç", "ğ", "ü", "ö", "ı"],["ü", "İ", "ç"]),","))
yazdır(birlestir(kume_fark(["İ", "ş", "ç", "ğ", "ü", "ö", "ı"],["ü", "İ", "ç"]),","))
yazdır(kume_alt(["İ", "ş", "ç", "ğ", "ü", "ö", "ı"],["ü", "İ", "ç"]))
yazdır(kume_esit(["İ", "ş", "ç", "ğ", "ü", "ö", "ı"],["ü", "İ", "ç"]))
yazdır(kume_tam_fark([-99999999, 0, 1],[1, 0]))
yazdır(kume_tam_alt([-99999999, 0, 1],[1, 0]))
```
```text
İ,ş,ç,ğ,ü,ö,ı
İ,ç,ü
ş,ğ,ö,ı
False
False
[-99999999]
False
```

```can
içe_aktar "std/kume.can"
yazdır(birlestir(kume_birlesim(["ç", "ç", "a"],["a", "ç"]),","))
yazdır(birlestir(kume_kesisim(["ç", "ç", "a"],["a", "ç"]),","))
yazdır(birlestir(kume_fark(["ç", "ç", "a"],["a", "ç"]),","))
yazdır(kume_alt(["ç", "ç", "a"],["a", "ç"]))
yazdır(kume_esit(["ç", "ç", "a"],["a", "ç"]))
yazdır(kume_tam_fark([2, 3, 3],[3, 2]))
yazdır(kume_tam_alt([2, 3, 3],[3, 2]))
```
```text
ç,a
ç,a

True
True
[]
True
```
