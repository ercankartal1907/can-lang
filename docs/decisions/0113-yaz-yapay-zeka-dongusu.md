# 0113: `can yaz`: yapay zekaya program yazdırma (2.11.1)

Status: accepted

## Sorun
Yapay zekanın yazdığı kod CAN'de çoğu kez çalışmıyor: model dili tanımıyor, Python ya da uydurma komut yazıyor.

## Karar
`can yaz "istek"` Claude'a CAN başvurusunu (komutlar, kütüphane, sözdizimi, bilinen tuzaklar) verip tek kod bloğu ister.
Gelen kod çalıştırılmadan denetlenir: söz dizimi, `içe_aktar` (std/ dahil), tür kuralları (lowering), tanımsız adlar (`kontrol`).
Sorun varsa hata metni modele geri verilir ve en çok 3 denemeye kadar düzelttirilir. Sonuçta kod, hangi `içe_aktar`/`--allow` gerektiği ve
denetimi geçip geçmediği yazılır. `-o dosya.can` ile kaydedilir; var olan dosyanın üzerine yazılmaz.

## Güvenlik
Kod asla otomatik çalıştırılmaz; yalnızca denetlenir. Ağa yalnızca sen `can yaz` yazdığında ve ANTHROPIC_API_KEY varken çıkılır; gönderilen:
isteğin ve CAN başvurusu (dosyaların değil). Anahtar yoksa çevrimdışı öneri (`can ne`) gösterilir.
