# 0136 — Türkçe form/web uygulamaları, çağrı argümanı çevirisi, JS kütüphane listesi

Status: accepted

Karar: (1) `can/turkform.py` tkinter üzerine ince Türkçe katman, `can/turkweb.py` http.server üzerine (varsayılan yalnızca 127.0.0.1; yanıtlarda Türkçe HTML çevrilir). Çeviri yerine doğrudan Türkçe adlı API: tkinter'ın tamamını çevirmeye çalışmak yanlış/uydurma karşılıklar üretirdi. (2) turkpy: çağrı içindeki `ad=değer` artık kullanıcı atamasına sayılmaz (yoksa `metin=` yazan biri `metin(5)`'i bozardı); bunlar KWARG tablosuyla çevrilir. (3) `can js kur/kutuphane`: listeyi paketin kendisinden `require` ile çıkarır. (4) Studio form/web programlarını arka planda başlatır.

**Ek (2.18.13, gerçek Tk denemesi):** `can.turkform`/`can.turkweb` kullanan dosyalarda tkinter-türü argüman adları çevrilmez (turkform iki dili de kabul eder); `parametre()/form()` varsayılan olarak HTML-kaçışlıdır, ham değer ayrı metotla.
