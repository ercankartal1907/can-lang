"""std/ kütüphaneleri (Gemini taslakları, CAN'da doğrulandı): her modül tek programda çalışır, çıktı satır satır karşılaştırılır."""
import os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# modül -> [(ifade, beklenen çıktı)]; ifade yazdır(...) içine konur
CASES = {
 "dogrusal": [
  ("dogrusal_vektor_topla([1.0, 2.0], [3.0, 4.0])", "[4.0, 6.0]"),
  ("uzunluk(dogrusal_vektor_topla([1.0], [1.0, 2.0]))", "0"),
  ("dogrusal_vektor_cikar([5.0, 3.0], [2.0, 1.0])", "[3.0, 2.0]"),
  ("dogrusal_skaler_carp([1.0, -2.0], 3.0)", "[3.0, -6.0]"),
  ("dogrusal_nokta_carpim([1.0, 2.0, 3.0], [4.0, 5.0, 6.0])", "32.0"),
  ("dogrusal_norm([3.0, 4.0])", "5.0"),
  ("dogrusal_normalize([3.0, 4.0])", "[0.6, 0.8]"),
  ("dogrusal_kosinus_benzerlik([1.0, 0.0], [0.0, 1.0])", "0.0"),
  ("dogrusal_birim_matris(2)", "[1.0, 0.0, 0.0, 1.0]"),
  ("dogrusal_matris_al([1.0, 2.0, 3.0, 4.0], 2, 1, 0)", "3.0"),
  ("dogrusal_devrik([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], 2, 3)", "[1.0, 4.0, 2.0, 5.0, 3.0, 6.0]"),
  ("dogrusal_matris_carp([1.0, 2.0, 3.0, 4.0], 2, 2, [5.0, 6.0, 7.0, 8.0], 2)", "[19.0, 22.0, 43.0, 50.0]"),
  ("uzunluk(dogrusal_matris_carp([1.0, 2.0], 1, 2, [3.0, 4.0, 5.0], 1))", "0"),
 ],
 "oyun_fizik": [
  ("oyun_fizik_mesafe_kare(-3.0, -4.0, 0.0, 0.0)", "25.0"),
  ("oyun_fizik_mesafe(0.0, 0.0, 6.0, 8.0)", "10.0"),
  ("oyun_fizik_daire_carp(0.0, 0.0, 10.0, 15.0, 0.0, 10.0)", "True"),
  ("oyun_fizik_daire_carp(0.0, 0.0, 5.0, 20.0, 0.0, 5.0)", "False"),
  ("oyun_fizik_nokta_daire(3.0, 4.0, 0.0, 0.0, 5.0)", "True"),
  ("oyun_fizik_sinirla(15.0, 0.0, 10.0)", "10.0"),
  ("oyun_fizik_sinirla(-5.0, 0.0, 10.0)", "0.0"),
  ("oyun_fizik_lerp(0.0, 100.0, 0.25)", "25.0"),
  ("oyun_fizik_daire_kutu(12.0, 5.0, 2.0, 0.0, 0.0, 10.0, 10.0)", "True"),
  ("oyun_fizik_daire_kutu(20.0, 20.0, 2.0, 0.0, 0.0, 10.0, 10.0)", "False"),
  ("oyun_fizik_adim(100.0, -20.0, 2.0)", "60.0"),
  ("oyun_fizik_ivme(10.0, -2.0, 3.0)", "4.0"),
  ("oyun_fizik_surtunme(10.0, 0.9)", "9.0"),
  ("oyun_fizik_sekme(10.0, 0.8)", "-8.0"),
  ("oyun_fizik_sekme(10.0, 0.0)", "0.0"),
  ("oyun_fizik_sekme(-5.0, 1.0)", "5.0"),
  ("oyun_fizik_kamera(50.0, 100.0)", "-50.0"),
 ],
 "ml": [
  ("ml_sigmoid(0.0)", "0.5"),
  ("ml_sigmoid(10.0) > 0.99", "True"),
  ("ml_dogrusal_tahmin(ml_dogrusal_egit([1.0, 2.0, 3.0], [3.0, 5.0, 7.0], 0.1, 500), 4.0) > 8.9", "True"),
  ("ml_dogrusal_egit([], [], 0.1, 100)", "[0.0, 0.0]"),
  ("ml_dogrusal_egit([1.0, 2.0], [3.0], 0.1, 100)", "[0.0, 0.0]"),
  ("ml_dogrusal_tahmin([2.0, 1.0], 4.0)", "9.0"),
  ("ml_lojistik_sinif(ml_lojistik_egit([-2.0, -1.0, 1.0, 2.0], [0.0, 0.0, 1.0, 1.0], 0.5, 200), 3.0, 0.5)", "1"),
  ("ml_lojistik_tahmin([], 2.0)", "0.5"),
  ("ml_lojistik_sinif([1.0, 0.0], -2.0, 0.5)", "0"),
  ("ml_knn_tahmin([0.0, 0.0, 1.0, 0.0, 10.0, 10.0, 11.0, 10.0], [0, 0, 1, 1], 2, [0.5, 0.5], 3)", "0"),
  ("ml_knn_tahmin([0.0, 0.0, 1.0, 0.0, 10.0, 10.0, 11.0, 10.0], [0, 0, 1, 1], 2, [10.5, 9.5], 3)", "1"),
  ("ml_knn_tahmin([], [], 2, [0.0, 0.0], 1)", "-1"),
  ("ml_kmeans_kumele([0.0, 0.0, 10.0, 10.0, 0.5, 0.5, 10.5, 10.5], 2, 2, 10)", "[0, 1, 0, 1]"),
  ("uzunluk(ml_kmeans_kumele([1.0, 2.0], 2, 3, 5))", "0"),
 ],
 "sinir": [
  ("sinir_sigmoid(0.0)", "0.5"),
  ("sinir_sigmoid_turev(0.5)", "0.25"),
  ("sinir_relu(-2.0)", "0.0"),
  ("sinir_relu_turev(3.0)", "1.0"),
  ("sinir_tanh(0.0)", "0.0"),
  ("sinir_tanh(-10.0) < -0.99", "True"),
  ("sinir_tanh_turev(1.0)", "0.0"),
  ("sinir_softmax([0.0, 0.0])", "[0.5, 0.5]"),
  ("sinir_softmax([1000.0, 1000.0])", "[0.5, 0.5]"),
  ("uzunluk(sinir_softmax([]))", "0"),
  ("sinir_mse([1.0, 0.0], [1.0, 1.0])", "0.5"),
  ("sinir_mse([1.0, 2.0], [1.0])", "0.0"),
  ("sinir_ileri([1.0], [0.0, 0.0, 0.0, 0.0], 1, 1, 1)", "[0.5]"),
  ("uzunluk(sinir_ileri([1.0], [0.0], 1, 1, 1))", "0"),
  ("uzunluk(sinir_egit_adim([1.0], [1.0], [0.5, 0.0], 1, 1, 1, 0.1))", "2"),
  ("uzunluk(sinir_egit_adim([], [1.0], [0.5, 0.0, 0.5, 0.0], 1, 1, 1, 0.1))", "4"),
  ("sinir_mse(sinir_ileri([1.0, 0.0], sinir_egit_tur(), 2, 2, 1), [1.0]) < 0.05", "True"),
 ],
 "metin_ai": [
  ('metin_ai_kucuk_tr("İSTANBUL IŞIK")', "istanbul ışık"),
  ('metin_ai_kucuk_tr("ÇĞIÖŞÜ")', "çğıöşü"),
  ('metin_ai_kelime_say("İstanbul istanbul IŞIK")', "{'istanbul': 2, 'ışık': 1}"),
  ('metin_ai_tf("elma armut elma kiraz", "elma")', "0.5"),
  ('metin_ai_tf("", "elma")', "0.0"),
  ('metin_ai_idf(["elma armut", "elma kiraz"], "elma")', "1.0"),
  ('metin_ai_idf([], "elma")', "0.0"),
  ('metin_ai_tfidf("elma armut", ["elma armut", "elma kiraz"], "elma")', "0.5"),
  ('metin_ai_ngram("bir iki üç", 2)', "['bir iki', 'iki üç']"),
  ('uzunluk(metin_ai_ngram("bir iki", 3))', "0"),
  ('metin_ai_levenshtein("kedi", "yedi")', "1"),
  ('metin_ai_levenshtein("", "abc")', "3"),
  ('metin_ai_levenshtein("ışık", "ısık")', "1"),
  ('metin_ai_jaccard("a b", "a b")', "1.0"),
  ('metin_ai_jaccard("a b", "c d")', "0.0"),
  ('metin_ai_jaccard("İstanbul ışık", "istanbul IŞIK")', "1.0"),
 ],
}

CASES.update({
 "renk": [
  ("renk_rgb(300, -10, 50)", "[255, 0, 50]"),
  ("renk_rgb_hsv([255, 0, 0])", "[0.0, 1.0, 1.0]"),
  ("renk_rgb_hsv([0, 0, 0])", "[0.0, 0.0, 0.0]"),
  ("renk_rgb_hsv([0, 255, 0])[0]", "120.0"),
  ("renk_hsv_rgb([0.0, 1.0, 1.0])", "[255, 0, 0]"),
  ("renk_hsv_rgb([120.0, 1.0, 1.0])", "[0, 255, 0]"),
  ("renk_hsv_rgb([240.0, 1.0, 1.0])", "[0, 0, 255]"),
  ("renk_hsv_rgb([60.0, 1.0, 1.0])", "[255, 255, 0]"),
  ("renk_hsv_rgb([300.0, 1.0, 1.0])", "[255, 0, 255]"),
  ("renk_hsv_rgb([0.0, 0.0, 0.0])", "[0, 0, 0]"),
  ("renk_hsv_rgb(renk_rgb_hsv([200, 100, 50]))", "[200, 100, 50]"),
  ("renk_karistir([0, 0, 0], [255, 255, 255], 0.5)", "[128, 128, 128]"),
  ("renk_karistir([10, 20, 30], [200, 100, 50], 1.0)", "[200, 100, 50]"),
  ("renk_ac([100, 100, 100], 0.5)", "[178, 178, 178]"),
  ("renk_ac([50, 100, 150], 1.0)", "[255, 255, 255]"),
  ("renk_koyulastir([200, 100, 0], 0.5)", "[100, 50, 0]"),
  ("renk_koyulastir([200, 100, 50], 1.0)", "[0, 0, 0]"),
  ("uzunluk(renk_gradyan([0, 0, 0], [255, 255, 255], 3))", "9"),
  ("uzunluk(renk_gradyan([0, 0, 0], [255, 255, 255], 0))", "0"),
  ("renk_gradyan([100, 0, 0], [200, 0, 0], 3)", "[100, 0, 0, 150, 0, 0, 200, 0, 0]"),
 ],
 "yapi": [
  ("yapi_yigin_ekle([1, 2], 3)", "[1, 2, 3]"),
  ("yapi_yigin_bak([], -1)", "-1"),
  ("yapi_yigin_cikar([1, 2, 3])", "[1, 2]"),
  ("uzunluk(yapi_yigin_cikar([]))", "0"),
  ("yapi_kuyruk_ekle([10, 20], 30)", "[10, 20, 30]"),
  ("yapi_kuyruk_bak([10, 20, 30], -1)", "10"),
  ("yapi_kuyruk_cikar([10, 20, 30])", "[20, 30]"),
  ("yapi_oncelik_ekle([2, 5], 3)", "[2, 3, 5]"),
  ("yapi_oncelik_ekle([5, 10], 1)", "[1, 5, 10]"),
  ("yapi_oncelik_bak([], -1)", "-1"),
  ("yapi_oncelik_cikar([2, 3, 5])", "[3, 5]"),
  ("yapi_kume_birlesim([1, 1], [1, 2])", "[1, 2]"),
  ("yapi_kume_kesisim([1, 2, 3], [2, 3, 4])", "[2, 3]"),
  ("yapi_kume_kesisim([2, 2, 3], [2, 4])", "[2]"),
  ("yapi_kume_var_mi([1, 2, 3], 5)", "False"),
 ],
 "oyun_animasyon": [
  ("anim_kare_sec(0.35, 0.1, 4, doğru)", "3"),
  ("anim_kare_sec(0.45, 0.1, 4, doğru)", "0"),
  ("anim_kare_sec(5.0, 0.1, 4, yanlış)", "3"),
  ("anim_pingpong_kare(0.4, 0.1, 4)", "2"),
  ("anim_ilerleme(0.5, 2.0)", "0.25"),
  ("anim_bitti_mi(2.0, 2.0)", "True"),
  ("anim_lerp(0.0, 100.0, 0.25)", "25.0"),
  ("anim_ease_in(0.5)", "0.25"),
  ("anim_ease_out(0.5)", "0.75"),
  ("anim_ease_in_out(0.5)", "0.5"),
  ("anim_smoothstep(0.5)", "0.5"),
  ("anim_gecis(0.0, 10.0, 0.5, 1)", "2.5"),
  ("anim_bekleme_guncelle(1.5, 0.5)", "1.0"),
  ("anim_bekleme_guncelle(0.2, 0.5)", "0.0"),
  ("anim_hazir_mi(0.0)", "True"),
  ("anim_sayac_tetik_mi(0.8, 0.3, 1.0)", "True"),
  ("anim_sayac_sonraki(0.75, 0.5, 1.0) < 0.26", "True"),
 ],
 "oyun_efekt": [
  ("uzunluk(efekt_havuz_olustur(10))", "70"),
  ("efekt_aktif_say(efekt_patlama(efekt_havuz_olustur(10), 10, 5.0, 5.0, 4, 7), 10)", "4"),
  ("efekt_aktif_say(efekt_patlama(efekt_havuz_olustur(3), 3, 5.0, 5.0, 9, 7), 3)", "3"),
  ("efekt_aktif_say(efekt_guncelle(efekt_patlama(efekt_havuz_olustur(10), 10, 0.0, 0.0, 5, 3), 10, 2.0, 100.0), 10)", "0"),
  ("efekt_aktif_mi(efekt_kivilcim(efekt_havuz_olustur(4), 4, 0.0, 0.0, 1, 5), 0)", "True"),
  ("efekt_aktif_mi(efekt_havuz_olustur(4), 0)", "False"),
  ("efekt_omur_orani(efekt_ekle(efekt_havuz_olustur(2), 2, 0.0, 0.0, 0.0, 0.0, 2.0, 2), 0)", "1.0"),
  ("efekt_omur_orani(efekt_guncelle(efekt_ekle(efekt_havuz_olustur(2), 2, 0.0, 0.0, 0.0, 0.0, 2.0, 1), 2, 0.5, 0.0), 0)", "0.75"),
  ("efekt_aktif_say(efekt_temizle(efekt_duman(efekt_havuz_olustur(5), 5, 0.0, 0.0, 5, 1), 5), 5)", "0"),
  ("efekt_guncelle(efekt_ekle(efekt_havuz_olustur(1), 1, 0.0, 0.0, 10.0, 0.0, 5.0, 1), 1, 1.0, 10.0)", "[10.0, 10.0, 10.0, 10.0, 4.0, 5.0, 1.0]"),
 ],
 "oyun_harita": [
  ("harita_indis(2, 1, 5)", "7"),
  ("harita_sinir_mi(5, 1, 5, 5)", "False"),
  ("harita_dolu(3, 2)", "[1, 1, 1, 1, 1, 1]"),
  ("uzunluk(harita_dolu(0, 3))", "0"),
  ("harita_labirent(9, 9, 42) == harita_labirent(9, 9, 42)", "True"),
  ('degistir(harita_yazdir_metin(harita_dolu(2, 2), 2, 2), "\\n", "/")', "##/##"),
  ("uzunluk(harita_magara(20, 12, 7, 45, 3))", "240"),
  ("uzunluk(harita_oda_koridor(30, 20, 4, 9))", "600"),
  ("harita_labirent(7, 7, 1)[8]", "0"),
 ],
 "oyun_yol": [
  ("oy_indis(4, 3, 5)", "19"),
  ("oy_sinir_icinde_mi(-1, 0, 5, 5)", "False"),
  ("oy_gecilir_mi([0, 1, 0, 0], 2, 2, 1, 0)", "False"),
  ("uzunluk(oy_harita_bos(3, 2))", "6"),
  ("oy_hucre_koy(oy_harita_bos(3, 3), 3, 3, 1, 1, 1)[4]", "1"),
  ("oy_hucre_koy(oy_harita_bos(3, 3), 3, 3, 5, 5, 1)[0]", "0"),
  ("oy_manhattan(3, 4, 0, 0)", "7"),
  ("oy_bfs_yol(oy_hucre_koy(oy_hucre_koy(oy_harita_bos(3, 3), 3, 3, 1, 0, 1), 3, 3, 1, 1, 1), 3, 3, 0, 0, 2, 0)", "[0, 3, 6, 7, 8, 5, 2]"),
  ("oy_bfs_yol(oy_harita_bos(3, 3), 3, 3, 1, 1, 1, 1)", "[4]"),
  ("uzunluk(oy_bfs_yol(oy_hucre_koy(oy_hucre_koy(oy_harita_bos(3, 3), 3, 3, 1, 0, 1), 3, 3, 0, 1, 1), 3, 3, 0, 0, 2, 2))", "0"),
  ("oy_astar_yol(oy_hucre_koy(oy_hucre_koy(oy_harita_bos(3, 3), 3, 3, 1, 0, 1), 3, 3, 1, 1, 1), 3, 3, 0, 0, 2, 0)", "[0, 3, 6, 7, 8, 5, 2]"),
  ("uzunluk(oy_astar_yol(oy_harita_bos(5, 5), 5, 5, 0, 0, 4, 4))", "9"),
  ("uzunluk(oy_astar_yol(oy_hucre_koy(oy_hucre_koy(oy_harita_bos(3, 3), 3, 3, 1, 0, 1), 3, 3, 0, 1, 1), 3, 3, 0, 0, 2, 2))", "0"),
  ("uzunluk(oy_astar_yol(harita_labirent(15, 15, 5), 15, 15, 1, 1, 13, 13)) == uzunluk(oy_bfs_yol(harita_labirent(15, 15, 5), 15, 15, 1, 1, 13, 13))", "True"),
 ],
 "bicim": [
  ('bicim_sola_yasla("CAN", 6, " ") + "|"', "CAN   |"),
  ('bicim_saga_yasla("CAN", 6, " ")', "   CAN"),
  ('bicim_saga_yasla("7", 3, "0")', "007"),
  ('bicim_ortala("CAN", 7, "-")', "--CAN--"),
  ('bicim_ortala("CAN", 6, "-")', "-CAN--"),
  ('bicim_yer_tutucu("Ad: {}, Yaş: {}", ["Ali", "25"])', "Ad: Ali, Yaş: 25"),
  ('bicim_yer_tutucu("{} {}", ["a"])', "a {}"),
  ('bicim_binlik_ayrac(1234567, ".")', "1.234.567"),
  ('bicim_binlik_ayrac(-1000, ",")', "-1,000"),
  ('bicim_binlik_ayrac(999, ",")', "999"),
  ('bicim_ondalik(3.14159, 2)', "3.14"),
  ('bicim_ondalik(2.5, 0)', "3"),
  ('bicim_ondalik(0.05, 1)', "0.1"),
  ('bicim_ondalik(-0.001, 2)', "0.00"),
  ('bicim_ondalik(-1.5, 2)', "-1.50"),
  ('degistir(bicim_tablo(["ad", "yas"], ["Ali", "25", "Veli", "30"], 4), "\\n", "/") + "|"', "ad   | yas /-----+-----/Ali  | 25  /Veli | 30  |"),
 ],
 "desen": [
  ('desen_eslesir_mi("CAN123", "\\\\w*\\\\d\\\\d\\\\d")', "True"),
  ('desen_eslesir_mi("aba", "*a")', "True"),
  ('desen_eslesir_mi("abc", "*a")', "False"),
  ('desen_eslesir_mi("abc", "a?c")', "True"),
  ('desen_eslesir_mi("abc", "a*")', "True"),
  ('desen_eslesir_mi("", "*")', "True"),
  ('desen_eslesir_mi("qwx", "\\\\w\\\\w\\\\w")', "True"),
  ('desen_eslesir_mi("şğ", "\\\\w\\\\w")', "True"),
  ('desen_bul("kod: 42", "\\\\d\\\\d")', "5"),
  ('desen_bul("abc", "x")', "-1"),
  ('desen_hepsini_bul("a1 b2 c3", "\\\\w\\\\d")', "['a1', 'b2', 'c3']"),
  ('desen_degistir("tel: 123-456", "\\\\d", "#")', "tel: ###-###"),
 ],
 "kodlama": [
  ('kodlama_hex_kodla([10, 255])', "0aff"),
  ('kodlama_hex_coz("0aFF")', "[10, 255]"),
  ('uzunluk(kodlama_hex_coz("abc"))', "0"),
  ('kodlama_base64_kodla("CAN")', "Q0FO"),
  ('kodlama_base64_kodla("CA")', "Q0E="),
  ('kodlama_base64_kodla("C")', "Qw=="),
  ('kodlama_base64_kodla("çok güzel İŞ")', "w6dvayBnw7x6ZWwgxLDFng=="),
  ('kodlama_base64_coz("w6dvayBnw7x6ZWwgxLDFng==")', "çok güzel İŞ"),
  ('kodlama_base64_coz("Q0FO")', "CAN"),
  ('kodlama_base64_coz("Q0F")', ""),
  ('kodlama_crc32("123456789")', "3421780262"),
  ('kodlama_crc32("çok güzel İŞ")', "1113895402"),
  ('kodlama_crc32("")', "0"),
  ('kodlama_fnv1a("a")', "3826002220"),
  ('kodlama_fnv1a("çok güzel İŞ")', "2511088593"),
 ],
 "geometri": [
  ("geo_cokgen_alan([0.0, 0.0, 4.0, 0.0, 4.0, 3.0, 0.0, 3.0])", "12.0"),
  ("geo_nokta_icinde_mi(2.0, 1.0, [0.0, 0.0, 4.0, 0.0, 4.0, 3.0, 0.0, 3.0])", "True"),
  ("geo_nokta_icinde_mi(5.0, 1.0, [0.0, 0.0, 4.0, 0.0, 4.0, 3.0, 0.0, 3.0])", "False"),
  ("geo_dogru_kesisir_mi(0.0, 0.0, 2.0, 2.0, 0.0, 2.0, 2.0, 0.0)", "True"),
  ("geo_dogru_kesisir_mi(0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 1.0)", "False"),
  ("tam_sayı(geo_dondur(1.0, 0.0, 0.0, 0.0, 90.0)[1] * 1000.0 + 0.5)", "1000"),
  ("geo_disbukey_ortu([0.0, 0.0, 2.0, 0.0, 1.0, 1.0, 2.0, 2.0, 0.0, 2.0])", "[0.0, 0.0, 2.0, 0.0, 2.0, 2.0, 0.0, 2.0]"),
 ],
 "oyun_yapayzeka": [
  ("yz_mesafe(0.0, 0.0, 3.0, 4.0)", "5.0"),
  ("yz_goruyor_mu(0.0, 0.0, 1.0, 0.0, 5.0, 0.0, 10.0, 45.0)", "True"),
  ("yz_goruyor_mu(0.0, 0.0, 1.0, 0.0, -5.0, 0.0, 10.0, 45.0)", "False"),
  ("yz_durum_guncelle(0, 100, 20, doğru, 5.0, 20.0)", "2"),
  ("yz_yaklas(0.0, 0.0, 10.0, 0.0, 2.0, 1.0)", "[2.0, 0.0]"),
 ],
 "oyun_envanter": [
  ('env_adet(env_ekle(env_olustur(), "odun", 5, 10), "odun")', "5"),
  ('env_adet(env_ekle(env_ekle(env_olustur(), "odun", 8, 10), "odun", 5, 10), "odun")', "10"),
  ('env_var_mi(env_ekle(env_olustur(), "tas", 3, 10), "tas", 4)', "False"),
  ('env_para_al(env_para_harca(env_para_ekle(env_olustur(), 50), 80))', "50"),
  ('env_uretilebilir_mi(env_ekle(env_ekle(env_olustur(), "odun", 5, 10), "tas", 3, 10), ["odun", "tas"], [2, 1])', "True"),
  ('env_adet(env_uret(env_ekle(env_ekle(env_olustur(), "odun", 5, 10), "tas", 3, 10), ["odun", "tas"], [2, 1], "balta", 1), "balta")', "1"),
  ('env_adet(env_metinden_yukle(env_metne_kaydet(env_ekle(env_olustur(), "odun", 7, 10))), "odun")', "7"),
 ],
 "karar": [
  ("karar_agac_tahmin(karar_agac_egit([1.0, 1.0, 2.0, 1.0, 8.0, 9.0, 9.0, 9.0], [0, 0, 1, 1], 2), [1.5, 1.0])", "0"),
  ("karar_agac_tahmin(karar_agac_egit([1.0, 1.0, 2.0, 1.0, 8.0, 9.0, 9.0, 9.0], [0, 0, 1, 1], 2), [8.5, 9.0])", "1"),
  ("karar_nb_tahmin(karar_nb_egit([1, 0, 1, 1, 0, 1, 0, 0], [0, 0, 1, 1], 2), [1, 0])", "0"),
 ],
 "birim": [
  ('birim_uzunluk_cevir(1.0, "km", "m")', "1000.0"),
  ('birim_uzunluk_cevir(250.0, "cm", "m")', "2.5"),
  ('birim_agirlik_cevir(2.0, "kg", "g")', "2000.0"),
  ('birim_agirlik_cevir(1.0, "ton", "kg")', "1000.0"),
  ('birim_sicaklik_cevir(0.0, "C", "F")', "32.0"),
  ('birim_sicaklik_cevir(0.0, "C", "K")', "273.15"),
  ('birim_hiz_cevir(10.0, "ms", "kmh")', "36.0"),
  ('birim_hiz_cevir(72.0, "kmh", "ms")', "20.0"),
  ('birim_veri_cevir(1.0, "KB", "B")', "1024.0"),
  ('birim_veri_cevir(2.0, "MB", "KB")', "2048.0"),
 ],
 "buyuk_sayi": [
  ('bs_temizle("00042")', "42"),
  ('bs_temizle("000")', "0"),
  ('bs_karsilastir("1000", "999")', "1"),
  ('bs_karsilastir("05", "5")', "0"),
  ('bs_topla("999999999999", "1")', "1000000000000"),
  ('bs_topla("123", "456")', "579"),
  ('bs_cikar("1000", "1")', "999"),
  ('bs_cikar("5", "10")', "0"),
  ('bs_carp("123456789", "2")', "246913578"),
  ('bs_carp("99999", "0")', "0"),
  ('bs_carp("12345678901234567890", "98765432109876543210")', "1219326311370217952237463801111263526900"),
  ('bs_topla("99999999999999999999", "1")', "100000000000000000000"),
 ],
 "cizge": [
  ("uzunluk(cizge_olustur(3))", "9"),
  ("uzunluk(cizge_olustur(0))", "0"),
  ("cizge_kenar_ekle(cizge_olustur(3), 3, 0, 1, 5)[1]", "5"),
  ("cizge_yonsuz_kenar_ekle(cizge_olustur(3), 3, 0, 2, 3)[2] + cizge_yonsuz_kenar_ekle(cizge_olustur(3), 3, 0, 2, 3)[6]", "6"),
  ("cizge_dfs(cizge_kenar_ekle(cizge_kenar_ekle(cizge_olustur(3), 3, 0, 1, 1), 3, 1, 2, 1), 3, 0)", "[0, 1, 2]"),
  ("uzunluk(cizge_dfs(cizge_kenar_ekle(cizge_olustur(3), 3, 0, 1, 1), 3, 0))", "2"),
  ("cizge_dijkstra(cizge_kenar_ekle(cizge_kenar_ekle(cizge_kenar_ekle(cizge_olustur(3), 3, 0, 1, 2), 3, 1, 2, 3), 3, 0, 2, 10), 3, 0)[2]", "5"),
  ("cizge_dijkstra(cizge_kenar_ekle(cizge_olustur(3), 3, 0, 1, 2), 3, 0)[2]", "1000000000"),
  ("cizge_bagli_parcalar(cizge_yonsuz_kenar_ekle(cizge_yonsuz_kenar_ekle(cizge_olustur(4), 4, 0, 1, 1), 4, 2, 3, 1), 4)[0] == cizge_bagli_parcalar(cizge_yonsuz_kenar_ekle(cizge_yonsuz_kenar_ekle(cizge_olustur(4), 4, 0, 1, 1), 4, 2, 3, 1), 4)[1]", "True"),
  ("cizge_bagli_parcalar(cizge_yonsuz_kenar_ekle(cizge_yonsuz_kenar_ekle(cizge_olustur(4), 4, 0, 1, 1), 4, 2, 3, 1), 4)[0] == cizge_bagli_parcalar(cizge_yonsuz_kenar_ekle(cizge_yonsuz_kenar_ekle(cizge_olustur(4), 4, 0, 1, 1), 4, 2, 3, 1), 4)[2]", "False"),
  ("cizge_topolojik_sira(cizge_kenar_ekle(cizge_kenar_ekle(cizge_olustur(3), 3, 0, 1, 1), 3, 1, 2, 1), 3)", "[0, 1, 2]"),
  ("uzunluk(cizge_topolojik_sira(cizge_kenar_ekle(cizge_kenar_ekle(cizge_olustur(2), 2, 0, 1, 1), 2, 1, 0, 1), 2))", "0"),
 ],
})

# sinir_egit_tur: XOR benzeri küçük bir eğitim için yardımcı (programın başına eklenir)
PRE = {"oyun_harita": 'içe_aktar "std/metin.can"\n', "oyun_yol": 'içe_aktar "std/oyun_harita.can"\n', "sinir": '''fn sinir_egit_tur(): liste[ondalık]
    değişken w: liste[ondalık] = [0.3, -0.2, 0.4, 0.1, 0.5, -0.3, 0.2]
    değişken t = 0
    iken t < 300
        w = sinir_egit_adim([1.0, 0.0], [1.0], w, 2, 2, 1, 0.5)
        w = sinir_egit_adim([0.0, 1.0], [1.0], w, 2, 2, 1, 0.5)
        w = sinir_egit_adim([0.0, 0.0], [0.0], w, 2, 2, 1, 0.5)
        t = t + 1
    son
    döndür w
son
'''}

def calistir(modul, kod):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "t.can")
        with open(p, "w", encoding="utf-8") as f:
            f.write(kod)
        r = subprocess.run([sys.executable, "-m", "can", p, "--allow", "console.write"], capture_output=True,
                           text=True, encoding="utf-8", env=dict(os.environ, PYTHONPATH=ROOT), timeout=300, cwd=ROOT)
    return (r.stdout + r.stderr).strip()

class StdlibGemini(unittest.TestCase):
    def test_dersler(self):
        """docs/CAN_DERSLERI.md: her dersin ilk kod bloğu çalışır, çıktısı 'Beklenen çıktı' ile aynıdır."""
        import re
        with open(os.path.join(ROOT, "docs", "CAN_DERSLERI.md"), encoding="utf-8") as f:
            t = f.read()
        parcalar = re.split(r"^## (Ders \d+[^\n]*)\n", t, flags=re.M)
        self.assertEqual((len(parcalar) - 1) // 2, 25)
        for i in range(1, len(parcalar), 2):
            kod = re.search(r"```can\n(.*?)```", parcalar[i + 1], re.S).group(1)
            m = re.search(r"Beklenen çıktı: `([^`]*)`", parcalar[i + 1]) or re.search(r"Beklenen çıktı:\n```\n(.*?)\n```", parcalar[i + 1], re.S)
            self.assertEqual(calistir("ders", kod), m.group(1).strip(), parcalar[i])

    def _olay(self, dosya, ad, degerler, durum=""):
        """Örnekteki olay() işlevini tek başına çağırır (pencere çalıştırıcısı gibi, her olay yeni VM)."""
        from can.engine import run_program
        with open(os.path.join(ROOT, "examples", dosya), encoding="utf-8") as f:
            kaynak = f.read()
        kaynak = kaynak[:kaynak.index("değişken ilk =")]
        lit = durum.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        satirlar = []
        run_program(kaynak + f'yazdır(olay("{ad}", "{degerler}", "{lit}"))\n', grants=frozenset({"console.write"}),
                    root=ROOT, max_steps=20_000_000, output=satirlar.append)
        r = "\n".join(satirlar)
        return r, r[r.index("DURUM:") + 6:].strip("\n")

    def test_ornek_butce_gecersiz_girdi(self):
        _, d = self._olay("ornek_butce.can", "gelir_ekle", "ad=Maas;x=y&tutar=1000")
        r, d = self._olay("ornek_butce.can", "gider_ekle", "ad=Kira&tutar=abc", d)
        self.assertIn("say=1;", d)
        r, d = self._olay("ornek_butce.can", "gider_ekle", "ad=Kira&tutar=400", d)
        self.assertIn("say=2;", d)
        self.assertIn("Net: 600 TL", r)

    def test_ornek_kelime_bosluk(self):
        r, _ = self._olay("ornek_kelime.can", "kontrol", "cevap=  APPLE ")
        self.assertIn("Doğru!", r)

    def test_oyun_olaylari(self):
        for dosya in ("ornek_tetris.can", "ornek_platform.can", "ornek_uzay.can"):
            r, d = self._olay(dosya, "yeniden", "")
            r, d = self._olay(dosya, "tus", "tus=Left", d)
            r, d = self._olay(dosya, "tik", "", d)
            self.assertIn("baslik|", r, dosya)

    def test_ornek_ciftlik(self):
        from can.engine import run_program
        with open(os.path.join(ROOT, "examples", "ornek_ciftlik.can"), encoding="utf-8") as f:
            kaynak = f.read()
        satirlar = []
        run_program(kaynak, grants=frozenset({"console.write"}), root=ROOT, max_steps=20_000_000, output=satirlar.append)
        self.assertIn("Küçük Çiftlik", "\n".join(satirlar))

    def test_ornek_zindan(self):
        from can.engine import run_program
        with open(os.path.join(ROOT, "examples", "ornek_zindan.can"), encoding="utf-8") as f:
            kaynak = f.read()
        satirlar = []
        run_program(kaynak, grants=frozenset({"console.write"}), root=ROOT, max_steps=20_000_000, output=satirlar.append)
        cikti = "\n".join(satirlar)
        self.assertIn("tuval|sahne|300|300|", cikti)
        self.assertIn("DURUM:", cikti)
        self.assertIn("harita=", cikti)

def _yap(modul, vakalar):
    def t(self):
        kod = f'içe_aktar "std/{modul}.can"\n' + PRE.get(modul, "") + "".join(f"yazdır({e})\n" for e, _ in vakalar)
        cikti = calistir(modul, kod).split("\n")
        self.assertEqual(cikti, [b for _, b in vakalar], modul)
    return t

for _m, _v in CASES.items():
    setattr(StdlibGemini, f"test_{_m}", _yap(_m, _v))

if __name__ == "__main__":
    unittest.main()
