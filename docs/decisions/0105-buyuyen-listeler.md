# 0105: Büyüyen listeler: liste_yap ve ekle (2.8.0)

Status: accepted

## Sorun
Listeler sabit boyutluydu: `+` ile birleşmiyor, `[0] * n` yoktu. Çalışma sırasında boyutu belli olan bir liste (sayıların kareleri,
metni böl, süz) yazılamıyordu; kütüphane işlevleri bu yüzden sınırlıydı.

## Karar
İki yerleşik komut, iki yeni IR komutu (`list_fill`, `list_append`):
- `liste_yap(n, değer)` (`make_list`): n kopyadan liste. n eksi olamaz, en fazla 10 000 (MAX_COLLECTION_ITEMS).
- `liste_ekle(liste, değer)` (`append`): sonuna bir eleman eklenmiş yeni liste döndürür; listeler değer gibi davrandığı için
  özgün liste değişmez. Yazım: `xs = liste_ekle(xs, 4)`. Her ekleme O(n)'dir.
Tür kuralı rules.py'de tek yerde: eklenen değer liste eleman türünde olmalı. Yorumlayıcı, IR değerlendirici, VM ve .canbc
aynı `_list_grow` ve aynı kuralı kullanır; bayt kodunda `LGROW` komutu vardır ve bozuk komut yüklenirken reddedilir.

## Sonuç
Kütüphane artık ayir/birlestir/liste_araligi gibi işlevleri sunar. Sınırlar: WASM ve yerel x86 arka uçları bu komutları henüz
desteklemez ve açık bir hata verir; işletim sistemi içindeki yorumlayıcı değişmedi.
