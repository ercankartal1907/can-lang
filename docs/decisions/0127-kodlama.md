# 0127 — Metin kodlama ve yorumlayıcıda bayt işlevleri (2.19.1)

Status: accepted (2.19.1)

`bayt_al`, `bayt_say` ve `kod_metin` donanıma dokunmaz, ama yorumlayıcı onları donanım işlevleriyle birlikte reddediyordu. Artık yorumlayıcı da VM ile aynı sonucu ve aynı hata metnini verir. Bellek, port ve işlemci işlevleri yorumlayıcıda kapalı kalır.

`std/kodlama.can` bu işlevlerle metnin UTF-8 baytlarını kodlar. Çözücü aşırı uzun kodlamaları, vekil çiftleri, eksik baytları ve U+10FFFF üstünü reddeder. Base64 standart alfabe ve zorunlu `=` dolgusu kullanır; dolgu bitleri sıfır olmalıdır. CRC-32, Python `zlib.crc32` ile aynıdır.
