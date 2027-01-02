# CAN ile pencereli program (2.18.2, tuval/oyun 2.18.4)

```text
python -m can pencere examples/pencere/sayac.can
```

Program iki işlev yazar; pencereyi CAN çizer (Tk), sen yalnızca ne gösterileceğini ve düğmeye basılınca ne olacağını yazarsın:

```text
içe_aktar "std/pencere.can"

fn arayuz(durum: metin): metin
    döndür pencere_baslik("Merhaba") + pencere_girdi("ad", "Adın", "") + pencere_dugme("selam", "Selam ver") + pencere_yazi(durum)
son

fn olay(ad: metin, degerler: metin, durum: metin): metin
    döndür "Merhaba " + girdi_al(degerler, "ad") + "!"
son
```

- `durum` programın tek hafızasıdır (metin); `olay` yeni durumu döndürür, `arayuz` onunla yeniden çizilir.
- Öğeler: `pencere_baslik`, `pencere_yazi`, `pencere_girdi`, `pencere_alan`, `pencere_liste`, `pencere_dugme`, `pencere_ayirici`. Girdi/alan/liste adları tekrar etmemeli; adlar harf, rakam, `_` (en çok 32).
- Dosya/ağ isteyen program `--allow filesystem.read,...` ile çalıştırılır (varsayılan yalnızca console.write).
- `arayuz` yazmadan da olur: `olay` görünümü ve onun ardından `"\nDURUM:" + yeni_durum` döndürür, ilk görünümü program kendisi `yazdır` ile yazar (`examples/ornek_*.can`).
- Tk olmadan sınamak için: `--yaz` (ilk görünüm), `--tikla art --durum 4 --deger ad=Can` (bir olayı çalıştırıp yeni görünümü yazar).
- Örnekler: `examples/pencere/` (sayaç, hesap makinesi, not defteri).

## Çizim ve oyun (2.18.4)
`std/cizim.can` şekil komutları üretir, `pencere_tuval` bunları bir çizim alanında gösterir:

```text
içe_aktar "std/pencere.can"
içe_aktar "std/cizim.can"
fn arayuz(durum: metin): metin
    döndür pencere_tuval("sahne", 300, 200, cizim_zemin(300, 200, "white") + cizim_daire(150, 100, 40, "orange"))
son
```
- Tuvale tıklanınca `olay("sahne", "x=..&y=..", durum)` çağrılır (`girdi_al(degerler, "x")`).
- `pencere_zaman(100)` ekle: her 100 ms'de `olay("tik", ...)` gelir (animasyon). `pencere_klavye()` ekle: tuşa basılınca `olay("tus", "tus=Left", ...)` (Left, Right, Up, Down, space, a, b ...).
- `std/oyun.can`: durum metni için `oyun_sayi/oyun_al/oyun_koy`, ayrıca `sinirla`, `carpisma_mu`, `nokta_icinde_mi`.
- Örnekler: `examples/pencere/09_cizim.can`, `10_yakala_oyunu.can`, `11_ok_tuslari_oyunu.can` (Studio'daki "Örnekler" menüsünde de var).
- Sınırlar: tuval 10..1000 piksel, en çok 2000 çizim komutu, zamanlayıcı 50..10000 ms. Ölçüm (Tk dışı): örnek oyunlarda bir olay 2–17 ms (2.18.17).

Sınırlar: her olayda program baştan çalışır (hızlı olmalı); durumda baştaki boş satır kaybolur; çizim/animasyon yok (sonraki sürüm).
Tk penceresi bu geliştirme ortamında (tkinter yok) denenemedi; mantık ve CLI testli.
