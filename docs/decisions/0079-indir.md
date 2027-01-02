# 0079 — Programlar için ağ: indir()

Status: accepted (2.0.0)

OS içindeki dilde `indir(ad, yol)` yerleşiği: ağ sürücüsünün tek girişi `ag_indir` (ad çözme, TCP, GET) ile sayfayı alır ve başlıkları atıp gövdeyi metin olarak verir; en çok 64 KB. Hata olursa (kart yok, ad çözülemedi, bağlantı kurulamadı) hata 27. Kabuktaki `http` aynı girişi kullanır; sürücü artık konsola değil bir arabelleğe yazar. Örnek program `ornek/web`.

**Verified** in v86 only.
