# 0112: `can yeni` proje şablonları (2.10.1)

Status: accepted

## Sorun
Yeni başlayan biri boş dosyayla başlıyordu; ne yazacağını bilmiyordu.

## Karar
`can yeni <şablon> <klasör>` yeni bir klasör açıp çalışan bir program yazar. Şablonlar: web (site.can), hesap (hesap makinesi),
oyun (sayı tahmin), not (dosyalı not defteri), veri (internetten JSON). Her şablonun ilk satırı nasıl çalıştırılacağını söyler.
Klasör adı yol olamaz (`/`, `..` yok), var olan klasörün üzerine yazılmaz. Şablon programlar testlerde gerçekten çalıştırılır.
Yardımcı (`can ne ...`) "hazır proje başlat" isteğinde bu komutu önerir.

## Not
Şablonu denerken bulunan hata: henüz oluşmamış sandbox'ta `dizin_listele()` "klasör değil" hatası veriyordu; artık boş liste verir.
