# CAN ile web sitesi (2.8.4)

Hazır dosyaları (HTML, CSS, resim) yayınlamak için:

```text
python -m can sunucu siteklasoru
```

Sonra tarayıcıda `http://localhost:8000` aç. Başka bir port için `--port 9000`.

CAN ile sayfa üretmek için bir program yaz; her tarayıcı isteğinde `istek` işlevi çağrılır:

```text
içe_aktar "std/web.can"

fn istek(yol: metin, sorgu: metin): metin
    eğer yol == "/"
        döndür sayfa("Ana sayfa", baslik1("Merhaba!") + paragraf("CAN ile yazıldı."))
    son
    döndür "DURUM 404\n" + sayfa("Yok", baslik1("404"))
son
```

```text
python -m can web site.can
```

Tam örnek: `examples/web/site.can` (menü, form, tablo, JSON). Adres çubuğundaki `?ad=Can` kısmı `sorgu_al(sorgu, "ad")` ile okunur.

Güvenlik: sunucu yalnızca senin bilgisayarından erişilebilir; ağdaki diğerleri için `--herkes` yazman gerekir. Program dosya ya da ağ
kullanacaksa `--allow filesystem.read,...` vermelisin. Bu sunucu denemek ve öğrenmek içindir, internete açma.
