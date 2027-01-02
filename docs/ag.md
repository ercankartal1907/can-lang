# İnternet, saat, tarih ve JSON (2.8.5)

```text
içe_aktar "std/json.can"
içe_aktar "std/tarih.can"

yazdır(zaman_metin(simdi()))
let cevap = web_al("http://localhost:8000/api/saat")
yazdır(json_deger(cevap, "mesaj"))
```

Çalıştır: `python -m can program.can --allow network.connect`

- `web_al(adres)` internetten metin indirir (en çok 1 MB, 10 saniye). `network.connect` izni gerekir; bu izin bilgisayarının ulaşabildiği her adrese bağlanmayı açar, yalnızca güvendiğin programlara ver.
- `simdi()` Unix zamanıdır (1970'ten beri saniye); `std/tarih.can` bunu tarihe çevirir (UTC): `tarih_metin`, `zaman_metin`, `hafta_gunu_adi`, `ay_adi`, `zaman_yap`...
- `std/json.can`: `json_nesne`, `json_liste`, `json_metin` ile JSON yazılır; `json_deger(js, "alan")`, `json_ham`, `json_dizi_deger` ile okunur.
