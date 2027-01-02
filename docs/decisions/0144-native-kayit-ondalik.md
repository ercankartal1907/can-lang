# 0144 — x86'da kayıt, ondalık sayı ve metinden sayı

Status: accepted

Sorun: 0140'tan sonra native derleyici kayıtları, ondalık sayıları ve `tam_dene`yi hâlâ reddediyordu; oyunların ve `std/` kütüphanelerinin çoğu bunları kullanır.

Karar:
- Kayıt, 0140'taki sayılan bloktur: alan başına 8 bayt, başlıksız. Tür tanımı alan sayısını ve alanların yazılışını taşır; yazdırma, eşitlik, kopyalama ve geri verme aynı yollardan geçer. Kimsenin tutmadığı kayıt yerinde değişir.
- `tam_dene` ve `tam_sayı(metin)`: Python'un `int` kuralları (işaret, `_`, her yazının rakamları, boşluklar, en çok 128 karakter). Rakam ve boşluk tablosu derleme anında bu Python'dan okunur.
- Ondalık sayı 8 baytlık yuvada duran double'dır. Dört işlem ve tam sayıdan dönüşüm SSE2 ile yapılır. Karşılaştırma ve tam sayıya dönüşüm bitler üzerindedir.
- Ondalıktan metne en kısa doğru yazılış (Python `repr`), metinden ondalığa en yakın double. İkisi de 1664 bitlik tam sayılarla kesin hesaplanır (`can/native/x86_float.py`).
- Çıplak makinede başlangıçta SSE açılır. Kesme gelirse yazmaçlar karışmasın diye her işlem kesmeler kapalıyken yapılır.
- Parçalar yalnızca kullanan programa eklenir.

Sınırlar: metin ve ondalık dönüşümünün çalışma alanı tektir: kesmeyle bölünen iki görev aynı anda ondalık yazdırırsa sonuç karışabilir (`küçük_harf` ve liste yazdırma da böyledir). Kapanış, `büyük_harf`, `kırp`, `içerir`, `başlar` ve dosya/girdi native'de yok. Metinler geri verilmez. Gerçek donanımda denenmedi.

Test: `tests/test_x86_yapilar.py` (rastgele programlarda VM ile aynı çıktı ve sıfır sızıntı; rastgele bit dizileri, komşu iki sayının tam ortası, en küçük ve en büyük sayılar), `tests/test_os_kodlama.py` (v86'da açılan çekirdekte).
