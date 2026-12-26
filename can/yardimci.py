"""CAN yardımcısı (2.7.0, karar 0104): ne yapmak istediğini anlayıp komut ve program önerir.

Çevrimdışı çalışır (ağ gerekmez). Dört iş yapar:
  * `oner("asal sayı bul")`   niyeti anlar, ilgili komutları ve hazır örnek programı döndürür;
  * `tamamla("uz")`           yazılmakta olan bir adın olası tamamlamaları;
  * `kontrol(kaynak)`         programı okur: yanlış yazılmış adlar ("bunu mu demek istedin"),
                              eksik `içe_aktar`, eksik izin (`--allow ...`);
  * `yapay_zeka(soru)`        isteğe bağlı: ANTHROPIC_API_KEY varsa Claude'a sorar, yoksa çevrimdışı döner.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from .imports import STDLIB_DIR


@dataclass(frozen=True)
class Oge:
    ad: str                 # komut / kütüphane işlevi / tarif adı
    tur: str                # "yerleşik", "kütüphane", "tarif", "sözdizimi"
    aciklama: str
    ornek: str = ""
    anahtar: tuple = ()     # niyeti yakalayan sözcükler (Türkçe + İngilizce)
    ice_aktar: str = ""     # örn. "std/matematik.can"
    izin: str = ""          # örn. "filesystem.read"


def _t(*sozler):
    return tuple(sozler)


# ---- yerleşik komutlar ---------------------------------------------------------------
YERLESIK = [
    Oge("yazdır", "yerleşik", "Ekrana değer yazar.", 'yazdır("Merhaba")',
        _t("yaz", "ekrana", "göster", "print", "output", "çıktı")),
    Oge("uzunluk", "yerleşik", "Liste, metin ya da sözlüğün eleman sayısı.", "uzunluk([1, 2, 3])",
        _t("uzunluk", "boy", "kaç", "eleman", "sayısı", "length", "len", "count")),
    Oge("büyük_harf", "yerleşik", "Metni büyük harfe çevirir.", 'büyük_harf("can")',
        _t("büyük", "harf", "upper", "uppercase")),
    Oge("küçük_harf", "yerleşik", "Metni küçük harfe çevirir.", 'küçük_harf("CAN")',
        _t("küçük", "harf", "lower", "lowercase")),
    Oge("içerir", "yerleşik", "Metin başka bir metni içeriyor mu?", 'içerir("merhaba", "erh")',
        _t("içerir", "içinde", "geçiyor", "var", "mı", "contains", "find", "ara")),
    Oge("başlar", "yerleşik", "Metin belirli bir şeyle başlıyor mu?", 'başlar("merhaba", "mer")',
        _t("başlar", "başlıyor", "starts", "begin")),
    Oge("biter", "yerleşik", "Metin belirli bir şeyle bitiyor mu?", 'biter("merhaba", "ba")',
        _t("biter", "bitiyor", "ends", "end")),
    Oge("kırp", "yerleşik", "Metnin baş ve sonundaki boşlukları siler.", 'kırp("  a  ")',
        _t("kırp", "boşluk", "temizle", "trim", "strip")),
    Oge("metin_yap", "yerleşik", "Bir değeri metne çevirir.", "metin_yap(42)",
        _t("metne", "çevir", "yazıya", "string", "to_string", "dönüştür")),
    Oge("tam_sayı", "yerleşik", "Değeri tam sayıya çevirir.", 'tam_sayı("42")',
        _t("tam", "sayıya", "çevir", "int", "integer", "dönüştür")),
    Oge("ondalık_sayı", "yerleşik", "Değeri ondalık sayıya çevirir.", "ondalık_sayı(3)",
        _t("ondalık", "kesirli", "float", "çevir")),
    Oge("tam_dene", "yerleşik", "Metni güvenle tam sayıya çevirir; hata olursa sonuç[tam] hata verir.",
        'değer(tam_dene("12"))', _t("güvenli", "dene", "hatalı", "geçersiz", "try", "doğrula")),
    Oge("tür", "yerleşik", "Bir değerin türünü metin olarak verir.", "tür(3.5)", _t("tür", "tip", "type")),
    Oge("satır_oku", "yerleşik", "Kullanıcıdan bir satır metin okur.", "let ad = satır_oku()",
        _t("kullanıcıdan", "oku", "girdi", "input", "al", "klavye", "sor"), izin="console.read"),
    Oge("tam_oku", "yerleşik", "Kullanıcıdan tam sayı okur.", "let n = tam_oku()",
        _t("kullanıcıdan", "sayı", "oku", "girdi", "input", "al", "sor"), izin="console.read"),
    Oge("istem", "yerleşik", "Soru yazıp cevabı okur.", 'let ad = istem("Adın? ")',
        _t("soru", "sor", "prompt", "kullanıcıdan", "adını"), izin="console.read"),
    Oge("dosya_oku", "yerleşik", "Bir dosyanın içeriğini metin olarak okur.", 'let m = dosya_oku("not.txt")',
        _t("dosya", "oku", "aç", "read", "file", "içeriği"), izin="filesystem.read"),
    Oge("dosya_yaz", "yerleşik", "Metni dosyaya yazar.", 'dosya_yaz("not.txt", "merhaba")',
        _t("dosya", "yaz", "kaydet", "write", "file", "sakla"), izin="filesystem.write"),
    Oge("dizin_listele", "yerleşik", "Klasördeki dosya adlarını liste olarak verir.", "dizin_listele()",
        _t("klasör", "dizin", "dosyaları", "listele", "directory", "folder", "ls"), izin="filesystem.list"),
    Oge("anahtar_var", "yerleşik", "Sözlükte anahtar var mı?", "anahtar_var(yas, \"Ali\")",
        _t("sözlük", "anahtar", "var", "has_key", "map", "dict")),
    Oge("anahtarlar", "yerleşik", "Sözlüğün anahtarlarını liste yapar.", "anahtarlar(yas)",
        _t("sözlük", "anahtar", "keys", "map", "dict")),
    Oge("liste_yap", "yerleşik", "n tane aynı değerden liste yapar: liste_yap(3, 0) = [0, 0, 0].", "liste_yap(5, 0)",
        _t("liste", "yap", "oluştur", "doldur", "boş", "yeni", "make_list", "create", "sıfır", "dizi")),
    Oge("liste_ekle", "yerleşik", "Listenin sonuna eleman ekler (yeni liste döndürür): xs = liste_ekle(xs, 4).", "liste_ekle([1, 2], 3)",
        _t("liste_ekle", "ekle", "listeye", "sona", "büyüt", "append", "push", "liste", "eleman")),
    Oge("web_al", "yerleşik", "Bir internet adresinden metin (HTML/JSON) indirir; en çok 1 MB, 10 sn.", 'web_al("http://localhost:8000/")',
        _t("internet", "indir", "web", "adres", "url", "http", "sayfa", "api", "çek", "get", "fetch", "download", "ağ"), izin="network.connect"),
    Oge("simdi", "yerleşik", "Şimdiki zaman: 1970'ten beri geçen saniye (Unix zamanı).", "simdi()",
        _t("şimdi", "saat", "zaman", "now", "tarih", "bugün", "süre", "time", "kaç")),
    Oge("bit_ve", "yerleşik", "Bit düzeyinde VE (ayrıca bit_veya, bit_özel, bit_değil, sola_kaydır, sağa_kaydır).",
        "bit_ve(12, 10)", _t("bit", "ikilik", "maske", "binary", "and", "xor", "shift", "kaydır")),
]

# ---- standart kütüphane (can/stdlib) --------------------------------------------------
_I = "std/istatistik.can"
_R = "std/rastgele.can"
_C = "std/csv.can"
_K = "std/kodlama.can"
_M, _S, _L, _O, _W = "std/matematik.can", "std/metin.can", "std/liste.can", "std/ondalik.can", "std/web.can"
_T, _J = "std/tarih.can", "std/json.can"
KUTUPHANE = [
    Oge("onaltilik_yaz", "kütüphane", "Metni küçük harfli onaltılık biçime çevirir.", 'onaltilik_yaz("Can")', _t("hex", "onaltılık", "kodla"), _K),
    Oge("onaltilik_coz", "kütüphane", "Büyük veya küçük harfli onaltılık veriyi metne çevirir.", 'onaltilik_coz("43616E")', _t("hex", "onaltılık", "çöz"), _K),
    Oge("base64_yaz", "kütüphane", "Metni standart Base64 biçiminde kodlar.", 'base64_yaz("Can!")', _t("base64", "kodla"), _K),
    Oge("base64_coz", "kütüphane", "Standart Base64 verisini metne çözer.", 'base64_coz("Q2FuIQ==")', _t("base64", "çöz"), _K),
    Oge("crc32", "kütüphane", "Metnin CRC-32 (IEEE) sağlama toplamını hesaplar.", 'crc32("123456789")', _t("crc", "crc32", "sağlama", "checksum"), _K),
    Oge("mutlak", "kütüphane", "Sayının mutlak değeri.", "mutlak(-7)  # 7", _t("mutlak", "eksi", "negatif", "abs", "absolute"), _M),
    Oge("en_az", "kütüphane", "İki sayıdan küçüğü.", "en_az(3, 8)", _t("küçük", "minimum", "min", "en", "az"), _M),
    Oge("en_cok", "kütüphane", "İki sayıdan büyüğü.", "en_cok(3, 8)", _t("büyük", "maksimum", "max", "en", "çok"), _M),
    Oge("sinirla", "kütüphane", "Sayıyı alt ve üst sınır arasında tutar.", "sinirla(15, 0, 10)  # 10", _t("sınırla", "aralık", "clamp", "limit", "kırp"), _M),
    Oge("kare", "kütüphane", "Sayının karesi.", "kare(9)", _t("kare", "square"), _M),
    Oge("kuvvet", "kütüphane", "Üs alır: kuvvet(2, 10) = 1024.", "kuvvet(2, 10)", _t("kuvvet", "üs", "power", "pow", "üssü"), _M),
    Oge("faktoriyel", "kütüphane", "n! hesaplar.", "faktoriyel(5)  # 120", _t("faktöriyel", "faktoriyel", "factorial"), _M),
    Oge("ebob", "kütüphane", "En büyük ortak bölen.", "ebob(12, 18)  # 6", _t("ebob", "ortak", "bölen", "gcd"), _M),
    Oge("ekok", "kütüphane", "En küçük ortak kat.", "ekok(4, 6)  # 12", _t("ekok", "ortak", "kat", "lcm"), _M),
    Oge("bolum", "kütüphane", "Tam sayı bölmesi (bölüm).", "bolum(17, 5)  # 3", _t("böl", "bölüm", "bölme", "divide", "division"), _M),
    Oge("asal_mi", "kütüphane", "Sayı asal mı?", "asal_mi(97)", _t("asal", "prime"), _M),
    Oge("fibonacci", "kütüphane", "n. Fibonacci sayısı.", "fibonacci(20)", _t("fibonacci", "fib"), _M),
    Oge("karekok", "kütüphane", "Tam karekökün tabanı.", "karekok(50)  # 7", _t("karekök", "kök", "sqrt", "root"), _M),
    Oge("ondalik_mutlak", "kütüphane", "Ondalık sayının mutlak değeri.", "ondalik_mutlak(-2.5)", _t("mutlak", "ondalık", "abs", "eksi"), _M),
    Oge("ondalik_karekok", "kütüphane", "Ondalık karekök (Newton yöntemi).", "ondalik_karekok(2.0)", _t("karekök", "ondalık", "sqrt", "root"), _M),
    Oge("basamak_say", "kütüphane", "Sayının kaç basamaklı olduğu.", "basamak_say(12345)", _t("basamak", "kaç", "digits"), _M),
    Oge("basamak_toplami", "kütüphane", "Rakamlar toplamı.", "basamak_toplami(123)  # 6", _t("rakam", "basamak", "toplam", "digits", "sum"), _M),
    Oge("sayi_ters", "kütüphane", "Sayıyı tersten yazar.", "sayi_ters(123)  # 321", _t("ters", "çevir", "reverse", "sayı"), _M),
    Oge("cift_mi", "kütüphane", "Sayı çift mi?", "cift_mi(8)", _t("çift", "even"), _M),
    Oge("tek_mi", "kütüphane", "Sayı tek mi?", "tek_mi(7)", _t("tek", "odd"), _M),
    Oge("ters_metin", "kütüphane", "Metni tersine çevirir.", 'ters_metin("kalem")  # melak', _t("ters", "çevir", "reverse", "metin", "tersle"), _S),
    Oge("palindrom_mu", "kütüphane", "Metin tersiyle aynı mı (kayak)?", 'palindrom_mu("kayak")', _t("palindrom", "ters", "aynı", "palindrome"), _S),
    Oge("tekrarla", "kütüphane", "Metni n kez art arda yazar.", 'tekrarla("ab", 3)', _t("tekrar", "çoğalt", "repeat", "kez"), _S),
    Oge("sol_doldur", "kütüphane", "Metni soldan dolgu ile genişletir (007).", 'sol_doldur("7", 3, "0")', _t("doldur", "sıfır", "hizala", "pad", "sol"), _S),
    Oge("sag_doldur", "kütüphane", "Metni sağdan dolgu ile genişletir.", 'sag_doldur("a", 3, ".")', _t("doldur", "hizala", "pad", "sağ"), _S),
    Oge("harf_say", "kütüphane", "Metinde bir harf kaç kez geçiyor?", 'harf_say("elma", "a")', _t("harf", "kaç", "say", "count", "geçiyor"), _S),
    Oge("sesli_mi", "kütüphane", "Tek harf sesli mi?", 'sesli_mi("a")', _t("sesli", "ünlü", "vowel", "harf", "mı"), _S),
    Oge("sesli_say", "kütüphane", "Metindeki sesli harf sayısı.", 'sesli_say("merhaba")', _t("sesli", "ünlü", "vowel", "say"), _S),
    Oge("kelime_say", "kütüphane", "Metindeki kelime sayısı.", 'kelime_say("bir iki üç")', _t("kelime", "sözcük", "word", "say", "kaç"), _S),
    Oge("ilk_harf_buyuk", "kütüphane", "İlk harfi büyütür.", 'ilk_harf_buyuk("ankara")', _t("ilk", "harf", "büyük", "capitalize", "baş"), _S),
    Oge("bos_mu", "kütüphane", "Metin boş ya da yalnız boşluk mu?", 'bos_mu("  ")', _t("boş", "empty", "blank"), _S),
    Oge("say_metin_icinde", "kütüphane", "Bir metin, başka metinde kaç kez geçiyor?", 'say_metin_icinde("abababa", "aba")', _t("kaç", "geçiyor", "say", "count", "içinde"), _S),
    Oge("liste_topla", "kütüphane", "Liste elemanlarının toplamı.", "liste_topla([1, 2, 3])", _t("topla", "toplam", "sum", "liste"), _L),
    Oge("liste_ortalama", "kütüphane", "Liste elemanlarının ortalaması (ondalık).", "liste_ortalama([1, 2, 3, 4])", _t("ortalama", "average", "mean", "liste"), _L),
    Oge("liste_en_buyuk", "kütüphane", "Listenin en büyük elemanı.", "liste_en_buyuk([3, 9, 2])", _t("en", "büyük", "maksimum", "max", "liste"), _L),
    Oge("liste_en_kucuk", "kütüphane", "Listenin en küçük elemanı.", "liste_en_kucuk([3, 9, 2])", _t("en", "küçük", "minimum", "min", "liste"), _L),
    Oge("liste_ara", "kütüphane", "Değerin listedeki yeri; yoksa -1.", "liste_ara([5, 6, 7], 7)", _t("ara", "bul", "yeri", "index", "find", "liste"), _L),
    Oge("liste_icerir", "kütüphane", "Değer listede var mı?", "liste_icerir([1, 2], 2)", _t("var", "içerir", "mı", "contains", "liste"), _L),
    Oge("rastgele_aralik", "kütüphane", "Tohumdan [alt, ust] aralığında sayı üretir (zar, piyango).", "rastgele_aralik(rastgele_sonraki(simdi()), 1, 6)", _t("rastgele", "random", "zar", "şans", "piyango", "sayı", "üret"), _R),
    Oge("rastgele_karistir", "kütüphane", "Listeyi karıştırır (tohumla).", "rastgele_karistir([1, 2, 3], simdi())", _t("karıştır", "shuffle", "rastgele", "kart", "liste"), _R),
    Oge("rastgele_sec", "kütüphane", "Listeden rastgele bir eleman seçer.", "rastgele_sec([10, 20, 30], simdi())", _t("seç", "rastgele", "pick", "choice", "liste"), _R),
    Oge("csv_satir", "kütüphane", "Bir CSV satırını alanlara böler (tırnaklı alanlar dahil).", 'csv_satir("ad,\\"a,b\\",5", ",")', _t("csv", "tablo", "excel", "virgül", "satır", "alan", "böl"), _C),
    Oge("csv_satirlar", "kütüphane", "CSV metnini satırlara böler.", 'csv_satirlar("a,1\\nb,2\\n")', _t("csv", "satır", "dosya", "oku", "tablo"), _C),
    Oge("csv_alan", "kütüphane", "Satırın n. alanını verir.", 'csv_alan("a,b,c", 1, ",")', _t("csv", "alan", "sütun", "kolon", "hücre"), _C),
    Oge("csv_satir_yaz", "kütüphane", "Alan listesini CSV satırına çevirir.", 'csv_satir_yaz(["a", "b,c"], ",")', _t("csv", "yaz", "kaydet", "tablo", "satır"), _C),
    Oge("csv_sutun_topla", "kütüphane", "CSV'de bir sütundaki sayıları toplar.", 'csv_sutun_topla("ad,puan\\nali,10\\nveli,5", 1, ",", doğru)', _t("csv", "sütun", "topla", "toplam", "kolon"), _C),
    Oge("ist_medyan", "kütüphane", "Listenin medyanı (ortadaki değer).", "ist_medyan([5, 1, 3])", _t("medyan", "ortanca", "median", "orta", "değer", "istatistik"), _I),
    Oge("ist_mod", "kütüphane", "Listede en sık geçen değer.", "ist_mod([1, 2, 2, 3])", _t("mod", "sık", "çok", "geçen", "mode", "istatistik"), _I),
    Oge("ist_aralik", "kütüphane", "En büyük ile en küçük farkı.", "ist_aralik([4, 9, 1])", _t("aralık", "fark", "range", "yayılım", "istatistik"), _I),
    Oge("ist_varyans", "kütüphane", "Varyans (tam sayı bölmeyle).", "ist_varyans([2, 4, 4, 5])", _t("varyans", "variance", "yayılma", "istatistik"), _I),
    Oge("ist_standart_sapma", "kütüphane", "Standart sapma (tam).", "ist_standart_sapma([2, 4, 4, 5])", _t("standart", "sapma", "deviation", "istatistik"), _I),
    Oge("ist_yuzde", "kütüphane", "a, b'nin yüzde kaçı.", "ist_yuzde(25, 200)", _t("yüzde", "oran", "percent", "yüzdelik"), _I),
    Oge("liste_say", "kütüphane", "Değer listede kaç kez geçiyor?", "liste_say([1, 2, 2], 2)", _t("kaç", "say", "count", "liste"), _L),
    Oge("liste_sirala", "kütüphane", "Listeyi küçükten büyüğe sıralar.", "liste_sirala([5, 2, 9])", _t("sırala", "sıra", "sort", "order", "liste"), _L),
    Oge("liste_ters", "kütüphane", "Listeyi tersine çevirir.", "liste_ters([1, 2, 3])", _t("ters", "çevir", "reverse", "liste"), _L),
    Oge("liste_sirali_mi", "kütüphane", "Liste sıralı mı?", "liste_sirali_mi([1, 2, 3])", _t("sıralı", "sorted", "liste", "mı"), _L),
    Oge("liste_araligi", "kütüphane", "bas'tan bitis'e (bitiş hariç) sayı listesi.", "liste_araligi(2, 6)  # [2, 3, 4, 5]", _t("aralık", "range", "sayı", "listesi", "dizi", "liste", "1den"), _L),
    Oge("liste_birlestir", "kütüphane", "İki listeyi art arda birleştirir.", "liste_birlestir([1, 2], [3])", _t("birleştir", "ekle", "iki", "liste", "concat", "join"), _L),
    Oge("liste_dilim", "kütüphane", "Listeden bir parça alır: liste_dilim(xs, 1, 3).", "liste_dilim([1, 2, 3, 4], 1, 3)", _t("dilim", "parça", "kes", "slice", "liste", "ilk"), _L),
    Oge("liste_tekrarsiz", "kütüphane", "Tekrarlayan elemanları atar.", "liste_tekrarsiz([1, 2, 1, 3])", _t("tekrar", "benzersiz", "unique", "aynı", "sil", "liste"), _L),
    Oge("liste_sil_yer", "kütüphane", "Verilen yerdeki elemanı çıkarır.", "liste_sil_yer([1, 2, 3], 1)", _t("sil", "çıkar", "remove", "delete", "liste", "yer"), _L),
    Oge("liste_ekle_yer", "kütüphane", "Verilen yere eleman sokar.", "liste_ekle_yer([1, 2, 3], 1, 9)", _t("araya", "sok", "insert", "ekle", "liste", "yer"), _L),
    Oge("liste_topla_cift", "kütüphane", "İki listeyi eleman eleman toplar.", "liste_topla_cift([1, 2], [10, 20])", _t("eleman", "toplam", "iki", "liste", "vektör"), _L),
    Oge("liste_cift_olanlar", "kütüphane", "Listedeki çift sayıları süzer.", "liste_cift_olanlar([1, 2, 3, 4])", _t("çift", "süz", "filtre", "filter", "liste"), _L),
    Oge("liste_kareleri", "kütüphane", "Her elemanın karesini alır.", "liste_kareleri([1, 2, 3])", _t("kare", "karesi", "her", "eleman", "map", "liste"), _L),
    Oge("kes", "kütüphane", "Metinden parça alır: kes(\"merhaba\", 1, 4) = erh.", 'kes("merhaba", 1, 4)', _t("kes", "parça", "alt", "metin", "substring", "dilim", "slice"), _S),
    Oge("metin_ara", "kütüphane", "Metnin içinde aranan şeyin yeri; yoksa -1.", 'metin_ara("merhaba", "ha")', _t("ara", "bul", "yeri", "index", "find", "metin", "içinde"), _S),
    Oge("ayir", "kütüphane", "Metni ayraçtan bölüp liste yapar: ayir(\"a,b\", \",\").", 'ayir("a,b,c", ",")', _t("ayır", "böl", "split", "virgül", "parçala", "metin", "liste"), _S),
    Oge("kelimeler", "kütüphane", "Cümleyi kelime listesine böler.", 'kelimeler("bir iki üç")', _t("kelime", "cümle", "böl", "split", "words", "sözcük"), _S),
    Oge("birlestir", "kütüphane", "Metin listesini ayraçla tek metin yapar.", 'birlestir(["a", "b"], "-")', _t("birleştir", "join", "ekle", "liste", "metin", "yapıştır"), _S),
    Oge("degistir", "kütüphane", "Metinde bir parçayı başkasıyla değiştirir.", 'degistir("elma armut", "elma", "kiraz")', _t("değiştir", "replace", "yerine", "koy", "metin"), _S),
    Oge("metin_liste_ara", "kütüphane", "Metin listesinde değerin yeri; yoksa -1.", 'metin_liste_ara(["a", "b"], "b")', _t("ara", "bul", "liste", "metin", "yeri", "find"), _S),
    Oge("metin_liste_sirala", "kütüphane", "Metin listesini alfabetik sıralar.", 'metin_liste_sirala(["z", "a", "m"])', _t("sırala", "alfabetik", "sort", "isim", "liste", "metin"), _S),
    Oge("en_uzun_metin", "kütüphane", "Listedeki en uzun metin.", 'en_uzun_metin(["a", "abc", "ab"])', _t("uzun", "en", "longest", "kelime", "metin"), _S),
    Oge("harfleri", "kütüphane", "Metni harf harf liste yapar.", 'harfleri("can")', _t("harf", "harfler", "karakter", "chars", "parçala", "metin"), _S),
    Oge("html_kacis", "kütüphane", "Metindeki < > & \" karakterlerini HTML için güvenli yapar (kullanıcı metni için şart).", 'html_kacis("a<b")', _t('html', 'kaçış', 'güvenli', 'escape', 'güvenlik', 'xss'), _W),
    Oge("etiket", "kütüphane", "Herhangi bir HTML etiketi: etiket(\"p\", \"yazı\").", 'etiket("p", "merhaba")', _t('etiket', 'tag', 'html', 'p', 'div'), _W),
    Oge("baslik1", "kütüphane", "Büyük başlık (h1).", 'baslik1("Merhaba")', _t('başlık', 'h1', 'html', 'büyük', 'sayfa'), _W),
    Oge("baslik2", "kütüphane", "Alt başlık (h2).", 'baslik2("Hakkında")', _t('başlık', 'h2', 'html', 'alt', 'sayfa'), _W),
    Oge("paragraf", "kütüphane", "Paragraf (p); metin güvenle konur.", 'paragraf("Selam")', _t('paragraf', 'yazı', 'p', 'html', 'metin', 'sayfa'), _W),
    Oge("kalin", "kütüphane", "Kalın yazı (b).", 'kalin("önemli")', _t('kalın', 'bold', 'html', 'vurgu'), _W),
    Oge("baglanti", "kütüphane", "Bağlantı (a href): baglanti(adres, yazı).", 'baglanti("/hakkinda", "Hakkında")', _t('bağlantı', 'link', 'adres', 'html', 'sayfa', 'git'), _W),
    Oge("resim", "kütüphane", "Resim (img).", 'resim("a.png", "açıklama")', _t('resim', 'görsel', 'image', 'img', 'fotoğraf', 'html'), _W),
    Oge("madde_listesi", "kütüphane", "Maddeli liste (ul/li) yapar.", 'madde_listesi(["a", "b"])', _t('liste', 'madde', 'ul', 'html', 'sayfa'), _W),
    Oge("tablo", "kütüphane", "HTML tablosu: başlıklar ve satır satır hücreler.", 'tablo(["Ad", "Not"], ["Ali", "90"])', _t('tablo', 'table', 'html', 'satır', 'sütun', 'sayfa'), _W),
    Oge("form_html", "kütüphane", "Tek alanlı form: form_html(eylem, alan, düğme).", 'form_html("/ara", "q", "Ara")', _t('form', 'giriş', 'arama', 'input', 'html', 'düğme', 'alan'), _W),
    Oge("sayfa", "kütüphane", "Tam web sayfası (başlık + gövde, sade stil).", 'sayfa("Başlık", baslik1("Merhaba"))', _t('sayfa', 'web', 'site', 'html', 'tam', 'döküman'), _W),
    Oge("url_coz", "kütüphane", "%20 ve + işaretlerini çözer.", 'url_coz("a+b%21")', _t('url', 'çöz', 'decode', '%', 'adres'), _W),
    Oge("sorgu_al", "kütüphane", "Sorgu metninden değer alır: sorgu_al(\"ad=Can&yas=15\", \"yas\").", 'sorgu_al("ad=Can&yas=15", "yas")', _t('sorgu', 'parametre', 'form', 'query', 'değer', 'al', 'adres'), _W),
    Oge("tarih_yil", "kütüphane", "Unix saniyesinden yıl.", 'tarih_yil(simdi())', _t('yıl', 'year', 'tarih', 'bugün', 'hangi'), _T),
    Oge("tarih_ay", "kütüphane", "Unix saniyesinden ay (1-12).", 'tarih_ay(simdi())', _t('ay', 'month', 'tarih', 'bugün'), _T),
    Oge("tarih_gun", "kütüphane", "Unix saniyesinden ayın günü.", 'tarih_gun(simdi())', _t('gün', 'day', 'tarih', 'bugün'), _T),
    Oge("tarih_saat", "kütüphane", "Unix saniyesinden saat (UTC).", 'tarih_saat(simdi())', _t('saat', 'hour', 'zaman'), _T),
    Oge("tarih_dakika", "kütüphane", "Unix saniyesinden dakika.", 'tarih_dakika(simdi())', _t('dakika', 'minute', 'zaman'), _T),
    Oge("tarih_saniye", "kütüphane", "Unix saniyesinden saniye.", 'tarih_saniye(simdi())', _t('saniye', 'second', 'zaman'), _T),
    Oge("hafta_gunu", "kütüphane", "Haftanın günü: 0 = Pazartesi ... 6 = Pazar.", 'hafta_gunu(simdi())', _t('hafta', 'günü', 'weekday', 'pazartesi'), _T),
    Oge("hafta_gunu_adi", "kütüphane", "Haftanın günü adı (Salı...).", 'hafta_gunu_adi(simdi())', _t('hafta', 'günü', 'adı', 'hangi', 'gün', 'weekday'), _T),
    Oge("ay_adi", "kütüphane", "Ay adı: ay_adi(12) = Aralık.", 'ay_adi(12)', _t('ay', 'adı', 'month', 'name'), _T),
    Oge("artik_yil_mi", "kütüphane", "Yıl artık yıl mı?", 'artik_yil_mi(2024)', _t('artık', 'yıl', 'leap', 'year'), _T),
    Oge("ayin_gun_sayisi", "kütüphane", "Ayın kaç gün olduğu.", 'ayin_gun_sayisi(2024, 2)', _t('ay', 'kaç', 'gün', 'days', 'month'), _T),
    Oge("tarih_metin", "kütüphane", "Unix saniyesini 2026-12-12 biçimine çevirir.", 'tarih_metin(simdi())', _t('tarih', 'bugün', 'date', 'göster', 'yazdır', 'metin'), _T),
    Oge("saat_metin", "kütüphane", "Unix saniyesini 15:30:05 biçimine çevirir.", 'saat_metin(simdi())', _t('saat', 'time', 'şimdi', 'göster', 'metin'), _T),
    Oge("zaman_metin", "kütüphane", "Tarih ve saati birlikte (UTC): 2026-12-12 15:30:05.", 'zaman_metin(simdi())', _t('zaman', 'tarih', 'saat', 'şimdi', 'datetime', 'bugün', 'göster'), _T),
    Oge("zaman_yap", "kütüphane", "Yıl, ay, gün, saat, dakika, saniyeden Unix saniyesi yapar.", 'zaman_yap(2024, 1, 1, 0, 0, 0)', _t('zaman', 'yap', 'tarihten', 'saniye', 'timestamp', 'fark', 'hesapla'), _T),
    Oge("json_metin", "kütüphane", "Metni JSON metin sabiti yapar (tırnak ve kaçışlarla).", 'json_metin("Can")', _t('json', 'metin', 'tırnak', 'kaçış', 'api'), _J),
    Oge("json_mantiksal", "kütüphane", "Mantıksal değeri true/false yapar.", 'json_mantiksal(doğru)', _t('json', 'mantıksal', 'true', 'false'), _J),
    Oge("json_liste", "kütüphane", "JSON dizisi yapar (elemanlar JSON metni olmalı).", 'json_liste(["1", "2"])', _t('json', 'liste', 'dizi', 'array', 'api'), _J),
    Oge("json_nesne", "kütüphane", "JSON nesnesi yapar: json_nesne(anahtarlar, değerler).", 'json_nesne(["ad"], [json_metin("Can")])', _t('json', 'nesne', 'object', 'api', 'yaz', 'oluştur'), _J),
    Oge("json_deger", "kütüphane", "JSON nesnesinden bir alanın değerini okur.", 'json_deger("{\\"ad\\":\\"Can\\"}", "ad")', _t('json', 'oku', 'alan', 'değer', 'parse', 'ayrıştır', 'api', 'cevap'), _J),
    Oge("json_ham", "kütüphane", "JSON nesnesinden alanın ham değeri (iç içe nesne/dizi için).", 'json_ham("{\\"a\\":[1,2]}", "a")', _t('json', 'ham', 'iç', 'içe', 'nesne', 'dizi'), _J),
    Oge("json_dizi_deger", "kütüphane", "JSON dizisinin i. elemanı.", 'json_dizi_deger("[5, 6]", 1)', _t('json', 'dizi', 'eleman', 'array', 'sıra'), _J),
    Oge("json_dizi_ham", "kütüphane", "JSON dizisinin i. elemanının ham değeri.", 'json_dizi_ham("[5, 6]", 0)', _t('json', 'dizi', 'ham', 'eleman'), _J),
    Oge("json_dizi_uzunluk", "kütüphane", "JSON dizisinin eleman sayısı.", 'json_dizi_uzunluk("[5, 6]")', _t('json', 'dizi', 'kaç', 'eleman', 'uzunluk'), _J),
    Oge("json_coz_metin", "kütüphane", "Ham JSON metin sabitini çözer (\\n \\\" ...).", 'json_coz_metin("\\"a\\"")', _t('json', 'çöz', 'metin', 'kaçış'), _J),
    Oge("json_var_mi", "kütüphane", "JSON nesnesinde alan var mı?", 'json_var_mi("{\\"a\\":1}", "a")', _t('json', 'var', 'alan', 'mı', 'mevcut'), _J),
    Oge("json_sayi", "kütüphane", "JSON alanını tam sayı olarak okur (yoksa varsayılan).", 'json_sayi("{\\"a\\":15}", "a", 0)', _t('json', 'sayı', 'alan', 'oku', 'tam', 'yaş'), _J),
    Oge("json_ondalik", "kütüphane", "JSON alanını ondalık sayı olarak okur (yoksa varsayılan).", 'json_ondalik("{\\"a\\":1.5}", "a", 0.0)', _t('json', 'ondalık', 'sayı', 'alan', 'oku', 'fiyat'), _J),
    Oge("json_mantiksal_oku", "kütüphane", "JSON alanı true mu?", 'json_mantiksal_oku("{\\"a\\":true}", "a")', _t('json', 'mantıksal', 'true', 'alan', 'oku', 'aktif'), _J),
    Oge("pi", "kütüphane", "Pi sayısı (ondalık).", "pi()", _t("pi", "3.14", "sayısı"), _O),
    Oge("daire_alani", "kütüphane", "Dairenin alanı (yarıçap verilir).", "daire_alani(2.0)", _t("daire", "alan", "yarıçap", "circle", "area"), _O),
    Oge("daire_cevresi", "kütüphane", "Dairenin çevresi.", "daire_cevresi(2.0)", _t("daire", "çevre", "yarıçap", "circle", "perimeter"), _O),
    Oge("yuvarla", "kütüphane", "Ondalığı n basamağa yuvarlar: yuvarla(2.567, 2) = 2.57.", "yuvarla(2.567, 2)", _t("yuvarla", "basamak", "round", "virgülden", "sonra"), _O),
    Oge("ondalik_en_az", "kütüphane", "İki ondalıktan küçüğü.", "ondalik_en_az(1.5, 2.5)", _t("küçük", "minimum", "min", "ondalık"), _O),
    Oge("ondalik_en_cok", "kütüphane", "İki ondalıktan büyüğü.", "ondalik_en_cok(1.5, 2.5)", _t("büyük", "maksimum", "max", "ondalık"), _O),
    Oge("ondalik_topla", "kütüphane", "Ondalık listenin toplamı.", "ondalik_topla([1.5, 2.5])", _t("topla", "toplam", "sum", "ondalık", "liste"), _O),
    Oge("ondalik_ortalama", "kütüphane", "Ondalık listenin ortalaması.", "ondalik_ortalama([1.0, 2.0, 4.5])", _t("ortalama", "average", "mean", "ondalık", "liste", "not"), _O),
    Oge("ondalik_en_buyuk", "kütüphane", "Ondalık listenin en büyüğü.", "ondalik_en_buyuk([1.5, 2.5])", _t("en", "büyük", "max", "ondalık", "liste"), _O),
    Oge("ondalik_en_kucuk", "kütüphane", "Ondalık listenin en küçüğü.", "ondalik_en_kucuk([1.5, 2.5])", _t("en", "küçük", "min", "ondalık", "liste"), _O),
    Oge("ondalik_sirala", "kütüphane", "Ondalık listeyi sıralar.", "ondalik_sirala([3.5, 1.5, 2.5])", _t("sırala", "sort", "ondalık", "liste"), _O),
    Oge("ondalik_listesi", "kütüphane", "Tam sayı listesini ondalık listeye çevirir.", "ondalik_listesi([1, 2])", _t("çevir", "ondalık", "liste", "dönüştür", "float"), _O),
]

# ---- tarifler: istenen şeyi yapan hazır programlar -------------------------------------
TARIFLER = [
    Oge("tarif: merhaba dünya", "tarif", "Ekrana bir şey yazan en küçük program.", 'yazdır("Merhaba dünya")',
        _t("merhaba", "dünya", "hello", "world", "başla", "ilk", "program")),
    Oge("tarif: kullanıcıdan isim al", "tarif", "Adını sorar, selam verir.",
        'let ad = istem("Adın ne? ")\nyazdır("Merhaba " + ad)',
        _t("isim", "ad", "kullanıcıdan", "selam", "sor", "al", "girdi", "input", "name"), izin="console.read"),
    Oge("tarif: ekrana yazdır", "tarif", "Metin, sayı ya da hesap sonucunu ekrana yazar.", 'yazdır("Selam")\nyazdır(2 + 3)',
        _t("ekrana", "yaz", "yazdır", "göster", "çıktı", "print", "output")),
    Oge("tarif: sayıları topla", "tarif", "İki sayı sorar ve toplar.",
        'let a = tam_oku()\nlet b = tam_oku()\nyazdır(a + b)', _t("iki", "sayı", "topla", "toplam", "hesap", "makinesi", "calculator", "add"), izin="console.read"),
    Oge("tarif: 1'den n'ye say", "tarif", "Döngü ile sayı sayar.",
        'let i = 1\niken i <= 10\n    yazdır(i)\n    i = i + 1\nson',
        _t("döngü", "say", "tekrar", "loop", "while", "1", "10", "kadar", "sayı", "yazdır")),
    Oge("tarif: listenin her elemanı", "tarif", "Liste üzerinde dolaşır.",
        'for meyve içinde ["elma", "armut", "kiraz"]\n    yazdır(meyve)\nend',
        _t("liste", "her", "eleman", "dolaş", "for", "gez", "foreach", "döngü", "meyve")),
    Oge("tarif: asal sayıları bul", "tarif", "1-50 arasındaki asal sayıları yazar.",
        'içe_aktar "std/matematik.can"\nlet i = 2\niken i <= 50\n    eğer asal_mi(i)\n        yazdır(i)\n    son\n    i = i + 1\nson',
        _t("asal", "sayı", "bul", "prime", "listele", "yazdır"), "std/matematik.can"),
    Oge("tarif: faktöriyel hesapla", "tarif", "Bir sayının faktöriyelini yazar.",
        'içe_aktar "std/matematik.can"\nyazdır(faktoriyel(6))', _t("faktöriyel", "faktoriyel", "factorial", "hesapla"), "std/matematik.can"),
    Oge("tarif: fibonacci dizisi", "tarif", "İlk 15 Fibonacci sayısını yazar.",
        'içe_aktar "std/matematik.can"\nlet i = 0\niken i < 15\n    yazdır(fibonacci(i))\n    i = i + 1\nson',
        _t("fibonacci", "dizi", "fib", "sequence"), "std/matematik.can"),
    Oge("tarif: sayı tahmin oyunu", "tarif", "Bilgisayarın tuttuğu sayıyı tahmin et.",
        'let gizli = 42\nlet tahmin = 0\niken tahmin != gizli\n    tahmin = tam_oku()\n    eğer tahmin < gizli\n        yazdır("Daha büyük")\n    son\n    eğer tahmin > gizli\n        yazdır("Daha küçük")\n    son\nson\nyazdır("Bildin!")',
        _t("tahmin", "oyun", "sayı", "game", "guess", "tut"), izin="console.read"),
    Oge("tarif: listeyi sırala", "tarif", "Sayıları küçükten büyüğe dizer.",
        'içe_aktar "std/liste.can"\nyazdır(liste_sirala([5, 2, 9, 1]))', _t("sırala", "sort", "diz", "sıra", "liste", "küçükten", "büyüğe"), "std/liste.can"),
    Oge("tarif: en büyük sayıyı bul", "tarif", "Listenin en büyüğü.",
        'içe_aktar "std/liste.can"\nyazdır(liste_en_buyuk([3, 9, 2]))', _t("en", "büyük", "bul", "maksimum", "max", "liste"), "std/liste.can"),
    Oge("tarif: ortalama hesapla", "tarif", "Not ortalaması.",
        'içe_aktar "std/liste.can"\nyazdır(liste_ortalama([70, 85, 100]))', _t("ortalama", "not", "average", "mean", "hesapla"), "std/liste.can"),
    Oge("tarif: kelimeyi ters yaz", "tarif", "Metni tersten yazar, palindrom kontrolü yapar.",
        'içe_aktar "std/metin.can"\nyazdır(ters_metin("kalem"))\nyazdır(palindrom_mu("kayak"))', _t("ters", "kelime", "palindrom", "kayak", "yaz"), "std/metin.can"),
    Oge("tarif: dosyaya kaydet ve oku", "tarif", "Bir notu dosyaya yazar, geri okur.",
        'dosya_yaz("not.txt", "merhaba")\nyazdır(dosya_oku("not.txt"))',
        _t("dosya", "kaydet", "yaz", "oku", "not", "sakla", "file", "save"), izin="filesystem.read,filesystem.write"),
    Oge("tarif: büyüyen liste", "tarif", "Boş listeye eleman ekleyerek kareler listesi yapar.",
        'let kareler: liste[tam] = liste_yap(0, 0)\nlet i = 1\niken i <= 5\n    kareler = liste_ekle(kareler, i * i)\n    i = i + 1\nson\nyazdır(kareler)',
        _t("liste", "ekle", "büyüt", "boş", "sonuna", "eleman", "topla", "biriktir", "append", "kareler")),
    Oge("tarif: metni parçala", "tarif", "Virgülle ayrılmış metni listeye böler, tekrar birleştirir.",
        'içe_aktar "std/metin.can"\nlet parcalar = ayir("elma,armut,kiraz", ",")\nyazdır(parcalar)\nyazdır(birlestir(parcalar, " - "))',
        _t("metni", "parçala", "böl", "ayır", "split", "virgül", "birleştir", "csv", "kelimelere"), "std/metin.can"),
    Oge("tarif: yazıda kelime say", "tarif", "Cümledeki kelimeleri ve sesli harfleri sayar.",
        'içe_aktar "std/metin.can"\nlet c = "can dili çok güzel"\nyazdır(kelime_say(c))\nyazdır(sesli_say(c))',
        _t("kelime", "say", "cümle", "yazı", "sesli", "harf", "kaç"), "std/metin.can"),
    Oge("tarif: daire alanı", "tarif", "Yarıçaptan alan ve çevre.",
        'içe_aktar "std/ondalik.can"\nyazdır(yuvarla(daire_alani(3.0), 2))\nyazdır(yuvarla(daire_cevresi(3.0), 2))',
        _t("daire", "alan", "çevre", "yarıçap", "pi", "geometri", "yuvarla"), "std/ondalik.can"),
    Oge("tarif: web sitesi yap", "tarif", "Tarayıcıda açılan bir site: dosyayı kaydet, `can web site.can` ile çalıştır, http://localhost:8000 adresini aç.",
        'içe_aktar "std/web.can"\nfn istek(yol: metin, sorgu: metin): metin\n    eğer yol == "/"\n        döndür sayfa("Ana sayfa", baslik1("Merhaba!") + paragraf("CAN ile yazıldı."))\n    son\n    döndür "DURUM 404\\n" + sayfa("Yok", baslik1("404"))\nson',
        _t("web", "site", "sitesi", "internet", "sayfa", "html", "sunucu", "tarayıcı", "website", "server", "yap"), "std/web.can"),
    Oge("tarif: klasörü web'de sun", "tarif", "Hazır HTML/CSS dosyalarını yerel sunucuyla yayınla (terminalde çalıştır): can sunucu klasor",
        "# terminalde:  python -m can sunucu siteklasoru --port 8000",
        _t("klasör", "sun", "yayınla", "html", "css", "statik", "site", "sunucu", "serve", "web", "tarayıcı")),
    Oge("tarif: bugünün tarihi", "tarif", "Şu anki tarih ve saati (UTC) yazar.",
        'içe_aktar "std/tarih.can"\nyazdır(zaman_metin(simdi()))\nyazdır(hafta_gunu_adi(simdi()))',
        _t("bugün", "tarih", "saat", "şimdi", "gün", "zaman", "date", "time", "hangi"), "std/tarih.can"),
    Oge("tarif: internetten veri çek", "tarif", "Bir adresten metin indirir, JSON alanını okur.",
        'içe_aktar "std/json.can"\nlet cevap = web_al("http://localhost:8000/api/saat")\nyazdır(json_deger(cevap, "mesaj"))',
        _t("internet", "veri", "çek", "indir", "api", "json", "web", "http", "adres", "get"), "std/json.can", "network.connect"),
    Oge("tarif: hazır proje başlat", "tarif", "Çalışan bir başlangıç projesi oluşturur (terminalde): can yeni web sitem | hesap | oyun | not | veri",
        "# terminalde:  python -m can yeni web sitem",
        _t("yeni", "proje", "başlat", "şablon", "hazır", "örnek", "oluştur", "template", "başla", "site", "oyun", "hesap")),
    Oge("tarif: yapay zekaya program yazdır", "tarif", "Ne istediğini anlat, Claude CAN programını yazsın; CAN denetler, hata varsa düzelttirir (terminalde, ANTHROPIC_API_KEY gerekir).",
        '# terminalde:  python -m can yaz "kelime sıklığını sayan bir program" -o sayac.can',
        _t("yapay", "zeka", "yazdır", "yaz", "otomatik", "ai", "claude", "program", "kendisi", "üret", "oluştur")),
    Oge("tarif: sözlük kullan", "tarif", "Anahtar → değer tablosu.",
        'let yas: sözlük[metin, tam] = {"Ali": 20, "Ayşe": 22}\nyazdır(yas["Ali"])\nyazdır(anahtar_var(yas, "Can"))',
        _t("sözlük", "tablo", "anahtar", "değer", "dict", "map", "rehber")),
    Oge("tarif: fonksiyon yaz", "tarif", "Kendi komutunu tanımla.",
        'fn selam(ad: metin): metin\n    döndür "Merhaba " + ad\nson\nyazdır(selam("Can"))',
        _t("fonksiyon", "komut", "tanımla", "function", "def", "yeni", "kendi", "işlev")),
    Oge("tarif: kayıt (struct) tanımla", "tarif", "Birkaç alanı bir arada tutar.",
        'record Kisi\n    ad: metin\n    yas: tam\nend\nlet k = Kisi("Can", 15)\nyazdır(k.ad)',
        _t("kayıt", "record", "struct", "nesne", "alan", "kişi", "sınıf")),
    Oge("tarif: hata güvenli sayı oku", "tarif", "Yanlış girişte çökmeden metni sayıya çevirir.",
        'let s = tam_dene("12x")\neğer başarılı(s)\n    yazdır(değer(s))\ndeğilse\n    yazdır(hata_metni(s))\nson',
        _t("hata", "güvenli", "çökme", "dene", "geçersiz", "sayı", "doğrula", "try", "error")),
    Oge("tarif: çarpım tablosu", "tarif", "1-10 çarpım tablosu.",
        'let i = 1\niken i <= 10\n    yazdır(metin_yap(i) + " x 7 = " + metin_yap(i * 7))\n    i = i + 1\nson',
        _t("çarpım", "tablo", "çarpma", "multiplication", "table")),
    Oge("tarif: dosyaları listele", "tarif", "Klasördeki dosyaları yazar.",
        'for d içinde dizin_listele()\n    yazdır(d)\nend', _t("dosyaları", "klasör", "listele", "dizin", "ls"), izin="filesystem.list"),
]

SOZDIZIMI = [
    Oge("eğer / değilse / son", "sözdizimi", "Koşul.", 'eğer x > 3\n    yazdır("büyük")\ndeğilse\n    yazdır("küçük")\nson',
        _t("eğer", "koşul", "if", "else", "değilse", "ise", "şart")),
    Oge("iken ... son", "sözdizimi", "Koşul doğru olduğu sürece tekrar eder.", "iken i < 10\n    i = i + 1\nson",
        _t("iken", "döngü", "while", "tekrar", "sürece")),
    Oge("for ... içinde", "sözdizimi", "Listenin her elemanı için.", "for x içinde liste\n    yazdır(x)\nend",
        _t("for", "içinde", "döngü", "her", "foreach", "liste")),
    Oge("fn", "sözdizimi", "Fonksiyon tanımı.", "fn kare(x: tam): tam\n    döndür x * x\nson", _t("fn", "fonksiyon", "function", "işlev", "tanım")),
    Oge("içe_aktar", "sözdizimi", "Başka dosya veya standart kütüphaneyi kullanır.", 'içe_aktar "std/matematik.can"',
        _t("içe", "aktar", "import", "kütüphane", "library", "modül", "include")),
    Oge("kır / devam", "sözdizimi", "Döngüden çık / sonraki tura geç (break, continue).", "kır\ndevam",
        _t("kır", "çık", "break", "continue", "devam", "döngüden")),
]

HEPSI = YERLESIK + KUTUPHANE + TARIFLER + SOZDIZIMI
_AD_KUMESI = {o.ad: o for o in YERLESIK + KUTUPHANE}
_ANAHTAR_KELIMELER = ["eğer", "değilse", "iken", "son", "fn", "fonksiyon", "döndür", "let", "değişken", "for", "içinde",
                      "kır", "devam", "record", "kayıt", "içe_aktar", "doğru", "yanlış", "ve", "veya", "değil", "end", "return", "if", "else", "while", "import"]


# ---- Türkçe metin eşleme -------------------------------------------------------------
_TR = str.maketrans({"ı": "i", "İ": "i", "I": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g",
                     "ü": "u", "Ü": "u", "ö": "o", "Ö": "o", "ç": "c", "Ç": "c"})


def normalize(metin: str) -> str:
    metin = metin.translate(_TR).lower()
    metin = unicodedata.normalize("NFKD", metin)
    return "".join(c for c in metin if not unicodedata.combining(c))


def _kok(kelime: str) -> str:
    """Kaba kök: Türkçe ekleri atmak yerine ilk 5 harfe bakılır (bulunuyor/bulmak -> bulun/bulma ~ bul)."""
    return kelime[:5]


_ETKISIZ = {"bir", "bu", "ve", "ile", "icin", "gibi", "bana", "ben", "istiyorum", "yapmak", "yap", "nasil", "olsun", "lazim",
            "program", "kod", "komut", "ne", "mi", "mu", "de", "da", "the", "a", "to", "how", "do", "i", "want", "make", "write"}


def _sozcukler(metin: str) -> list:
    return [s for s in re.findall(r"[a-z0-9_']+", normalize(metin)) if s not in _ETKISIZ]


def _puan(sorgu: list, oge: Oge) -> float:
    if not sorgu:
        return 0.0
    anahtar = [normalize(a) for a in oge.anahtar]
    anahtar_kok = {_kok(a) for a in anahtar}
    ad = normalize(oge.ad)
    ad_parcalari = re.findall(r"[a-z0-9]+", ad)
    toplam = 0.0
    for s in sorgu:
        k = _kok(s)
        if s == ad:
            toplam += 6.0
        elif s in ad_parcalari:
            toplam += 3.0
        elif k in {_kok(p) for p in ad_parcalari}:
            toplam += 2.0
        if s in anahtar:
            toplam += 2.0
        elif k in anahtar_kok:
            toplam += 1.5
        elif len(s) >= 4:
            yakin = difflib.get_close_matches(s, anahtar + ad_parcalari, n=1, cutoff=0.82)
            if yakin:
                toplam += 1.0
    # kısa ve odaklı öneriler için hafif ceza: çok sayıda anahtar sözcüğü olan genel öğeler öne geçmesin
    toplam = toplam / (1.0 + 0.04 * len(anahtar))
    if oge.tur == "tarif":
        toplam *= 1.25
    return toplam


@dataclass
class Oneri:
    oge: Oge
    puan: float
    ek: dict = field(default_factory=dict)

    def metin(self) -> str:
        o = self.oge
        satirlar = [f"• {o.ad}  [{o.tur}]", f"  {o.aciklama}"]
        if o.ornek:
            satirlar.append("  örnek:")
            satirlar += ["    " + l for l in o.ornek.splitlines()]
        notlar = []
        if o.ice_aktar and 'içe_aktar "' + o.ice_aktar not in o.ornek:
            notlar.append(f'başa ekle: içe_aktar "{o.ice_aktar}"')
        if o.izin:
            notlar.append(f"çalıştırırken: --allow {o.izin}")
        satirlar += ["  (" + n + ")" for n in notlar]
        return "\n".join(satirlar)


def oner(istek: str, en_fazla: int = 4) -> list:
    """İsteği anlar; en uygun komutları/tarifleri puana göre döndürür."""
    sorgu = _sozcukler(istek)
    puanli = [(Oneri(o, _puan(sorgu, o))) for o in HEPSI]
    puanli = [p for p in puanli if p.puan >= 1.5]
    puanli.sort(key=lambda p: (-p.puan, p.oge.ad))
    # tarif başa gelsin ama komutlar da görünsün: en iyi 2 tarif + kalan komutlar
    return puanli[:en_fazla]


def oner_metni(istek: str, en_fazla: int = 4) -> str:
    sonuc = oner(istek, en_fazla)
    if not sonuc:
        yakin = difflib.get_close_matches(normalize(istek), [normalize(o.ad) for o in HEPSI], n=3, cutoff=0.5)
        ipucu = "\nBelki şunlardan birini kastettin: " + ", ".join(yakin) if yakin else ""
        return ("Bunu tam anlayamadım. Daha farklı anlat (ör. \"listeyi sırala\", \"dosyaya yaz\", \"asal sayı bul\")." + ipucu
                + "\nHer şeyi görmek için: can yardim --hepsi\nYapay zekadan yardım için: can yardim --ai \"sorun\"")
    return "\n\n".join(p.metin() for p in sonuc)


_BAGLAC = re.compile(r"\s*(?:,|;|\bve\b|\bsonra\b|\bardından\b|\bardindan\b|\bdaha sonra\b|\bsonrasında\b|\bthen\b|\band then\b|\band\b)\s*", re.IGNORECASE)


def plan(istek: str) -> list:
    """Birden çok iş içeren isteği adımlara böler; her adım için en uygun öneriyi seçer: [(adım, Oneri|None), ...]."""
    adimlar = [a.strip() for a in _BAGLAC.split(istek) if len(a.strip()) > 2]
    return [(a, (oner(a, 1) or [None])[0]) for a in adimlar]


def plan_metni(istek: str) -> str:
    adimlar = plan(istek)
    if len(adimlar) < 2:
        return oner_metni(istek)
    satirlar, ice, izin = ["İsteğini adımlara böldüm:"], [], []
    for no, (adim, p) in enumerate(adimlar, 1):
        if p is None:
            satirlar.append(f"{no}. {adim}  →  (uygun komut bulamadım; farklı anlatmayı dene)")
            continue
        o = p.oge
        satirlar.append(f"{no}. {adim}  →  {o.ad}")
        satirlar.append(f"     {o.aciklama}")
        for l in o.ornek.splitlines():
            if not l.startswith("içe_aktar"):
                satirlar.append(f"     {l}")
        if o.ice_aktar and o.ice_aktar not in ice:
            ice.append(o.ice_aktar)
        for i in filter(None, o.izin.split(",")):
            if i not in izin:
                izin.append(i)
    if ice:
        satirlar.append("Programın başına ekle: " + "  ".join(f'içe_aktar "{i}"' for i in ice))
    if izin:
        satirlar.append("Çalıştırırken: --allow " + ",".join(izin))
    return "\n".join(satirlar)


def tamamla(onek: str, en_fazla: int = 8) -> list:
    """Yazılmakta olan adın olası tamamlamaları."""
    n = normalize(onek)
    if not n:
        return []
    adaylar = sorted({o.ad for o in YERLESIK + KUTUPHANE} | set(_ANAHTAR_KELIMELER))
    bas = [a for a in adaylar if normalize(a).startswith(n)]
    iceren = [a for a in adaylar if n in normalize(a) and a not in bas]
    benzer = difflib.get_close_matches(n, [normalize(a) for a in adaylar], n=3, cutoff=0.6)
    benzer = [a for a in adaylar if normalize(a) in benzer and a not in bas and a not in iceren]
    return (bas + iceren + benzer)[:en_fazla]


# ---- program kontrolü ----------------------------------------------------------------
_AD_RE = re.compile(r"(?<![\w\"'.])([^\W\d]\w*)\s*\(")
_BILDIRIM_RE = re.compile(r"\b(?:fn|fonksiyon|record|kayıt)\s+([^\W\d]\w*)")
_IZIN_YERLESIK = {o.ad: o.izin for o in YERLESIK if o.izin}
_IZIN_YERLESIK.update({"read_text": "filesystem.read", "write_text": "filesystem.write", "list_directory": "filesystem.list", "read_line": "console.read",
                       "read_int": "console.read", "prompt": "console.read"})


def _bos_metinler(kaynak: str) -> str:
    """Tırnak içindeki metinleri ve açıklamaları boşaltır (ad aramasını yanıltmasın)."""
    kaynak = re.sub(r'"(?:[^"\\\n]|\\.)*"', '""', kaynak)
    return re.sub(r"#.*", "", kaynak)


def kontrol(kaynak: str) -> list:
    """Programı okur ve yardımcı öneriler döndürür (hata değil, ipucu): [(satır, mesaj), ...]."""
    from .rules import BUILTINS, RESULT_FUNCS

    temiz = _bos_metinler(kaynak)
    tanimli = set(_BILDIRIM_RE.findall(temiz))
    tanimli |= set(BUILTINS) | set(RESULT_FUNCS) | set(_ANAHTAR_KELIMELER) | {"yazdır", "print", "yaz"}
    ice_aktarilanlar = set(re.findall(r'(?:içe_aktar|import)\s+"(std/[\w]+\.can)"', kaynak))
    # her kayıt tanımı kendi adıyla yapıcı olarak çağrılır; let ile atanan işlev değerleri de çağrılabilir
    tanimli |= set(re.findall(r"\b(?:let|değişken)\s+([^\W\d]\w*)", temiz))
    for parametreler in re.findall(r"\b(?:fn|fonksiyon)\s+\w+\s*\(([^)]*)\)", temiz):
        tanimli |= {p.split(":")[0].strip() for p in parametreler.split(",") if p.strip()}
    ipuclari, gorulen = [], set()
    kutuphane_ad = {}
    for o in KUTUPHANE:
        kutuphane_ad[o.ad] = o
    for no, satir in enumerate(temiz.splitlines(), 1):
        if re.match(r"\s*(?:fn|fonksiyon|record|kayıt)\b", satir):
            continue
        for ad in _AD_RE.findall(satir):
            if (no, ad) in gorulen:
                continue
            gorulen.add((no, ad))
            if ad in kutuphane_ad and kutuphane_ad[ad].ice_aktar not in ice_aktarilanlar and ad not in tanimli:
                ipuclari.append((no, f'{ad}: standart kütüphanede; başa şunu ekle: içe_aktar "{kutuphane_ad[ad].ice_aktar}"'))
                continue
            if ad in tanimli or ad in kutuphane_ad:
                if ad in _IZIN_YERLESIK:
                    ipuclari.append((no, f"{ad}: çalıştırırken izin gerekir: --allow {_IZIN_YERLESIK[ad]}"))
                continue
            adaylar = sorted(set(_AD_KUMESI) | tanimli | set(_ANAHTAR_KELIMELER))
            yakin = difflib.get_close_matches(ad, adaylar, n=3, cutoff=0.6)
            if not yakin:
                n = normalize(ad)
                yakin = [a for a in adaylar if normalize(a) == n]
            if yakin:
                ipuclari.append((no, f"{ad}: tanımsız. Bunu mu demek istedin: {', '.join(yakin)}?"))
            else:
                bulunan = oner(ad.replace("_", " "), 2)
                ek = f" Belki: {', '.join(p.oge.ad for p in bulunan)}." if bulunan else ""
                ipuclari.append((no, f"{ad}: tanımsız bir komut.{ek}"))
    return ipuclari


def kontrol_metni(kaynak: str) -> str:
    ipuclari = kontrol(kaynak)
    if not ipuclari:
        return "Her şey yolunda görünüyor; önerilecek bir şey yok."
    return "\n".join(f"  satır {no}: {mesaj}" for no, mesaj in ipuclari)


# ---- isteğe bağlı yapay zeka -----------------------------------------------------------
YZ_MODEL = "claude-sonnet-5-5"
YZ_ADRES = "https://api.anthropic.com/v1/messages"


def _kilavuz() -> str:
    """Modele verilen kısa CAN başvurusu: komutlar, kütüphane ve sözdizimi."""
    satirlar = ["CAN: Türkçe/İngilizce anahtar sözcüklü, basit bir programlama dili. Python değildir.",
                "Blok açan satırlar (eğer, iken, fn) `son` ile kapanır. Değişken: let ad = değer. Ekrana yazma: yazdır(...).",
                "Tam sayılarda `/` yok (bölüm için std/matematik.can içindeki bolum). Listeye eleman eklemek için: xs = liste_ekle(xs, değer); n elemanlı liste: liste_yap(n, başlangıç). `+` ile liste birleşmez.",
                "Anahtar sözcükler değişken/parametre adı olamaz (örn. `son`).",
                "Yerleşik komutlar:"]
    satirlar += [f"- {o.ad}: {o.aciklama}" for o in YERLESIK]
    satirlar.append('Standart kütüphane (içe_aktar "std/matematik.can" | "std/metin.can" | "std/liste.can" | "std/ondalik.can"):')
    satirlar += [f"- {o.ad}: {o.aciklama} ({o.ice_aktar})" for o in KUTUPHANE]
    satirlar.append("Sözdizimi örnekleri:")
    satirlar += [f"{o.ad}:\n{o.ornek}" for o in SOZDIZIMI]
    return "\n".join(satirlar)


def yapay_zeka(soru: str, anahtar: str = None, gonder=None) -> str:
    """Claude'a sorar. ANTHROPIC_API_KEY yoksa çevrimdışı öneriyle döner. `gonder` testler içindir."""
    anahtar = anahtar if anahtar is not None else os.environ.get("ANTHROPIC_API_KEY", "")
    if not anahtar and gonder is None:
        return ("Yapay zeka için ANTHROPIC_API_KEY ortam değişkeni gerekli (Windows: set ANTHROPIC_API_KEY=...). "
                "Şimdilik çevrimdışı önerim:\n\n" + oner_metni(soru))
    govde = {"model": YZ_MODEL, "max_tokens": 1500,
             "system": "Sen CAN programlama dilinin yardımcısısın. Türkçe cevap ver. Yalnızca aşağıdaki CAN başvurusundaki "
                       "komutları ve sözdizimini kullanarak kısa, çalışır CAN kodu yaz; kodu ``` içinde ver ve gerekli "
                       "içe_aktar / --allow bilgisini söyle.\n\n" + _kilavuz(),
             "messages": [{"role": "user", "content": soru}]}
    try:
        if gonder is not None:
            cevap = gonder(govde)
        else:
            import urllib.request
            istek = urllib.request.Request(YZ_ADRES, data=json.dumps(govde).encode("utf-8"), method="POST",
                                           headers={"content-type": "application/json", "x-api-key": anahtar,
                                                    "anthropic-version": "2023-06-01"})
            with urllib.request.urlopen(istek, timeout=60) as r:
                cevap = json.loads(r.read().decode("utf-8"))
        return "".join(b.get("text", "") for b in cevap.get("content", []) if b.get("type") == "text").strip() or "(boş cevap)"
    except Exception as exc:  # ağ, anahtar, kota: yardımcı asla çökmemeli
        return f"Yapay zekaya ulaşılamadı ({type(exc).__name__}: {exc}). Çevrimdışı önerim:\n\n" + oner_metni(soru)


_KOD_BLOGU = re.compile(r"```(?:can|CAN)?[ \t]*\n(.*?)```", re.S)


def kod_ayikla(cevap: str) -> str:
    """Modelin cevabındaki ilk kod bloğu (yoksa cevabın kendisi)."""
    m = _KOD_BLOGU.search(cevap)
    return (m.group(1) if m else cevap).strip("\n") + "\n"


def kaynak_dogrula(kaynak: str):
    """Programı çalıştırmadan denetler: söz dizimi, içe aktarmalar, tür kuralları, tanımsız adlar.
    Sorun yoksa None, varsa kısa bir hata metni döner."""
    from .engine import load_program
    from .errors import CANError
    from .lower import LowerError, lower_statements
    try:
        program = load_program(kaynak, Path.cwd())
    except CANError as exc:
        return str(exc)
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}"
    try:
        lower_statements(program)
    except LowerError as exc:
        mesaj = str(exc)
        if "desteklenmeyen" not in mesaj and "dışında" not in mesaj and "desteklenmiyor (IR" not in mesaj:
            return mesaj
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}"
    sorunlar = [f"satır {no}: {m}" for no, m in kontrol(kaynak) if "tanımsız" in m]
    return "; ".join(sorunlar) if sorunlar else None


def program_yaz(istek: str, deneme: int = 3, anahtar: str = None, gonder=None) -> dict:
    """İsteğe göre Claude'a CAN programı yazdırır, CAN ile denetler, hata varsa hatayı geri verip düzelttirir.
    Döner: {"kod": str, "tamam": bool, "hata": str|None, "deneme": int, "notlar": [..]}"""
    anahtar = anahtar if anahtar is not None else os.environ.get("ANTHROPIC_API_KEY", "")
    if not anahtar and gonder is None:
        return {"kod": "", "tamam": False, "hata": "ANTHROPIC_API_KEY yok", "deneme": 0, "notlar": []}
    sistem = ("Sen CAN programlama dilinin program yazarısın. Kullanıcının istediği programı YALNIZCA aşağıdaki başvurudaki komutlar ve "
              "sözdizimiyle yaz. Cevabında tek bir ``` kod bloğu ver, başka açıklama yazma. Girdi gerekiyorsa istem(...) kullan. "
              "Bir hata mesajı gelirse kodu düzeltip yine tek kod bloğu ver.\n\n" + _kilavuz())
    mesajlar = [{"role": "user", "content": istek}]
    son_hata, kod = None, ""
    for n in range(1, deneme + 1):
        govde = {"model": YZ_MODEL, "max_tokens": 3000, "system": sistem, "messages": mesajlar}
        try:
            if gonder is not None:
                cevap = gonder(govde)
            else:
                import urllib.request
                istek_ = urllib.request.Request(YZ_ADRES, data=json.dumps(govde).encode("utf-8"), method="POST",
                                                headers={"content-type": "application/json", "x-api-key": anahtar,
                                                         "anthropic-version": "2023-06-01"})
                with urllib.request.urlopen(istek_, timeout=90) as r:
                    cevap = json.loads(r.read().decode("utf-8"))
        except Exception as exc:
            return {"kod": kod, "tamam": False, "hata": f"Yapay zekaya ulaşılamadı ({type(exc).__name__}: {exc})", "deneme": n, "notlar": []}
        metin = "".join(b.get("text", "") for b in cevap.get("content", []) if b.get("type") == "text")
        kod = kod_ayikla(metin)
        son_hata = kaynak_dogrula(kod)
        if son_hata is None:
            notlar = [m for _, m in kontrol(kod) if "izin" in m or "içe_aktar" in m]
            return {"kod": kod, "tamam": True, "hata": None, "deneme": n, "notlar": notlar}
        mesajlar += [{"role": "assistant", "content": metin},
                     {"role": "user", "content": f"Bu kod CAN'de hata verdi: {son_hata}\nKodu düzelt ve yalnızca tek kod bloğu ver."}]
    return {"kod": kod, "tamam": False, "hata": son_hata, "deneme": deneme, "notlar": []}


def hepsi_metni() -> str:
    cikti = []
    for baslik, liste in (("Yerleşik komutlar", YERLESIK), ("Standart kütüphane", KUTUPHANE), ("Sözdizimi", SOZDIZIMI), ("Tarifler", TARIFLER)):
        cikti.append(f"== {baslik} ==")
        cikti += [f"  {o.ad:<26} {o.aciklama}" for o in liste]
    return "\n".join(cikti)


def yardim_main(argv: list) -> int:
    """`can yardim ...` / `can oner ...` / `can kontrol dosya.can` / `can tamamla ön`."""
    import sys
    komut, *geri = argv
    k = normalize(komut)
    if k == "kontrol":
        if not geri:
            print("kullanım: can kontrol dosya.can")
            return 2
        try:
            print(kontrol_metni(Path(geri[0]).read_text(encoding="utf-8")))
        except OSError as exc:
            print(f"Dosya okunamadı: {exc}")
            return 1
        return 0
    if k == "yaz":
        cikis = None
        if "-o" in geri:
            i = geri.index("-o")
            cikis = geri[i + 1] if i + 1 < len(geri) else None
            geri = geri[:i] + geri[i + 2:]
        istek = " ".join(geri)
        if not istek:
            print('kullanım: can yaz "istediğin program" [-o program.can]   (ANTHROPIC_API_KEY gerekir)')
            return 2
        sonuc = program_yaz(istek)
        if sonuc["hata"] == "ANTHROPIC_API_KEY yok":
            print("Programı yapay zekaya yazdırmak için ANTHROPIC_API_KEY gerekli (Windows: set ANTHROPIC_API_KEY=...).\nŞimdilik çevrimdışı önerim:\n")
            print(plan_metni(istek))
            return 1
        print(sonuc["kod"])
        if sonuc["tamam"]:
            print(f"-- CAN denetimini geçti ({sonuc['deneme']}. denemede).")
            for n in sonuc["notlar"]:
                print("-- " + n)
        else:
            print(f"-- UYARI: program denetimi geçemedi: {sonuc['hata']}")
        if cikis and sonuc["kod"]:
            yol = Path(cikis)
            if yol.exists():
                print(f"-- {cikis} zaten var, üzerine yazılmadı.")
                return 1
            yol.write_text(sonuc["kod"], encoding="utf-8")
            print(f"-- {cikis} dosyasına kaydedildi.")
        return 0 if sonuc["tamam"] else 1
    if k == "tamamla":
        print("\n".join(tamamla(" ".join(geri))) or "(öneri yok)")
        return 0
    yz = "--ai" in geri
    hepsi = "--hepsi" in geri
    istek = " ".join(a for a in geri if a not in ("--ai", "--hepsi"))
    if hepsi:
        print(hepsi_metni())
        return 0
    if not istek:
        print('kullanım: can oner "ne yapmak istiyorsun"   |   can yardim --ai "soru"   |   can yardim --hepsi\n'
              "          can kontrol dosya.can           |   can tamamla uz")
        return 2
    print(yapay_zeka(istek) if yz else plan_metni(istek))
    return 0


KOMUTLAR = {"yardim", "yardım", "oner", "öner", "kontrol", "tamamla", "ne", "yaz"}


_TANIMSIZ_RE = re.compile(r"Tanımsız (fonksiyon|değişken)(?: veya [^:]*)?: (\w+)")


def hata_ipucu(mesaj: str, kaynak: str = "") -> str:
    """Bir "Tanımsız ..." hata mesajı için ipucu üretir ("" = ipucu yok). 2.8.1: CLI hatanın altına ekler."""
    m = _TANIMSIZ_RE.search(mesaj)
    if not m:
        return ""
    tur, ad = m.groups()
    if ad in {o.ad for o in KUTUPHANE}:
        o = next(o for o in KUTUPHANE if o.ad == ad)
        return f'İpucu: {ad} standart kütüphanede. Programın başına şunu ekle: içe_aktar "{o.ice_aktar}"'
    temiz = _bos_metinler(kaynak)
    yerel = set(_BILDIRIM_RE.findall(temiz)) | set(re.findall(r"\b(?:let|değişken)\s+([^\W\d]\w*)", temiz))
    adaylar = sorted(yerel | set(_AD_KUMESI) | set(_ANAHTAR_KELIMELER))
    yakin = []
    if tur == "değişken":  # a misspelt variable is most likely one of the program's own names
        yakin = difflib.get_close_matches(ad, sorted(yerel), n=3, cutoff=0.6)
    if not yakin:
        yakin = difflib.get_close_matches(ad, adaylar, n=3, cutoff=0.6)
    if not yakin:
        n = normalize(ad)
        yakin = [a for a in adaylar if normalize(a) == n]
    if yakin:
        return f"İpucu: bunu mu demek istedin: {', '.join(yakin)}?"
    bulunan = oner(ad.replace("_", " "), 2)
    if bulunan:
        return "İpucu: belki şunlardan biri işine yarar: " + ", ".join(p.oge.ad for p in bulunan)
    return ""
