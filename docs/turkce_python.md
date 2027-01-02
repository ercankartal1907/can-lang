# Türkçe Python (`can py`)

Python'u Türkçe anahtar sözcük ve yerleşik adlarla yazıp çalıştır. Çeviri sadece adları değiştirir (metinlere ve yorumlara
dokunmaz, satır numaraları aynı kalır); sonuç düz Python'dur, Python'un **bütün kütüphaneleri** çalışır. Türkçe harfler
(ç ğ ı ö ş ü İ) ad olarak serbesttir: `çocuk_sayısı = 3`.

```
can py program.tpy            # çalıştır   (can program.tpy de olur)
can py program.tpy --goster   # çevrilen Python'u yazdır
```
CAN Studio'da dosya `.tpy` olarak kaydedilince Çalıştır (F5) Türkçe Python olarak çalışır (ayrı süreç, 30 sn sınır, `girdi()` yok).

**Önemli:** bu CAN'ın izin sistemi değildir. Program normal Python gibi dosya/ağ erişebilir; tanımadığın kodu çalıştırma.

## Sözcükler
CAN'la aynı olanlar: `eğer`, `değilse`(else), `iken`, `her … içinde`, `kır`, `devam`, `döndür`, `fonksiyon`, `ve`, `veya`, `değil`,
`doğru`, `yanlış`, `boş`, `içe_aktar`, `yazdır`. Python'a özgü: `değilse_eğer`/`yoksa_eğer` (elif), `yoksa` (else), `geç` (pass), `sınıf`,
`isimsiz` (lambda), `şuradan … içe_aktar … olarak`, `dene`/`hata_olursa`/`sonunda`/`fırlat`, `ile` (with), `genel`, `ver` (yield), `doğrula`, `sil`.

Yerleşikler: `girdi uzunluk aralık tam_sayı ondalık_sayı metin liste sözlük küme demet toplam en_küçük en_büyük mutlak yuvarla sırala ters numaralandır eşle harita süz tür aç hepsi herhangi`.
Hatalar: `Hata SıfıraBölmeHatası DeğerHatası TürHatası İndeksHatası AnahtarHatası DosyaBulunamadıHatası AdHatası NitelikHatası`.
Yöntemler (noktadan sonra): `ekle genişlet sırala böl birleştir büyük_harf küçük_harf kırp değiştir başlar biter anahtarlar değerler öğeler oku yaz kapat`.
Modüller: `matematik rastgele zaman sistem işletim tarihsaat yol kayıtlar düzenli koleksiyonlar` (+ `kök taban tavan uyu`).

Kendi tanımladığın ad (değişken, parametre, `fonksiyon` adı) çevrilmez: `liste = [3, 1]` ya da `fonksiyon ekle(a, b)` güvenle yazılır.
Çevrilmeyen her Python adı olduğu gibi çalışır (`print`, `len` da yazabilirsin). Hata mesajları Türkçe verilir: `HATA: SıfıraBölmeHatası (satır 2): division by zero`.

Örnek: `examples/turkce_python/ornek.tpy`. Başka diller (JavaScript vb.) ileride aynı yöntemle eklenebilir.

## Kütüphaneler ve komut listesi
```
can py kur <paket> [modül_adı]   # pip ile kurar, ardından komut listesini gösterir
can py kutuphane <modül>         # kurulu bir kütüphanenin bütün komutları
```
Liste kütüphanenin kendisinden üretilir (özgün ad, imza, tür, ilk satır açıklama; açıklama kütüphanenin dilinde, yani çoğunlukla İngilizce).
"Türkçe:" sütunu yalnızca bilinen karşılıklardan gelir (yerleşik tablo + kendi sözlüğün); **otomatik çeviri uydurulmaz**, karşılığı yoksa `—` görünür.
Özgün İngilizce adlar her zaman çalışır. Kendi karşılıklarını `~/.can/turkpy/sozluk.json` dosyasına yaz:
`{"kosinüs": "cos", "çiz": "plot"}` — ardından `matematik.kosinüs(0)` çalışır. Not: listeyi çıkarmak modülü içe aktarır, yani kütüphanenin kodunu çalıştırır.
