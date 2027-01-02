# 0127 — `web_gonder`, std/yapay.can, std/dosya.can (2.18.1)

Status: accepted (2.18.1)

**web_gonder(adres, govde)** (takma ad `http_post`): metin gövdeyi POST eder, yanıt metnini döndürür. `web_al` ile aynı sınırlar ve aynı izin (`network.connect`): yalnızca http/https, adreste kullanıcı/parola yok, 3 yönlendirme, 10 sn, 1 MB, UTF-8. Gövde `{` veya `[` ile başlıyorsa `application/json`, değilse `text/plain`. Sistem çağrısı `net.post`; yorumlayıcı ve VM'de çalışır, WASM/x86 `web_al` gibi reddeder.

**std/yapay.can**: OpenAI uyumlu `/v1/chat/completions` konuşur (CAN Asistan'ın yerel llama-server'ı, Ollama vb.). `yapay_sor(adres, soru)`, `yapay_sor_ayrintili`, `yapay_istek`, `yapay_istek_mesajlar` (çok turlu), `yapay_cevap`, `yapay_hata`, `yapay_kod_ayikla` (ilk ``` bloğu). Anahtar/parola taşımaz (başlık eklenemez): yalnızca anahtarsız yerel sunucular içindir. Sıcaklık JSON sayısı olarak metin verilir (`/` tam sayıda yok). Not: `json_coz_metin` \uXXXX ile gelen ASCII dışı harfleri çözemez ("?"); llama-server ham UTF-8 gönderdiği için sorun olmaz. CAN Asistan'ın kod modu `kaynak_dogrula` arayüzüne dokunulmadı.

**std/dosya.can**: saf metin yol işleri (yol_birlestir, dosya_adi, dizin_adi, uzanti, uzantisiz_ad, uzanti_degistir, uzantiya_gore, satirlara_bol). Dosya sistemine dokunmaz, izin gerektirmez.

Sınama: `tests/test_yapay_dosya.py` (sahte sohbet sunucusu, iki motor, izin yok → hata). Çekirdek ve imajlar 2.18.0 ile aynı.
