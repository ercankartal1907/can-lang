# Türkçe JavaScript ve HTML (`can js`, `can html`)

Türkçe Python ile aynı yöntem (docs/turkce_python.md): yalnızca adlar çevrilir, metin/yorum/düzenli ifade değişmez, satır numaraları kalır, sonuç düz JavaScript/HTML'dir. Node.js (JS için) ve tarayıcı (HTML için) gerekir, ISO'ya eklenmez. **Korumalı alan değildir.**

```
can js program.tjs            # node ile çalıştır   (--goster: çevrilen JS)
can html sayfa.thtml          # sayfa.html yazar    (--ac: tarayıcıda aç, --goster)
```
Studio: `.tjs` F5'te çalışır, `.thtml` F5'te çevrilip tarayıcıda açılır.

**JS sözcükleri:** `eğer değilse iken yap her içinde içinden kır devam döndür fonksiyon değişken(let) sabit(const) sınıf yeni bu doğru yanlış boş tanımsız dene yakala sonunda fırlat seç durum varsayılan bekle eşzamansız içe_aktar dışa_aktar ve(&&) veya(||) değil(!)`.
Yerleşik: `yazdır`(console.log) `konsol Matematik Metin Sayı Dizi Nesne Tarih Söz Hata Harita Küme belge pencere beklet tekrarla tam_sayı ondalık_sayı`.
Noktadan sonra: `ekle çıkar uzunluk harita süz azalt her_biri birleştir böl içerir dilimle sırala ters_çevir bul büyük_harf küçük_harf kırp değiştir kök taban tavan yuvarla rastgele sonra kimliğe_göre metin_içeriği olay_dinle` …

**three.js** (sayfaya three.min.js'i `<betik kaynak="…">` ile ekle): `THREE.Sahne PerspektifKamera WebGLÇizici KutuGeometri KüreGeometri TemelMalzeme StandartMalzeme Ağ Renk NoktaIşık YönlüIşık Saat`, `sahneye_ekle`(add) `konum dönüş ölçek ayarla çiz boyutu_ayarla animasyon_döngüsü`. Bu başlangıç listesidir; eksik karşılığı `~/.can/turkpy/sozluk.json` dosyasına yaz (Python'la ortak).

**HTML:** etiketler `sayfa baş gövde sayfa_başlığı biçim betik başlık1..6 paragraf bağlantı resim düğme girdi liste sıralı_liste öğe tablo satır hücre kutu aralık kalın italik satır_sonu çizgi form etiket tuval üst_bölüm alt_bölüm menü bölüm makale ana metin_alanı`;
öznitelikler `sınıf kimlik kaynak adres tür değer ad yer_tutucu stil genişlik yükseklik açıklama tıklanınca değişince girilince yüklenince dil`;
`<biçim>` içinde CSS (`renk arka_plan yazı_boyutu kenarlık boşluk iç_boşluk hizala yuvarlak_köşe…`, değerler `kırmızı mavi siyah beyaz turuncu orta…`, seçicide etiket adları) ve `<betik>`/olay özniteliklerinde Türkçe JS çevrilir.

Bilinen sınırlar: `büyük_harf` JS'in `toUpperCase`'idir ("ı" → "I" olur, Türkçe İ/ı kuralı için `toLocaleUpperCase("tr")` yaz); düzenli ifade ayrımı sezgiseldir; kendi tanımladığın adlar çevrilmez.
