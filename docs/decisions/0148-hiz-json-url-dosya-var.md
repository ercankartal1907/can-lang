# 0148 — Hız, Türkçe json/url, dosya_var, içe aktarılan sabitler

Status: accepted

Yama ChatGPT tarafından yazıldı (çino'nun 27 Aralık listesi). Okundu, eski sürümle karşılaştırıldı ve WASM'daki hata metni düzeltilerek alındı.

Karar:
- `can/pycode.py`: girişte yeni oluşan, başka yerde okunmayan ve düz bir döngüde büyüyen listeye `liste_ekle` yerinde ekler. Koşullardan biri sağlanmazsa eskisi gibi kopyalar; listelerin değer anlamı değişmez.
- `can/ir/host.py`: 16 MiB sanal bellek ilk kullanımda ayrılır.
- `std/oyun.can`: `oyun_al` ayraçla arar, `oyun_koy` listeye ayırmaz. Sonuçlar aynıdır.
- `json_coz_metin`: `\u` ile yazılmış ÇĞİÖŞÜ, çğıöşü ve şapkalı harfler. Diğer ASCII dışı kodlar hâlâ `?`.
- `url_coz`: 1-4 baytlık UTF-8; bozuk kaçış olduğu gibi kalır.
- `dosya_var(yol)`: `filesystem.read` izni ve aynı klasör sınırları (üst dizin, mutlak yol ve sembolik bağ yasak). Klasör için yanlış döner.
- Yorumlayıcı: içe aktarılan dosyadaki sabitler işlevlerden okunur, değiştirilemez. `kod_metin` artık her motorda var.

Ölçüm (aynı makine, `tools/olc19.py`, bir adımın ortalaması): uzay 20,6 → 7,1 ms, tetris 4,7 → 2,0, platform 3,1 → 1,1, zindan 9,5 → 7,4; 9000 `liste_ekle` 92 → 2,2 ms; tepe bellek 17 MiB az.

Denetim: 4500 rastgele durum metninde eski ve yeni `std/oyun.can` aynı; beş oyunda 500'er rastgele olayın bütün yanıtları aynı; 4500 rastgele liste programında hızlı yol ve bytecode döngüsü aynı (672 yerinde ekleme).

Sınırlar: `dosya_var` WASM'da yok (dosya işlemleri gibi); native'de 2.18.21'de geldi. Programın kendi üst düzey sabitlerini işlevden okumak yorumlayıcıda hâlâ hatadır, VM'de çalışır.
