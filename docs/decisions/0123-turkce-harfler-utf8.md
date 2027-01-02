# 0123 — Türkçe harfler: UTF-8 giriş, CP857 hücre kodu (2.15.0)

Status: accepted (2.15.0)

2.14.1 ile `bellek_metin` geçerli UTF-8'i kabul ediyor. Klavye Türkçe düzende ç Ç ö Ö ü Ü ğ Ğ ı İ ş Ş için 0x300 + dizin kodu döndürür; kabuk satırı iki baytlık UTF-8'i arabelleğe yazar (geri silme iki baytı birlikte siler). Ekran sürücüsü (`ekran_harf`) UTF-8'i çözer ve hücreye CP857 kodunu yazar; masaüstünde `gui_font_tr()` ROM yazı tipinde eksik ı İ ğ Ğ ş Ş glifleri türetir (ç ü ö Ç Ü Ö ROM'da var). Seri çıkış ham UTF-8 baytlarını gönderir. Kapsam dışı: tam ekran düzenleyici ve not defteri (bayt = hücre varsayar), metin kipinde (masaüstüsüz) yazı tipi ROM'dur, ı İ ğ Ğ ş Ş yanlış glifle görünür. Tabloları `kernel/utf8tr.can` tutar.
