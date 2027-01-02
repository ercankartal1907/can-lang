# kombinatorik

```can
içe_aktar "std/kombinatorik.can"
yazdır(kombinatorik_perm(5,3))
yazdır(kombinatorik_sec(5,3))
yazdır(birlestir(kombinatorik_alt("abc"),","))
yazdır(kombinatorik_sonraki([1, 3, 2]))
```
```text
60
10
,a,b,ab,c,ac,bc,abc
[2, 1, 3]
```

```can
içe_aktar "std/kombinatorik.can"
yazdır(kombinatorik_perm(0,0))
yazdır(kombinatorik_sec(0,0))
yazdır(birlestir(kombinatorik_alt(""),","))
yazdır(kombinatorik_sonraki([2, 1]))
```
```text
1
1

[]
```

```can
içe_aktar "std/kombinatorik.can"
yazdır(kombinatorik_perm(20,20))
yazdır(kombinatorik_sec(20,20))
yazdır(birlestir(kombinatorik_alt("çüç"),","))
yazdır(kombinatorik_sonraki([1, 1, 9999]))
```
```text
2432902008176640000
1
,ç,ü,çü
[1, 9999, 1]
```

```can
içe_aktar "std/kombinatorik.can"
yazdır(kombinatorik_sec(66,33))
```
```text
7219428434016265740
```
