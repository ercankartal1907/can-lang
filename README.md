# CAN: Türkçe programlama dili ve işletim sistemi

Kendi dilimiz **CAN** ve onunla gelen Linux tabanlı **CAN OS**. Kodu Türkçe (istersen İngilizce) yazarsın.
*A bilingual Turkish/English programming language, with a small kernel written in it and an Ubuntu-based distribution.*

```can
fn kare(x: tam): tam
    döndür x * x
son

her i içinde [1, 2, 3]
    yazdır(kare(i))
son
```

## Neler var
- **CAN dili:** tip denetimi, bytecode sanal makinesi, WebAssembly ve x86 çıktısı, CAN Studio (IDE).
- **Türkçe standart kütüphane:** matematik, metin, JSON, CSV, web sayfası, oyun, grafik ve dahası (`can/stdlib/`).
- **Türkçe Python, JavaScript, HTML, C++, Rust ve C#:** `can py`, `can js`, `can html`, `can cpp`, `can rust`, `can cs`. Adlar Türkçe yazılır, asıl dile çevrilip çalıştırılır ([JS/HTML](docs/turkce_js.md), [C++/Rust/C#](docs/turkce_cpp_rust_cs.md)).
- **CAN ile yazılmış deneysel çekirdek:** kabuk, bellek ayırıcı, dosya sistemi (`kernel/`). Emülatörde denenir, gerçek donanımda denenmedi.
- **CAN OS dağıtımı:** Ubuntu tabanlı masaüstü ([os/](os/)).

## Çalıştır
Python 3.10+ gerekir.
```bash
python -m can examples/merhaba_tr.can
python -m can.studio
python -m unittest discover -s tests
```

Belgeler: [başlangıç](docs/baslangic.md) · [teknik ayrıntılar](docs/TEKNIK.md) · [yol haritası](ROADMAP.md) · [değişiklikler](CHANGELOG.md)

Lisans: GPL-3.0
