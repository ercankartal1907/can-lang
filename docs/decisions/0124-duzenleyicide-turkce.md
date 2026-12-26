# 0124 — Düzenleyicide Türkçe harfler (2.16.0)

Status: accepted (2.16.0)

`edit` artık UTF-8 uyumlu: Türkçe iki baytlık harfler (öncü 0xC3..0xC5 + devam 0x80..0xBF) tek karakter sayılır. Çizimde `tr_hucre` ile hücre koduna çevrilir (masaüstü yazı tipinde ı İ ğ Ğ ş Ş glifleri var), sütun karakter sayısıyla hesaplanır, sol/sağ ok, Backspace ve Del harfi bütün olarak taşır/siler, yukarı/aşağı konumu harf başına hizalar, Türkçe klavye kodu (0x300 + dizin) iki bayt olarak eklenir. Sorgu satırları (ara, satıra git) ve not defteri hâlâ ASCII. Durum satırındaki bayt sayısı bayt olarak kalır.
