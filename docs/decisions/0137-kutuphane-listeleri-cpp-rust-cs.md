# 0137 — C++, Rust, C# kütüphane komut listeleri

Status: accepted

Karar: `can/turkkut.py`. Python'daki gibi listeyi kütüphanenin kendisinden üretir ama dil başına kaynak farklı: C++ başlık taraması (yaklaşık, ayrıştırıcı yok), Rust `pub` + `///` belge satırları, C# XML belge dosyası. Türkçe sütunu yalnızca bilinen karşılıklardan; uydurma çeviri yok. C++ `kur` sistem paketi olduğu için komutu yazar, kendisi sudo çalıştırmaz. Sınır: C++ std başlıkları için tam doğruluk gerçek bir C++ ayrıştırıcısı (clang) ister; şimdilik yaklaşık ve belgelendi.
