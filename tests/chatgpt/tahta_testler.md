# tahta

```can
içe_aktar "std/tahta.can"
yazdır(tahta_oku("xx..x...x",4))
yazdır(tahta_yaz("xx..x...x",4,"ğ"))
yazdır(tahta_komsu("xx..x...x",3,4))
yazdır(tahta_dizi("xx..x...x",3,"x",3))
yazdır(tahta_say("xx..x...x",3,4,1,0,"x"))
yazdır(tahta_say("xx..x...x",3,4,0,1,"x"))
yazdır(tahta_say("xx..x...x",3,4,1,1,"x"))
yazdır(tahta_say("xx..x...x",3,4,-1,1,"x"))
```
```text
x
xx..ğ...x
[0, 1, 2, 3, 5, 6, 7, 8]
0
1
2
3
1
```

```can
içe_aktar "std/tahta.can"
yazdır(tahta_oku("",0))
yazdır(tahta_yaz("",0,"ğ"))
yazdır(tahta_komsu("",3,0))
yazdır(tahta_dizi("",3,"a",3))
yazdır(tahta_say("",3,0,1,0,"a"))
yazdır(tahta_say("",3,0,0,1,"a"))
yazdır(tahta_say("",3,0,1,1,"a"))
yazdır(tahta_say("",3,0,-1,1,"a"))
```
```text


[]
-1
0
0
0
0
```

```can
içe_aktar "std/tahta.can"
yazdır(tahta_oku("..ş.ş.ş..",2))
yazdır(tahta_yaz("..ş.ş.ş..",2,"ğ"))
yazdır(tahta_komsu("..ş.ş.ş..",3,2))
yazdır(tahta_dizi("..ş.ş.ş..",3,"ş",3))
yazdır(tahta_say("..ş.ş.ş..",3,2,1,0,"ş"))
yazdır(tahta_say("..ş.ş.ş..",3,2,0,1,"ş"))
yazdır(tahta_say("..ş.ş.ş..",3,2,1,1,"ş"))
yazdır(tahta_say("..ş.ş.ş..",3,2,-1,1,"ş"))
```
```text
ş
..ğ.ş.ş..
[1, 4, 5]
2
1
1
1
3
```

```can
içe_aktar "std/tahta.can"
yazdır(tahta_oku("..xx..",2))
yazdır(tahta_yaz("..xx..",2,"ğ"))
yazdır(tahta_komsu("..xx..",3,2))
yazdır(tahta_dizi("..xx..",3,"x",3))
yazdır(tahta_say("..xx..",3,2,1,0,"x"))
yazdır(tahta_say("..xx..",3,2,0,1,"x"))
yazdır(tahta_say("..xx..",3,2,1,1,"x"))
yazdır(tahta_say("..xx..",3,2,-1,1,"x"))
```
```text
x
..ğx..
[1, 4, 5]
-1
1
1
1
1
```
