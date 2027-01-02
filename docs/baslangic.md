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

Sayarak dönmek için `0:5` (5 dahil değil; `10:0:-1` geri sayar). İkiden çok seçenekte `yoksa eğer` kullan, hepsine tek `son` yeter. `f"..."` içindeki `{...}` yerine değeri yazılır, `x += 1` ise `x = x + 1` demektir:

```can
let toplam = 0
her i içinde 1:4
    toplam += i * 10
    eğer toplam < 20
        yazdır(f"{i}. tur: az, {toplam}")
    yoksa eğer toplam < 40
        yazdır(f"{i}. tur: orta, {toplam}")
    değilse
        yazdır("çok:", toplam)
    son
son
```

```text
1. tur: az, 10
2. tur: orta, 30
çok: 60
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

## 11. Kayıtlar

Birbirine ait değerleri tek bir türde toplamak için `kayıt` kullan. Alanlar tek tek, `ad: tür` biçiminde yazılır. Kaydı kayıt adıyla, alanları sırayla vererek yaparsın; bir alanı nokta ile okur ve yine nokta ile değiştirirsin. Kayıtlar listeler gibi değer olarak davranır: kopyayı değiştirmek aslını değiştirmez.

```can
kayıt Nokta
    x: tam
    y: tam
son
değişken p = Nokta(3, 4)
değişken q = p
q.x = 10
yazdır(p.x)
yazdır(q.x)
yazdır(q)
```

```text
3
10
Nokta(x: 10, y: 4)
```

Alan türü `tam`, `ondalık`, `mantıksal`, `metin`, bunların `liste[...]` hâli ya da dosyada daha önce tanımlanmış başka bir kayıt olabilir. Kayıt listesi (`liste[Nokta]`) henüz yok. Ayrıntılar: `docs/decisions/0019-records.md`.

## 12. Hata değerleri

Bir iş başarısız olabiliyorsa programı durdurmak yerine `sonuç[T]` döndür. `tamam(x)` başarılı, `hata("neden")` başarısız bir sonuç yapar; `başarılı(r)` bakar, `değer(r)` değeri, `hata_metni(r)` nedeni verir. `tam_dene("12")` ve `ondalık_dene("1.5")` metni sayıya çevirmeyi dener, olmazsa program durmaz, başarısız sonuç döner.

```can
fonksiyon ters(x: ondalık): sonuç[ondalık]
    eğer x == 0.0
        döndür hata("sıfıra bölme")
    son
    döndür tamam(1.0 / x)
son
yazdır(ters(4.0))
yazdır(ters(0.0))
yazdır(tam_dene("abc"))
```

```text
tamam(0.25)
hata('sıfıra bölme')
hata('Tam sayıya dönüştürülemedi.')
```

`değer` başarısız bir sonuca uygulanırsa program durur; önce `başarılı` ile bak. `hata(...)` türünü bulunduğu yerden alır: `döndür`, türü yazılmış bir `değişken`, atama ya da bir fonksiyonun argümanı. Ayrıntılar: `docs/decisions/0020-result-values.md`.

## 13. Sabit genişlikli tam sayılar ve baytlar

`tam` her zaman 64 bit işaretlidir. Tam genişlik gerektiğinde `u8`, `u16`, `u32` (işaretsiz) ve `i8`, `i16`, `i32` (işaretli) kullan; bayt dizisi `liste[u8]`dir. `u8(x)` dönüştürür ve sığmıyorsa program durur; `tam_sayı(x)` geri `tam` yapar. Türler asla kendiliğinden karışmaz, toplama, çıkarma, çarpma ve `%` aynı genişlikte olmalı, sonuç sığmazsa program durur. Bit işlemleri işlev olarak gelir: `bit_ve`, `bit_veya`, `bit_özel`, `bit_değil`, `sola_kaydır`, `sağa_kaydır`.

```can
değişken a: u8 = u8(200)
yazdır(bit_ve(a, u8(15)))
yazdır(sola_kaydır(a, 1))
yazdır(tam_sayı(a) * 1000)
yazdır(tür(a))
```

```text
8
144
200000
u8
```

`200 + 100` gibi bir toplam `u8` içinde sığmaz ve program durur; kaydırmada taşan bitler ise düşer. Ayrıntılar: `docs/decisions/0021-fixed-width-integers.md`.

## 14. Kayıt listeleri ve iç içe listeler

Bir listenin elemanı kayıt ya da başka bir liste olabilir: `liste[Nokta]`, `liste[liste[tam]]`. Bir listedeki bütün elemanlar aynı türde olmalı, iç listenin türü yazılmalıdır (`liste[liste]` olmaz). `l[i] = v` yeni bir liste üretir. `l[i][j] = v`, `l[i].x = v` ve `k.liste[i] = v` de yazılabilir (2.18.18).

```can
kayıt Nokta
    x: tam
    y: tam
son
değişken ps: liste[Nokta] = [Nokta(1, 2), Nokta(3, 4)]
değişken m: liste[liste[tam]] = [[1, 2], [3]]
ps[0] = Nokta(9, 9)
yazdır(ps)
yazdır(m[0][1])
```

```text
[Nokta(x: 9, y: 9), Nokta(x: 3, y: 4)]
2
```

Ayrıntılar: `docs/decisions/0022-lists-of-records-and-nested-lists.md`.

## 15. Sözlükler

`sözlük[K, V]` bir anahtardan değere giden tablodur. Anahtar `tam` ya da `metin`, değer sayı, metin, liste, kayıt ya da başka bir sözlük olabilir. `d[k]` okur (anahtar yoksa program durur), `d[k] = v` yeni bir sözlük üretir. `anahtar_var(d, k)`, `anahtarlar(d)`, `değerler(d)`, `anahtar_sil(d, k)` ve `uzunluk(d)` vardır. Boş sözlük `{}` türünü bulunduğu yerden alır, bu yüzden türü yazılmış bir `değişken` ya da `döndür` içinde kullan.

```can
değişken yaş: sözlük[metin, tam] = {"ali": 30, "ece": 25}
yaş["can"] = 7
yazdır(yaş)
yazdır(anahtar_var(yaş, "ece"))
yazdır(anahtarlar(yaş))
```

```text
{'ali': 30, 'ece': 25, 'can': 7}
True
['ali', 'ece', 'can']
```

Sözlükler liste gibi değerdir: `b = a` kopyalar, `==` sıraya bakmaz. Ayrıntılar: `docs/decisions/0023-maps.md`.

## 16. Modüller

`içe_aktar "geo.can"` başka bir dosyanın işlevlerini, kayıtlarını ve sabitlerini getirir. Sabit, değeri bir sabit değer (sayı, metin, mantıksal, ya da bunlardan oluşan liste/sözlük) olan üst düzey `değişken`dir. Kütüphane dosyasında başka üst düzey kod olamaz. Adı `_` ile başlayan her şey o dosyaya özeldir; başka bir dosya o adı hiç kullanamaz. Aynı ad iki dosyada tanımlanamaz.

```text
# geo.can
kayıt Nokta
    x: tam
    y: tam
son
fonksiyon _kare(n: tam): tam
    döndür n * n
son
fonksiyon uzaklık_kare(a: Nokta, b: Nokta): tam
    döndür _kare(a.x - b.x) + _kare(a.y - b.y)
son

# main.can
içe_aktar "geo.can"
yazdır(uzaklık_kare(Nokta(0, 0), Nokta(3, 4)))
```

Çıktı `25`. Kütüphane işlevleri kütüphane sabitlerini okuyamaz; sabitler ana programın kullanımı içindir. Ayrıntılar: `docs/decisions/0024-modules.md`, çalışan örnek: `examples/acceptance/moduller/`.

## 17. WASM motoru

Sayısal programlar WebAssembly'ye derlenip `node` ile çalışabilir: `python -m can program.can --engine wasm`.

```can
fonksiyon kare_topla(n: tam): tam
  değişken s: tam = 0
  değişken i: tam = 1
  while i <= n
    s = s + i * i
    i = i + 1
  son
  return s
son

yazdır(kare_topla(10))
yazdır(2.5 * 4.0)
```

```text
385
10.0
```

Desteklenen: `tam`, `ondalık`, `mantıksal`, sabit genişlikli tam sayılar, bunların listeleri (doğrusal bellekte; `l[i]`, `l[i] = v`, `uzunluk`), metin (`+`, `uzunluk`, karşılaştırmalar, `yazdır`, `metin[i]`, `içerir`, `başlar`, `biter`, `kırp`, `büyük_harf`, `küçük_harf`, sayıdan ve metinden dönüşümler: `metin_yap`, `tam_sayı`, `ondalık_sayı`), kayıtlar (alan okuma/yazma, iç içe, kayıt listeleri), iç içe listeler, döngü, koşul, fonksiyon çağrısı, `yazdır`. Sözlük ve sonuç da çalışır. Kayıt/liste/sözlük karşılaştırması, kapanışlar, liste/kayıt/sözlük için `metin_yap` ve dosya/girdi henüz yok; bunlar `--engine wasm` ile açık bir hatayla reddedilir. Taşma ve sıfıra bölme hataları VM'deki iletilerle aynıdır.

## Hazır uygulamalar

`examples/uygulamalar/` klasöründe gerçek işler yapan dört küçük program var; her biri testte çalıştırılıyor:

- `faktoriyel.can`: kendini çağıran bir fonksiyon (`python -m can examples/uygulamalar/faktoriyel.can`)
- `hesap_makinesi.can`: iki sayı ve bir işlem okur (`--allow console.read`, girdi: `6`, `*`, `7`)
- `bosluk_say.can`: bir satırdaki kelimeleri sayar (`--allow console.read`)
- `not_defteri.can`: bir notu dosyaya yazar ve geri okur (`--allow filesystem.read,filesystem.write`)
- `fibonacci_say.can`: istenen sayıda Fibonacci sayısı yazar (`--allow console.read,console.write`, girdi: `8`)
- `not_derecesi.can`: bir puanı harf notuna çevirir (`--allow console.read,console.write`, girdi: `85`)
- `carpim_tablosu.can`: girdiğin sayının 1'den 10'a çarpım tablosunu yazar (`--allow console.read,console.write`, girdi: `7`)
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
