# CAN Studio (2.18.6)

`python -m can.studio` (Linux CAN OS'ta masaüstündeki CAN Studio).

- **Örnekler ▾**: 11 sıralı hazır program (merhaba'dan ok tuşlu oyuna). Açılınca dosyanın üstüne yazmaz; Kaydet ile kendi adınla kaydedersin.
- **Kütüphane paneli (solda)**: arama kutusuna yaz (ör. `csv`, `zar`, `çiz`), listeden seç, **çift tıkla** ya da "Koda ekle": gerekli `içe_aktar` satırı en üste, örnek çağrı imlecin olduğu yere gelir.
- **Renklendirme**: yorum, metin, sayı, anahtar sözcük, fonksiyon adı. Yazmayı bırakınca (300 ms) güncellenir; 3000 satırdan uzun dosyada kapanır.
- **Hata satırı**: program hata verirse hatalı satır kırmızı boyanır ve ekrana kaydırılır.
- **F5 / Çalıştır ▶**: normal program çıktı alanında çalışır; `istem()` bir girdi kutusu açar. `fn arayuz` ve `fn olay` olan program ayrı bir pencerede açılır (bkz. docs/pencere.md).
- **Yardımcı** kutusu: ne yapmak istediğini yaz ("oyun yap", "resim çiz", "pencere aç"), tarif/öneri verir.
- İzinler: ekrana yazma ve klavye girdisi hep açık; dosya ve ağ için "İzinler" düğmesi.

## Verini koruma (2.18.6)
- **Açılamayan dosya** editörü ve açık dosyayı değiştirmez (eskiden yol önce atanıp metin silindiği için sonraki Ctrl+S dosyayı boşaltabilirdi).
- **Kaydedilmemiş değişiklik** varsa Yeni, Aç, Örnekler ve pencereyi kapatma önce sorar: Kaydet / Kaydetme / Vazgeç.
- **Kaydetme atomiktir**: önce aynı klasörde geçici dosyaya yazılıp diske zorlanır, sonra yer değiştirilir; elektrik gitse eski dosya sağlam kalır, dosya izinleri korunur. Dosya sen açtıktan sonra başka yerde değişmişse ya da silinmişse sorar. Özel ACL ve sabit bağlantılar yeni dosyada korunmayabilir.
- **Otomatik kurtarma**: kaydedilmemiş metin 30 saniyede bir (yalnızca değiştiyse) `~/.local/state/can-studio/` altına yazılır; kaydedince ya da kapatınca silinir. Çökme/zorla kapatma sonrası Studio açılınca "Geri yüklensin mi?" diye sorar.
- **Ctrl+G** satıra git, **F6** programı denetle (çalıştırmadan), **F5** çalıştır.
- Kütüphane: `std/sayi.can` — `ikili_ara(liste, sayi)` (sıralı listede hızlı arama), `alt_sinir`, `sirali_icinde_mi`; örnek 12.
