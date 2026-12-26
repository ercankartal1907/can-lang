# 0104: Akıllı yardımcı ve standart kütüphane (2.7.0)

Status: accepted

## Sorun
CAN'de matematik, metin ve liste işleri için hazır komut azdı; her program aynı küçük işlevleri yeniden yazıyordu.
Ne yazacağını bilmeyen biri hangi komutun işe yarayacağını bulamıyordu.

## Karar
1. `can/stdlib/` altında CAN ile yazılmış üç kütüphane: `std/matematik.can`, `std/metin.can`, `std/liste.can`
   (42 işlev). `içe_aktar "std/…"` bunları bulur; yol paketin içinde kalır (`..` ve alt klasör yok). Yeni yerleşik
   komut eklenmedi: kütüphaneler yorumlayıcıda ve VM'de aynı çıktıyı verir (testle doğrulanır) ve dil çekirdeğine dokunmaz.
2. `can/yardimci.py` çevrimdışı yardımcı: niyet anlama (Türkçe/İngilizce, ek ve yazım toleranslı puanlama), tarifler
   (çalışan hazır programlar), tamamlama, program kontrolü (yazım hatası → "bunu mu demek istedin", eksik `içe_aktar`,
   eksik `--allow`).
3. Komutlar: `can oner "…"` (ya da `can ne …`), `can yardim --hepsi`, `can tamamla ön`, `can kontrol dosya.can`;
   `can>` isteminde `?istek`.
4. İsteğe bağlı yapay zeka: `can yardim --ai "soru"` ya da `?ai soru`. Yalnızca kullanıcı bu bayrağı verirse ve
   `ANTHROPIC_API_KEY` tanımlıysa ağa çıkar; soru ve kısa bir CAN başvurusu gönderilir, program dosyaları gönderilmez.
   Anahtar yoksa ya da ağ hatası olursa çevrimdışı öneriye düşer.

## Sonuç
Tüm tarifler ve kütüphane örnekleri testte çalıştırılır; kütüphaneye eklenen her işlevin yardımcıya da eklenmesi testle zorunlu.
Sınırlar: listeler sabit boyutlu olduğu için kütüphane yalnız `liste[tam]` ile çalışır; ondalık ve metin listeleri sonraki sürüm.
