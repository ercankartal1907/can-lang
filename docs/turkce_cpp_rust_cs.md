# Türkçe C++, Rust ve C# (`can cpp`, `can rust`, `can cs`)

Türkçe Python/JS ile aynı yöntem (docs/turkce_python.md): yalnızca adlar çevrilir; metin, yorum ve karakterler değişmez; **satır numaraları kalır**, yani derleyici hatası doğru satırı gösterir (derleyici mesajı İngilizce gelir). Çalıştırmak için derleyici gerekir ve CAN OS'a gömülü gelmez; yoksa komut nasıl kurulacağını yazar.

```
can cpp  prog.tcpp   # g++ -std=c++17     (kur: sudo apt install g++)
can rust prog.trs    # rustc 2021         (kur: rustup ya da sudo apt install rustc)
can cs   prog.tcs    # dotnet run (net8)  (kur: sudo apt install dotnet-sdk-8.0 — büyük paket)
... --goster         # çevrilmiş kodu yazdır
```
Studio'da `.tcpp .trs .tcs` F5 ile çalışır. **Korumalı alan değildir.** Dürüst durum: C++ ve Rust ile gerçekten derlenip çalıştı; C# çevirisi sınandı ama .NET bu ortamda kurulu olmadığı için C# programı çalıştırılamadı.

Ortak: `eğer değilse iken yap her kır devam döndür seç durum varsayılan doğru yanlış ve(&&) veya(||) değil(!)`.
- **C++:** `tam uzun ondalık(double) kesir(float) karakter mantık boşluk işaretsiz otomatik sabit statik sınıf yapı ad_alanı kullanarak genel özel korumalı şablon tür_adı sanal yeni sil bu boş(nullptr) dene yakala fırlat ana`; `#içer #tanımla #eğer_tanımlı…`; `standart(std) çıktı girdi satır_sonu metin vektör harita küme ekle_sona boyut başı sonu sırala bul kök üs …`
- **Rust:** `fonksiyon(fn) değişken(let) değişebilir(mut) sabit yapı sıralama uygula özellik genel modül kullan eşleş kendi Kendi döngü içinde taşı`; türler `tam32 tam64 işaretsiz32 ondalık64 mantık Metin Seçenek Sonuç Biraz Hiç Tamam Hata Vektör Kutu Harita`; makrolar `yazdır! yaz! biçimle! panik! vektör! doğrula!`; yöntemler `uzunluk ekle çıkar aç yinele topla süz klonla metne`.
- **C#:** `sınıf yapı arayüz genel özel korumalı statik sabit boşluk tam uzun ondalık(double) kesir(float) metin mantık değişken(var) yeni bu boş dene yakala sonunda fırlat bekle eşzamansız`; `her (… içinde …)` otomatik `foreach`, `her (;;)` `for` olur; `Konsol.SatırYaz`, `Matematik`, `Liste`, `Sözlük`, `Ekle`, `Say`, `Uzunluk`, `Sırala`, `Ana`.

Kendi tanımladığın ad (değişken, fonksiyon, parametre) çevrilmez; giriş noktası `ana`/`Ana` her zaman çevrilir. Eksik karşılığı `~/.can/turkpy/sozluk.json` dosyasına yaz (bütün dillerde ortak). Başlık dosyası adları (`<iostream>`) ve kütüphane adları özgün kalır.
**Sınırlar:** kütüphane komut listesi (Python'daki `can py kutuphane`) bu dillerde yok; başlık/NuGet/crate bilgisini ayrıştırmak ayrı iştir, şimdilik standart adlar tabloda ve özgün adlar her zaman çalışır. Ad çevirisi sezgiseldir (tür çıkarımı yok): kendi adın bir tablo adıyla çakışıp tanım biçimi alışılmışın dışındaysa özgün adı kullan.

## Kütüphane komut listeleri
```
can cpp  kutuphane <başlık>     # ör. vector, cmath, stdio.h ya da dosya yolu
can cpp  kur <ad>               # C++ kütüphaneleri sistem paketidir: kurulacak komutu (sudo apt install lib<ad>-dev) yazar
can rust kur <crate>            # cargo ile ~/.can/rust altına indirir, sonra listeler;  can rust kutuphane <crate | klasör>
can cs   kur <paket>            # dotnet ile ~/.can/cs altına kurar, sonra listeler;     can cs kutuphane <paket | .xml>
```
Liste kütüphanenin kendisinden çıkar; **Türkçe sütunu yalnızca bilinen karşılıklardan gelir, uydurma yoktur** (`—` = yok).
- **C++:** başlık dosyası düzenli ifadelerle taranır, bu yüzden *yaklaşıktır*: C başlıkları (`stdio.h`, `cmath`) iyi çıkar; şablon/makro ağırlıklı std başlıkları (`vector`) eksik ya da fazla öğe verebilir. Aşırı yüklemeler tek satırda toplanır. Açıklama önceki yorum satırıdır.
- **Rust:** crate kaynağındaki `pub` öğeler ve `///` belge satırı (kaynak dosya adıyla). `pub(crate)` ve özel öğeler gösterilmez.
- **C#:** NuGet paketinin XML belge dosyasından (`<summary>`); paket XML belgesi taşımıyorsa liste çıkmaz. dotnet bu ortamda yoktu: XML okuyucu örnek dosyayla sınandı, `can cs kur` gerçek paketle denenmedi.
Başka dillerdeki gibi `~/.can/turkpy/sozluk.json` ile kendi Türkçe karşılıklarını ekleyebilirsin.
