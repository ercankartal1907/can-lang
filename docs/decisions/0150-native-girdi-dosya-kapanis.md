# 0150 — Native girdi, dosya ve kapanış

Status: accepted

Girdi: `can/native/x86_io.py`. 4096 baytlık tampon; satır `\n`, `\r` veya `\r\n` ile biter. Girdi biterse ve UTF-8 bozuksa VM ile aynı hata.

Dosya: `can/filesystem.py` kuralları. Program tek bir klasörün içinde çalışır (`--sandbox`; derlenmiş programda başlatıldığı yerdeki `.can_sandbox`, ilk kullanımda açılır). Mutlak yol, sürücü, `..`, sembolik bağ, çok bağlantılı dosya ve 4.000.000 bayttan büyük dosya reddedilir. Yol parça parça `openat` ve `O_NOFOLLOW` ile yürünür; denetim ile açma arasında araya bağ konamaz.

İzin: çalışırken değil derlerken verilir. Verilmemiş izin isteyen program derlenmez.

Kapanış: başvuru sayılı bir blok: kodun adresi, tutulan değerlerin tür tanımı, değerler. Çağrıda tutulan değerler ilk argümanlardır. Adıyla kullanılan işlev hiç silinmeyen sabit bir bloktur. Çekirdek görüntüsünde de çalışır.

Test: `tests/test_x86_girdi_dosya.py` (50 yol × 4 işlem, iki motorda aynı yanıt ve diskte aynı dosyalar), `tests/test_x86_kapanis.py` (rastgele programlar, geride blok kalmıyor, v86'da açılış).

Sınırlar: işletim sisteminin kendi hata sözü (`[Errno 13] ...`) native'de yazılmaz. Okunan metinler de geri verilmez: 32 MiB'lik yığın, büyük dosyaları defalarca okuyan programda dolar. Ağ ve saat yok. Çekirdek görüntüsünde girdi ve dosya yok.
