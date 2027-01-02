# 0134 — Türkçe JavaScript ve HTML

Status: accepted

Bağlam: çino Python'dan sonra JS/HTML/three.js, C++, Rust, C#, form ve web uygulamalarını Türkçe yazmak istiyor.

Karar: `can/turkjs.py`: Python'daki gibi ad-düzeyi çeviri, ama JS için kendi tarayıcı (string, şablon `${}`, yorum, regex sezgisi) var; HTML/CSS ayrı kurallı. Sözcük listeleri tablo olarak durur, kullanıcı sözlüğü (`~/.can/turkpy/sozluk.json`) ortak. Çalıştırma dışarıdaki node/tarayıcı ile; ISO'ya paket eklenmez. Derleyici gerektiren diller (C++, Rust, C#) bir sonraki adım: aynı kalıp, kurulum istek üzerine.
