# 0109: İnternet istemcisi, zaman, tarih ve JSON (2.8.5)

Status: accepted

## Sorun
CAN programları internetten veri çekemiyor, saati bilemiyor, tarih hesaplayamıyor ve JSON okuyup yazamıyordu.

## Karar
- `web_al(adres)` (`http_get`): `network.connect` izniyle metin indirir. Yalnızca http/https, adreste kullanıcı adı/parola yok,
  en çok 3 yönlendirme (http/https dışına yönlendirme reddedilir), 10 sn zaman aşımı, yanıt en çok 1 MB ve UTF-8 olmalı.
  Yorumlayıcı, IR ve VM'de çalışır (`net.get` sistem çağrısı); WASM ve yerel x86 reddeder.
- `simdi()` (`now`): Unix saniyesi, izin gerektirmez (`time.now`). Sistem çağrılarında yetenek `None` olabildiği için
  lower.py artık `None` yeteneği modül bildirimine eklemez (VM doğrulaması bunu hata sayıyordu).
- `std/tarih.can` (UTC takvimi: yıl/ay/gün/saat, hafta günü, zaman_metin, zaman_yap, artık yıl), `std/json.can` (json_metin, json_nesne,
  json_liste, json_deger, json_ham, dizi erişimi). JSON okuyucu eksiksiz bir ayrıştırıcı değil, ama kaçışlı metinleri ve iç içe yapıları atlar.
- `std/matematik.can`'daki `bolum` ikili bölmeye çevrildi (eksi sayılarda aşağı yuvarlar); tarih hesabı 100 000 adım bütçesine sığsın diye.

## Sonuç
`network.connect` bilgisayarın erişebildiği her adrese (yerel ağ dahil) bağlanmayı açar; yalnızca güvenilen programlara verilmeli.
Saat dilimi yok (UTC). Sınırlar: JSON sayıları metin olarak okunur (`tam_sayı(json_deger(...))`).
