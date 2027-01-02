# 0128 — `can pencere` ve std/pencere.can (2.18.2)

Status: accepted (2.18.2)

Yeni dil sözdizimi/op eklemek beş motoru değiştirir; bunun yerine `can web` modelini pencereye uyguladık: program `arayuz(durum)` ile öğeleri satır satır anlatır, `olay(ad, degerler, durum)` yeni durumu verir; her olayda `run_program` ile yeniden çalışır (izin kümesi aynı, 20M adım sınırı). Tk ön yüzü (`can/pencere.py: run_tk`) yalnızca çizer ve girdileri toplar; bütün mantık (`parse_ui`, `PencereProgram`) Tk'siz sınanır (`--yaz`, `--tikla`). Girdi değerleri programa `a=b&c=d` metni olarak gider, yalnızca ayraçlar %XX'lenir (std/web.can `url_coz` UTF-8 bayt çözmediği için Türkçe harfler ham kalır). Olay adı ASCII ve ≤32. Öğe sayısı ≤200. Tk gerçek pencerede denenmedi (tkinter yok). Linux CAN OS'ta tkinter var (Asistan de kullanıyor). Çekirdek ve imajlar 2.18.0 ile aynı.
