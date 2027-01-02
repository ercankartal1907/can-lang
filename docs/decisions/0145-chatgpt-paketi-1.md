# 0145 — ChatGPT'nin yazdığı ilk paket

Status: accepted

Paket: 4 kütüphane (takvim, sayi_yazi, kume, ayar), 4 oyun (2048, mayin, tugla, hafiza), 4 pencereli program (yapilacaklar, kronometre, birim_cevir, takvim_goster). CAN 2.18.17 rehberiyle yazıldı, teslim denetleyicisinden geçti, kod okundu ve değiştirilmeden alındı.

Kurallar: takvim UTC saniyesiyle çalışır, ay eklerken gün hedef ayın son gününe iner. Roma rakamı 1..3999, geçersizde "" ya da 0 döner. Kümeler ilk görülme sırasını korur. Ayar metninde son tanım geçerlidir, yorumlar korunur, geçersiz yazma isteği metni değiştirmez.

Test: `tests/test_chatgpt.py`, beklenen değerler `tests/chatgpt/`. Kütüphaneler VM'de ve yorumlayıcıda aynı sonucu verir (2.18.18'in kısa devresi ve `//`si bir şeyi değiştirmedi). Ay tablosu Python'un `calendar`ıyla, Roma rakamları gidiş dönüşle karşılaştırılır. Pencereler senaryolarla ve rastgele olaylarla denenir; Tk penceresi bu ortamda açılamadı.
