# CAN Programlama Dili — 25 Derste Sıfırdan Öğrenme Rehberi

## Ders 1: Merhaba Dünya
`yazdır(...)` komutu ekrana çıktı verir.
```can
yazdır("Merhaba Dünya!")
```
Beklenen çıktı: `Merhaba Dünya!`
- Alıştırma 1: Ekrana kendi adını yazdır. Cevap: `yazdır("Ali")`
- Alıştırma 2: Ekrana 2 satır yazdır. Cevap:
  ```can
  yazdır("Bir")
  yazdır("İki")
  ```

## Ders 2: Değişkenler
`değişken ad = değer` ile veri saklanır.
```can
değişken sehir = "İstanbul"
yazdır(sehir)
```
Beklenen çıktı: `İstanbul`
- Alıştırma 1: `yas` değişkenine 18 ata ve yazdır. Cevap:
  ```can
  değişken yas = 18
  yazdır(yas)
  ```
- Alıştırma 2: `renk` değişkenini "mavi" yapıp yazdır. Cevap:
  ```can
  değişken renk = "mavi"
  yazdır(renk)
  ```

## Ders 3: Tam ve Ondalık Sayılar
CAN'da `tam` (tam sayı) ve `ondalık` (kesirli sayı) tipleri vardır.
```can
değişken a: tam = 5
değişken b: ondalık = 2.5
yazdır(a)
```
Beklenen çıktı: `5`
- Alıştırma 1: `x = 10` ve `y = 3` toplamını yazdır. Cevap: `yazdır(10 + 3)`
- Alıştırma 2: `10.0 / 4.0` sonucunu yazdır. Cevap: `yazdır(10.0 / 4.0)`

## Ders 4: Metin Birleştirme
Metinler `+` ile birleştirilir.
```can
yazdır("CAN" + " " + "Dili")
```
Beklenen çıktı: `CAN Dili`
- Alıştırma 1: `"Merhaba "` ve `"Dünya"`yı birleştir. Cevap: `yazdır("Merhaba " + "Dünya")`
- Alıştırma 2: `metin_yap(42)` ile sayıyı metne çevir. Cevap: `yazdır("Sayı: " + metin_yap(42))`

## Ders 5: Mantıksal Değerler
`doğru` (`True`) ve `yanlış` (`False`) mantıksal değerlerdir.
```can
yazdır(5 > 3)
```
Beklenen çıktı: `True`
- Alıştırma 1: `2 == 3` sonucunu yazdır. Cevap: `yazdır(2 == 3)` (False)
- Alıştırma 2: `10 >= 10` sonucunu yazdır. Cevap: `yazdır(10 >= 10)` (True)

## Ders 6: Koşullar (eğer / değilse)
Karar vermek için `eğer ... değilse ... son` kullanılır.
```can
değişken puan = 70
eğer puan >= 50
    yazdır("Geçti")
değilse
    yazdır("Kaldı")
son
```
Beklenen çıktı: `Geçti`
- Alıştırma 1: Sayı 0'dan büyükse "Pozitif" yaz. Cevap:
  ```can
  eğer x > 0
      yazdır("Pozitif")
  son
  ```
- Alıştırma 2: Sayı çiftse "Çift" yaz. Cevap:
  ```can
  eğer (x % 2) == 0
      yazdır("Çift")
  son
  ```

## Ders 7: İç İçe Koşullar
`ve`/`veya` kısa devre yapar (2.18.18): sol taraf sonucu belirliyorsa sağ taraf hesaplanmaz, yani `i < uzunluk(l) ve l[i] > 0` güvenlidir.
```can
değişken x = 5
eğer x > 0
    eğer x < 10
        yazdır("Rakam")
    son
son
```
Beklenen çıktı: `Rakam`
- Alıştırma 1: `x == 1` ve `y == 2` ise "Tamam" yaz. Cevap: iç içe `eğer` ile iki kontrol.
- Alıştırma 2: `x >= 18` ve `x <= 65` ise "Çalışma çağı" yaz. Cevap: iç içe `eğer` ile aralık kontrolü.

## Ders 8: Döngüler (iken)
`iken koşul ... son` koşul sağlandıkça tekrarlar.
```can
değişken i = 1
iken i <= 3
    yazdır(i)
    i = i + 1
son
```
Beklenen çıktı:
```
1
2
3
```
- Alıştırma 1: 0'dan 4'e kadar sayıları yazdır. Cevap: `i = 0`, `iken i <= 4`.
- Alıştırma 2: 3'ten 1'e geri say. Cevap: `i = 3`, `iken i >= 1`, `i = i - 1`.

## Ders 9: Döngüden Çıkma (kır)
`kır` komutu döngüyü erken sonlandırır.
```can
değişken i = 0
iken i < 10
    eğer i == 2
        kır
    son
    yazdır(i)
    i = i + 1
son
```
Beklenen çıktı:
```
0
1
```
- Alıştırma 1: `i == 5` olunca döngüyü kır. Cevap:
  ```can
  eğer i == 5
      kır
  son
  ```
- Alıştırma 2: `i == 0` olduğunda kır. Cevap:
  ```can
  eğer i == 0
      kır
  son
  ```

## Ders 10: İşlevler (fn)
Tekrar eden işler `fn ad(parametre): tip ... son` ile tanımlanır.
```can
fn topla(a: tam, b: tam): tam
    döndür a + b
son
yazdır(topla(3, 4))
```
Beklenen çıktı: `7`
- Alıştırma 1: Sayının karesini döndüren `kare(x)` yaz. Cevap: `döndür x * x`
- Alıştırma 2: Sayının iki katını döndüren `iki_kat(x)` yaz. Cevap: `döndür x * 2`

## Ders 11: Listeler
Birden fazla veriyi sıralı tutmak için `liste[tip]` kullanılır.
```can
değişken sayilar: liste[tam] = [10, 20, 30]
yazdır(sayilar[1])
```
Beklenen çıktı: `20`
- Alıştırma 1: Listenin ilk elemanını yazdır. Cevap: `yazdır(sayilar[0])`
- Alıştırma 2: Listenin uzunluğunu yazdır. Cevap: `yazdır(uzunluk(sayilar))`

## Ders 12: liste_yap ile Yer Ayırma
Döngülerde bellek dostu çalışmak için `liste_yap(boy, değer)` kullanılır.
```can
değişken d: liste[tam] = liste_yap(3, 0)
d[1] = 5
yazdır(d[1])
```
Beklenen çıktı: `5`
- Alıştırma 1: 4 adet 1 içeren liste oluştur. Cevap: `liste_yap(4, 1)`
- Alıştırma 2: 5 adet `""` içeren metin listesi oluştur. Cevap: `liste_yap(5, "")`

## Ders 13: Sözlükler
Anahtar-değer çiftleri `sözlük[metin, tam]` ile saklanır.
```can
değişken puanlar: sözlük[metin, tam] = {}
puanlar["Ali"] = 90
yazdır(puanlar["Ali"])
```
Beklenen çıktı: `90`
- Alıştırma 1: `"Veli"` anahtarına 80 ata. Cevap: `puanlar["Veli"] = 80`
- Alıştırma 2: `anahtar_var(puanlar, "Ali")` sonucunu yazdır. Cevap: `True`

## Ders 14: Metin İşlemleri
`uzunluk`, `küçük_harf`, `büyük_harf`, `içerir` metinlerde kullanılır.
```can
yazdır(uzunluk("CAN"))
```
Beklenen çıktı: `3`
- Alıştırma 1: `"merhaba"` kelimesinde `"ha"` var mı? Cevap: `içerir("merhaba", "ha")`
- Alıştırma 2: `"CAN"` metnini küçük harfe çevir. Cevap: `küçük_harf("CAN")`

## Ders 15: Modül İçe Aktarma
`içe_aktar "std/..."` ile standart kütüphaneler kullanılır.
```can
içe_aktar "std/matematik.can"
yazdır(mutlak(-7))
```
Beklenen çıktı: `7`
- Alıştırma 1: `std/rastgele.can` modülünü içe aktar. Cevap: `içe_aktar "std/rastgele.can"`
- Alıştırma 2: `std/metin.can` modülünü içe aktar. Cevap: `içe_aktar "std/metin.can"`

## Ders 16: Modül ( % ) İşlemi
`a % b` kalanı verir.
```can
yazdır(10 % 3)
```
Beklenen çıktı: `1`
- Alıştırma 1: `15 % 4` kaçtır? Cevap: `3`
- Alıştırma 2: `8 % 2` kaçtır? Cevap: `0`

## Ders 17: Tür Dönüşümleri
`tam_sayı`, `ondalık_sayı`, `metin_yap` ile türler arasında geçiş yapılır.
```can
yazdır(ondalık_sayı(5))
```
Beklenen çıktı: `5.0`
- Alıştırma 1: `3.9` değerini `tam_sayı` ile çevir. Cevap: `3`
- Alıştırma 2: `100` sayısını `metin_yap` ile metne çevir. Cevap: `"100"`

## Ders 18: 2B Izgarayı Düz Listede Tutma
`(y * genislik) + x` formülüyle 2B harita tek listede saklanır.
```can
değişken idx = (1 * 5) + 2
yazdır(idx)
```
Beklenen çıktı: `7`
- Alıştırma 1: 4x4 ızgarada `(0, 0)` indisi nedir? Cevap: `0`
- Alıştırma 2: 4x4 ızgarada `(3, 2)` indisi nedir? Cevap: `11`

## Ders 19: Rastgele Sayılar (Tohumlu)
`std/rastgele.can` ile tekrarlanabilir rastgele sayılar üretilir.
```can
içe_aktar "std/rastgele.can"
değişken t = rastgele_sonraki(42)
yazdır(rastgele_aralik(t, 1, 6) >= 1)
```
Beklenen çıktı: `True`
- Alıştırma 1: 1-10 arası sayı üret. Cevap: `rastgele_aralik(t, 1, 10)`
- Alıştırma 2: Aynı tohum aynı diziyi üretir mi? Cevap: Evet (`True`).

## Ders 20: Grafik ve Tuval (std/cizim.can)
Oyun sahneleri `cizim_zemin`, `cizim_dikdortgen`, `cizim_daire` ile çizilir.
```can
içe_aktar "std/cizim.can"
değişken c = cizim_zemin(100, 100, "#000000")
yazdır(uzunluk(c) > 0)
```
Beklenen çıktı: `True`
- Alıştırma 1: Kırmızı daire çiz. Cevap: `cizim_daire(50, 50, 10, "#ef4444")`
- Alıştırma 2: Beyaz yazı çiz. Cevap: `cizim_yazi(10, 20, "Puan", "#ffffff")`

## Ders 21: Pencere ve Olaylar (std/pencere.can)
Grafik arayüzlü programlarda `olay(ad, degerler, durum)` işlevi tuş ve zaman olaylarını yönetir.
```can
fn olay(ad: metin, degerler: metin, durum: metin): metin
    döndür "DURUM:" + durum
son
yazdır(olay("tik", "", "0"))
```
Beklenen çıktı: `DURUM:0`
- Alıştırma 1: Pencere başlığı ekle. Cevap: `pencere_baslik("Oyun")`
- Alıştırma 2: Düğme ekle. Cevap: `pencere_dugme("basla", "Başla")`

## Ders 22: Durum Saklama (std/oyun.can)
`oyun_koy_sayi` ve `oyun_sayi` ile oyun durumu tek bir metinde taşınır.
```can
içe_aktar "std/oyun.can"
değişken d = oyun_koy_sayi("", "puan", 100)
yazdır(oyun_sayi(d, "puan", 0))
```
Beklenen çıktı: `100`
- Alıştırma 1: `"can"` değerini 3 yap. Cevap: `oyun_koy_sayi(d, "can", 3)`
- Alıştırma 2: `"can"` değerini oku. Cevap: `oyun_sayi(d, "can", 0)`

## Ders 23: Arama ve Graf (std/cizge.can)
`cizge_dijkstra` ile en kısa yol mesafeleri bulunur.
```can
içe_aktar "std/cizge.can"
değişken g = cizge_olustur(2)
g = cizge_kenar_ekle(g, 2, 0, 1, 7)
yazdır(cizge_dijkstra(g, 2, 0)[1])
```
Beklenen çıktı: `7`
- Alıştırma 1: 3 düğümlü boş graf oluştur. Cevap: `cizge_olustur(3)`
- Alıştırma 2: 0'dan DFS başlat. Cevap: `cizge_dfs(g, 3, 0)`

## Ders 24: Büyük Sayılar (std/buyuk_sayi.can)
Standart tam sayı sınırını aşan sayılar metin olarak işlenir.
```can
içe_aktar "std/buyuk_sayi.can"
yazdır(bs_topla("999999999999", "1"))
```
Beklenen çıktı: `1000000000000`
- Alıştırma 1: `"100"` ile `"25"`i çıkar. Cevap: `bs_cikar("100", "25")`
- Alıştırma 2: `"12"` ile `"12"`yi çarp. Cevap: `bs_carp("12", "12")`

## Ders 25: Birim Dönüşümleri ve İlk Projen
`std/birim.can` ile uzunluk, ağırlık, sıcaklık, hız ve veri boyutu dönüştürülür.
```can
içe_aktar "std/birim.can"
yazdır(birim_uzunluk_cevir(1.0, "km", "m"))
```
Beklenen çıktı: `1000.0`
- Alıştırma 1: `0.0` Celsius kaç Kelvin'dir? Cevap: `273.15`
- Alıştırma 2: `1.0` KB kaç bayttır? Cevap: `1024.0`