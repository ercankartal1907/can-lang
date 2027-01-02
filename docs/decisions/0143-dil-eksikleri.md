# 0143 — Dilin eksikleri: //, dilim, kısa devre, çok düzeyli atama, can test

Status: accepted

Sorun: oyun ve kütüphane yazarken aynı engeller çıkıyordu. Tam sayıyı bölmek için `/` reddediliyor, yerine ne yazılacağı söylenmiyordu. `i < uzunluk(l) ve l[i] > 0` listenin sonunda duruyordu, çünkü iki taraf da hesaplanıyordu. `[]` geçen program IR'a inmeyip yavaş yorumlayıcıya düşüyordu. `oyuncular[i].can = 5` yazılamıyordu. Çalışma anı hataları satırı göstermiyordu.

Karar:
- `a // b`: tam sayılarda aşağı yuvarlanan bölme (Python gibi, `%` ile uyumlu). `7 / 2` hatası artık `//` yazmayı söyler.
- `m[a:b]`, `m[a:]`, `m[:b]`: metin ve liste dilimi. Uzunluğu aşan son kırpılır, eksi sınır indeks hatasıdır. IR'da `slice` işlemi vardır. VM tek adımda keser; WASM ve x86 için `can/ir/slices.py` onu döngülü bir yardımcı işleve açar.
- `ve`/`veya`: sağ taraf durabilen ya da iş yapan bir şey içeriyorsa dallanmaya iner, yoksa eskisi gibi tek işlemdir.
- `l[i].x = v`, `m[y][x] = v`, `k.liste[i] = v`: ayrıştırıcı bunu bilinen deyimlere açar (içteki değeri al, değiştir, geri koy). İndeksler bir kez hesaplanır.
- Boş liste, türü bildirimden, parametreden, dönüş türünden ya da atandığı yerden biliniyorsa derlenir.
- IR komutları kaynak satırını taşır (`ins.line`); CLI ve Studio hatayı satırla ve kısa bir ipucuyla gösterir.
- `can test [yol...]` (`can sına`): `*_test.can` dosyalarında `test_` ile başlayan, parametresiz, mantıksal döndüren işlevleri; `.md` dosyalarında ```can bloğunu ardındaki ```text çıktısıyla dener (`can/sinama.py`).
- CLI ve Studio'da adım bütçesi 200 milyon.
- İki kütüphanedeki işlevin gövdesi ve imzası aynıysa ikisi birden içe aktarılabilir.

Sınırlar: WASM'da hâlâ boş liste, `liste_yap` ve `liste_ekle` yok. WASM'da dilim eleman eleman kopyalanır (x86'da 2.18.19'a kadar öyleydi, 0147). Çok düzeyli atama içteki listeyi kopyalar, yani büyük bir ızgarada `m[y][x] = v` satır boyu kadar iş yapar. İşlevler dışarıdaki değişkeni değiştiremez.

Test: `tests/test_dil_eksikleri.py` her programı yorumlayıcı, VM (hızlı yol, döngü, dosyadan), WASM ve x86'da koşar.
