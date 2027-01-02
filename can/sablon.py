"""`can yeni <şablon> <klasör>`: hazır, çalışan başlangıç projeleri (2.10.1, karar 0112)."""
from __future__ import annotations

import re
from pathlib import Path

ENGLISH_NAMES = {"web": "web", "site": "web", "hesap": "hesap", "calculator": "hesap", "oyun": "oyun", "game": "oyun",
                 "not": "not", "notes": "not", "veri": "veri", "data": "veri", "api": "veri"}

SABLONLAR = {
    "web": ("Tarayıcıda açılan küçük bir web sitesi (menü, form, tablo)", {
        "site.can": '''# Çalıştır:  python -m can web site.can   sonra tarayıcıda http://localhost:8000 aç
içe_aktar "std/web.can"

fn menu(): metin
    döndür baglanti("/", "Ana sayfa") + " | " + baglanti("/hakkinda", "Hakkında") + " | " + baglanti("/carpim?n=7", "Çarpım tablosu")
son

fn istek(yol: metin, sorgu: metin): metin
    eğer yol == "/"
        döndür sayfa("Ana sayfa", menu() + baslik1("Merhaba!") + paragraf("Bu site CAN ile yazıldı.") + form_html("/selam", "ad", "Selam ver"))
    son
    eğer yol == "/hakkinda"
        döndür sayfa("Hakkında", menu() + baslik2("Hakkında") + paragraf("Burayı kendi bilgilerinle değiştir."))
    son
    eğer yol == "/selam"
        let ad: metin = sorgu_al(sorgu, "ad")
        eğer uzunluk(ad) == 0
            ad = "yabancı"
        son
        döndür sayfa("Selam", menu() + baslik1("Selam " + ad + "!"))
    son
    eğer yol == "/carpim"
        let n: tam = tam_sayı(sorgu_al(sorgu, "n"))
        let hucreler: liste[metin] = liste_yap(0, "")
        let i: tam = 1
        iken i <= 10
            hucreler = liste_ekle(hucreler, metin_yap(i) + " x " + metin_yap(n))
            hucreler = liste_ekle(hucreler, metin_yap(i * n))
            i = i + 1
        son
        döndür sayfa("Çarpım", menu() + tablo(["İşlem", "Sonuç"], hucreler))
    son
    döndür "DURUM 404\\n" + sayfa("Yok", menu() + baslik1("404: sayfa bulunamadı"))
son
'''}),
    "hesap": ("Metin tabanlı hesap makinesi (+ - * % ve bölüm)", {
        "hesap.can": '''# Çalıştır:  python -m can hesap.can --allow console.read
içe_aktar "std/matematik.can"

yazdır("Hesap makinesi. Bitirmek için işlem yerine q yaz.")
iken doğru
    let islem = kırp(istem("İşlem (+ - * / % q): "))
    eğer islem == "q"
        kır
    son
    let a = tam_dene(istem("Birinci sayı: "))
    let b = tam_dene(istem("İkinci sayı: "))
    eğer başarılı(a) ve başarılı(b)
        let x = değer(a)
        let y = değer(b)
        eğer islem == "+"
            yazdır(x + y)
        değilse
            eğer islem == "-"
                yazdır(x - y)
            değilse
                eğer islem == "*"
                    yazdır(x * y)
                değilse
                    eğer islem == "/"
                        eğer y == 0
                            yazdır("Sıfıra bölünmez.")
                        değilse
                            yazdır(bolum(x, y))
                        son
                    değilse
                        eğer islem == "%"
                            eğer y == 0
                                yazdır("Sıfıra bölünmez.")
                            değilse
                                yazdır(x % y)
                            son
                        değilse
                            yazdır("Bilinmeyen işlem.")
                        son
                    son
                son
            son
        son
    değilse
        yazdır("Geçerli bir sayı girmelisin.")
    son
son
'''}),
    "oyun": ("Sayı tahmin oyunu (zamandan rastgele sayı)", {
        "oyun.can": '''# Çalıştır:  python -m can oyun.can --allow console.read
let gizli = simdi() % 100 + 1
let hak = 7
yazdır("1 ile 100 arasında bir sayı tuttum. " + metin_yap(hak) + " hakkın var.")
iken hak > 0
    let t = tam_dene(istem("Tahmin: "))
    eğer değil başarılı(t)
        yazdır("Sayı yazmalısın.")
        devam
    son
    let tahmin = değer(t)
    hak = hak - 1
    eğer tahmin == gizli
        yazdır("Bildin!")
        kır
    son
    eğer tahmin < gizli
        yazdır("Daha büyük. Kalan hak: " + metin_yap(hak))
    değilse
        yazdır("Daha küçük. Kalan hak: " + metin_yap(hak))
    son
    eğer hak == 0
        yazdır("Kaybettin, sayı " + metin_yap(gizli) + " idi.")
    son
son
'''}),
    "not": ("Dosyaya kayıt tutan not defteri", {
        "notlar.can": '''# Çalıştır:  python -m can notlar.can --allow console.read,console.write,filesystem.read,filesystem.write,filesystem.list
içe_aktar "std/metin.can"

let ad = "notlar.txt"
let mevcut = ""
eğer içerir(birlestir(dizin_listele(), ","), ad)
    mevcut = dosya_oku(ad)
son
yazdır("Kayıtlı notlar:")
yazdır(mevcut)
let yeni = kırp(istem("Yeni not (boş bırakırsan eklenmez): "))
eğer uzunluk(yeni) > 0
    dosya_yaz(ad, mevcut + yeni + "\\n")
    yazdır("Kaydedildi.")
son
'''}),
    "veri": ("İnternetten JSON çekip alan okuyan program", {
        "veri.can": '''# Çalıştır:  python -m can veri.can --allow network.connect
# Önce başka bir terminalde:  python -m can web site.can   (ya da kendi API adresini yaz)
içe_aktar "std/json.can"
içe_aktar "std/tarih.can"

let adres = "http://localhost:8000/api/saat"
let cevap = web_al(adres)
yazdır("Cevap: " + cevap)
yazdır("mesaj alanı: " + json_deger(cevap, "mesaj"))
yazdır("Şu an (UTC): " + zaman_metin(simdi()))
'''}),
}


def olustur(ad: str, klasor: str, kok: Path = None) -> list:
    """Şablon dosyalarını `klasor` altına yazar; yazılan dosya adlarını döndürür. Hata olursa ValueError."""
    anahtar = ENGLISH_NAMES.get(ad.lower())
    if anahtar is None:
        raise ValueError(f"Bilinmeyen şablon: {ad}. Seçenekler: {', '.join(sorted(SABLONLAR))}")
    if not re.fullmatch(r"[\w][\w.-]{0,63}", klasor) or klasor in (".", ".."):
        raise ValueError("Klasör adı harf, rakam, _ . - içerebilir (en çok 64 karakter) ve bir ad olmalı, yol olamaz.")
    hedef = (Path(kok) if kok else Path.cwd()) / klasor
    if hedef.exists():
        raise ValueError(f"{klasor} zaten var; başka bir ad seç.")
    hedef.mkdir(parents=True)
    yazilan = []
    for dosya, icerik in SABLONLAR[anahtar][1].items():
        (hedef / dosya).write_text(icerik, encoding="utf-8")
        yazilan.append(dosya)
    return yazilan


def main(argv: list) -> int:
    if len(argv) != 2:
        print("kullanım: can yeni <şablon> <klasör>\nşablonlar:")
        for ad, (aciklama, _) in sorted(SABLONLAR.items()):
            print(f"  {ad:<6} {aciklama}")
        return 2
    try:
        yazilan = olustur(argv[0], argv[1])
    except ValueError as exc:
        print(f"Hata: {exc}")
        return 1
    anahtar = ENGLISH_NAMES[argv[0].lower()]
    ilk = yazilan[0]
    print(f"{argv[1]}/ oluşturuldu: {', '.join(yazilan)}")
    ilk_satir = SABLONLAR[anahtar][1][ilk].splitlines()[0]
    print(ilk_satir.lstrip("# ").replace("Çalıştır:", "Çalıştırmak için:").strip().replace("python -m can ", f"cd {argv[1]} && python -m can ", 1))
    return 0
