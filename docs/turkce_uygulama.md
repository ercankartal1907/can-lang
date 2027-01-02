# Türkçe form ve web uygulamaları

İkisi de Türkçe Python (`.tpy`, docs/turkce_python.md) içinden kullanılır; ek paket gerekmez.

## Form (masaüstü pencere): `can.turkform`
```python
şuradan can.turkform içe_aktar Pencere, Etiket, Düğme, Girdi, ListeKutusu, mesaj_göster
pencere = Pencere("Başlık", 360, 320)
Etiket(pencere, "Merhaba").yerleştir()
Düğme(pencere, "Tamam", komut=işlev).yerleştir(yan="sol")
pencere.çalıştır()
```
Bileşenler: `Pencere Çerçeve Etiket Düğme Girdi MetinKutusu ListeKutusu İşaretKutusu Tuval`; yöntemler `yerleştir(yan, doldur, genişlet)`, `ızgara(satır, sütun)`, `oku() yaz() temizle() ekle() seçili()`, `Pencere.sonra(ms, işlev)`, `tuş_bağla`; iletişim `mesaj_göster hata_göster evet_hayır_sor dosya_seç dosya_kaydet_seç`. Tuval: `dikdörtgen daire çizgi yazı` (renkler `turuncu kırmızı mavi…`). Argümanlar Türkçe (`komut=`, `doldur=`, `metin=`); tkinter'in İngilizce adları (`command=`, `fill=`) da kabul edilir. Görünüm CAN Studio ile aynı koyu tema + turuncu vurgu. Python'da tkinter gerekir (CAN OS'ta `python3-tk`). Örnek: `examples/turkce_uygulama/form.tpy`.

## Web uygulaması: `can.turkweb`
```python
şuradan can.turkweb içe_aktar Uygulama, Json
uygulama = Uygulama("Adım")
@uygulama.sayfa("/")
fonksiyon ana(istek):
    döndür "<başlık1>Merhaba</başlık1>"      # Türkçe HTML otomatik HTML'e çevrilir (docs/turkce_js.md)
uygulama.çalıştır(8000)
```
`istek.parametre("ad")` (adresten), `istek.form("ad")` (POST) — ikisi de **HTML-kaçışlı** döner (güvenli; ham değer için `ham_parametre`/`ham_form`, onu HTML'e koyma), `istek.yol`, `istek.yöntem`; yanıt: metin, `(metin, durum)`, `Json({...})`. Varsayılan olarak yalnızca bu bilgisayardan (127.0.0.1) erişilir; başkalarına açmak için `dışarıya_aç=True` (bilerek yap). Hata sayfası 500 verir, sunucu düşmez. Örnek: `examples/turkce_uygulama/web.tpy`.

Studio'da `can.turkform`/`can.turkweb` kullanan `.tpy` F5'te arka planda başlar (çıktıda adres görünür); yeniden çalıştırınca ya da Studio kapanınca durur.

**Dürüst durum:** web uygulaması gerçek sunucuda denendi; form katmanı bu ortamda tkinter olmadığından sahte tkinter ile sınandı, gerçek pencerede denenmedi. Korumalı alan değildir.

# Kütüphane komut listesi (JavaScript)
`can js kur <paket>` (npm ile ~/.can/js altına kurar ve listeler), `can js kutuphane <paket>`: kurulu paketin (ya da node çekirdek modülünün, ör. `path`) dışa verdiği adlar: özgün ad, imza, tür, Türkçe karşılık (bilinen varsa, yoksa "—"). JS'te çalışma zamanında açıklama metni olmadığından açıklama sütunu yoktur. Paket `require` edilir, kodu çalışır.
