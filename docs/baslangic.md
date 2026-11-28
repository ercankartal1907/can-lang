# CAN'e başlangıç

Bu rehberdeki her örnek gerçekten çalışır; testler her birinin altındaki çıktıyı kontrol eder.

Çalıştırmak için bir dosya yaz (ör. `ornek.can`) ve şunu çalıştır:

```
python -m can ornek.can
```

## 1. Merhaba

```can
yazdır("Merhaba dünya")
```

```text
Merhaba dünya
```

## 2. Değişkenler ve işlemler

```can
let elma = 3
let armut = 4
yazdır(elma + armut)
yazdır(elma * armut)
```

```text
7
12
```

Tam sayılar (`tam`) ve ondalıklar (`ondalık`) arasında otomatik dönüşüm yok. ikisini karıştırmak için açıkça çevir:

```can
yazdır(ondalık_sayı(3) + 0.5)
```

```text
3.5
```

## 3. Koşullar

```can
let yas = 17
eğer yas >= 18
    yazdır("yetişkin")
değilse
    yazdır("çocuk")
son
```

```text
çocuk
```

## 4. Döngüler

```can
let i = 1
iken i <= 3
    yazdır(i)
    i = i + 1
son
```

```text
1
2
3
```

Bir listenin her elemanı için:

```can
for meyve içinde ["elma", "armut"]
    yazdır(meyve)
end
```

```text
elma
armut
```

## 5. Fonksiyonlar

```can
fn topla(a: tam, b: tam): tam
    döndür a + b
son

yazdır(topla(2, 5))
```

```text
7
```

## 6. Listeler ve metinler

```can
let sayilar = [10, 20, 30]
yazdır(uzunluk(sayilar))
yazdır(sayilar[1])
let kelime = "kalem"
yazdır(kelime[0])
```

```text
3
20
k
```

## 7. Anonim fonksiyonlar

Bir fonksiyonu değer olarak saklayabilir, başka bir fonksiyona verebilirsin:

```can
fn uygula(f: işlev(tam): tam, x: tam): tam
    döndür f(x)
son

let iki_kat = fn(x: tam): tam
    döndür x * 2
end

yazdır(uygula(iki_kat, 21))
```

```text
42
```

## 8. Dosya ve kullanıcı girdisi (izin gerekir)

Bu örnekler ek izin ister; komut satırında açıkça verilmelidir:

- `dosya_yaz`, `dosya_oku`: `--allow filesystem.write,filesystem.read`
- `satır_oku()`: `--allow console.read`

```can
let ad = satır_oku()
yazdır("Merhaba " + ad)
```

Çalıştırmak için: `python -m can ornek.can --allow console.read`

## 9. Kullanıcıdan girdi (izin gerekir)

Girdi okumak için komut satırında `--allow console.read` vermelisin. Aşağıdaki örneklerde "girdi" bloğu, kullanıcının yazdığı satırları gösterir.

Bir satır oku:

```can
let ad = satır_oku()
yazdır("Merhaba " + ad)
```

```input
Ada
```

```text
Merhaba Ada
```

Bir tam sayı oku (metin sayı değilse program durur):

```can
let sayi = tam_oku()
yazdır(sayi * 2)
```

```input
21
```

```text
42
```

Bir ondalık sayı oku:

```can
let fiyat = ondalık_oku()
yazdır(fiyat * 2.0)
```

```input
2.5
```

```text
5.0
```

Önce bir soru sor, cevabı aynı satırda al (`istem`; `console.write` ve `console.read` gerekir):

```can
let ad = istem("Adın: ")
yazdır("Merhaba " + ad)
```

```input
Ada
```

```text
Adın: Merhaba Ada
```

## 10. Hata ayıklama

Bir hata olduğunda CAN satır ve sütun numarasını gösterir. İlk bakacağın yer orasıdır.

Tür hatası: tam sayı ile metin toplanamaz.

```can
let a = 1
let b = "iki"
yazdır(a + b)
```

```error
3. satır, 8. sütun: '+': türler uyuşmuyor (int, text); açık dönüşüm kullanın (ondalık_sayı, tam_sayı).
```

Tanımsız değişken: bir ad kullanmadan önce tanımlamalısın.

```can
let x = 1
yazdır(y)
```

```error
2. satır, 8. sütun: Tanımsız değişken: y
```

Hatayı düzeltmek için: satırı oku, ad yazımını ve türleri kontrol et, gerekiyorsa `tam_sayı` ya da `metin_yap` gibi açık dönüşüm ekle.

## Hazır uygulamalar

`examples/uygulamalar/` klasöründe gerçek işler yapan dört küçük program var; her biri testte çalıştırılıyor:

- `faktoriyel.can`: kendini çağıran bir fonksiyon (`python -m can examples/uygulamalar/faktoriyel.can`)
- `hesap_makinesi.can`: iki sayı ve bir işlem okur (`--allow console.read`, girdi: `6`, `*`, `7`)
- `bosluk_say.can`: bir satırdaki kelimeleri sayar (`--allow console.read`)
- `not_defteri.can`: bir notu dosyaya yazar ve geri okur (`--allow filesystem.read,filesystem.write`)
- `fibonacci_say.can`: istenen sayıda Fibonacci sayısı yazar (`--allow console.read,console.write`, girdi: `8`)
- `not_derecesi.can`: bir puanı harf notuna çevirir (`--allow console.read,console.write`, girdi: `85`)
- `eposta_kontrol.can`: girilen metnin bir e-posta biçimi gibi görünüp görünmediğini kontrol eder (`--allow console.read,console.write`, girdi: `  ali@ornek.com  `)
- `harf_say.can`: bir kelimede belirli bir harfin kaç kez geçtiğini sayar (`--allow console.read,console.write`, girdi: `a`, `kalem`)
- `sifre_kontrol.can`: parolanın en az 8 karakter olup olmadığını söyler (`--allow console.read,console.write`, girdi: `abc`)
- `yas_hesapla.can`: doğum yılından yaşını hesaplar (`--allow console.read,console.write`, girdi: `1990`, `2026`)
- `bolusum.can`: bir tutarı kişilere eşit böler (`--allow console.read,console.write`, girdi: `100`, `4`)
- `kelime_ters.can`: girdiğin kelimeyi tersten yazar (`--allow console.read,console.write`, girdi: `kalem`)
- `asal_mi.can`: girdiğin sayının asal olup olmadığını söyler (`--allow console.read,console.write`, girdi: `9`)
- `sayi_toplam.can`: 0 girene kadar sayıları okur, toplamı yazar (`--allow console.read,console.write`, girdi: `5`, `3`, `0`)
- `palindrom.can`: girdiğin kelimenin ters okunuşunun aynı olup olmadığını söyler (`--allow console.read,console.write`, girdi: `kayak`)
- `sicaklik_donustur.can`: Celsius derecesini Fahrenheit'a çevirir (`--allow console.read,console.write`, girdi: `100`)
- `not_ortalamasi.can`: girilen notların ortalamasını hesaplar (`--allow console.read,console.write`, girdi: `2`, `80`, `90`)
- `sayi_tahmin.can`: gizli sayıyı tahmin etme oyunu; her tahminde "Daha büyük" ya da "Daha küçük" der (`--allow console.read,console.write`, girdi: `3`, `9`, `7`)

## Sınırlar

- arayüz, grafik, web ve ağ yok.
- dış kütüphane yok; yalnızca kendi dosyalarını içe aktarabilirsin.
- bir `.exe` üretmez; çalıştırmak için Python gerekir.
- hatalar satır ve sütun numarasıyla gelir; ilk bakacağın yer orasıdır.
