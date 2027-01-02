# 0147 — x86'da kalan metin işlemleri ve dilim

Status: accepted

Sorun: native derleyici `büyük_harf`, `kırp`, `içerir` ve `başlar`ı reddediyordu. Dilim (0143) x86'da eleman eleman eklenerek yapılıyordu: native metinler geri verilmediği için n karakterlik bir metin dilimi n²/2 bayt bırakıyordu.

Karar (`can/native/x86_heap.py`):
- `büyük_harf`: önce ölçer, sonra yazar. Tablolar derleme anında bu Python'un Türkçe kurallı dönüşümünden çıkar; bir karakterin iki ya da üç karaktere döndüğü durumlar (ß → SS) ayrı tablodadır.
- `kırp`: Python'un boşluk saydığı bütün karakterler. Kırpılacak bir şey yoksa aynı metin döner.
- `içerir`, `başlar`: bayt karşılaştırması (UTF-8'de karakter sınırını bozmaz).
- `slice` x86'da artık kendi işlemidir: metin bir kez, liste tek blok hâlinde kopyalanır. WASM 0143'teki yardımcı işlevi kullanmayı sürdürür.

Sınırlar: native'de kapanış, dosya ve girdi yok; metinler hâlâ geri verilmez.

Test: `tests/test_x86_yapilar.py` (büyük harfi değişen bütün Unicode karakterleri, rastgele kırpma, arama ve dilimler, sızıntı sayacı), `tests/test_os_kodlama.py` (v86'daki çekirdek).
