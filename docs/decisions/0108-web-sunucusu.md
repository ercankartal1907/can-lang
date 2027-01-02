# 0108: Web sitesi yazma ve yerel web sunucusu (2.8.4)

Status: accepted

## Sorun
CAN ile HTML dosyası yazılabiliyordu ama sayfayı tarayıcıda açacak bir sunucu ve sayfa üretmeyi kolaylaştıran araçlar yoktu.

## Karar
1. `std/web.can`: sayfa, baslik1/2, paragraf, baglanti, resim, madde_listesi, tablo, form_html, html_kacis, sorgu_al, url_coz.
   Kullanıcıdan gelen her metin `html_kacis` ile konur (sayfa araçları bunu kendileri yapar).
2. `can sunucu [klasör]`: klasördeki dosyaları sunar (Python http.server, klasör dışına çıkamaz).
3. `can web program.can`: her istekte programdaki `fn istek(yol: metin, sorgu: metin): metin` çağrılır. POST gövdesi sorguya eklenir.
   Yanıt `DURUM 404` satırıyla başlarsa durum kodu o olur; `<` ile başlayan gövde html, `{`/`[` json, diğeri düz metindir.
   Program her istekte baştan çalışır (durum tutmaz), tek seferde bir istek (kilit), en çok 20 milyon adım.
4. Güvenlik: yalnızca 127.0.0.1'e bağlanır (`--herkes` ile açıkça değiştirilir); program yalnızca `--allow` ile verilen izinlerle
   çalışır (varsayılan console.write, dosya/ağ yok); istekten gelen yol ve sorgu CAN koduna dönüşmeden önce her şüpheli karakter
   `\xNN` olarak kaçışlanır (`can_literal`), bu yüzden istek kod enjekte edemez; POST gövdesi 64 KiB ile sınırlıdır.

## Sonuç
Sınırlar: oturum/çerez, veritabanı ve yüksek trafik yok; sunucu geliştirme içindir, internete açmak için uygun değildir.
