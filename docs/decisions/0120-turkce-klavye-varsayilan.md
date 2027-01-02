# 0120 — Türkçe Q varsayılan düzen (masaüstü kalıbı)

Status: accepted (2.14.0)

Kullanıcının klavyesi Türkçe Q; 2.13.1'in `klavyetr` düzeni, açılışta masaüstü imajında (`ana_gui.can`) varsayılan yapıldı. Metin kabuğu denemeleri (`ana.can`, testler) US olarak kalır, çünkü emülatör testleri karakterleri US konumlarıyla yazar. `klavyeus` ile US'e dönülür. Menüden komut başlatan klavye enjeksiyonu artık etkin düzene göre arar, gerekirse Shift ile (büyük harf ve `/` gibi), bu yüzden düzen değişince bozulmaz. Neden sorunun asıl kaynağı hâlâ doğrulanmadı; `tus` çıktısı bekleniyor.
