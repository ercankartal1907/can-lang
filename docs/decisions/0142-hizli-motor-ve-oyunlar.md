# 0142 — VM'in hızlı yolu ve pencerede açılan örnek oyunlar

Status: accepted

Sorun: `examples/ornek_uzay.can` bir adımda 4 saniye sürüyor, dokuzuncu olayda "İşlem bütçesi aşıldı." ile duruyordu (zamanlayıcısı 70 ms). Diğer oyunlar adım başına 0,3–0,9 saniyeydi. Ayrıca sekiz `ornek_*.can` programının hiçbiri `can pencere` ile açılmıyordu.

Ölçüm: süre iki yere gidiyordu. VM her küçük bytecode adımını tek tek okuyor. `std/oyun.can` her okuma ve yazmada bütün durum metnini parçalara ayırıyor, `std/metin.can` bunu her harf için ayrı bir işlev çağrısıyla yapıyordu.

Karar:
- `can/pycode.py`: doğrulanmış IR'dan gelen işlev ilk çağrıldığında bir Python işlevine çevrilir. Çıktı, hata metni ve adım sayısı bytecode döngüsüyle aynıdır; adım bütçesi ve çağrı derinliği aynen geçerlidir. Çevrilemeyen işlev döngüde kalır, iki tür birbirini çağırabilir. `.canbc` dosyasından okunan bytecode eskisi gibi döngüde çalışır. `VM(..., fast=False)` hızlı yolu kapatır.
- Kaynaktaki hiçbir metin koda dönüşmez: adlar yuva numarasıdır, değerler `repr` ile yazılır.
- `kes`, `metin_ara`, `ayir` ve `oyun_al` metni bir kez okur. Sonuçları eskisiyle aynıdır (yalnızca adım sayısı azaldı).
- `can pencere` ve Studio tek işlevli biçimi de açar: `arayuz` yoksa `olay` görünümü ve `DURUM:` ile başlayan son satırda yeni durumu verir; ilk görünüm programın kendi çıktısıdır.
- `ornek_uzay.can` ateş için `space` adını da kabul eder (Tk boşluk tuşunu böyle adlandırır; pencerede ateş edilemiyordu).

Bir olayın süresi (aynı makine, ortalama, `tik`):

| Oyun | önce | sonra |
|---|---|---|
| uzay | 3954 ms, 9. olayda duruyordu | 17 ms |
| zindan | 848 ms | 7 ms |
| tetris | 457 ms | 3 ms |
| platform | 334 ms | 2 ms |
| yılan | 312 ms | 2 ms |
| çiftlik | 104 ms | 2 ms |

Sınırlar: hata ile bütçe sonu iki denetim arasına düşerse hata bildirilir (döngü bütçeyi bildirebilirdi). İlk olay, çeviri yüzünden 15–35 ms sürer. `[]` döndüren işlevi olan dosya IR'a inmez ve yorumlayıcıda çalışır, orada hızlanma yoktur. Tk penceresi bu ortamda açılamadı.

Test: `tests/test_pycode.py` (rastgele programlar, her adım bütçesi, derinlik, hata sırası), `tests/test_pencere.py` (sekiz örnek). Ayrıca eski ve yeni kütüphaneyle beş oyunda 600'er rastgele olay oynandı: yanıtlar aynı.
