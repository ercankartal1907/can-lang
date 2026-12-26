# 0121 — bellek_metin UTF-8 okur

Status: accepted (2.14.1)

`bellek_metin(adres, bayt_sayisi)` artık ASCII ile sınırlı değil: baytlar geçerli UTF-8 olmalı (aşırı uzun kodlamalar, vekil çiftler ve U+10FFFF üstü reddedilir). Sayı BAYT sayısıdır; `uzunluk()` karakter sayısını verir (`ışğ` = 6 bayt, 3 karakter). VM `bytes.decode("utf-8")` kullanır; x86 arka ucu aynı kuralları `__mem_text` içinde elle denetler ve karakter sayısını metin başlığına yazar. Geçersiz dizi `Bellek metni UTF-8 olmalı.` hatası verir (iki motorda aynı). Gerekçe: CAN OS ekrana Türkçe harf çizerken çekirdek metnini bayt bayt çözebilsin (`bayt_al`, `bayt_say`, `kod_metin` zaten UTF-8 idi). Test: tests/test_hardware.py::test_text_from_memory_is_utf8.
