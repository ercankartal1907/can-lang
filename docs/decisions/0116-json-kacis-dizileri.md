# 0116 — JSON kaçış dizileri

Status: accepted (2.12.1)

`json_coz_metin` artık `\r \b \f \/` ve ASCII `\uXXXX` kodlarını çözer. ASCII dışı `\u` kodları `?` olur: `kod_metin` yalnızca derlenen motorlarda (vm, native) çalıştığı için kütüphanede kullanılırsa yorumlayıcıda yükleme hatası verir. Geçersiz `\u12` olduğu gibi `u12` kalır.
