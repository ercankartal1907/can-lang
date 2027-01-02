# 0146 — Kısa yazımlar

Status: accepted

Sorun: günlük yazımda en çok yer tutan kalıpların kısa hâli yoktu: `x = x + 1`, iç içe `değilse eğer` (her biri ayrı `son` ister), sayaçlı `iken`, `"Puan: " + metin_yap(p)`.

Karar (hepsi ayrıştırıcıda bilinen deyimlere açılır, motorlar değişmez):
- `x += v`, `-=`, `*=`, `/=`, `//=`, `%=`. Hedef `l[i]`, `k.x`, `l[i].x` da olabilir; indeks bir kez hesaplanır.
- `yoksa eğer koşul` (ya da `elif koşul`): zincirin tamamı tek `son` ile biter. `değilse eğer` eskisi gibi iki `son` ister.
- `her i içinde a:b` ve `a:b:adım`: b dahil değil. a ve b bir kez hesaplanır, liste oluşmaz. Adım sıfırdan farklı bir tam sayı sabitidir.
- `f"...{değer}..."`: değer `metin_yap` ile metne çevrilir. Süslü ayraç `{{` ve `}}`.
- `yazdır(a, b, c)`: aralarına boşluk koyup tek satır yazar.
- Studio'nun yardımcısı, tek başına duran `liste_ekle(l, x)` için uyarır (sonuç kayboluyordu).

Uyumluluk: bu yazımların hepsi önceden söz dizimi hatasıydı. `f`, `yoksa` ve `elif` ayrılmış sözcük değildir, değişken adı olarak kullanılabilir.

Test: `tests/test_yazim_kolayliklari.py` (bütün motorlar).
