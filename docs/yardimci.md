# CAN yardımcısı ve standart kütüphane (2.8.0)

Ne yapacağını bilmiyorsan CAN'a sor. Yardımcı ne istediğini anlar, uygun komutları ve çalışan bir örnek programı gösterir.

```text
can oner "asal sayıları bul"
can ne listeyi küçükten büyüğe sırala
can yardim --hepsi            tüm komutlar, kütüphane ve tarifler
can tamamla uz                yazdığın adın tamamlamaları (uzunluk)
can kontrol program.can       yazım hatası, eksik içe_aktar, eksik --allow ipuçları
can yardim --ai "sorun"       Claude'a sor (ANTHROPIC_API_KEY gerekir)
```

`can>` isteminde: `?asal sayı bul`, `?uz`, `?ai bir hesap makinesi yaz`.

Yapay zeka yalnızca sen `--ai` ya da `?ai` yazarsan çalışır. Gönderilen: sorun ve kısa bir CAN başvurusu (program dosyaların gönderilmez).
Anahtar ya da ağ yoksa çevrimdışı öneri verilir. Windows'ta anahtar için: `set ANTHROPIC_API_KEY=...`

## Standart kütüphane

Başa `içe_aktar "std/matematik.can"` (ya da `std/metin.can`, `std/liste.can`, `std/ondalik.can`) yaz; bu dosyalar CAN'ın içinde gelir.

```text
matematik: mutlak en_az en_cok sinirla kare kuvvet faktoriyel ebob ekok bolum asal_mi fibonacci karekok
           ondalik_karekok ondalik_mutlak basamak_say basamak_toplami sayi_ters cift_mi tek_mi
metin:     ters_metin palindrom_mu tekrarla sol_doldur sag_doldur harf_say sesli_mi sesli_say kelime_say
           bos_mu ilk_harf_buyuk say_metin_icinde kes metin_ara ayir kelimeler birlestir degistir
           metin_liste_ara metin_liste_sirala en_uzun_metin harfleri
ondalik:   pi daire_alani daire_cevresi yuvarla ondalik_topla ondalik_ortalama ondalik_en_buyuk ondalik_en_kucuk ondalik_sirala ondalik_listesi
liste:     liste_topla liste_ortalama liste_en_buyuk liste_en_kucuk liste_ara liste_icerir liste_say
           liste_sirala liste_ters liste_sirali_mi liste_araligi liste_birlestir liste_dilim liste_tekrarsiz
           liste_sil_yer liste_ekle_yer liste_topla_cift liste_cift_olanlar liste_kareleri   (liste[tam] için)
```

Örnek: `içe_aktar "std/liste.can"` yazıp `yazdır(liste_sirala([5, 2, 9, 1]))` çalıştırınca `[1, 2, 5, 9]` çıkar.

## Büyüyen listeler (2.8.0)

Yeni yerleşik komutlar: `liste_yap(n, değer)` n kopyadan liste yapar, `liste_ekle(liste, değer)` sona eleman ekleyip yeni liste verir
(`xs = liste_ekle(xs, 4)`). Bunlarla `ayir`, `liste_araligi` gibi işlevler yazıldı.

Birden çok işi tek cümlede anlatabilirsin: `can ne "kullanıcıdan isim al ve listeyi sırala"` adımlara bölüp her biri için öneri verir.

## Örnek programlar

`examples/gelismis/` altında standart kütüphaneyi kullanan beş tam program var (kelime_sikligi, ogrenci_notlari, asal_tablosu, csv_toplam, cevir). Çalıştır: `python -m can examples/gelismis/ogrenci_notlari.can --allow console.read`
