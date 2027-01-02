# 0118 — Türkçe Q klavye düzeni ve `tus` tanılaması (2.13.1)

Status: accepted (2.13.1)

Kullanıcı Türkçe Q klavyeyle QEMU'da rakam, noktalama ve Türkçe karakter yazamadığını bildirdi (letters worked); v86'da masaüstündeki kabuk rakam ve noktalamayı yazıyor, yani neden QEMU/Windows tarafında. Karar: `klavyetr` ve `klavyeus` komutları (varsayılan US, durum 0x8A1940), Türkçe Q tabloları (NORMAL_TR, DEGISIMLI_TR, ALTGR_TR; ISO tuşu 0x56 = < > |; AltGr = tarama kodu 0x38 basılıyken). ı ğ ü ş ö ç yazı tipi CP437 olduğundan ASCII'ye indirgenir. `tus` komutu basılan tuşların ham tarama kodlarını gösterir; asıl neden bu çıktıyla anlaşılacak. Masaüstünün klavye enjeksiyonu (menüden komut başlatma) US'e döner, çünkü tabloyu US varsayar.
