# 0130 — Studio'yu büyütme ve çizim/oyun kütüphaneleri (2.18.4)

Status: accepted (2.18.4)

- **pencere**: `tuval` (çizim komutları metin olarak: dikdortgen, daire, cizgi, yazi; boyut 10..1000, ≤2000 komut, renk adı ya da #rrggbb, sayılar ±10000), `zaman` (50..10000 ms, olay `tik`), `klavye` (olay `tus`). Tuvale tıklama `olay(ad, x, y)`. Komutlar ayrıştırıcıda doğrulanır (Tk'ye bozuk veri gitmez). Tk ön yüzü öğeler aynı kaldıkça pencereyi yeniden kurmaz, yalnızca yazı/tuval günceller ve tek zamanlayıcı döngüsü kullanır (titreme ve bellek harcaması olmasın).
- **Hız**: her olayda programı baştan derlemek ~50 ms idi; iki program (arayuz/olay çağıran) bir kez derlenir, olay bilgileri `satır_oku()` ile okuyucudan gelir (kaynağa gömülmez), derlenmiş kod yeniden çalışır. Sonuç (bu kutuda): olay+çizim ~100 ms → ~30 ms. Bedeli: pencere programları `console.read` alır (okuyucu yalnızca olay bilgilerine bağlı, gerçek klavyeye değil). VM dışına çıkan program yorumlayıcıya düşer (eski hız).
- **std/cizim.can, std/oyun.can**: komut üreticileri; oyun durumu `k=v;k2=v2` metni.
- **Studio**: kütüphane gezgini (yardimci.KUTUPHANE'den, 170+ öğe, arama, çift tıkla ekle), renklendirme (lexer regex'i, 300 ms geciktirme, ≤3000 satır), hata satırı işareti, pencere programlarını Toplevel olarak açma. Mantığın hepsi `studio_core`'da, testli; Tk gövdesi sahte tkinter ile duman testinden geçer, gerçek ekranda denenmedi.
- **Ölçüm** (sandbox, Tk hariç): `studio_core` içe aktarma maks. RSS 17.68 → 17.72 MB (+~40 KB); 676 satırlık dosyayı renklendirme 11 ms, tepe 145 KB; `pencere` olayı yukarıdaki gibi.
- Pencere programı çalışma zamanı hataları artık `CANError` olur (pencere çökmez, hata ekranda görünür).
