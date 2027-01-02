# 0138 — Gemini taslağı standart kütüphaneler (14 modül + yılan örneği)

Status: accepted

Karar: çino'nun Gemini'ye yazdırdığı modüller CAN'da gerçekten çalıştırılıp düzeltilerek `can/stdlib/` altına alındı: dogrusal, oyun_fizik, ml, sinir, metin_ai, renk, yapi, oyun_efekt, oyun_animasyon, oyun_harita, oyun_yol, bicim, desen, kodlama; ayrıca `examples/ornek_yilan.can`. Gemini testleri "çalıştırılmadı" diyordu; hepsi `tests/test_stdlib_gemini.py` içinde (modül başına tek program, çıktı satır satır) çalışır hale getirildi.

Düzeltmeler: eksik kalan kod tamamlandı (sinir_egit_adim geri yayılım, metin_ai_jaccard/levenshtein sonu, renk HSV sonu ve karıştır/aç/koyulaştır/gradyan); `liste_ekle` döngüleri (O(n²)) önceden ayrılmış listeye çevrildi; bool çıktısı `True/False` (Gemini "doğru/yanlış" bekliyordu); `oyun_fizik_sekme` -0.0 vermez; `bicim_ondalik(-0.001, 2)` "-0.00" vermez; `desen_eslesir_mi` `*` sonrası geri izlemeyle tam eşleşme arar ("aba" ~ "*a"), q/w/x harfleri eklendi; `kodlama` UTF-8 baytlarıyla çalışır (Türkçe harf "?" olmaz) ve `bit_özel` kullanır; `oy_astar_yol` açık kümeyi ayrı listede tutar (her adımda tüm ızgara taranmaz); `oyun_efekt` işlevleri parametre listesini kopyalayıp günceller; `ornek_yilan` tersine dönüş kontrolü son hareket yönüne bakar; modüllerin `std/matematik`/`metin` içe aktarmaları eklendi. Testlerdeki `oy_hucre_koy(h, 1, 1, 1)` hatası düzeltildi.

Sınırlar: kodlama/CRC kriptografik değildir. VM işlem bütçesi büyük döngülerde (ör. 31x31 labirentte BFS) aşılabilir; desen özyinelemesi çok uzun metinde sınırlıdır. Aynı harita biçimi oyun_yol ve oyun_harita arasında paylaşılır (indis y*genislik+x).
