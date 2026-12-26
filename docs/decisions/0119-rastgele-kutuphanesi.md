# 0119 — std/rastgele.can

Status: accepted (2.13.2)

Yerleşik rastgele işlevi eklenmedi (yeni op = beş motor değişikliği). `std/rastgele.can` tohum taşıyan bir LCG'dir: rastgele_sonraki, rastgele_aralik, rastgele_karistir, rastgele_sec. Aynı tohum aynı sonucu verir (test edilebilir); gerçek rastgelelik için tohum `simdi()` ile verilir. Güvenlik amaçlı değildir. Her iki motorda aynı sonucu verir.
