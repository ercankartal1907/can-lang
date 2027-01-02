# 0140 — Native derleyicide liste, sözlük, sonuç, `metin[i]`, `biter`, `küçük_harf`

Status: accepted

Sorun: `std/kodlama.can` (hex, Base64, CRC-32) VM'de çalışıyor, native derlemede ve bu yüzden CAN OS çekirdeğinde derlenmiyordu. Eksik olanlar: sözlük, sonuç, `metin[i]`, `biter`, `küçük_harf`; 2.18.14'ten beri kütüphane liste de kullanıyor.

Karar: Bu işlemler x86 arka ucuna eklendi (`can/native/x86_heap.py`). Çıktı ve hata metinleri VM ile aynıdır.
- Liste, sözlük ve sonuç referans sayılı bloklardır (WASM'daki 0029 kuralları). Canlılık çözümlemesi `wasm.py`'den `can/native/liveness.py`'ye taşındı, iki arka uç aynı kodu kullanır. Son sahibi giden blok, boyunun boş listesine döner; tek sahibi olan liste/sözlük yerinde değişir, paylaşılan kopyalanır (değer anlamı korunur).
- Metin eskisi gibi kalır: ayrılır, geri verilmez. `metin[i]` ASCII karakterde hiç bellek ayırmaz (hazır tablo), diğerlerinde 16 bayt ayırır.
- Çalışma zamanının yalnızca kullanılan parçaları eklenir. Bu işlemleri kullanmayan programın (CAN OS çekirdeği) çıktısı bayt bayt aynıdır.
- `küçük_harf` ve metin kaçışları için Unicode tabloları derleme sırasında VM'in kendi işlevlerinden üretilir.
- Programın ulaşmadığı işlevler (içe aktarılan kütüphanenin geri kalanı) desteklenmeyen bir şey kullanıyorsa dışarıda bırakılır; ulaşılan işlevde hata eskisi gibi verilir.
- Çekirdekteki `sinirla` (fare) `fare_sinirla` oldu: `std/matematik.can` ile aynı adı taşıdığından `std/kodlama.can` çekirdeğe bağlanamıyordu.

Sınırlar:
- Native'de hâlâ yok: ondalık sayılar, kayıtlar, işlev değerleri, `tam_dene`, `büyük_harf`, `kırp`, `içerir`, `başlar`, metinden sayıya dönüşüm.
- Çekirdekte üretilen kodun yığını 4 MB'tır ve metin geri verilmez; uzun süre metin üreten kod bunu doldurur ("Bellek sınırı aşıldı.").
- Blok ayırma kesmeye karşı korunmaz (metin ayırma gibi): kesme işleyicisi ve öncelikli görevler liste, sözlük, sonuç üretmemeli.
- `std/kodlama.can` yorumlayıcıda (`--engine interp`) ve WASM'da eskisi gibi çalışmaz: `bayt_say`, `bayt_al`, `kod_metin` orada yok.
- CAN OS'un içindeki dil (`calistir`) ayrı bir yorumlayıcıdır, bu değişiklikle büyümedi.

Test: `tests/test_x86_yapilar.py` (VM ile birebir; rastgele programlar ve bellek sızıntısı denetimi; hex/Base64/CRC-32 Python'un `binascii`, `base64`, `zlib` çıktılarına karşı) ve `tests/test_os_kodlama.py` (aynı kütüphane CAN OS çekirdeğinde, v86'da). Gerçek donanımda denenmedi.
