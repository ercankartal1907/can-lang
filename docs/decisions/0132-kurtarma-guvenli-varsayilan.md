# 0132 — Kurtarma sorusunda güvenli varsayılan

Status: accepted

Gerçek Tk denemesi: kurtarma sorusunda "Sil" odaklı ve turuncuydu; dalgınlıkla boşluğa basan kişi kurtarılan metni kaybedebilirdi.

Karar: `evet_hayir` artık `varsayilan` ("evet"/"hayir") ve `kapat` (pencere çarpı/Esc dönüşü) alır. Kurtarma sorusu `varsayilan="evet"`, `kapat=None`: odak ve vurgu "Geri yükle"de; çarpı/Esc hiçbir şey silmez. Kaydedilmemiş değişiklik soruları eskisi gibi güvenli seçeneği (Hayır/Vazgeç) varsayar.
